"""Statistiques anonymes des parties (pour améliorer ensuite les questions et les manches).

Base SQLite (module sqlite3 de la bibliothèque standard, rien à installer). Chemin :
- variable d'environnement QUIZ_STATS (en ligne : un volume Railway monté, ex. /data/stats.sqlite) ;
- sans QUIZ_STATS : rien (en local et dans l'exécutable, aucune statistique n'est enregistrée) ;
- `--sans-stats` : rien du tout, même avec QUIZ_STATS.

Règles :
- JAMAIS ralentir ni faire planter le jeu. server.py appelle quelques fonctions courtes (partie_debut, manche_debut, vote,
  question, holdup, manche_fin, partie_fin, abandon) qui ne font que photographier des valeurs simples et les poser dans
  une file ; un fil dédié écrit dans la base. Toute erreur est avalée et journalisée (sur la console, au plus une fois
  par minute) ; file pleine : l'événement est perdu (compté), le jeu continue.
- Aucune donnée personnelle : ni prénom, ni adresse IP, ni jeton, ni texte tapé par un joueur (mensonges du Menteur,
  réponses du Tiroir) ; les choix de « Qui dans le salon ? » (des prénoms) ne sont pas gardés. Une partie = un
  identifiant tiré au hasard. Seuls les textes des banques de questions sont copiés (énoncé, proposition choisie).
- Schéma créé et migré tout seul (table `version`, liste MIGRATIONS).

Lecture : resumes() (utilisée par outils/stats.py et par la page /stats du serveur, protégée par QUIZ_STATS_CLE).
"""
import atexit
import html
import json
import os
import queue
import secrets
import sys
import threading
import time
import weakref
from urllib.parse import parse_qs, quote

import avis

try:
    import sqlite3
except ImportError:                    # Python sans sqlite3 : les statistiques sont simplement absentes
    sqlite3 = None

NOM_FICHIER = "stats.sqlite"
FILE_MAX = 5000                        # événements en attente d'écriture ; au-delà, ils sont perdus (jamais bloquant)
EN_TETE_CLE = "X-Quiz-Stats-Cle"       # la clé d'admin de la page /stats : en-tête ou formulaire, jamais dans l'URL
CHOIX_SIMPLES = ("qcm", "intrus", "carte", "roi", "lettres", "duo")   # QCM : bonne + fausses de la banque

# ───────────── Schéma ─────────────
MIGRATIONS = [
    # version 1
    """
    CREATE TABLE parties (
        id TEXT PRIMARY KEY,           -- tiré au hasard, sans lien avec les joueurs
        debut REAL, fin REAL, derniere REAL,   -- heures (secondes depuis 1970) ; derniere = dernier événement enregistré
        duree REAL,                    -- secondes, si la partie est allée jusqu'à la remise des prix
        mode TEXT,                     -- local | en_ligne
        acc REAL,                      -- QUIZ_ACCELERE (1 en vrai)
        n_humains INTEGER, n_robots INTEGER, robots TEXT,      -- robots : niveaux, ex. "fort,nul"
        manches_reglees INTEGER, questions_reglees INTEGER, explications INTEGER,
        plan TEXT,                     -- JSON : qcm, vote, impose…, pesee
        manches_jouees TEXT,           -- JSON : les types joués, dans l'ordre
        statut TEXT                    -- en_cours (sans fin = abandonnée) | terminee | abandonnee
    );
    CREATE TABLE manches (
        id TEXT PRIMARY KEY, partie TEXT, numero INTEGER, type TEXT,
        choix TEXT,                    -- fixe (1re manche, finale) | vote | impose | seule (une seule possible) | surprise (la course, l'image floue)
        theme TEXT, mult REAL, debut REAL, fin REAL, duree REAL,
        questions_prevues INTEGER, questions_jouees INTEGER,
        points_humains REAL, points_robots REAL,   -- points moyens gagnés dans la manche
        n_humains INTEGER, n_robots INTEGER
    );
    CREATE TABLE votes (
        id TEXT PRIMARY KEY, partie TEXT, numero INTEGER, heure REAL,
        choisi TEXT, tirage INTEGER,   -- tirage : égalité départagée au sort
        double INTEGER,                -- la voix de la dernière place comptait double
        n_humains INTEGER, n_robots INTEGER, votants_humains INTEGER
    );
    CREATE TABLE vote_candidats (
        vote TEXT, partie TEXT, type TEXT,
        voix INTEGER,                  -- décompte officiel (voix double et robots compris)
        voix_humaines INTEGER, voix_robots INTEGER, choisi INTEGER
    );
    CREATE TABLE questions (
        id TEXT PRIMARY KEY, partie TEXT, manche INTEGER, rang INTEGER,
        type TEXT,                     -- type de manche (holdup pour les duels du Hold-up)
        banque TEXT,                   -- banque de questions (qcm pour carte, roi, lettres, duo, holdup)
        question TEXT,                 -- identifiant stable : empreinte(identite(q)) de server.py
        texte TEXT, theme TEXT, niveau TEXT, heure REAL, chrono REAL, mult REAL,
        n_humains INTEGER, n_robots INTEGER,
        detail TEXT                    -- JSON : mode de Lettre par lettre, valeur de la Pesée…
    );
    CREATE TABLE reponses (
        question TEXT, partie TEXT, type TEXT, question_id TEXT,
        robot INTEGER,                 -- 1 : un robot (exclu des taux)
        resultat TEXT,                 -- juste | faux | muet (pas de réponse) | camp (Tous contre le roi : un coéquipier a répondu) | repondu (Qui, Pesée)
        juste INTEGER,                 -- 1, 0, ou NULL quand il n'y a pas de bonne réponse (Qui, Pesée) ou pas de réponse
        temps REAL,                    -- secondes de jeu, mesurées comme le jeu les mesure
        choix TEXT,                    -- stable : bonne | f0, f1… (fausses de la banque) | vrai/faux | a/b | vrai/leurre0/mensonge | ordre
        choix_texte TEXT,              -- texte de la banque (jamais un texte écrit par un joueur)
        valeur REAL, ecart REAL, ecart_rel REAL,   -- Pesée : estimation et écart ; Chronologie : ecart = éléments mal placés
        points INTEGER, detail TEXT
    );
    CREATE INDEX reponses_q ON reponses(question_id);
    CREATE INDEX questions_q ON questions(question);
    CREATE INDEX manches_p ON manches(partie);
    """,
    # version 2 : « Question louche ? », touché sur un téléphone après la réponse (un par joueur et par question, sans dire qui)
    """
    CREATE TABLE signalements (
        partie TEXT, heure REAL, type TEXT,
        question TEXT,                 -- la même empreinte que questions.question
        texte TEXT, reponse TEXT       -- l'énoncé et la bonne réponse de la banque, au moment du signalement
    );
    CREATE INDEX signalements_q ON signalements(question);
    """,
]


