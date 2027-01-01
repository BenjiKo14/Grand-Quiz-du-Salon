"""Un, deux, trois… Paillettes ! : la course, vérifiée sur la classe Jeu (fausse horloge, sans navigateur).

Usage : python outils/test_paillettes.py
Cas : avancer, s'arrêter, être pris, la tolérance (réseau compris), poser le doigt pendant le regard, l'ordre d'arrivée et les
points, la pause, l'état envoyé (jamais la suite du compte), les comptes et leurs répliques, les robots à 2, 8 et 20 joueurs.
"""
import io
import json
import random
import sys
from contextlib import redirect_stdout
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
import server  # noqa: E402

horloge = [1000.0]
server.time.time = lambda: horloge[0]
ACC = server._ACC


def nouveau(banques, humains=2, robots=(), questions=5):
    jeu = server.Jeu(banques, memoire=False)
    jeu.config = {"manches": 6, "questions": questions, "explications": True}
    jt = [jeu.rejoindre("H%d" % i, "")[0] for i in range(humains)]
    for n in robots:
        assert jeu.api_robot({"action": "ajouter", "niveau": n})[0] is None
    assert jeu.lancer() is None
    jeu.i_manche = 1
    jeu._intro("paillettes")
    aller(jeu, lambda: jeu.phase == "question")
    return jeu, jt


def aller(jeu, cond, pas=0.05, maxi=400):
    for _ in range(int(maxi / pas)):
        if cond():
            return
        horloge[0] += pas
        jeu.avancer()
    raise AssertionError("jamais arrivé (phase %s)" % jeu.phase)


def jusqua(jeu, t):
    while horloge[0] < t - 1e-9:
        horloge[0] = min(t, horloge[0] + 0.05)
        jeu.avancer()


