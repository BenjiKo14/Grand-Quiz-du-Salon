"""Vérifie les statistiques anonymes (stats.py) : sans navigateur, fausse horloge, bases dans un dossier temporaire.

Usage : python3 outils/test_stats.py
Cas : schéma créé puis migré (table version) ; partie simulée complète (3 humains aux prénoms reconnaissables + 1 robot,
vote, Qui dans le salon ?, Le Menteur, Le Tiroir, Chronologie, QCM, La Pesée) : parties, manches, votes, questions et
réponses cohérentes ; robots exclus des taux ; aucune donnée personnelle dans la base (ni prénom, ni mensonge, ni texte
tapé au Tiroir, ni jeton) ; base illisible, disque plein, erreur interne → le jeu continue ; page /stats : 404 sans
QUIZ_STATS_CLE, refusée sans la bonne clé, clé acceptée en en-tête ou en formulaire, jamais dans l'URL.
"""
import http.client
import io
import os
import random
import shutil
import sqlite3
import sys
import tempfile
import threading
from contextlib import redirect_stdout
from http.server import ThreadingHTTPServer
from urllib.parse import urlencode

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.pop("QUIZ_STATS", None)
os.environ.pop("QUIZ_STATS_CLE", None)
import server  # noqa: E402
import stats  # noqa: E402

horloge = [1_800_000_000.0]
server.time.time = lambda: horloge[0]
DOSSIER = tempfile.mkdtemp(prefix="quiz-stats-")
NOMS = ["Zéphyrine", "Barnabé", "Ondine"]
MENSONGE = "Xylophonix"
TAPE = "Wolfgangus"


def base(nom):
    return os.path.join(DOSSIER, nom)


def test_schema():
    chemin = base("schema.sqlite")
    conn = stats.ouvrir(chemin)
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"version", "parties", "manches", "votes", "vote_candidats", "questions", "reponses", "signalements"} <= tables, tables
    assert conn.execute("SELECT numero FROM version").fetchall() == [(stats.version_schema(),)]
    conn.close()
    conn = stats.ouvrir(chemin)                        # rouvrir ne refait rien
    assert conn.execute("SELECT COUNT(*) FROM version").fetchone()[0] == 1
    conn.close()
    # Une base d'une version future plus ancienne : on simule une version 0 avec la table vide
    chemin = base("v0.sqlite")
    c = sqlite3.connect(chemin)
    c.execute("CREATE TABLE version (numero INTEGER NOT NULL)")
    c.execute("INSERT INTO version VALUES (0)")
    c.commit()
    c.close()
    conn = stats.ouvrir(chemin)
    assert conn.execute("SELECT numero FROM version").fetchone()[0] == stats.version_schema()
    conn.close()
    print("ok  schéma créé et migré")


def jouer(jeu, jetons, maxi=20000):
    """Les humains répondent tous (vite), les robots jouent seuls ; jusqu'à la fin de la partie."""
    ids = {t: jeu.jetons[t] for t in jetons}
    vus = set()
    for _ in range(maxi):
        if jeu.phase == "final":
            return
        horloge[0] += 0.4
        jeu.avancer()
        cle = (jeu.phase, jeu.i_manche, jeu.i_q)
        if cle in vus:
            continue
        vus.add(cle)
        if jeu.phase == "question":
            # les réponses arrivent 1,5 s après l'apparition des propositions (après le temps de lecture, jeu.t_choix)
            horloge[0] = max(horloge[0], getattr(jeu, "t_choix", 0) or 0) + 1.5
        for k, t in enumerate(jetons):
            j, s = jeu.joueurs[ids[t]], jeu.saisie or {}
            if jeu.phase == "vote":
                jeu.repondre(t, jeu.vote["candidats"][k % len(jeu.vote["candidats"])])
            elif jeu.phase == "theme" and jeu.decideur == j["id"]:
                jeu.repondre(t, 0)
            elif jeu.phase == "pause":
                jeu.repondre(t, "pret")
            elif jeu.phase == "ecrire":
                jeu.repondre(t, "%s %d" % (MENSONGE, k))
            elif jeu.phase == "question" and jeu.type == "tiroir":
                jeu.repondre(t, TAPE)
            elif jeu.phase == "question" and s.get("type") == "nombre":
                jeu.repondre(t, 1234 + k, 2.0)
            elif jeu.phase == "question" and s.get("type") == "ordre":
                jeu.repondre(t, [o["id"] for o in s["options"]], 3.0)
            elif jeu.phase == "question" and s.get("type") == "choix":
                for o in s["options"][k:] + s["options"][:k]:      # pas tous la même réponse (Menteur : jamais son mensonge)
                    if jeu.repondre(t, o["id"], 1.0 + k) is None:
                        break
            elif jeu.phase == "holdup_cible":
                for i in jeu.classement():
                    if jeu.repondre(t, i) is None:
                        break
            elif jeu.phase == "holdup_duel":
                jeu.repondre(t, 0)
    raise AssertionError("partie jamais finie (bloquée en %s)" % jeu.phase)


