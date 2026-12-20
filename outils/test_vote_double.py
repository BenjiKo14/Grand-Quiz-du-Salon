"""Vérifie que la voix de la dernière place ne compte double qu'à UN SEUL vote par partie (tiré au lancement),
et jamais à deux joueurs.

Usage : python3 outils/test_vote_double.py
"""
import io
import os
import random
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402


def votes_doubles(banques, n, manches=8):
    """Lance une partie et ouvre chaque case « vote » du plan : renvoie la liste des drapeaux double."""
    jeu = server.Jeu(banques, memoire=False)
    jeu.config = {"manches": manches, "questions": 2, "explications": False}
    for i in range(n):
        jeu.rejoindre("J%d" % i, "")
    assert jeu.lancer() is None
    jeu.plan = ["qcm"] + ["vote"] * (manches - 2) + ["pesee"]     # que des votes au milieu (pas de manche imposée)
    votes = [i for i, c in enumerate(jeu.plan) if c == "vote"]
    jeu.vote_double = random.choice(votes)
    drapeaux = []
    for i in votes:
        jeu.i_manche = i - 1
        jeu.vote = None
        jeu._manche_suivante()
        if jeu.vote:
            drapeaux.append(jeu.vote["double"])
    return drapeaux


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()
    for graine in range(30):
        random.seed(graine)
        d = votes_doubles(banques, 4)
        assert d.count(True) == 1, d
        random.seed(graine)
        assert not any(votes_doubles(banques, 2)), "à deux joueurs, jamais de voix double"
    # lancer() tire bien le vote double parmi les cases « vote » du plan
    jeu = server.Jeu(banques, memoire=False)
    jeu.config = {"manches": 6, "questions": 2, "explications": False}
    for i in range(4):
        jeu.rejoindre("J%d" % i, "")
    assert jeu.lancer() is None
    assert jeu.vote_double is None or jeu.plan[jeu.vote_double] == "vote", (jeu.plan, jeu.vote_double)
    print("Vote double : une seule fois par partie, jamais à deux. OK")


if __name__ == "__main__":
    main()