def version_schema():
    return len(MIGRATIONS)


def _migrer(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS version (numero INTEGER NOT NULL)")
    ligne = conn.execute("SELECT numero FROM version").fetchone()
    v = ligne[0] if ligne else 0
    if not ligne:
        conn.execute("INSERT INTO version (numero) VALUES (0)")
    for n in range(v, len(MIGRATIONS)):
        conn.executescript("BEGIN;" + MIGRATIONS[n] + "UPDATE version SET numero = %d; COMMIT;" % (n + 1))


def ouvrir(chemin):
    """Connexion en écriture (fil d'écriture, tests), schéma à jour."""
    conn = sqlite3.connect(str(chemin), timeout=5, isolation_level=None, check_same_thread=False)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
    except sqlite3.DatabaseError:
        pass
    _migrer(conn)
    return conn


def ouvrir_lecture(chemin):
    """Connexion en lecture seule (outils/stats.py, page /stats) : ne crée rien, ne modifie rien."""
    return sqlite3.connect("file:%s?mode=ro" % quote(str(chemin)), uri=True, timeout=5)


# ───────────── Le fil d'écriture ─────────────
_FIN = object()
_etat = {"chemin": None, "decide": False, "fil": None, "perdus": 0, "erreurs": 0, "ecrits": 0,
         "derniere_erreur": None, "journal_t": -1e9, "journal_n": 0}
_file = queue.Queue(maxsize=FILE_MAX)
_verrou = threading.Lock()
_parties = weakref.WeakKeyDictionary()     # Jeu -> ce qu'on sait de sa partie en cours


def journaliser(msg):
    """Une erreur des statistiques : comptée, et affichée au plus une fois par minute (jamais d'exception)."""
    try:
        _etat["erreurs"] += 1
        _etat["derniere_erreur"] = str(msg)[:300]
        t = time.monotonic()
        if t - _etat["journal_t"] >= 60:
            n, _etat["journal_n"], _etat["journal_t"] = _etat["journal_n"], 0, t
            print("[stats] %s%s" % (str(msg)[:300], " (+%d autres erreurs)" % n if n else ""), file=sys.stderr, flush=True)
        else:
            _etat["journal_n"] += 1
    except Exception:
        pass


def configurer(chemin):
    """Choisit la base (None : statistiques désactivées) et démarre le fil d'écriture. Appelé par server.main()."""
    with _verrou:
        _etat["decide"] = True
        if sqlite3 is None and chemin:
            journaliser("sqlite3 absent : statistiques désactivées")
            chemin = None
        _etat["chemin"] = str(chemin) if chemin else None
        if _etat["chemin"] and not (_etat["fil"] and _etat["fil"].is_alive()):
            _etat["fil"] = threading.Thread(target=_ecrivain, name="stats", daemon=True)
            _etat["fil"].start()
    return _etat["chemin"]


def chemin_par_defaut(donnees, en_ligne, argv=None):
    """Où écrire : QUIZ_STATS seulement (le site en ligne) ; None sinon ou avec --sans-stats. Rien en local."""
    argv = sys.argv if argv is None else argv
    if "--sans-stats" in argv:
        return None
    env = os.environ.get("QUIZ_STATS", "").strip()
    if env:
        return env
    return None


def actif():
    if not _etat["decide"]:                    # outils (simulation.py…) : QUIZ_STATS suffit, sans passer par main()
        env = os.environ.get("QUIZ_STATS", "").strip()
        configurer(env or None)
    return bool(_etat["chemin"])


def _envoyer(ops):
    try:
        _file.put_nowait(ops)
    except queue.Full:
        _etat["perdus"] += 1
        journaliser("file pleine : un événement perdu")


def _ecrivain():
    conn = ouverte = None
    while True:
        item = _file.get()
        try:
            if item is _FIN:
                return
            if isinstance(item, threading.Event):     # attendre() : tout ce qui précède est écrit
                item.set()
                continue
            if not _etat["chemin"]:                    # statistiques coupées entre-temps : on jette ce qui restait
                continue
            if conn is not None and ouverte != _etat["chemin"]:     # autre base choisie entre-temps (tests)
                conn.close()
                conn = None
            if conn is None:
                ouverte = _etat["chemin"]
                conn = ouvrir(ouverte)
            conn.execute("BEGIN")
            try:
                for sql, params in item:
                    conn.execute(sql, params)
                conn.execute("COMMIT")
                _etat["ecrits"] += 1
            except BaseException:
                try:
                    conn.execute("ROLLBACK")
                except Exception:
                    pass
                raise
        except Exception as e:                         # base illisible, disque plein, verrou… : l'événement est perdu
            _etat["perdus"] += 1
            journaliser("écriture impossible dans %s : %s" % (_etat["chemin"], e))
            try:
                if conn is not None:
                    conn.close()
            except Exception:
                pass
            conn = None
        finally:
            _file.task_done()


def attendre(delai=5.0):
    """Attend que la file soit écrite (tests, fin du programme). Rend True si c'est fait."""
    f = _etat["fil"]
    if not f or not f.is_alive():
        return False
    ev = threading.Event()
    try:
        _file.put(ev, timeout=delai)
    except queue.Full:
        return False
    return ev.wait(delai)


atexit.register(lambda: attendre(3.0))


def _protege(f):
    """Les fonctions appelées par le jeu : jamais d'exception, rien si les statistiques sont désactivées."""
    def g(*a, **k):
        try:
            if actif():
                f(*a, **k)
        except Exception as e:
            journaliser("%s : %r" % (f.__name__, e))
    g.__name__, g.__doc__ = f.__name__, f.__doc__
    return g


def _insert(table, d):
    cles = list(d)
    return ("INSERT INTO %s (%s) VALUES (%s)" % (table, ", ".join(cles), ", ".join("?" * len(cles))),
            [d[c] for c in cles])


def _update(table, ident, d):
    cles = list(d)
    return ("UPDATE %s SET %s WHERE id = ?" % (table, ", ".join("%s = ?" % c for c in cles)), [d[c] for c in cles] + [ident])


def _id():
    return secrets.token_hex(8)


def _compte(jeu):
    js = list(jeu.joueurs.values())
    return sum(1 for j in js if not j.get("robot")), sum(1 for j in js if j.get("robot"))


# ───────────── Ce que le jeu enregistre ─────────────
@_protege
def partie_debut(jeu, en_ligne=False, acc=1.0):
    """lancer() : une nouvelle partie (une éventuelle partie précédente non finie est notée abandonnée)."""
    _cloturer(jeu, "abandonnee")
    t = time.time()
    h, r = _compte(jeu)
    p = {"id": _id(), "debut": t, "jouees": [], "manche": None}
    _parties[jeu] = p
    _envoyer([_insert("parties", {
        "id": p["id"], "debut": t, "derniere": t, "mode": "en_ligne" if en_ligne else "local", "acc": float(acc),
        "n_humains": h, "n_robots": r,
        "robots": ",".join(sorted(str(j["robot"]) for j in jeu.joueurs.values() if j.get("robot"))),
        "manches_reglees": jeu.config.get("manches"), "questions_reglees": jeu.config.get("questions"),
        "explications": int(bool(jeu.config.get("explications", True))), "plan": json.dumps(list(jeu.plan)),
        "manches_jouees": "[]", "statut": "en_cours"})])


@_protege
def manche_debut(jeu, impose=False):
    """_intro() : une manche commence (présentation comprise)."""
    p = _parties.get(jeu)
    if not p:
        return
    t = time.time()
    case = jeu.plan[jeu.i_manche] if 0 <= jeu.i_manche < len(jeu.plan) else None
    vote = jeu.vote if jeu.vote and jeu.vote.get("choisi") == jeu.type else None
    choix = "surprise" if jeu.surprise else "impose" if impose else "vote" if vote else "fixe" if case not in ("vote", "impose") else "seule"
    h, r = _compte(jeu)
    p["jouees"].append(jeu.type)
    p["manche"] = {"id": _id(), "debut": t, "numero": jeu.i_manche + 1}
    _envoyer([_insert("manches", {"id": p["manche"]["id"], "partie": p["id"], "numero": jeu.i_manche + 1, "type": jeu.type,
                                  "choix": choix, "mult": jeu.mult(), "debut": t, "questions_prevues": jeu.n_questions(),
                                  "questions_jouees": 0, "n_humains": h, "n_robots": r}),
              _update("parties", p["id"], {"manches_jouees": json.dumps(p["jouees"]), "derniere": t})])


@_protege
def vote(jeu):
    """_fin_vote() : les candidats, les voix de chacun, la manche choisie (et s'il a fallu tirer au sort)."""
    p, v = _parties.get(jeu), jeu.vote
    if not p or not v:
        return
    vid, h, r = _id(), *_compte(jeu)
    robot = lambda jid: bool(jeu.joueurs.get(jid, {}).get("robot"))
    ops = [_insert("votes", {"id": vid, "partie": p["id"], "numero": jeu.i_manche + 1, "heure": time.time(),
                             "choisi": v.get("choisi"), "tirage": int(bool(v.get("egalite"))), "double": int(bool(v.get("double"))),
                             "n_humains": h, "n_robots": r,
                             "votants_humains": sum(1 for jid in v["voix"] if not robot(jid))})]
    for t in v["candidats"]:
        ops.append(_insert("vote_candidats", {
            "vote": vid, "partie": p["id"], "type": t, "voix": (v.get("comptes") or {}).get(t, 0),
            "voix_humaines": sum(1 for jid, x in v["voix"].items() if x == t and not robot(jid)),
            "voix_robots": sum(1 for jid, x in v["voix"].items() if x == t and robot(jid)),
            "choisi": int(t == v.get("choisi"))}))
    _envoyer(ops)


def _texte_option(jeu, v):
    for o in (jeu.saisie or {}).get("options", []):
        if o["id"] == v:
            return o["texte"]
    return None


def _choix_stable(jeu, j, brut):
    """(choix, texte) d'une réponse à choix, indépendants du mélange d'affichage. Jamais un texte écrit par un joueur."""
    v, t = j["reponse"], jeu.type
    if v is None:
        return None, None
    if t in CHOIX_SIMPLES:
        x = _texte_option(jeu, v)
        if x == brut.get("bonne"):
            return "bonne", x
        fausses = list(brut.get("fausses", []))
        return ("f%d" % fausses.index(x) if x in fausses else None), x
    if t == "autre":                                   # ce qui était derrière le bouton : la bonne réponse ou l'une des fausses
        return jeu.q["cotes"][v], jeu.q["cachee"] if v else _texte_option(jeu, v)
    if t == "vf":
        return ("vrai" if v == 1 else "faux"), ("Vrai" if v == 1 else "Faux")
    if t == "plusmoins":
        x = _texte_option(jeu, v)
        return ("a" if x == brut.get("a") else "b" if x == brut.get("b") else None), x
    if t == "chrono":
        textes = {o["id"]: o["texte"] for o in jeu.saisie["options"]}
        return "-".join(str(brut["ordre"].index(textes[k])) for k in v), None
    if t == "menteur":
        o = next((o for o in jeu.q.get("options", []) if o["id"] == v), None)
        if not o:
            return None, None
        if o["vrai"]:
            return "vrai", o["texte"]
        if o["auteurs"]:
            return "mensonge", None                    # écrit par un joueur : on ne garde pas le texte
        leurres = list(brut.get("leurres", []))
        return ("leurre%d" % leurres.index(o["texte"]) if o["texte"] in leurres else "leurre"), o["texte"]
    return None, None                                  # Qui dans le salon ? : des prénoms, rien n'est gardé


def _enonce(brut):
    return brut.get("q") or (brut.get("categorie") and "On cherche : " + brut["categorie"]) or " / ".join(
        [brut.get("bonne", "")] + list(brut.get("fausses", [])))


def _solution(brut):
    """La bonne réponse d'une question, quelle que soit sa banque."""
    if "ordre" in brut:
        return " → ".join(brut["ordre"])
    if "answer" in brut:
        return ("%s %s" % (brut["answer"], brut.get("unit") or "")).strip()
    if isinstance(brut.get("vrai"), bool):
        return "Vrai" if brut["vrai"] else "Faux"
    if "a" in brut and "b" in brut:
        return str(brut[brut["bonne"]])
    return str(brut.get("bonne") or brut.get("vrai") or brut.get("reponse") or "")


@_protege
def signalement(jeu, ident, genre, brut):
    """Un joueur trouve la question louche (on ne note pas qui)."""
    p = _parties.get(jeu)
    if not p:                                          # partie d'essai (--essai) : jamais comptée
        return
    _envoyer([_insert("signalements", {"partie": p["id"], "heure": time.time(), "type": genre, "question": ident,
                                       "texte": str(_enonce(brut))[:300], "reponse": _solution(brut)[:300]})])


@_protege
def question(jeu, ident, chrono, banque):
    """_reveler(), avant le passage à la révélation (jeu.debut est encore l'heure du début de la question).
    ident : empreinte stable de la question (server.empreinte) ; chrono : durée de la question (secondes de jeu) ;
    banque : la banque de questions (qcm pour carte, roi, lettres, duo)."""
    p = _parties.get(jeu)
    if not p:
        return
    brut, t, res = jeu.q["brut"], jeu.type, jeu.resultat or {}
    h, r = _compte(jeu)
    if t == "solo":
        return _question_solo(jeu, p, chrono, banque)
    qid, maintenant = _id(), time.time()
    detail = {}
    if t == "lettres":
        detail["mode"] = ((jeu.saisie or {}).get("devoile") or {}).get("mode")
    if t == "pesee":
        detail.update(verite=brut.get("answer"), unite=brut.get("unit", ""))
    if t == "menteur":
        detail["mensonges"] = sum(1 for j in jeu.joueurs.values() if j.get("mensonge") and not j.get("robot"))
    if t == "roi":
        detail["gagnant"] = (jeu.duel or {}).get("gagnant")
    texte = _enonce(brut)
    m = p["manche"] or {}
    m["questions"] = m.get("questions", 0) + 1
    ops = [_insert("questions", {
        "id": qid, "partie": p["id"], "manche": jeu.i_manche + 1, "rang": jeu.i_q + 1, "type": t,
        "banque": banque, "question": ident, "texte": str(texte)[:300], "theme": brut.get("theme") or jeu.theme,
        "niveau": None if brut.get("niveau") is None else str(brut.get("niveau")), "heure": maintenant, "chrono": chrono,
        "mult": jeu.mult(), "n_humains": h, "n_robots": r, "detail": json.dumps(detail, ensure_ascii=False)})]
    verite = brut.get("answer") if t == "pesee" else None
    for j in jeu.joueurs.values():
        d = {"question": qid, "partie": p["id"], "type": t, "question_id": ident, "robot": int(bool(j.get("robot"))),
             "points": j.get("gain", 0)}
        repondu = j["reponse"] is not None
        if t == "tiroir":
            rep = jeu.q.get("reponses", {}).get(j["id"])
            repondu = rep is not None
            if rep:
                d.update(juste=int(bool(rep["juste"])), detail=json.dumps({"indice": rep["indice"]}))
        if repondu and j.get("t_reponse") is not None:
            d["temps"] = round(jeu._temps_reponse(j, chrono), 3)
        if not repondu:
            camp = t == "roi" and jeu.duel and jeu.duel["camps"][jeu.camp(j["id"])]["par"] is not None
            d["resultat"] = "camp" if camp else "muet"
        elif t == "tiroir":
            d["resultat"] = "juste" if d["juste"] else "faux"
        elif t == "pesee":
            d["resultat"], d["valeur"] = "repondu", float(j["reponse"])
            d["ecart"] = abs(float(j["reponse"]) - float(verite))
            d["ecart_rel"] = d["ecart"] / abs(float(verite)) if verite else None
        elif t == "qui":
            d["resultat"] = "repondu"
        elif t == "paillettes":                        # valeur : la distance parcourue (0 à 1) ; juste : arrivé avant la fin
            l = next((x for x in res.get("lignes", []) if x["id"] == j["id"]), None) or {"p": 0, "rang": None, "pris": 0}
            d["resultat"], d["valeur"], d["juste"] = "repondu", l["p"], int(bool(l["rang"]))
            d["detail"] = json.dumps({"rang": l["rang"], "pris": l["pris"]})
        else:
            d["choix"], d["choix_texte"] = _choix_stable(jeu, j, brut)
            if t == "chrono":
                d["juste"] = int(j["reponse"] == jeu.q["bonne"])
                d["ecart"] = sum(a != b for a, b in zip(j["reponse"], jeu.q["bonne"]))
            else:
                d["juste"] = int(j["reponse"] == jeu.q["bonne"])
            d["resultat"] = "juste" if d["juste"] else "faux"
        ops.append(_insert("reponses", d))
    ops.append(_update("parties", p["id"], {"derniere": maintenant}))
    _envoyer(ops)


def _question_solo(jeu, p, chrono, banque):
    """Chacun son thème : autant de questions que de joueurs, chacune posée à un seul (comme les duels du Hold-up)."""
    ops, maintenant, m = [], time.time(), p["manche"] or {}
    m["questions"] = m.get("questions", 0) + 1
    for jid, q in jeu.q["solo"].items():
        j = jeu.joueurs.get(jid)
        if not j:
            continue
        qid, brut, robot, ident = _id(), q["brut"], int(bool(j.get("robot"))), q["empreinte"]
        ops.append(_insert("questions", {
            "id": qid, "partie": p["id"], "manche": jeu.i_manche + 1, "rang": jeu.i_q + 1, "type": "solo", "banque": banque,
            "question": ident, "texte": str(brut["q"])[:300], "theme": brut.get("theme") or q["theme"],
            "niveau": None if brut.get("niveau") is None else str(brut.get("niveau")), "heure": maintenant, "chrono": chrono,
            "mult": jeu.mult(), "n_humains": 1 - robot, "n_robots": robot, "detail": "{}"}))
        d = {"question": qid, "partie": p["id"], "type": "solo", "question_id": ident, "robot": robot, "points": j.get("gain", 0), "resultat": "muet"}
        if j["reponse"] is not None:
            x = next(o["texte"] for o in q["options"] if o["id"] == j["reponse"])
            d.update(juste=int(j["reponse"] == q["bonne"]), choix_texte=x, temps=round(jeu._temps_reponse(j, chrono), 3),
                     choix="bonne" if x == brut["bonne"] else "f%d" % list(brut["fausses"]).index(x))
            d["resultat"] = "juste" if d["juste"] else "faux"
        ops.append(_insert("reponses", d))
    ops.append(_update("parties", p["id"], {"derniere": maintenant}))
    _envoyer(ops)


@_protege
def holdup(jeu, chrono, acc=1.0):
    """_holdup_verdict() : chaque duel du Hold-up est une question de QCM posée à deux joueurs."""
    p, h = _parties.get(jeu), jeu.holdup
    if not p or not h:
        return
    ops, maintenant = [], time.time()
    for k, duo in enumerate(h["duels"]):
        q = duo.get("q")
        if not q:
            continue
        qid = _id()
        ids = [duo["braqueur"], duo["cible"]]
        js = [jeu.joueurs[i] for i in ids if i in jeu.joueurs]
        ops.append(_insert("questions", {
            "id": qid, "partie": p["id"], "manche": jeu.i_manche + 1, "rang": k + 1, "type": "holdup", "banque": "qcm",
            "question": q.get("empreinte"), "texte": str(q.get("texte", ""))[:300], "heure": maintenant, "chrono": chrono,
            "mult": None, "n_humains": sum(1 for j in js if not j.get("robot")), "n_robots": sum(1 for j in js if j.get("robot")),
            "detail": json.dumps({"succes": duo.get("succes"), "butin": duo.get("butin")})}))
        for j in js:
            rep = h["reponses"].get(j["id"])
            d = {"question": qid, "partie": p["id"], "type": "holdup", "question_id": q.get("empreinte"),
                 "robot": int(bool(j.get("robot"))), "detail": json.dumps({"role": "braqueur" if j["id"] == duo["braqueur"] else "cible"})}
            if rep is None:
                d["resultat"] = "muet"
            else:
                x = next((o["texte"] for o in q["options"] if o["id"] == rep["choix"]), None)
                d.update(juste=int(rep["choix"] == q["bonne"]), choix="bonne" if rep["choix"] == q["bonne"] else "fausse",
                         choix_texte=x, temps=round(max(0.0, min(float(chrono), (rep["t"] - jeu.debut) * acc)), 3))
                d["resultat"] = "juste" if d["juste"] else "faux"
            ops.append(_insert("reponses", d))
    ops.append(_update("parties", p["id"], {"derniere": maintenant}))
    _envoyer(ops)


@_protege
def manche_fin(jeu):
    """_fin_manche() : durée réelle de la manche et points moyens (humains et robots à part)."""
    p = _parties.get(jeu)
    if not p or not p.get("manche"):
        return
    m, t = p["manche"], time.time()
    p["manche"] = None
    gains = {"h": [], "r": []}
    for j in jeu.joueurs.values():
        gains["r" if j.get("robot") else "h"].append(j["points"] - jeu.points_debut_manche.get(j["id"], 0))
    moy = lambda xs: round(sum(xs) / float(len(xs)), 1) if xs else None
    _envoyer([_update("manches", m["id"], {"fin": t, "duree": round(t - m["debut"], 2), "theme": jeu.theme,
                                            "questions_jouees": m.get("questions", 0),
                                            "points_humains": moy(gains["h"]), "points_robots": moy(gains["r"])}),
              _update("parties", p["id"], {"derniere": t})])


def _cloturer(jeu, statut):
    p = _parties.pop(jeu, None)
    if not p:
        return
    t = time.time()
    ops = []
    if p.get("manche"):                                # manche interrompue : on garde ce qu'on sait
        ops.append(_update("manches", p["manche"]["id"], {"fin": t, "duree": round(t - p["manche"]["debut"], 2),
                                                          "questions_jouees": p["manche"].get("questions", 0)}))
    ops.append(_update("parties", p["id"], {"fin": t, "derniere": t, "statut": statut,
                                            "duree": round(t - p["debut"], 2) if statut == "terminee" else None,
                                            "manches_jouees": json.dumps(p["jouees"])}))
    _envoyer(ops)


@_protege
def partie_fin(jeu):
    """_remise_des_prix() : la partie est allée au bout (ce qui suit, podium et prix, ne compte pas)."""
    _cloturer(jeu, "terminee")


@_protege
def abandon(jeu):
    """retour_lobby() en pleine partie. (Une salle en ligne fermée ou expirée, un redémarrage : la partie reste « en_cours »,
    ce qui revient au même dans les résumés : pas de fin = abandonnée.)"""
    _cloturer(jeu, "abandonnee")


# ───────────── Les résumés (outils/stats.py et page /stats) ─────────────
TAUX = "(TOTAL(r.juste = 1) / NULLIF(SUM(r.resultat IN ('juste', 'faux', 'muet')), 0))"


def resumes(conn, min_poses=3, limite=20, facile=0.9, dur=0.25):
    """Liste de (clé, titre, colonnes, lignes). Les taux ne comptent que les réponses humaines ; pas de réponse = raté."""
    q = lambda sql, *a: [tuple(x) for x in conn.execute(sql, a).fetchall()]
    out = []
    pct = lambda x: None if x is None else round(100.0 * x, 1)
    arr = lambda x, n=1: None if x is None else round(x, n)

    g = q("""SELECT COUNT(*), SUM(statut = 'terminee'), AVG(CASE WHEN statut = 'terminee' THEN duree END),
                    AVG(n_humains), AVG(n_robots), SUM(mode = 'en_ligne') FROM parties""")[0]
    nq = q("SELECT COUNT(*) FROM questions")[0][0]
    nr = q("SELECT COUNT(*) FROM reponses WHERE robot = 0")[0][0]
    out.append(("ensemble", "Vue d'ensemble", ["Mesure", "Valeur"], [
        ("Parties", g[0]), ("Parties terminées", g[1] or 0),
        ("Taux de parties terminées (%)", pct((g[1] or 0) / float(g[0])) if g[0] else None),
        ("Durée moyenne d'une partie terminée (min)", arr(g[2] / 60.0) if g[2] else None),
        ("Joueurs humains par partie", arr(g[3])), ("Robots par partie", arr(g[4])),
        ("Parties en ligne", g[5] or 0), ("Questions posées", nq), ("Réponses humaines", nr)]))

    signalees = []
    if q("SELECT 1 FROM sqlite_master WHERE name = 'signalements'"):       # base d'avant la version 2, pas encore rouverte en écriture
        signalees = q("""
        SELECT s.question, MAX(s.type), s.texte, s.reponse, COUNT(*), strftime('%%d/%%m/%%Y', MAX(s.heure), 'unixepoch'),
               (SELECT %s FROM reponses r WHERE r.question_id = s.question AND r.robot = 0)
        FROM signalements s GROUP BY s.question ORDER BY COUNT(*) DESC, MAX(s.heure) DESC LIMIT ?""" % TAUX, max(limite, 200))
    out.append(("signalees", "Questions signalées par les joueurs", ["Question", "Manche", "Texte", "Bonne réponse", "Signalée", "Dernière fois", "Réussite (%)"],
                [x[:6] + (pct(x[6]),) for x in signalees]))

    base = """SELECT r.question_id, MAX(qq.type), MAX(qq.theme), MAX(qq.texte), COUNT(DISTINCT r.question) AS poses,
                     SUM(r.resultat IN ('juste', 'faux', 'muet')) AS n, %s AS taux,
                     SUM(r.resultat = 'muet') * 1.0 / NULLIF(SUM(r.resultat IN ('juste', 'faux', 'muet')), 0),
                     AVG(r.temps)
              FROM reponses r JOIN questions qq ON qq.id = r.question
              WHERE r.robot = 0 AND r.type NOT IN ('qui', 'pesee')
              GROUP BY r.question_id HAVING poses >= ? AND n > 0""" % TAUX
    cols = ["Question", "Manche", "Thème", "Texte", "Posée", "Réponses", "Réussite (%)", "Sans réponse (%)", "Temps moyen (s)"]
    fmt = lambda rows: [(a, b, c, d, e, f, pct(g_), pct(h), arr(i)) for a, b, c, d, e, f, g_, h, i in rows]
    out.append(("ratees", "Questions les plus ratées", cols, fmt(q(base + " ORDER BY taux ASC, n DESC LIMIT ?", min_poses, limite))))
    out.append(("reussies", "Questions les plus réussies", cols, fmt(q(base + " ORDER BY taux DESC, n DESC LIMIT ?", min_poses, limite))))
    tout = q(base + " ORDER BY taux", min_poses)
    a_revoir = [x for x in tout if x[6] is not None and (x[6] >= facile or x[6] <= dur)][:limite * 2]
    out.append(("a_revoir", "Questions trop faciles (≥ %d %%) ou trop dures (≤ %d %%)" % (facile * 100, dur * 100),
                ["Verdict"] + cols, [("trop facile" if x[6] >= facile else "trop dure",) + fmt([x])[0] for x in a_revoir]))

    out.append(("pieges", "Pièges les plus choisis (mauvaises propositions)",
                ["Question", "Manche", "Texte", "Piège choisi", "Fois", "Part des réponses (%)"],
                [(a, b, c, d, e, pct(f)) for a, b, c, d, e, f in q("""
        SELECT r.question_id, MAX(r.type), MAX(qq.texte), r.choix_texte, COUNT(*) AS fois,
               COUNT(*) * 1.0 / (SELECT COUNT(*) FROM reponses x WHERE x.question_id = r.question_id AND x.robot = 0
                                  AND x.resultat IN ('juste', 'faux', 'muet'))
        FROM reponses r JOIN questions qq ON qq.id = r.question
        WHERE r.robot = 0 AND r.resultat = 'faux' AND r.choix_texte IS NOT NULL
        GROUP BY r.question_id, r.choix_texte ORDER BY fois DESC LIMIT ?""", limite)]))

    out.append(("pesee", "La Pesée : questions les plus mal estimées (écart relatif médian approché par la moyenne)",
                ["Question", "Texte", "Posée", "Estimations", "Écart relatif moyen (%)", "Vérité"],
                [(a, b, c, d, pct(e), f) for a, b, c, d, e, f in q("""
        SELECT r.question_id, MAX(qq.texte), COUNT(DISTINCT r.question), COUNT(*), AVG(r.ecart_rel),
               MAX(json_extract(qq.detail, '$.verite'))
        FROM reponses r JOIN questions qq ON qq.id = r.question
        WHERE r.robot = 0 AND r.type = 'pesee' AND r.ecart_rel IS NOT NULL
        GROUP BY r.question_id ORDER BY AVG(r.ecart_rel) DESC LIMIT ?""", limite)]))

    temps = {t: (n, d, ph, pr, qj) for t, n, d, ph, pr, qj in q("""
        SELECT type, COUNT(*), AVG(duree), AVG(points_humains), AVG(points_robots), AVG(questions_jouees)
        FROM manches WHERE duree IS NOT NULL GROUP BY type""")}
    rep = {t: (tm, tx) for t, tm, tx in q("""
        SELECT r.type, AVG(r.temps), %s FROM reponses r WHERE r.robot = 0 GROUP BY r.type""" % TAUX)}
    lignes = []
    for t in sorted(set(temps) | set(rep)):
        n, d, ph, pr, qj = temps.get(t, (0, None, None, None, None))
        tm, tx = rep.get(t, (None, None))
        lignes.append((t, n, arr(d / 60.0 if d else None), arr(qj), arr(tm), None if t in ("qui", "pesee") else pct(tx), arr(ph), arr(pr)))
    out.append(("manches", "Par type de manche", ["Manche", "Jouée", "Durée moyenne (min)", "Questions par manche",
                                                   "Temps de réponse moyen (s)", "Réussite humaine (%)",
                                                   "Points moyens humains", "Points moyens robots"], lignes))

    out.append(("votes", "Manches au vote (plus votées, moins choisies)",
                ["Manche", "Proposée", "Choisie", "Choisie (%)", "Voix humaines moyennes", "Gagnée au tirage", "Imposée par Jean-Mi"],
                [(a, b, c, pct(c / float(b)) if b else None, arr(d, 2), e, f) for a, b, c, d, e, f in q("""
        SELECT vc.type, COUNT(*), SUM(vc.choisi), AVG(vc.voix_humaines),
               SUM(vc.choisi AND v.tirage),
               (SELECT COUNT(*) FROM manches m WHERE m.type = vc.type AND m.choix = 'impose')
        FROM vote_candidats vc JOIN votes v ON v.id = vc.vote
        GROUP BY vc.type ORDER BY SUM(vc.choisi) * 1.0 / COUNT(*) DESC""")]))
    return out


def ouvrir_resumes(chemin, **k):
    conn = ouvrir_lecture(chemin)
    try:
        return resumes(conn, **k)
    finally:
        conn.close()


# ───────────── La page /stats du serveur ─────────────
def cle_admin():
    return os.environ.get("QUIZ_STATS_CLE", "").strip()


def chemin_lecture():
    return _etat["chemin"] or os.environ.get("QUIZ_STATS", "").strip() or None


def page_http(req):
    """GET ou POST /stats (appelé par server.Requete). Sans QUIZ_STATS_CLE : 404. Clé dans l'en-tête X-Quiz-Stats-Cle
    ou dans le formulaire (POST), jamais dans l'URL. Rend True si la requête a été traitée."""
    try:
        cle = cle_admin()
        if not cle:
            req.send_error(404)
            return True
        donnee = req.headers.get(EN_TETE_CLE, "")
        if req.command == "POST":
            n = min(int(req.headers.get("Content-Length") or 0), 4000)
            champs = parse_qs(req.rfile.read(n).decode("utf-8", "replace"))
            donnee = donnee or (champs.get("cle") or [""])[0]
        if not donnee:
            return _envoyer_page(req, 200, _formulaire(""))
        if not secrets.compare_digest(donnee.encode("utf-8"), cle.encode("utf-8")):
            time.sleep(0.5)                            # freine les essais à la chaîne
            return _envoyer_page(req, 403, _formulaire("Clé incorrecte."))
        return _envoyer_page(req, 200, _rapport())
    except Exception as e:
        journaliser("page /stats : %r" % e)
        try:
            req.send_error(500)
        except Exception:
            pass
        return True


def _envoyer_page(req, code, corps):
    b = corps.encode("utf-8")
    req.send_response(code)
    req.send_header("Content-Type", "text/html; charset=utf-8")
    req.send_header("Content-Length", str(len(b)))
    req.send_header("Cache-Control", "no-store")
    req.send_header("Referrer-Policy", "no-referrer")
    req.send_header("X-Robots-Tag", "noindex")
    req.end_headers()
    req.wfile.write(b)
    return True


STYLE = """<style>
:root{--fond:#14121c;--carte:#1f1b2b;--texte:#f2efe6;--doux:#a9a3b8;--accent:#ffd23f;--ligne:#332d44}
body{margin:0;padding:16px;background:var(--fond);color:var(--texte);font:15px/1.45 system-ui,sans-serif}
h1{font-size:22px;margin:0 0 12px}h2{font-size:17px;margin:28px 0 8px;color:var(--accent)}
.boite{overflow-x:auto;background:var(--carte);border-radius:10px;padding:4px}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{padding:6px 8px;border-bottom:1px solid var(--ligne);text-align:left;vertical-align:top}
th{cursor:pointer;user-select:none;white-space:nowrap;color:var(--doux)}th:hover{color:var(--texte)}
td.n{text-align:right;font-variant-numeric:tabular-nums}code{color:var(--doux)}
form{max-width:340px;margin:60px auto;background:var(--carte);padding:20px;border-radius:12px}
input,button{font:inherit;padding:8px 10px;border-radius:8px;border:1px solid var(--ligne);width:100%;box-sizing:border-box;margin-top:8px}
button{background:var(--accent);color:#000;border:0;cursor:pointer}.err{color:#ff7a7a}
</style>"""

TRI = """<script>
document.querySelectorAll('th').forEach(function(th){th.addEventListener('click',function(){
var t=th.closest('table'),b=t.tBodies[0],i=[].indexOf.call(th.parentNode.children,th),asc=th.dataset.s!=='a';
t.querySelectorAll('th').forEach(function(x){delete x.dataset.s});th.dataset.s=asc?'a':'d';
var v=function(r){var x=r.children[i].textContent.trim(),n=parseFloat(x.replace(',','.'));return x===''?null:isNaN(n)?x:n};
[].slice.call(b.rows).sort(function(r1,r2){var a=v(r1),c=v(r2);if(a===null)return 1;if(c===null)return -1;
var s=(typeof a==='number'&&typeof c==='number')?a-c:String(a).localeCompare(String(c),'fr');return asc?s:-s})
.forEach(function(r){b.appendChild(r)})})});
</script>"""


def _formulaire(msg):
    return ("<!doctype html><html lang=fr><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            "<meta name=robots content=noindex><title>Statistiques du quiz</title>%s<form method=post action=/stats>"
            "<h1>Statistiques</h1><label>Clé d'administration<input type=password name=cle autocomplete=current-password "
            "autofocus></label>%s<button>Voir</button></form></html>"
            % (STYLE, "<p class=err>%s</p>" % html.escape(msg) if msg else ""))


def _avis():
    """Les commentaires laissés sur l'accueil (avis.py, base à part)."""
    try:
        lignes = avis.liste()
    except Exception as e:
        return "<h2>Commentaires</h2><p>Illisibles pour l'instant (%s).</p>" % html.escape(str(e)[:200])
    return "<h2>Commentaires et idées (%d)</h2><div class=boite><table><tbody>%s</tbody></table></div>" % (
        len(lignes), "".join("<tr><td>%s</td><td>%s</td><td style='white-space:pre-line;overflow-wrap:anywhere'>%s</td></tr>"
                             % tuple(html.escape(x) for x in l) for l in lignes) or "<tr><td>Rien pour l'instant.</td></tr>")


def _rapport():
    chemin = chemin_lecture()
    corps = [_avis()]
    if not chemin or not os.path.exists(chemin):
        corps.append("<p>Aucune base de statistiques (%s).</p>" % ("QUIZ_STATS non réglée" if not chemin else "pas encore de partie"))
    else:
        try:
            tables = ouvrir_resumes(chemin)
        except Exception as e:                         # base vide (aucune partie encore écrite) ou illisible
            tables = []
            corps.append("<p>Base illisible pour l'instant (%s).</p>" % html.escape(str(e)[:200]))
        for _, titre, cols, lignes in tables:
            corps.append("<h2>%s</h2><div class=boite><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>" % (
                html.escape(titre), "".join("<th>%s</th>" % html.escape(c) for c in cols),
                "".join("<tr>%s</tr>" % "".join(_cellule(x) for x in l) for l in lignes) or
                "<tr><td colspan=%d>Rien pour l'instant.</td></tr>" % len(cols)))
    info = "Base : <code>%s</code> · événements écrits : %d · perdus : %d · erreurs : %d" % (
        html.escape(os.path.basename(chemin or "-")), _etat["ecrits"], _etat["perdus"], _etat["erreurs"])
    return ("<!doctype html><html lang=fr><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            "<meta name=robots content=noindex><title>Statistiques du quiz</title>%s<h1>Statistiques des parties</h1>"
            "<p style='color:var(--doux)'>%s. Réponses humaines seulement dans les taux ; « sans réponse » compte comme raté. "
            "Cliquez sur un titre de colonne pour trier.</p>%s%s</html>" % (STYLE, info, "".join(corps), TRI))


def _cellule(x):
    if x is None:
        return "<td></td>"
    if isinstance(x, (int, float)):
        return "<td class=n>%s</td>" % (("%g" % x) if isinstance(x, float) else x)
    return "<td>%s</td>" % html.escape(str(x))