def nouvelle_partie(banques, plan, robots=("fort",), questions=2):
    jeu = server.Jeu(banques, memoire=False)
    jeu.config = {"manches": len(plan), "questions": questions, "explications": True}
    jetons = [jeu.rejoindre(n, "")[0] for n in NOMS]
    for niveau in robots:
        assert jeu.api_robot({"action": "ajouter", "niveau": niveau})[0] is None
    assert jeu.lancer() is None
    jeu.plan = list(plan)
    return jeu, jetons


def test_partie(banques):
    chemin = base("partie.sqlite")
    stats.configurer(chemin)
    plan = ["qcm", "vote", "qui", "menteur", "tiroir", "chrono", "pesee"]
    jeu, jetons = nouvelle_partie(banques, plan)
    jeu.holdup_apres = 1                              # le Hold-up après la manche 2 (s'il n'y a pas d'égalité)
    jeu.surprise_apres = jeu.flou_apres = None        # tirées au hasard : sinon une « manche » de plus
    with redirect_stdout(io.StringIO()):
        jouer(jeu, jetons)
    assert stats.attendre(10), "file jamais écrite"
    assert stats._etat["perdus"] == 0 and stats._etat["erreurs"] == 0, stats._etat
    c = sqlite3.connect(chemin)
    q = lambda sql, *a: c.execute(sql, a).fetchall()
    p = q("SELECT statut, n_humains, n_robots, robots, manches_jouees, duree, mode, manches_reglees, questions_reglees FROM parties")
    assert len(p) == 1, p
    statut, nh, nr, robots, jouees, duree, mode, mr, qr = p[0]
    assert (statut, nh, nr, robots, mode, mr, qr) == ("terminee", 3, 1, "fort", "local", 7, 2), p
    jouees = __import__("json").loads(jouees)
    assert jouees == jeu.jouees and len(jouees) == 7 and jouees[0] == "qcm" and jouees[-1] == "pesee", jouees
    assert duree and duree > 0
    m = q("SELECT numero, type, choix, duree, questions_jouees, questions_prevues, points_humains FROM manches ORDER BY numero")
    assert [x[1] for x in m] == jouees and all(x[3] and x[3] > 0 for x in m), m
    assert m[0][2] == "fixe" and m[-1][2] == "fixe" and m[1][2] in ("vote", "seule"), m
    assert all(x[4] == x[5] for x in m), m
    v = q("SELECT id, choisi, n_humains, votants_humains FROM votes")
    assert len(v) == 1 and v[0][1] == jouees[1] and v[0][3] == 3, v
    vc = q("SELECT type, voix_humaines, choisi FROM vote_candidats WHERE vote = ?", v[0][0])
    assert len(vc) >= 2 and sum(x[1] for x in vc) == 3 and sum(x[2] for x in vc) == 1, vc
    # chaque question des manches : une ligne par joueur (3 humains + 1 robot)
    qs = q("SELECT id, type, question, n_humains, n_robots FROM questions WHERE type != 'holdup'")
    assert len(qs) == 2 * 7, qs
    for qid, t, ident, h, r in qs:
        assert (h, r) == (3, 1) and len(ident) == 10, (t, h, r, ident)
        lignes = q("SELECT robot, resultat FROM reponses WHERE question = ?", qid)
        assert sorted(x[0] for x in lignes) == [0, 0, 0, 1], (t, lignes)
        assert all(x[1] != "muet" for x in lignes if x[0] == 0), (t, lignes)   # les humains ont tous répondu
    # temps mesurés comme le jeu : la réponse à 1 s du premier humain sur un QCM
    tq = q("SELECT MIN(temps), MAX(temps) FROM reponses WHERE type = 'qcm' AND robot = 0")[0]
    assert tq[0] is not None and 0.3 <= tq[0] <= 3.5, tq
    # choix stables : bonne / f0… au QCM, texte de la banque ; Pesée : écart ; Chronologie : ordre et éléments mal placés
    assert all(x[0] == "bonne" or x[0].startswith("f") for x in q("SELECT choix FROM reponses WHERE type = 'qcm'")), "choix qcm"
    pe = q("SELECT valeur, ecart, ecart_rel FROM reponses WHERE type = 'pesee' AND robot = 0")
    assert len(pe) == 6 and all(x[0] in (1234, 1235, 1236) and x[1] is not None for x in pe), pe
    ch = q("SELECT choix, ecart, juste FROM reponses WHERE type = 'chrono' AND robot = 0")
    assert all(len(x[0].split("-")) == 4 and 0 <= x[1] <= 4 and x[2] == (x[1] == 0) for x in ch), ch
    assert q("SELECT COUNT(*) FROM reponses WHERE type = 'qui' AND choix IS NOT NULL")[0][0] == 0
    me = q("SELECT DISTINCT choix FROM reponses WHERE type = 'menteur' AND robot = 0")
    assert {x[0] for x in me} <= {"vrai", "mensonge"} | {"leurre%d" % i for i in range(9)} | {"leurre"}, me
    # rien de personnel : ni prénom, ni mensonge, ni texte tapé, ni jeton, ni nom de robot
    tout = "\n".join(c.iterdump())
    secrets_ = NOMS + [MENSONGE, TAPE] + jetons + [j["nom"] for j in jeu.joueurs.values()]
    for s in secrets_:
        assert s not in tout, "donnée personnelle dans la base : %r" % s
    c.close()
    for f in os.listdir(DOSSIER):
        if f.startswith("partie.sqlite"):
            brut = open(os.path.join(DOSSIER, f), "rb").read()
            for s in secrets_:
                assert s.encode("utf-8") not in brut, "%r dans %s" % (s, f)
    # le résumé se fabrique
    r = stats.ouvrir_resumes(chemin, min_poses=1)
    assert [x[0] for x in r] == ["ensemble", "signalees", "ratees", "reussies", "a_revoir", "pieges", "pesee", "manches", "votes"]
    assert dict(r[0][3])["Parties terminées"] == 1
    print("ok  partie complète enregistrée (%d questions, Hold-up : %s), aucune donnée personnelle"
          % (len(qs), "oui" if jeu.holdup_fait else "non"))
    return chemin


