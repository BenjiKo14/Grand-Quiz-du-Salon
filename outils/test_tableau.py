"""Le tableau (chaton ou licorne) regardé sur le téléphone pendant la pause : qui peut, ce que la télé en sait, et rien d'autre ne bouge.

Usage : python3 outils/test_tableau.py
"""
from test_depart import horloge, nouveau, server


def main():
    server.time.time = lambda: horloge[0]
    jeu, jt = nouveau(3)
    a, b, c = sorted(jt)
    tele = lambda: jeu.etat("", "").get("regarde")
    jeu.plan = ["qcm"] * 4
    jeu.phase = "scores"
    jeu._pause()
    jeu.repondre(jt[a], "regarde")
    assert tele() is None and not jeu.prets, "sans tableau, rien"
    jeu.cadeau = {"id": a, "image": "chaton.svg"}
    jeu.repondre(jt[b], "regarde")
    assert tele() is None and not jeu.prets, "le tableau d'un autre, rien"
    jeu.repondre(jt[a], "regarde")
    jeu.repondre(jt[a], "regarde")
    assert tele() == 1 and jeu.joueurs[a]["reponse"] is None, "deux fois de suite : une seule"
    jeu.repondre(jt[a], "repose")
    assert tele() is None
    jeu.repondre(jt[a], "regarde")
    assert tele() == 2
    for x in (b, c):
        jeu.repondre(jt[x], "ok")
    horloge[0] += 60
    jeu.avancer()
    assert jeu.phase == "pause", "tout le salon attend"
    avant = jeu.i_manche
    jeu.repondre(jt[a], "ok")
    assert tele() is None
    jeu.repondre(jt[a], "regarde")
    assert tele() is None and a in jeu.prets, "déjà prêt : la télé n'en dit rien"
    jeu.avancer()
    assert jeu.phase != "pause" and jeu.i_manche == avant + 1
    jeu._pause()
    jeu.repondre(jt[a], "regarde")
    assert tele() == 3
    assert jeu.retirer(a) is None and tele() is None, "parti avec son tableau"
    print("ok  le tableau regardé pendant la pause")


if __name__ == "__main__":
    main()
