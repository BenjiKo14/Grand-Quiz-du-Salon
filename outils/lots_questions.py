"""Ajouter beaucoup de questions sans se tromper : contrôle d'un lot, relecture « à l'aveugle », fusion dans questions/.

Un lot = un fichier « <type>__<nom>.json » (une liste de questions, au format de la banque <type>). Étapes :
  python outils/lots_questions.py existantes qcm "géographie"      ce qui existe déjà (à ne pas refaire)
  python outils/lots_questions.py controler LOT.json               format, longueurs, doublons (banque + lot)
  python outils/lots_questions.py aveugle LOT.json                 écrit LOT.aveugle.json : les questions SANS la réponse
  (un relecteur répond dans LOT.verdict.json : [{"n": 0, "r": <sa réponse>, "sur": true, "pb": "…"}])
  python outils/lots_questions.py fusionner DOSSIER [--ecrire]     garde ce que le relecteur a retrouvé seul, sans doublon,
                                                                   et l'écrit dans questions/<type>_<nom>.json
Une question est rejetée si le relecteur répond autre chose, n'est pas sûr, signale un problème ou l'a oubliée.
"""
import io
import json
import random
import re
import signal
import sys
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402

VIDES = set("""le la les l un une des du de d a au aux en et ou est sont etait qui que quoi quel quelle quels quelles
    dans par pour sur avec son sa ses ce cette ces il elle ils elles on y se s n ne pas plus c qu lequel laquelle comment
    combien ou quand fut ont comme entre chez salon serait premier premiere capable""".split())


def mots(texte):
    s = server.unicodedata.normalize("NFD", str(texte).lower().replace("œ", "oe"))
    s = "".join(c for c in s if not server.unicodedata.combining(c))
    return {m[:7] for m in re.findall(r"[a-z0-9]+", s) if m not in VIDES}


def proche(a, b):
    """Part de mots communs entre deux textes (0 à 1)."""
    return len(a & b) / len(a | b) if a and b else 0.0


class Deja:
    """Les fiches déjà vues, rangées par mot et par réponse : on ne compare qu'à celles qui ont quelque chose en commun."""

    def __init__(self, type_, questions=()):
        self.type, self.index = type_, {}
        for q in questions:
            self.ajouter(fiche(type_, q))

    def _cles(self, f):
        return [("t", f[0])] * bool(f[0]) + [("m", m) for m in f[1]] + [("r", r) for r in f[2]]

    def ajouter(self, f):
        for c in self._cles(f):
            self.index.setdefault(c, []).append(f)

    def pareille(self, f):
        vues = set()
        for c in self._cles(f):
            for v in self.index.get(c, ()):
                if id(v) not in vues:
                    vues.add(id(v))
                    if doublon(self.type, f, v):
                        return v


def fiche(type_, q):
    f = _fiche(type_, q)
    return (server.normaliser(f[0]),) + f[1:]


def _fiche(type_, q):
    """(clé exacte, mots de l'énoncé, ensemble des réponses) : ce qui sert à reconnaître un doublon."""
    if type_ == "qui":
        t = q if isinstance(q, str) else q["q"]
        return t, mots(t), set()
    n = server.sans_article
    if type_ == "tiroir":
        return n(q["reponse"]), set(), {n(q["reponse"])}
    if type_ == "intrus":
        return "", set(), {n(x) for x in [q["bonne"]] + q["fausses"]}
    if type_ == "plusmoins":
        return "", mots(q["q"]), {n(q["a"]), n(q["b"])}
    if type_ == "chrono":
        return "", mots(q["q"]), {n(x) for x in q["ordre"]}
    rep = {"qcm": "bonne", "menteur": "vrai", "pesee": "answer"}.get(type_)
    return q["q"] + str(q.get("image") or ""), mots(q["q"]), {n(q[rep])} if rep else set()


def doublon(type_, x, y):
    if x[0] and x[0] == y[0]:
        return True
    p, memes = proche(x[1], y[1]), len(x[2] & y[2])
    if type_ == "tiroir":
        return memes > 0
    if type_ in ("intrus", "chrono"):
        return memes >= 3
    if type_ == "plusmoins":
        return memes == 2 and p > 0.3
    if type_ in ("vf", "qui"):
        return p >= 0.6
    return p >= 0.75 or (memes > 0 and p >= 0.4)


def banque(type_):
    with redirect_stdout(io.StringIO()):
        b = server.charger_banques()
    return b.get(type_, [])


def type_de(chemin):
    return Path(chemin).name.split("__")[0]


def lire(chemin):
    # même apostrophe partout (les banques utilisent la droite)
    return json.loads(Path(chemin).read_text(encoding="utf-8").replace("’", "'"))


