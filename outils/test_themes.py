"""Vérifie le choix des thèmes de l'accueil (familles de thèmes décochées : config « themes_off »).

Usage : python3 outils/test_themes.py
Cas : chaque thème brut des banques a sa famille (aucun oublié) ; réglage validé (noms inconnus ignorés, au moins un thème
gardé, autres réglages conservés) et gardé dans config.json ; aucune question d'une famille décochée, dans aucune manche,
ni dans les thèmes proposés (QCM à la carte, Tous contre le roi), ni au Hold-up ; repli quand une banque n'a plus assez
de questions (manche retirée, ou filtre ignoré pour le QCM d'ouverture et La Pesée) ; état de l'accueil sans réponse ;
route /api/config ; partie complète (robots) avec un filtre sévère, jusqu'au bout sans erreur.
"""
import http.client
import io
import json
import os
import sys
import tempfile
import threading
from contextlib import redirect_stdout
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402

horloge = [1000.0]
server.time.time = lambda: horloge[0]
# jamais le vrai config.json ni la vraie mémoire des questions posées
TMP = Path(tempfile.mkdtemp(prefix="quiz-themes-"))
server.FICHIER_CONFIG = TMP / "config.json"
server.FICHIER_DEJA = TMP / "deja_posees.json"


def avancer_jusqua(jeu, phases, maxi=7200):
    phases = (phases,) if isinstance(phases, str) else phases
    for _ in range(int(maxi / 0.5)):
        if jeu.phase in phases:
            return
        horloge[0] += 0.5
        jeu.avancer()
    raise AssertionError("jamais arrivé en %s (bloqué en %s)" % (phases, jeu.phase))