def moi(jeu, jeton):
    return jeu.etat(jeton, "x")["course"]["moi"]


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()
    m = server.MANCHES["paillettes"]
    assert "paillettes" not in server.VOTABLES and "paillettes" in banques      # une surprise, jamais une manche

    # 1. Une seule traversée, quel que soit le réglage.
    jeu, jt = nouveau(banques, questions=12)
    assert jeu.n_questions() == m["n_max"] == 1
    jeu.config["questions"] = 2
    assert jeu.n_questions() == 1 and jeu._secondes_manche("paillettes") > 0
    jeu.config["themes_off"] = list(server.NOMS_FAMILLES)
    assert "paillettes" in jeu.banques               # pas de question : aucun thème décoché ne la retire
    print("1. nombre de traversées, thèmes : ok")

    # 2. Le doigt posé fait avancer, levé il arrête ; à temps = pas pris ; toujours appuyé au verdict = trois pas en arrière.
    jeu, jt = nouveau(banques)
    c = jeu.course["compte"]
    assert jeu.repondre(jt[0], "appui") is None and jeu.repondre(jt[1], "appui") is None      # avant le départ : on ne bouge pas encore
    jusqua(jeu, c["t0"])
    assert moi(jeu, jt[0])["p"] == 0 and moi(jeu, jt[0])["depuis"] == c["t0"]
    jusqua(jeu, c["t_verdict"] - 0.02 / ACC)
    assert jeu.repondre(jt[0], "lache") is None       # juste avant qu'il ne voie
    jusqua(jeu, c["t_verdict"] + 0.4 / ACC)
    a, b = moi(jeu, jt[0]), moi(jeu, jt[1])
    p = (c["t_verdict"] - c["t0"]) * ACC / server.T_COURSE
    assert a["pris"] == 0 and abs(a["p"] - p) < 0.01, (a, p)
    assert b["pris"] == 1 and b["puni"] and b["depuis"] is None and abs(b["p"] - max(0, p - server.RECUL_COURSE)) < 0.01, (b, p)
    assert jeu.repondre(jt[1], "appui") is None and moi(jeu, jt[1])["pris"] == 1       # jamais puni deux fois pour le même regard
    assert jeu.repondre(jt[0], "appui") is None and moi(jeu, jt[0])["pris"] == 1       # poser le doigt pendant qu'il regarde : pris
    assert jeu.repondre(jt[0], "danser") == "Choix inconnu."
    jusqua(jeu, c["t_fin"] - 0.1 / ACC)
    assert jeu.repondre(jt[0], "appui") is None and moi(jeu, jt[0])["pris"] == 1       # posé un rien trop tôt : pardonné
    print("2. avancer, s'arrêter, être pris : ok")

    # 3. Réseau : un doigt levé à l'heure (heure du téléphone) mais arrivé juste après le verdict est pardonné ; trop tard : pris.
    for retard, leve, pris in ((0.2, -0.05, 0), (0.2, 0.1, 1)):
        jeu, jt = nouveau(banques)
        c = jeu.course["compte"]
        jeu.repondre(jt[0], "appui")
        jusqua(jeu, c["t_verdict"] + leve)
        ecoule = horloge[0] - jeu.t_choix
        jusqua(jeu, max(horloge[0], c["t_verdict"] + leve + retard))
        jeu.repondre(jt[0], "lache", ecoule)
        jusqua(jeu, c["t_verdict"] + 0.5)
        assert moi(jeu, jt[0])["pris"] == pris, (retard, leve, moi(jeu, jt[0]))
    print("3. tolérance réseau : ok")

    # 4. Arrivées : dans l'ordre exact, 300 puis 250 (× le multiplicateur), les autres selon la distance ; tous arrivés : on abrège.
    jeu, jt = nouveau(banques, humains=4)
    ids = [jeu.jetons[x] for x in jt]
    for k, p in enumerate((0.95, 0.99, 0.5)):
        jeu.course["joueurs"][ids[k]]["p"] = p
    c = jeu.course["compte"]
    jusqua(jeu, c["t0"])
    for x in jt[:2]:
        jeu.repondre(x, "appui")
    jusqua(jeu, c["t0"] + 0.06 * server.T_COURSE / ACC)
    assert [jeu.course["joueurs"][i]["rang"] for i in ids] == [2, 1, None, None]
    jeu.repondre(jt[0], "lache")
    aller(jeu, lambda: jeu.phase == "reveal")
    mult, g = jeu.mult(), jeu.resultat["gains"]
    arr = lambda x: int(round(x * mult / 10.0)) * 10
    assert [g[i] for i in ids] == [arr(250), arr(300), arr(75), 0], (g, mult)
    assert jeu.resultat["lignes"][0]["id"] == ids[1] and jeu.joueurs[ids[3]]["stats"]["muet"] == 1
    assert jeu.joueurs[ids[0]]["stats"]["muet"] == 0
    jeu, jt = nouveau(banques)
    jeu.avancer()
    for i in jeu.course["joueurs"]:
        jeu.course["joueurs"][i].update(p=1.0, rang=i)
    jeu.avancer()
    assert jeu.fin - horloge[0] <= server.T_COMPLET / ACC + 0.01
    print("4. arrivées et points : ok")

    # 5. Pause : tout le monde s'arrête, personne n'est pris au retour.
    jeu, jt = nouveau(banques)
    c = jeu.course["compte"]
    jusqua(jeu, c["t0"])
    jeu.repondre(jt[0], "appui")
    jusqua(jeu, c["t0"] + 0.5 / ACC)
    p = 0.5 / server.T_COURSE
    jeu.pause(True)
    horloge[0] += 100
    jeu.pause(False)
    aller(jeu, lambda: jeu.course["compte"]["n"] == 2)
    assert abs(moi(jeu, jt[0])["p"] - p) < 0.01 and moi(jeu, jt[0])["pris"] == 0, moi(jeu, jt[0])
    print("5. pause : ok")

    # 6. L'état ne dit jamais la suite : ni l'heure du demi-tour, ni les mots à venir, ni le genre du compte ; un téléphone ne
    # reçoit que sa place, la télé toutes. Et il ne change pas à chaque tic (flux) quand personne ne touche à rien.
    jeu, jt = nouveau(banques, humains=6)
    jeu.repondre(jt[0], "appui")
    vues = set()
    for _ in range(600):
        horloge[0] += 0.05
        jeu.avancer()
        if jeu.phase != "question":
            break
        c, tele, tel = jeu.course["compte"], jeu.etat("", "x")["course"], jeu.etat(jt[1], "x")["course"]
        texte = json.dumps(tele) + json.dumps(tel)
        for k in ("t_tourne", "t_verdict", "t_fin"):
            assert str(c[k]) not in texte and k not in texte, k
        assert "genre" not in texte and all(h <= jeu.horloge() for h, _ in tele["mots"])
        assert "joueurs" not in tel and set(tele["joueurs"]) == set(jeu.joueurs) and "moi" not in tele
        vues.add(json.dumps(tele))
    assert len(vues) < 90, len(vues)                   # ~10 changements par compte, pas 20 par seconde
    print("6. l'état ne trahit rien (%d versions en 30 s) : ok" % len(vues))

    # 7. Chaque mot des comptes a sa réplique ; « paillettes » n'est dans aucun compte (il est ajouté à la fin, toujours).
    rep = (RACINE / "web" / "repliques.js").read_text(encoding="utf-8")
    mots = {x for l in server.COMPTES.values() for x, _ in l}
    assert "paillettes" not in mots
    for x in mots | {"paillettes"}:
        assert "'paillettes.mot.%s':" % x in rep, x
    for cle in ("paillettes.surprise", "intro.paillettes", "regle.paillettes", "paillettes.place", "paillettes.pris", "paillettes.personne", "paillettes.arrive",
                "reveal.paillettesPersonne", "reveal.paillettesTous", "reveal.paillettesCertains"):
        assert "'%s':" % cle in rep, cle
    jeu, jt = nouveau(banques)
    genres = []
    for _ in range(30):
        jeu._course_compter(horloge[0])
        c = jeu.course["compte"]
        genres.append(c["genre"])
        h = [x[0] for x in c["mots"]]
        assert h == sorted(h) and c["mots"][-1][1] == "paillettes" and h[-1] < c["t_tourne"] < c["t_verdict"] < c["t_fin"]
    assert len(set(genres[:len(server.COMPTES) - 1])) == len(server.COMPTES) - 1 and all(a != b for a, b in zip(genres, genres[1:]))
    print("7. %d comptes, %d mots, tous avec leur réplique : ok" % (len(server.COMPTES), len(mots) + 1))

    # 8. Les robots : ils avancent, se font prendre parfois, et le niveau se voit. Manche entière sans accroc à 2, 8 et 20 joueurs.
    bilan = {k: [] for k in server.ROBOTS}
    for n, robots in ((2, ("fort",)), (8, ("fort", "moyen", "nul", "moyen")), (20, ("fort", "moyen", "nul", "nul"))) * 6:
        jeu, jt = nouveau(banques, humains=n - len(robots), robots=robots)
        while jeu.phase not in ("vedette", "scores"):
            horloge[0] += 0.1
            jeu.avancer()
            if jeu.phase == "question" and random.random() < 0.3:
                jeu.repondre(random.choice(jt), random.choice(["appui", "lache"]))
        for j in jeu.joueurs.values():
            if j["robot"]:
                bilan[j["robot"]].append(j["points"])
    moy = {k: sum(v) / len(v) for k, v in bilan.items()}
    assert moy["fort"] > moy["moyen"] > moy["nul"] > 0, moy
    print("8. robots (points moyens par manche : %s) : ok" % ", ".join("%s %d" % x for x in moy.items()))
    # 9. La surprise : tirée au lancement, pas à toutes les parties, une fois au plus, entre deux manches, jamais avec le Hold-up.
    tires = []
    for _ in range(600):
        jeu = server.Jeu(banques, memoire=False)
        jeu.config = {"manches": 5, "questions": 2, "explications": True}
        for i in range(4):
            jeu.rejoindre("H%d" % i, "")
        jeu.lancer()
        assert jeu.surprise_apres is None or (0 <= jeu.surprise_apres < 4 and jeu.surprise_apres != jeu.holdup_apres)
        tires.append(jeu.surprise_apres)
    part = sum(x is not None for x in tires) / len(tires)
    assert abs(part - server.P_SURPRISE) < 0.1 and {0, 1, 2, 3} <= set(tires), part
    jeu.config["manches"] = 1
    jeu.retour_lobby()
    assert all(jeu._tirer_surprise() is None for _ in range(50))      # une seule manche : rien entre deux
    for type_ in ("qcm", "roi", "duo", "carte", "tiroir"):             # la manche d'avant est rendue telle quelle
        jeu = server.Jeu(banques, memoire=False)
        jeu.config = {"manches": 6, "questions": 1, "explications": True}
        jt = [jeu.rejoindre("H%d" % i, "")[0] for i in range(4)]
        jeu.lancer()
        jeu.i_manche, jeu.holdup_apres, jeu.surprise_apres, jeu.flou_apres = 3, None, 3, None
        jeu._intro(type_)
        aller(jeu, lambda: jeu.phase == "scores", maxi=900)
        jouees, avant, points = list(jeu.jouees), (jeu.type, jeu.i_q, jeu.rois, jeu.duos, jeu.theme), {i: j["points"] for i, j in jeu.joueurs.items()}
        aller(jeu, lambda: jeu.phase == "intro")
        e = jeu.etat(jt[0], "x")["manche"]
        assert e["type"] == "paillettes" and e["surprise"] and e["numero"] == 4 and e["n_q"] == 1 and not e["impose"]
        aller(jeu, lambda: jeu.phase == "question")
        for x in jeu.course["joueurs"].values():
            x.update(p=0.5)
        vues = []
        while jeu.phase != "pause":
            vues.append(jeu.phase)
            horloge[0] += 0.05
            jeu.avancer()
        assert set(vues) == {"question", "reveal"}, set(vues)         # ni meilleur score, ni classement : droit à la pause
        assert (jeu.type, jeu.i_q, jeu.rois, jeu.duos, jeu.theme) == avant and jeu.jouees == jouees and jeu.surprise is None
        assert all(j["points"] > points[i] for i, j in jeu.joueurs.items())
        assert not jeu.etat(jt[0], "x")["manche"]["surprise"] and jeu.surprise_apres is None
        for x in jt:
            jeu.repondre(x, "pret")
        aller(jeu, lambda: jeu.phase in ("vote", "intro"))
        assert jeu.i_manche == 4
    print("9. la surprise : dans %d %% des parties, une fois, puis la partie reprend : ok" % round(100 * part))
    print("Un, deux, trois… Paillettes ! : tout est bon.")


if __name__ == "__main__":
    random.seed(3)
    main()