def defauts(type_, q):
    """Pourquoi une question ne convient pas (en plus de la validation du serveur)."""
    if not server._valide(type_, q):
        return "format refusé par le serveur"
    if type_ == "qui":
        return "trop long" if len(q if isinstance(q, str) else q["q"]) > 90 else None
    if type_ != "tiroir" and type_ != "intrus" and len(q["q"]) > 140:
        return "énoncé trop long (140 caractères au plus)"
    if type_ == "qcm":
        if not q.get("theme"):
            return "pas de thème"
        if len(q["fausses"]) != 3:
            return "il faut 3 fausses réponses"
        if any(len(x) > 45 for x in [q["bonne"]] + q["fausses"]):
            return "réponse trop longue (45 caractères au plus)"
        b = server.sans_article(q["bonne"])
        if len(b) >= 4 and not b.isdigit() and b in server.normaliser(q["q"]):
            return "la bonne réponse est dans l'énoncé"
    if type_ == "tiroir":
        f = server.forme_tiroir(q["reponse"]).replace(" ", "")
        if len(f) >= 4 and any(f in server.normaliser(i) for i in q["indices"]):
            return "la réponse est dans un indice"
    if type_ == "menteur" and len(q.get("mensonges_robot") or []) < 4:
        return "il faut 5 « mensonges_robot »"
    if type_ == "pesee" and not q.get("unit") and "année" not in q["q"]:
        return "pas d'unité (sauf pour « En quelle année… »)"
    if type_ == "pesee" and 0 <= q["answer"] <= 15 and q["answer"] == int(q["answer"]):
        return "trop facile à trouver exactement : il faut un nombre à ESTIMER (plus de 15)"
    if type_ in ("intrus", "plusmoins", "chrono", "tiroir") and not q.get("theme"):
        return "pas de thème"
    return None


def trier(type_, lot, deja):
    """(gardées, [(n, raison)]) : format puis doublons, contre `deja` (Deja, complété par les gardées) et dans le lot."""
    bonnes, rejets = [], []
    for n, q in enumerate(lot):
        d = defauts(type_, q)
        if not d:
            f = fiche(type_, q)
            autre = deja.pareille(f)
            if autre:
                d = "doublon de : " + (autre[0] or " / ".join(sorted(autre[2])) or " ".join(sorted(autre[1])))
        if d:
            rejets.append((n, d))
        else:
            deja.ajouter(f)
            bonnes.append((n, q))
    return bonnes, rejets


def controler(chemin):
    type_, lot = type_de(chemin), lire(chemin)
    bonnes, rejets = trier(type_, lot, Deja(type_, banque(type_)))
    for n, r in rejets:
        q = lot[n]
        print("  n° %d : %s — %s" % (n, r, q if isinstance(q, str) else q.get("q") or q.get("reponse") or q.get("bonne")
                                      if isinstance(q, (dict, str)) else q))
    print("%s : %d questions, %d bonnes, %d à corriger ou remplacer." % (Path(chemin).name, len(lot), len(bonnes), len(rejets)))
    if type_ == "qcm" and bonnes:
        plus = sum(all(len(q["bonne"]) > len(x) for x in q["fausses"]) for _, q in bonnes)
        if plus > 0.4 * len(bonnes):
            print("  ! La bonne réponse est la plus longue dans %d questions sur %d : ça se devine, allongez des fausses."
                  % (plus, len(bonnes)))
    if type_ == "vf" and bonnes:
        print("  (vraies : %d sur %d ; visez la moitié)" % (sum(q["vrai"] for _, q in bonnes), len(bonnes)))


def aveugle(chemin):
    type_, lot, res = type_de(chemin), lire(chemin), []
    for n, q in enumerate(lot):
        if defauts(type_, q):
            continue
        h = random.Random("%s%d" % (Path(chemin).name, n))        # toujours le même mélange pour un même lot
        if type_ in ("qcm", "intrus"):
            c = [q["bonne"]] + q["fausses"]
            h.shuffle(c)
            res.append({"n": n, **({"q": q["q"]} if type_ == "qcm" else {}), "choix": c})
        elif type_ == "chrono":
            c = list(q["ordre"])
            h.shuffle(c)
            res.append({"n": n, "q": q["q"], "a_ranger": c})
        elif type_ == "plusmoins":
            c = [q["a"], q["b"]]
            h.shuffle(c)
            res.append({"n": n, "q": q["q"], "choix": c})
        elif type_ == "vf":
            res.append({"n": n, "q": q["q"]})
        elif type_ == "pesee":
            res.append({"n": n, "q": q["q"], "unit": q.get("unit")})
        elif type_ == "tiroir":
            res.append({"n": n, "categorie": q["categorie"], "indices": q["indices"]})
        else:                                                      # menteur, qui : relecture à découvert
            res.append({"n": n, "question": q})
    sortie = str(chemin)[:-5] + ".aveugle.json"
    Path(sortie).write_text("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False) for x in res) + "\n]\n", encoding="utf-8")
    print("%d questions à relire dans %s" % (len(res), sortie))


