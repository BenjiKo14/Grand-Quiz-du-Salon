"""Vérifie la manche « Chacun son thème » directement sur la classe Jeu (sans navigateur, fausse horloge).

Usage : python3 outils/test_solo.py
Cas : au vote et imposée jusqu'à 8 joueurs, jamais à 9 ; le QCM à la carte n'est plus jamais au vote mais peut être imposé ; choix des
thèmes de la dernière place à la première, un thème pris ne l'est qu'une fois, temps écoulé = au hasard ; chacun reçoit SA question, dans
son thème, et rien ne fuit avant la révélation ; barème du QCM ; robots ; arrivée en cours de manche ; thèmes décochés ; statistiques.
"""
import io
import json
import os
import sqlite3
import sys
import tempfile
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402

horloge = [1000.0]
server.time.time = lambda: horloge[0]


def avancer_jusqua(jeu, phase, maxi=600):
    for _ in range(int(maxi / 0.1)):
        if jeu.phase == phase:
            return
        horloge[0] += 0.1
        jeu.avancer()
    raise AssertionError("jamais arrivé en %s (bloqué en %s)" % (phase, jeu.phase))


def preparer(banques, n=4, robots=(), questions=3, lancer=True):
    jeu = server.Jeu(banques, memoire=False)
    jeu.config = dict(jeu.config, manches=6, questions=questions, explications=True)
    jetons = [jeu.rejoindre("J%d" % i, "")[0] for i in range(n)]
    for niveau in robots:
        assert jeu.api_robot({"action": "ajouter", "niveau": niveau})[0] is None
    if lancer:
        assert jeu.lancer() is None
        for k, j in enumerate(jeu.joueurs.values()):
            j["points"] = 1000 - 100 * k               # le premier arrivé est premier
        jeu.i_manche = 1
        jeu._intro("solo")
    return jeu, jetons, [jeu.jetons[t] for t in jetons]


