"""Les farces faites à une première place trop en avance : quand, à qui, lesquelles ; et jamais rien d'autre qui change.

Usage : python3 outils/test_farces.py
"""
from test_depart import horloge, nouveau, server


def main():
    server.time.time = lambda: horloge[0]
    assert not {"duo", "roi", "pesee"} & set(server.FARCES)
    jeu, jt = nouveau(3)
    a, b, c = sorted(jt)
    jeu.plan = ["qcm"] * 6
    seconds = set()

    def manche(type_="qcm", i=3, pts=(1000, 500, 100)):
        jeu.i_manche = i
        for x, p in zip((a, b, c), pts):
            jeu.joueurs[x]["points"] = p
        jeu._intro(type_)
        e = jeu.etat(jt[b], "")
        prevenue, duree = e.get("averti"), e["fin"] - e["debut"]
        assert prevenue in (None, a) and prevenue == jeu.averti
        if prevenue:
            jeu.averti = None
            assert abs(duree * server._ACC - jeu._t_intro(type_, jeu.impose) - server.duree_voix("farce.prevenir", 8) - 0.6) < 1e-6, "le temps de le dire"
            jeu.averti = prevenue
        jeu.themes_vus = set()
        farces = []
        for jeu.i_q in range(jeu.n_questions()):
            jeu._question()
            horloge[0] = jeu.t_choix + 1
            e = jeu.etat(jt[a], "")
            f = e.get("farce")
            assert f == jeu.etat("", "").get("farce")
            if f:
                assert f["id"] == a and f["genre"] in server.FARCES[type_]
                ids = [o["id"] for o in e["saisie"]["options"]]
                if f["genre"] == "ordre":
                    assert sorted(f["ordre"]) == sorted(ids) and all(x != y for x, y in zip(f["ordre"], ids)), f
                if f["genre"] == "balade":
                    assert all(len(o["texte"]) <= server.FARCE_COURTE for o in e["saisie"]["options"])
                if f["genre"] == "chat":
                    assert 0 <= f["sur"] < len(ids)
                if f["genre"] == "certain":
                    seconds.add(f["deux"])
                farces.append(f["genre"])
        assert bool(farces) == bool(prevenue), "prévenue si, et seulement si, il y a des farces"
        return farces

    vues = []
    for _ in range(40):
        for t in server.FARCES:
            f = manche(t)
            assert 1 <= len(f) <= 2 and len(set(f)) == len(f), (t, f)
            vues += f
    assert set(vues) == {g for v in server.FARCES.values() for g in v}
    assert seconds == {True, False}, "le second « sûr ? » : parfois seulement"
    print("ok  une ou deux par manche, jamais deux fois la même dans une manche :", {g: vues.count(g) for g in sorted(set(vues))})
    assert not manche(i=0) and not manche(i=1) and manche(i=2) and not manche(i=5), "pas au début, pas en finale"
    assert not manche(pts=(620, 500, 100)) and manche(pts=(625, 500, 100)) and not manche(pts=(500, 0, 0))
    jeu.i_manche = 3
    for x, n in ((a, 1000), (b, 500), (c, 100)):
        jeu.joueurs[x]["points"] = n
    jeu._intro("qcm")
    jeu.joueurs[b]["points"] = 2000                  # rattrapée depuis : plus de farce, et pas à l'autre non plus
    jeu.farces_ou, jeu.i_q = {0}, 0
    jeu._question()
    assert jeu.averti == a and jeu.farce is None
    for t in ("menteur", "tiroir", "chrono", "plusmoins", "lettres"):
        assert not manche(t)
    jeu.config["farces"] = False
    assert not manche()
    assert jeu.regler({"farces": True}, sauver=False) is None and manche(), "la case se change en pleine partie"
    jeu.joueurs[a]["robot"] = "fort"
    assert not manche(), "jamais un robot"
    print("ok  prévenue avant la manche, et farces seulement si prévenue")
    print("ok  avance de 25 %, ni avant la 3e manche ni en finale, ni un robot, ni case décochée")


if __name__ == "__main__":
    main()
