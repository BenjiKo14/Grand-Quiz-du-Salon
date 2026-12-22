"""Vérifie les points de La Pesée (22 décembre 2026).

Usage : python3 outils/test_pesee.py
Règles : le plus proche gagne 150 (300 pile dessus), un quart des joueurs (les plus loin) perd 50, tous les autres gagnent
leur précision × 100 ; un meilleur écart ne rapporte jamais moins ; sans réponse = le plus loin ; le tout doublé en finale.
"""
import io
import os
import random
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402

with redirect_stdout(io.StringIO()):
    BANQUES = server.charger_banques()


def gains(brut, reponses, mult=1):
    jeu = server.Jeu(BANQUES, memoire=False)
    ids = []
    for k in range(len(reponses)):
        jeton, err = jeu.rejoindre("Joueur%d" % k, "")
        assert not err, err
        ids.append(jeu.jetons[jeton])
    jeu.type, jeu.i_manche, jeu.themes_vus = "pesee", 0, set()
    jeu.mult = lambda: mult
    jeu._tirer = lambda type_: brut
    jeu._question()
    for i, r in zip(ids, reponses):
        jeu.joueurs[i].update(points=1000, reponse=r, t_reponse=None if r is None else jeu.horloge())
    jeu._reveler()
    return [jeu.joueurs[i]["gain"] for i in ids]


def main():
    tour = {"q": "Quelle est la hauteur de la tour Eiffel ?", "answer": 330, "unit": "m"}
    assert gains(tour, [320, 300, 200, 90]) == [150, 90, 60, -50]
    assert gains(tour, [330, 329, 900, 5000]) == [300, 100, 0, -50], "pile = 300, plus du double = 0"
    assert gains(tour, [320, 300, 200, 90], 2) == [300, 180, 120, -100], "doublés en finale"
    assert gains(tour, [300, 100]) == [150, -50], "à deux : un premier, un dernier"
    assert gains(tour, [320, 340, 200]) == [150, 150, -50], "ex æquo"
    assert gains(tour, [320, 100, None]) == [150, 30, -50], "sans réponse = le plus loin"
    huit = [330 - 10 * k for k in range(1, 9)]
    assert gains(tour, huit) == [150, 90, 90, 90, 80, 80, -50, -50], "à 8 joueurs, deux perdent"
    assert gains(tour, huit[:7] + [None]) == [150, 90, 90, 90, 80, 80, -50, -50], "un muet prend une des deux places"
    assert gains(tour, huit[:5] + [None] * 3)[4:] == [80, -50, -50, -50], "tous les muets perdent, personne d'autre"
    assert gains(tour, [320] + [300] * 3 + [200] * 3 + [100]) == [150, 90, 90, 90, 60, 60, 60, -50], "ex æquo de trop : épargnés"
    assert gains(tour, [320] + [100] * 3) == [150, -50, -50, -50], "derniers ex æquo : tous"
    assert [server.n_perdants(n) for n in (2, 4, 7, 8, 10, 12, 20)] == [1, 1, 1, 2, 2, 3, 5]
    assert gains(tour, [None, None]) == [-50, -50] and gains(tour, [300, 300]) == [150, 150]
    print("1. barème : ok")

    recente = {"q": "En quelle année la France a-t-elle gagné sa première Coupe du monde ?", "answer": 1998, "unit": ""}
    ancienne = {"q": "En quelle année la tour de Pise a-t-elle commencé à être construite ?", "answer": 1173, "unit": ""}
    r, a = (server.precision_pesee(20, q) for q in (recente, ancienne))
    assert 0.5 < r < 0.7 and a > 0.9, "20 ans d'écart : %s et %s" % (r, a)
    print("2. dates jugées à leur ancienneté : ok (20 ans d'écart : 1998 -> %d %%, 1173 -> %d %%)" % (100 * r, 100 * a))

    h = random.Random(4)
    for _ in range(400):
        q = h.choice(BANQUES["pesee"])
        reps = [round(q["answer"] * h.uniform(0, 2.5), 1) for _ in range(h.randint(2, 8))]
        g = gains(q, reps)
        rang = sorted(zip([abs(x - q["answer"]) for x in reps], g))
        assert all(x[1] >= y[1] for x, y in zip(rang, rang[1:])), (q, reps, g)
        mieux = [x for x in g if x not in (150, 300, -50)]
        assert rang[0][1] >= 150 and all(0 <= x <= 100 for x in mieux), (q, reps, g)
    print("3. 400 questions tirées de la banque : plus près = jamais moins de points, le premier loin devant : ok")


if __name__ == "__main__":
    main()
    print("La Pesée : tout est bon.")