def choisir_tous(jeu, jetons, ids):
    avancer_jusqua(jeu, "theme")
    while jeu.phase == "theme":
        if jeu.decideur in ids and jeu.decideur not in jeu.solo["choix"]:
            assert jeu.repondre(jetons[ids.index(jeu.decideur)], jeu.saisie["options"][0]["id"]) is None
        horloge[0] += 0.1
        jeu.avancer()


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()

    # 1. Qui peut y jouer, au vote et imposée ; le QCM à la carte n'est plus proposé au vote.
    assert "solo" in server.VOTABLES and "carte" not in server.VOTABLES and "carte" in server.IMPOSABLES
    for n in range(2, 11):
        jeu = preparer(banques, n, lancer=False)[0]
        assert ("solo" in jeu._dispo(1)) is ("solo" in jeu._dispo(1, True)) is (n <= 8), n
        assert "carte" not in jeu._dispo(1) and "carte" in jeu._dispo(1, True), n
    vus = {"vote": set(), "impose": set()}
    for case in vus:
        for _ in range(250):
            jeu = preparer(banques, 4)[0]
            jeu.jouees, jeu.i_manche, jeu.plan = [], 0, ["qcm", case, "vote", "pesee"]
            jeu._manche_suivante()
            vus[case].update(jeu.vote["candidats"] if case == "vote" else [jeu.type])
    assert "solo" in vus["vote"] and "carte" not in vus["vote"] and {"solo", "carte"} <= vus["impose"], vus
    print("1. au vote et imposée jusqu'à 8 joueurs ; le QCM à la carte seulement imposé : ok")

    # 2. Le choix des thèmes.
    for n in (2, 4, 8):
        jeu, jt, ids = preparer(banques, n)
        avancer_jusqua(jeu, "theme")
        assert jeu.solo["ordre"] == ids[::-1] and len(jeu.themes) == max(6, n + 2) == len(set(jeu.themes))
        for k in range(n):
            jid = ids[n - 1 - k]
            e = jeu.etat(jt[0], "x")
            assert e["theme"]["decideur"] == jid and e["theme"]["choisi"] is None and len(e["saisie"]["options"]) == len(jeu.themes) - k
            assert abs(jeu.fin - jeu.debut - (10 if k else 15)) < 1e-6
            autre = jt[(ids.index(jid) + 1) % n]
            assert jeu.repondre(autre, 0) == "Ce n'est pas à vous de choisir."
            pris = [i for i, t in enumerate(jeu.themes) if t in jeu.solo["choix"].values()]
            for mauvais in pris[:1] + [99, "x", None]:
                assert jeu.repondre(jt[ids.index(jid)], mauvais), mauvais
            if k == 1:                                 # trop tard : au hasard parmi les libres
                horloge[0] = jeu.fin + 0.01
                jeu.avancer()
                assert jeu.solo["choix"][jid] not in [t for i, t in jeu.solo["choix"].items() if i != jid]
            else:
                assert jeu.repondre(jt[ids.index(jid)], e["saisie"]["options"][-1]["id"]) is None
                assert jeu.repondre(jt[ids.index(jid)], e["saisie"]["options"][0]["id"]) == "Thème déjà choisi."
            assert jeu.etat("", "x")["theme"]["choisi"] == jeu.solo["choix"][jid]
            horloge[0] = jeu.fin + 0.01
            jeu.avancer()
        assert jeu.phase == "annonce" and len(set(jeu.solo["choix"].values())) == n
    print("2. de la dernière place à la première, un thème une seule fois, au hasard si trop tard : ok")

    # 3. À chacun sa question, dans son thème, sans fuite, et le barème du QCM.
    jeu, jt, ids = preparer(banques, 4, questions=12)
    choisir_tous(jeu, jt, ids)
    posees = []
    for tour in range(12):
        avancer_jusqua(jeu, "question")
        q = jeu.q["solo"]
        assert set(q) == set(ids) and len({x["texte"] for x in q.values()}) == 4
        posees += [x["empreinte"] for x in q.values()]
        for t, i in zip(jt, ids):
            theme = " ".join(q[i]["brut"]["theme"].split())
            assert theme.lower() == jeu.solo["choix"][i].lower()
            e = jeu.etat(t, "x")
            assert e["question"]["texte"] == q[i]["texte"] and e["saisie"]["options"] == q[i]["options"] and e["resultat"] is None
            brut = json.dumps(e, ensure_ascii=False)
            assert '"bonne"' not in brut and all(q[x]["texte"] not in brut for x in ids if x != i)
        tele = json.dumps(jeu.etat("", "x"), ensure_ascii=False)
        assert '"bonne"' not in tele and all(x["texte"] not in tele for x in q.values())
        assert abs(jeu.t_choix - jeu.debut - max(server.t_lecture(x["texte"]) for x in q.values())) < 1e-6
        assert jeu.repondre(jt[0], 0) == server.MSG_LECTURE
        horloge[0] = jeu.t_choix + 5
        bonne = [q[i]["bonne"] for i in ids]
        faux = next(o["id"] for o in q[ids[1]]["options"] if o["id"] != bonne[1])
        assert jeu.repondre(jt[0], 77) == "Choix inconnu."
        assert jeu.repondre(jt[0], bonne[0]) is None and jeu.repondre(jt[0], faux) == "Réponse déjà validée."
        assert jeu.repondre(jt[1], faux) is None
        horloge[0] += 5
        assert jeu.repondre(jt[2], bonne[2]) is None
        avancer_jusqua(jeu, "reveal")
        g = jeu.resultat["gains"]
        for i, s in ((ids[0], 5), (ids[2], 10)):
            base = int(round((20 + 230 * (1 - s / 20) ** 2) / 10.0)) * 10
            assert g[i] == int(round(base * jeu.mult() / 10.0)) * 10, (g, s)
        assert g[ids[1]] == g[ids[3]] == 0 and jeu.resultat["justes"] == [ids[0], ids[2]] and jeu.resultat["muets"] == [ids[3]]
        assert [jeu.etat(t, "x")["resultat"]["bonne"] for t in jt] == bonne and "bonne" not in jeu.etat("", "x")["resultat"]
    assert len(set(posees)) == 48                      # jamais deux fois la même question
    avancer_jusqua(jeu, "pause")
    print("3. à chacun sa question, rien ne fuit, barème du QCM, 48 questions différentes : ok")

    # 4. Tout le monde a répondu : on abrège. Un joueur arrivé entre deux attend la question suivante sans bloquer les autres.
    jeu, jt, ids = preparer(banques, 2, robots=("fort",))
    choisir_tous(jeu, jt, ids)
    avancer_jusqua(jeu, "question")
    nouveau = jeu.rejoindre("Tard", "")[0]
    assert jeu.etat(nouveau, "x")["saisie"]["options"] == []
    horloge[0] = jeu.t_choix + 0.5
    assert jeu.repondre(nouveau, 0) == "Vous jouerez à la prochaine question !"
    for t in jt:
        assert jeu.repondre(t, 0) is None
    jeu.actions_robots = []
    jeu.avancer()
    assert jeu.fin <= horloge[0] + server.T_COMPLET + 1e-6
    avancer_jusqua(jeu, "reveal")
    jeu.etat(nouveau, "x")
    avancer_jusqua(jeu, "question")
    assert jeu.jetons[nouveau] in jeu.q["solo"] and len(set(jeu.solo["choix"].values())) == 4
    print("4. on abrège, et on peut arriver en cours de manche : ok")

    # 5. Des robots seuls avec un humain distrait ; les robots forts trouvent souvent.
    jeu, jt, ids = preparer(banques, 1, robots=("fort", "fort", "fort"), questions=12)
    avancer_jusqua(jeu, "pause", 1200)
    assert sum(j["stats"]["bonnes"] for j in jeu.joueurs.values() if j["robot"]) >= 15
    print("5. robots : ok")

    # 6. Thèmes décochés : plus assez de thèmes, plus de manche.
    jeu = preparer(banques, 8, lancer=False)[0]
    jeu.config = dict(jeu.config, themes_off=[f for f in server.NOMS_FAMILLES if f not in ("Sport", "Musique")])
    assert not jeu._jouable("solo", 2) or jeu._n_themes() > 8
    jeu.config = dict(jeu.config, themes_off=[])
    assert jeu._jouable("solo", 2) and jeu._secondes_manche("solo") > 0
    print("6. thèmes décochés, durée estimée (%d s à 8) : ok" % jeu._secondes_manche("solo"))

    # 7. Statistiques : une question par joueur.
    with tempfile.TemporaryDirectory() as d:
        ops = []
        server.stats._envoyer, avant = ops.extend, server.stats._envoyer
        server.stats.actif, actif = lambda: True, server.stats.actif
        erreurs = []
        server.stats.journaliser = erreurs.append
        try:
            jeu, jt, ids = preparer(banques, 3)
            choisir_tous(jeu, jt, ids)
            avancer_jusqua(jeu, "question")
            horloge[0] = jeu.t_choix + 2
            jeu.repondre(jt[0], jeu.q["solo"][ids[0]]["bonne"])
            q = jeu.q["solo"]
            avancer_jusqua(jeu, "reveal")
        finally:
            server.stats._envoyer, server.stats.actif = avant, actif
        assert not erreurs, erreurs
        b = sqlite3.connect(os.path.join(d, "x.sqlite"))
        for m in server.stats.MIGRATIONS:
            b.executescript(m)
        for o in ops:
            b.execute(o[0], o[1])
        assert {x[0] for x in b.execute("SELECT question FROM questions WHERE type='solo' AND n_humains=1")} == {x["empreinte"] for x in q.values()}
        assert sorted(x[0] for x in b.execute("SELECT resultat FROM reponses WHERE type='solo'")) == ["juste", "muet", "muet"]
        b.close()
    print("7. statistiques : ok")


if __name__ == "__main__":
    main()
