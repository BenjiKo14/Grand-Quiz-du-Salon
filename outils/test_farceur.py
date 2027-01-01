"""Le pouvoir de farceur : à qui, sa victime en secret, des farces toute la manche suivante, une seule attaque à la fois, puis le nom.

Usage : python3 outils/test_farceur.py
"""
import json
import random

from test_depart import horloge, nouveau, server


def main():
    server.time.time = lambda: horloge[0]
    server.P_FARCEUR = 1
    server.P_INTERMEDE = 0

    def partie(n=4, plan=("qcm", "impose", "vote", "vf", "pesee"), pts=None, robots=0):
        jeu, jt = nouveau(n, robots)
        jeu.plan = list(plan)
        jeu.i_manche, jeu.type, jeu.jouees = 0, "qcm", ["qcm"]
        for x, p in zip(sorted(jeu.joueurs), pts or [2000, 900, 700, 100]):
            jeu.joueurs[x]["points"] = p
        jeu.phase = "scores"
        return jeu, jt, sorted(jt)

    # donné, choisi en secret, joué
    comptes, vus, qui = [], set(), []
    for tour in range(300):
        jeu, jt, (a, b, c, d) = partie(plan=("qcm", ("impose", "vote", "intrus", "autre", "vf")[tour % 5], "vote", "vf", "pesee"))
        jeu._apres_scores()
        assert jeu.phase == "intermede" and jeu.intermede["genre"] == "farceur" and jeu.pouvoir["id"] in (c, d)
        qui.append(jeu.pouvoir["id"] == d)
        jeu.pouvoir["id"] = d                          # la suite du test : toujours le dernier
        for x in (a, b, c, d):
            assert jeu.etat(jt[x], "")["moi"]["pouvoir"]["farceur"] == (x == d), "lui seul le sait"
        tele = jeu.etat("", "")
        assert "pouvoir" not in json.dumps(tele) and tele["intermede"]["id"] is None and "farceur" not in tele
        jeu._pause()
        assert jeu.etat("", "")["prepare"]
        assert "Pas vous-même" in jeu.repondre(jt[d], "choix:%d" % d)
        for faux in ("choix:%d" % d, "choix:99", "choix:x", "choix:-1"):
            assert jeu.repondre(jt[d], faux), faux
        assert not jeu.repondre(jt[d], "choix:%d" % a) and not jeu.repondre(jt[d], "choix:") and jeu.pouvoir["cible"] is None
        assert not jeu.repondre(jt[d], "choix:%d" % c) and d not in jeu.prets
        for x in (a, b, c):                            # les autres : un pronostic, sans toucher à la victime
            assert not jeu.repondre(jt[x], "choix:%d" % x) and jeu.pouvoir["pronos"][x] == x, "on peut parier sur soi-même"
            assert not jeu.repondre(jt[x], "choix:%d" % (b if x == a else a)) and jeu.pouvoir["cible"] == c
            m = [jeu.etat(jt[y], "")["moi"]["pouvoir"] for y in (x, d)]
            assert set(m[0]) == set(m[1]) and len(m[0]["choix"]) == len(m[1]["choix"]) == 4, "le même écran"
        if tour % 2:
            assert not jeu.repondre(jt[a], "choix:%d" % a)
        e = jeu.etat("", "")
        assert "farceur" not in e and "pouvoir" not in json.dumps(e)
        for x in (a, b, c, d):
            jeu.repondre(jt[x], "ok")
        jeu._manche_suivante()
        if jeu.phase == "vote":
            assert set(jeu.vote["candidats"]) <= set(server.FARCES) and len(jeu.vote["candidats"]) >= 2
            jeu._fin_vote()
            if jeu.phase == "vote":
                jeu._intro(jeu.vote["choisi"])
        assert jeu.type in server.FARCES, jeu.type
        genres = []
        n = jeu.n_questions()
        for jeu.i_q in range(n):
            jeu._question()
            f = jeu.farce
            if f:
                assert f["id"] == c and f["envoi"] and f["genre"] in server.FARCES[jeu.type], "la victime, et personne d'autre"
                assert "farceur" not in jeu.etat("", "")
                genres.append(f["genre"])
        assert genres and all(x != y for x, y in zip(genres, genres[1:]))
        dispo = len(server.FARCES[jeu.type]) - ("balade" in server.FARCES[jeu.type])
        assert len(set(genres)) >= min(len(genres), dispo), genres
        comptes.append(len(genres) / n)
        vus.add(jeu.type)
        gains = random.choice([{a: 500, b: 300}, {a: 300, b: 500}, {d: 500, a: 300}, {a: 400, b: 400}, {d: 400, a: 400, b: 100}, {}])
        for x in jeu.joueurs:
            jeu.joueurs[x]["points"] = jeu.points_debut_manche[x] + gains.get(x, 0)
        # a a parié sur b (ou sur lui-même une fois sur deux), b et c sur a, d (le farceur) sur lui-même
        paris = {a: jeu.pouvoir["pronos"][a], b: a, c: a, d: d}
        juste = {x for x, y in paris.items() if y in gains and gains[y] == max(gains.values())}
        jeu._apres_vedette()
        e = jeu.etat("", "")["farceur"]
        assert (e["id"], e["cible"], e["n"]) == (d, c, len(genres)) and set(e["pronos"]) == juste, (e, gains, juste)
        for x in jeu.joueurs:
            assert jeu.joueurs[x]["points"] == jeu.points_debut_manche[x] + gains.get(x, 0) + (server.BONUS_PRONO if x in juste else 0)
        jeu._manche_suivante()
        assert jeu.pouvoir is None and c not in jeu._cibles(d), "jamais deux fois la même victime"
    assert 0.38 < sum(qui) / len(qui) < 0.62, "la moitié du bas, à chances égales"
    moyenne = sum(comptes) / len(comptes)
    assert 0.55 < moyenne < 0.68, moyenne
    print("ok  %d manches (%s) : %d %% des questions, une farce au moins, jamais Jean-Mi en même temps" % (len(comptes), ", ".join(sorted(vus)), round(100 * moyenne)))

    # une chance sur vingt et quelques que rien ne sorte : il y en a quand même une
    server.FARCEUR_CHANCE = 0
    jeu, jt, (a, b, c, d) = partie()
    jeu._apres_scores()
    jeu._pause()
    jeu._manche_suivante()                             # « Continuer sans attendre » : rien n'a été choisi
    assert len(jeu.farces_ou) == 1 and jeu.pouvoir["cible"] in (a, b, c, d)
    server.FARCEUR_CHANCE = 0.6

    # des départs pendant la pause
    for part in ("victime", "farceur"):
        jeu, jt, (a, b, c, d) = partie()
        jeu._apres_scores()
        jeu._pause()
        jeu.pouvoir["id"] = d
        jeu.repondre(jt[d], "choix:%d" % c)
        jeu.repondre(jt[a], "choix:%d" % c)
        assert jeu.retirer(c if part == "victime" else d) is None
        jeu.etat(jt[d], "")
        jeu._manche_suivante()
        assert jeu.pouvoir["cible"] in (a, b) if part == "victime" else jeu.pouvoir is None

    # quand il n'est pas donné
    def donne(prep=None, **k):
        jeu, jt, ids = partie(**k)
        if prep:
            prep(jeu)
        jeu._apres_scores()
        return bool(jeu.pouvoir)

    assert donne()
    for n in range(2, 9):
        vus = set()
        for _ in range(120):
            jeu, jt, ids = partie(n=n, pts=[1000 - 100 * k for k in range(n)])
            vus.add(jeu.classement().index(jeu._farceur()) + 1)
        assert vus == set(range(n - n // 2 + 1, n + 1)), (n, vus)
    assert not donne(plan=("qcm", "pesee")) and not donne(plan=("qcm", "duo", "vote", "pesee")), "la manche d'après n'a pas de farces"
    assert not donne(lambda j: j.config.update(farces=False)) and not donne(lambda j: setattr(j, "pouvoirs", server.FARCEUR_MAX))
    assert not donne(lambda j: j.jouees.extend(["vf", "intrus", "carte", "autre"]))
    assert not donne(lambda j: setattr(j, "victimes", set(j.joueurs)))
    assert not donne(n=2, robots=2), "que des robots en bas"
    server.P_INTERMEDE = 1
    n = [0, 0]
    for _ in range(200):
        jeu, jt, ids = partie()
        jeu._apres_scores()
        n[bool(jeu.cadeau)] += 1
        assert bool(jeu.cadeau) != bool(jeu.pouvoir), "l'image ou le pouvoir"
    assert min(n) > 20
    server.P_FARCEUR = 0
    assert not donne()
    print("ok  jamais avec l'image, à la moitié du haut, à un robot, avant la finale, case décochée ; départs pendant la pause")


if __name__ == "__main__":
    random.seed()
    main()