def test_robots_exclus():
    """Une question ratée par les deux humains et réussie par cinq robots : 0 % de réussite."""
    chemin = base("robots.sqlite")
    conn = stats.ouvrir(chemin)
    conn.execute("INSERT INTO parties (id, statut) VALUES ('p', 'terminee')")
    conn.execute("INSERT INTO questions (id, partie, type, question, texte) VALUES ('q1', 'p', 'qcm', 'abc', 'Énoncé')")
    for robot, juste in [(0, 0), (0, 0)] + [(1, 1)] * 5:
        conn.execute("INSERT INTO reponses (question, partie, type, question_id, robot, resultat, juste, choix_texte, temps) "
                     "VALUES ('q1', 'p', 'qcm', 'abc', ?, ?, ?, ?, 2.0)",
                     (robot, "juste" if juste else "faux", juste, "Bonne" if juste else "Piège"))
    conn.close()
    r = {k: (cols, lignes) for k, _, cols, lignes in stats.ouvrir_resumes(chemin, min_poses=1)}
    cols, lignes = r["ratees"]
    assert len(lignes) == 1 and lignes[0][cols.index("Réussite (%)")] == 0 and lignes[0][cols.index("Réponses")] == 2, lignes
    cols, lignes = r["pieges"]
    assert lignes[0][cols.index("Fois")] == 2 and lignes[0][cols.index("Part des réponses (%)")] == 100, lignes
    assert r["manches"][1][0][5] == 0, r["manches"]
    print("ok  robots exclus des taux")


def test_pannes(banques):
    """Base illisible, disque plein, erreur interne : le jeu va au bout, les erreurs sont seulement comptées."""
    illisible = base("illisible.sqlite")
    with open(illisible, "wb") as f:
        f.write(b"ceci n'est pas une base SQLite" * 100)
    dossier = base("un-dossier")                      # un dossier à la place du fichier
    os.mkdir(dossier)
    for chemin in (illisible, dossier):
        stats.configurer(chemin)
        avant = stats._etat["erreurs"]
        jeu, jetons = nouvelle_partie(banques, ["qcm", "vf", "pesee"], questions=1)
        with redirect_stdout(io.StringIO()), redirect_stderr_vers_rien():
            jouer(jeu, jetons)
            stats.attendre(10)
        assert stats._etat["erreurs"] > avant, "aucune erreur journalisée pour %s" % chemin
    # disque plein : chaque écriture échoue
    vrai_ouvrir = stats.ouvrir

    class Pleine:
        def execute(self, sql, *a):
            if sql.startswith("INSERT") or sql.startswith("UPDATE"):
                raise sqlite3.OperationalError("database or disk is full")

        def close(self):
            pass

    stats.ouvrir = lambda chemin: Pleine()
    try:
        stats.configurer(base("pleine.sqlite"))
        perdus = stats._etat["perdus"]
        jeu, jetons = nouvelle_partie(banques, ["qcm", "pesee"], questions=1)
        with redirect_stdout(io.StringIO()), redirect_stderr_vers_rien():
            jouer(jeu, jetons)
            stats.attendre(10)
        assert stats._etat["perdus"] > perdus and "full" in stats._etat["derniere_erreur"], stats._etat
    finally:
        stats.ouvrir = vrai_ouvrir
    # erreur interne (état inattendu) : avalée
    with redirect_stderr_vers_rien():
        stats.configurer(base("interne.sqlite"))
        jeu, _ = nouvelle_partie(banques, ["qcm", "pesee"], questions=1)
        jeu.q = None
        stats.question(jeu, "x", 20, "qcm")
        stats.manche_fin(None)
        stats.vote(object())
    stats.configurer(None)                             # coupées avec des événements encore en file : jetés, aucun fichier créé
    stats.configurer(base("interne.sqlite"))
    stats.attendre(10)
    stats.configurer(None)
    assert not os.path.exists("None"), "fichier « None » créé"
    print("ok  base illisible, disque plein, erreur interne : le jeu continue")