def familles_de(questions):
    return {f for q in questions for f in server.familles(q)}


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()

    # 1. Tous les thèmes bruts ont une famille ; chaque famille a des questions.
    oublies = {str(q.get("theme")) for t, qs in server.banques_distinctes(banques).items() for q in qs
               if isinstance(q, dict) and q.get("theme") and not q.get("_bible")
               and server.forme_theme(q["theme"]) not in server._FAMILLE_DE}
    assert not oublies, "thèmes bruts sans famille (à ajouter dans FAMILLES) : %s" % oublies
    assert server.famille({"theme": "  GÉOGRAPHIE "}) == server.famille({"theme": "geographie"}) == "Géographie"
    assert server.famille({"theme": "Physique et maths"}) == "Sciences"
    assert server.famille({"q": "x", "_bible": True}) == "Bible"             # vf_bible, pesee_bible : pas de thème
    assert server.famille({"q": "x"}) == server.FAMILLE_DEFAUT
    # questions/themes.json : les autres thèmes de chaque question (« quand je décoche, je n'en veux nulle part »).
    plus = json.loads((server.DOSSIER_QUESTIONS / "themes.json").read_text(encoding="utf-8"))
    toutes = [q for t, qs in server.banques_distinctes(banques).items() if t not in server.SANS_THEMES for q in qs]
    connues = {server.empreinte(q) for q in toutes}
    assert not set(plus) - connues, "themes.json : questions qui n'existent plus : %s" % sorted(set(plus) - connues)[:9]
    assert not {f for l in plus.values() for f in l} - set(server.NOMS_FAMILLES), "themes.json : famille inconnue"
    seules = [q for q in toutes if not q.get("theme") and not q.get("_bible") and server.empreinte(q) not in plus]
    assert not seules, "questions sans thème, à ranger dans themes.json : %s" % [q.get("q") for q in seules][:9]
    trouver = lambda t, mot: next(q for q in banques[t] if mot in (q.get("q", "") + q.get("reponse", "")))
    for t, mot, f in (("tiroir", "Napoléon", "Histoire"), ("tiroir", "Astérix", "Télé, BD et culture pop"), ("tiroir", "Jérusalem", "Bible"),
                      ("tiroir", "Marie Curie", "Sciences"), ("pesee", "panier de basket", "Sport"), ("vf", "chauves-souris", "Nature et animaux")):
        assert f in server.familles(trouver(t, mot)), (t, mot, server.familles(trouver(t, mot)))
    comptes = {f["nom"]: f["n"] for f in server.compter_familles(banques)}
    assert list(comptes) == [f for f in server.NOMS_FAMILLES if f != server.FAMILLE_DEFAUT] and all(n > 0 for n in comptes.values()), comptes
    assert 12 <= len(comptes) <= 18
    print("1. %d familles, tous les thèmes bruts reconnus : %s" % (len(comptes), ", ".join("%s %d" % kv for kv in comptes.items())))

    # 2. Réglage : validé, conservé avec les autres réglages, gardé dans config.json.
    jeu = server.Jeu(banques, memoire=True)
    assert jeu.config["themes_off"] == [] and jeu.banques is banques, "tout coché par défaut"
    assert jeu.regler({"themes_off": ["Sciences", "Inconnu", "Drapeaux"]}) is None
    assert jeu.config["themes_off"] == ["Drapeaux", "Sciences"], jeu.config       # ordre fixe, inconnu ignoré
    assert jeu.regler({"manches": 4}) is None and jeu.config["themes_off"] == ["Drapeaux", "Sciences"]
    assert jeu.regler({"themes_off": "Sciences"}) == "Réglage illisible."
    assert jeu.regler({"themes_off": server.NOMS_FAMILLES}) == "Gardez au moins un thème."
    assert json.loads(server.FICHIER_CONFIG.read_text(encoding="utf-8"))["themes_off"] == ["Drapeaux", "Sciences"]
    assert server.Jeu(banques, memoire=True).config["themes_off"] == ["Drapeaux", "Sciences"], "relu au démarrage"
    jeu.config = {"manches": 6, "questions": 5, "explications": True}     # ancien config.json, sans themes_off
    assert jeu.banques is banques
    print("2. réglage validé, conservé, gardé dans config.json : ok")

    # 3. Familles décochées : jamais posées, jamais proposées.
    off = ["Drapeaux", "Sciences", "Bible"]
    jeu = server.Jeu(banques, memoire=False)
    for k in range(4):
        jeu.rejoindre("J%d" % k, "")
    assert jeu.regler({"themes_off": off}) is None
    for t, qs in jeu.banques.items():
        if t not in server.SANS_THEMES:
            assert not familles_de(qs) & set(off), (t, familles_de(qs) & set(off))
    assert len(jeu.banques["qcm"]) < len(banques["qcm"]) and len(jeu.banques["vf"]) < len(banques["vf"])
    assert jeu.banques["carte"] is jeu.banques["qcm"] and jeu.banques["qui"] is banques["qui"]
    themes = jeu._par_theme()
    assert themes and not {server.famille({"theme": t}) for t in themes} & set(off), sorted(themes)
    assert not any(server.forme_theme(t) in ("bible", "drapeaux", "sciences", "physique et maths") for t in themes)
    for _ in range(20):                                    # le choix de thème (QCM à la carte et roi)
        jeu.type, jeu.rois = "carte", []
        jeu._choix_theme()
        assert not {server.famille({"theme": t}) for t in jeu.themes} & set(off), jeu.themes
    jeu.theme = None
    for t in server.MANCHES:
        if t in jeu.banques and t not in server.SANS_THEMES:
            for _ in range(60):
                assert not set(server.familles(jeu._tirer(t))) & set(off), t
    assert not familles_de(jeu._questions_holdup()) & set(off)
    print("3. Drapeaux, Sciences et Bible décochés : aucune question ni thème proposé de ces familles : ok")

    # 4. Repli : manche retirée faute de questions, QCM et Pesée jamais retirés (le filtre est alors ignoré pour eux).
    garde = "Drapeaux"                                     # 16 questions de QCM, rien ailleurs
    jeu = server.Jeu(banques, memoire=False)
    for k in range(4):
        jeu.rejoindre("J%d" % k, "")
    assert jeu.regler({"themes_off": [f for f in server.NOMS_FAMILLES if f != garde]}) is None
    b = jeu.banques
    assert familles_de(b["qcm"]) == {garde} and len(b["qcm"]) >= 16
    assert b["pesee"] is banques["pesee"] and "vf" not in b and "chrono" not in b and "qui" in b
    assert not jeu._jouable("vf") and not jeu._jouable("chrono") and len(jeu._par_theme()) < 2   # pas de choix de thème
    bilan = jeu.bilan_themes()
    assert "La Pesée" in bilan["ignorees"] and "Vrai ou Faux Express" in bilan["retirees"], bilan
    assert jeu.regler({"themes_off": [f for f in server.NOMS_FAMILLES if f != "Actualité"]}) is None
    assert {server.famille(q) for q in jeu.banques["qcm"]} == {"Actualité"} and len(jeu.banques["qcm"]) > 50   # thème principal
    garde = "Nature et animaux"                            # une banque de QCM sans aucune question de la seule famille gardée
    qcm = [q for q in banques["qcm"] if garde not in server.familles(q)]
    banques2 = {t: qcm if server.MANCHES[t].get("banque", t) == "qcm" else qs for t, qs in banques.items()}
    jeu = server.Jeu(banques2, memoire=False)
    for k in range(4):
        jeu.rejoindre("J%d" % k, "")
    assert jeu.regler({"themes_off": [f for f in server.NOMS_FAMILLES if f != garde]}) is None
    b = jeu.banques                                        # plus aucune question de QCM : le QCM ignore le filtre…
    assert b["qcm"] is qcm and "La Pesée" not in jeu.bilan_themes()["ignorees"]
    for t in ("carte", "roi", "lettres", "duo"):            # … et les manches qui lui empruntent sa banque disparaissent
        assert t not in b and not jeu._jouable(t), t
    assert familles_de(b["vf"]) == {garde} and "Le QCM Éclair" in jeu.bilan_themes()["ignorees"]
    print("4. repli : manches retirées faute de questions, QCM d'ouverture et Pesée jamais retirés : ok")

    # 5. État de l'accueil : familles et comptes, aucune réponse ; rien hors de l'accueil.
    e = json.loads(json.dumps(jeu.etat("", "http://x/jouer")))
    assert set(e["themes"]) == {"familles", "retirees", "ignorees"}
    assert all(set(f) == {"nom", "n"} for f in e["themes"]["familles"])
    assert e["config"]["themes_off"] == jeu.config["themes_off"]
    print("5. état de l'accueil : %d familles avec leur nombre de questions, aucune réponse : ok" % len(e["themes"]["familles"]))

    # 6. Route /api/config (mode local).
    server.BANQUES = banques
    server.EN_LIGNE = False
    server.JEU = server.Jeu(banques, memoire=False)
    server.ADRESSE = "http://x/jouer"
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Requete)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
    c.request("POST", "/api/config", body=json.dumps({"themes_off": ["Actualité"]}).encode(), headers={"Content-Type": "application/json"})
    r = c.getresponse()
    r.read()
    assert r.status == 200 and server.JEU.config["themes_off"] == ["Actualité"]
    c.request("GET", "/api/etat")
    e = json.loads(c.getresponse().read())
    assert e["config"]["themes_off"] == ["Actualité"] and e["themes"]["familles"][0]["nom"] == "Bible"
    srv.shutdown()
    # En ligne : la télé renvoie ses thèmes décochés en créant la salle suivante ; une liste illisible est ignorée.
    server.SALLES = server.Salles()
    for envoye, attendu in ((["Sport", "Bible"], ["Bible", "Sport"]), (None, []), ("Sport", []), ([1, {}], []), (server.NOMS_FAMILLES, [])):
        code = server.SALLES.creer("9.9.9.%d" % len(server.SALLES.salles), "", None, envoye)[0]
        assert server.SALLES.trouver(code).jeu.config["themes_off"] == attendu, envoye
    print("6. /api/config {themes_off} puis /api/etat : ok")

    # 7. Partie complète avec un filtre sévère (4 robots, 6 manches) : elle va au bout, rien d'interdit n'est posé.
    off = [f for f in server.NOMS_FAMILLES if f not in ("Histoire", "Géographie", "Sciences", "Langue, littérature et arts")]
    for partie in range(3):
        jeu = server.Jeu(banques, memoire=False)
        for niv in ("fort", "moyen", "nul", "fort"):
            jeu.ajouter_robot(niv)
        assert jeu.regler({"manches": 6, "questions": 2, "themes_off": off}) is None
        poses, proposes = [], []
        tirer = jeu._tirer
        jeu._tirer = lambda t, f=tirer: poses.append((t, f(t))) or poses[-1][1]
        assert jeu.lancer() is None
        for _ in range(20000):
            if jeu.phase == "final":
                break
            if jeu.phase == "theme" and jeu.themes:
                proposes.extend(jeu.themes)
            horloge[0] += 0.5
            jeu.avancer()
        assert jeu.phase == "final", "partie bloquée en %s" % jeu.phase
        interdits = [(t, server.famille(q)) for t, q in poses if t not in server.SANS_THEMES and set(server.familles(q)) & set(off)]
        assert not interdits, interdits
        assert not {server.famille({"theme": t}) for t in proposes} & set(off), proposes
        print("7.%d partie complète (%s) : %d questions posées, aucune d'un thème décoché ; thèmes proposés : %s"
              % (partie + 1, ", ".join(jeu.jouees), len(poses), ", ".join(sorted(set(proposes))) or "aucun"))
    print("Tous les tests des thèmes sont passés.")


if __name__ == "__main__":
    main()