def accord(type_, q, r):
    """Le relecteur a-t-il trouvé la même réponse que l'auteur ?"""
    n = server.normaliser
    if type_ in ("qcm", "intrus"):
        return n(r) == n(q["bonne"])
    if type_ == "plusmoins":
        return n(r) == n(q[q["bonne"]])
    if type_ == "vf":
        return r is q["vrai"]
    if type_ == "chrono":
        return isinstance(r, list) and [n(x) for x in r] == [n(x) for x in q["ordre"]]
    if type_ == "pesee":
        # une date (sans unité) à 1 an près, une grandeur à 12 % près
        return isinstance(r, (int, float)) and abs(r - q["answer"]) <= (0.12 * abs(q["answer"]) if q.get("unit") else 1)
    if type_ == "tiroir":
        return server.tiroir_juste(r, q)
    return r is True or n(r) in ("true", "ok", "oui")


def fusionner(dossier, ecrire):
    dossier, totaux, deja, sorties = Path(dossier), Counter(), {}, {}
    disputes = []
    for chemin in sorted(dossier.glob("*__*.json")):
        if chemin.name.count(".") > 1:
            continue
        type_, lot, v = type_de(chemin), lire(chemin), Path(str(chemin)[:-5] + ".verdict.json")
        if not v.is_file():
            print("  ! %s : pas encore relu, ignoré" % chemin.name)
            continue
        verdicts = {x["n"]: x for x in lire(v) if isinstance(x, dict) and "n" in x}
        gardes, raisons = [], Counter()
        for n, q in enumerate(lot):
            x = verdicts.get(n)
            if defauts(type_, q):
                raisons["format"] += 1
            elif x is None:
                raisons["oubliée"] += 1
            elif x.get("pb") or x.get("sur") is False or not accord(type_, q, x.get("r")):
                raisons["problème signalé" if x.get("pb") else "désaccord ou doute"] += 1
                disputes.append({"lot": chemin.stem, "n": n, "question": q, "relecteur": x})
            else:
                gardes.append(q)
        if type_ not in deja:
            deja[type_] = Deja(type_, banque(type_))
        bonnes, doubles = trier(type_, gardes, deja[type_])
        raisons["doublon"] = len(doubles)
        sorties[server.DOSSIER_QUESTIONS / ("%s_%s.json" % (type_, chemin.stem.split("__", 1)[1]))] = [q for _, q in bonnes]
        totaux[type_] += len(bonnes)
        print("  %-38s %4d écrites, %4d gardées  %s" % (chemin.stem, len(lot), len(bonnes), dict(raisons)))
    print("Gardées :", dict(totaux), "total", sum(totaux.values()))
    (dossier / "disputes.json").write_text(json.dumps(disputes, ensure_ascii=False, indent=1), encoding="utf-8")
    if ecrire:
        for chemin, qs in sorties.items():
            chemin.write_text("[\n" + ",\n".join(json.dumps(q, ensure_ascii=False) for q in qs) + "\n]\n", encoding="utf-8")
        print("%d fichiers écrits dans %s" % (len(sorties), server.DOSSIER_QUESTIONS))


def existantes(type_, theme=None):
    f = server.forme_theme
    for q in banque(type_):
        if isinstance(q, str):
            print("-", q)
            continue
        if theme and f(q.get("theme")) != f(theme):
            continue
        r = q.get("bonne") if type_ in ("qcm", "intrus") else q.get("vrai", q.get("answer", q.get("reponse")))
        detail = {"plusmoins": lambda: "%s / %s" % (q["a"], q["b"]), "chrono": lambda: " < ".join(q["ordre"]),
                  "intrus": lambda: "%s | %s" % (r, ", ".join(q["fausses"]))}.get(type_, lambda: r)()
        print("-", q.get("q") or q.get("categorie") or "", "->", detail)


if __name__ == "__main__":
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)              # « | head » ne doit pas afficher d'erreur
    a = sys.argv[1:]
    if len(a) >= 2 and a[0] == "existantes":
        existantes(*a[1:3])
    elif len(a) == 2 and a[0] in ("controler", "aveugle"):
        globals()[a[0]](a[1])
    elif len(a) >= 2 and a[0] == "fusionner":
        fusionner(a[1], "--ecrire" in a)
    else:
        print(__doc__)