class redirect_stderr_vers_rien:
    def __enter__(self):
        self.ancien, sys.stderr = sys.stderr, io.StringIO()

    def __exit__(self, *a):
        sys.stderr = self.ancien


def requete(port, methode, chemin, corps=None, entetes=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request(methode, chemin, body=corps, headers=entetes or {})
    r = c.getresponse()
    texte = r.read().decode("utf-8", "replace")
    c.close()
    return r.status, texte


def test_page(chemin_partie):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Requete)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    stats.configurer(chemin_partie)
    form = {"Content-Type": "application/x-www-form-urlencoded"}
    try:
        os.environ.pop("QUIZ_STATS_CLE", None)        # sans clé réglée : la page n'existe pas
        assert requete(port, "GET", "/stats")[0] == 404
        assert requete(port, "POST", "/stats", urlencode({"cle": "x"}), form)[0] == 404
        assert requete(port, "GET", "/stats", entetes={stats.EN_TETE_CLE: "x"})[0] == 404
        os.environ["QUIZ_STATS_CLE"] = "cle-de-test-123"
        code, page = requete(port, "GET", "/stats")    # sans clé : le formulaire seulement
        assert code == 200 and "type=password" in page and "Questions les plus ratées" not in page, code
        assert 'method=post' in page and "cle-de-test" not in page
        code, page = requete(port, "POST", "/stats", urlencode({"cle": "mauvaise"}), form)
        assert code == 403 and "Questions les plus ratées" not in page, code
        code, page = requete(port, "GET", "/stats?cle=cle-de-test-123")       # jamais dans l'URL
        assert code == 200 and "Questions les plus ratées" not in page
        code, page = requete(port, "POST", "/stats", urlencode({"cle": "cle-de-test-123"}), form)
        assert code == 200 and "Questions les plus ratées" in page and "Pièges les plus choisis" in page, code
        for n in NOMS:
            assert n not in page
        code, page = requete(port, "GET", "/stats", entetes={stats.EN_TETE_CLE: "cle-de-test-123"})
        assert code == 200 and "Questions les plus ratées" in page
        server.EN_LIGNE = True                         # en ligne aussi (avant les routes des salles)
        assert requete(port, "GET", "/stats", entetes={stats.EN_TETE_CLE: "cle-de-test-123"})[0] == 200
        assert requete(port, "POST", "/stats", urlencode({"cle": "mauvaise"}), form)[0] == 403
        os.environ.pop("QUIZ_STATS_CLE")
        assert requete(port, "GET", "/stats")[0] == 404
    finally:
        server.EN_LIGNE = False
        os.environ.pop("QUIZ_STATS_CLE", None)
        srv.shutdown()
    print("ok  page /stats : 404 sans QUIZ_STATS_CLE, refusée sans la bonne clé, jamais par l'URL")


def test_chemins():
    assert stats.chemin_par_defaut("/d", False, ["server.py", "--sans-stats"]) is None
    os.environ.pop("QUIZ_STATS", None)
    assert stats.chemin_par_defaut("/d", False, ["server.py"]) is None         # en local : jamais de base
    assert stats.chemin_par_defaut("/d", True, ["server.py"]) is None          # en ligne sans volume : rien
    os.environ["QUIZ_STATS"] = "/data/stats.sqlite"
    try:
        assert stats.chemin_par_defaut("/d", True, ["server.py"]) == "/data/stats.sqlite"
        assert stats.chemin_par_defaut("/d", False, ["server.py", "--sans-stats"]) is None
    finally:
        os.environ.pop("QUIZ_STATS")
    print("ok  choix de la base (QUIZ_STATS, dossier de données, --sans-stats)")


def main():
    random.seed(7)
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()
    try:
        test_chemins()
        test_schema()
        chemin = test_partie(banques)
        test_robots_exclus()
        test_page(chemin)
        test_pannes(banques)
    finally:
        stats.configurer(None)
        shutil.rmtree(DOSSIER, ignore_errors=True)
    print("Tous les tests des statistiques sont passés.")


if __name__ == "__main__":
    main()
