"""Vérifie les points de La Pesée (22 décembre 2026).

Usage : python3 outils/test_pesee.py
Règles (doublées en finale) : le plus proche gagne 150 (225 pile dessus) ; un tiers des joueurs, les plus loin, perd un tarif
de 25 à 75 selon sa place, multiplié par la part manquée (1 - précision), le dernier toujours plus que l'avant-dernier ; les
autres gagnent leur précision × 100 ; sans réponse = le plus loin, tarif entier.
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
    seine = {"q": "Quelle est la longueur de la Seine ?", "answer": 777, "unit": "km"}
    neuf = [760, 800, 700, 900, 600, 500, 1100, 1200, 1500]
    assert gains(seine, neuf, 2) == [300, 190, 180, 170, 150, 130, -20, -50, -140], "à 9, trois perdent"
    assert gains(tour, [330, 329, 900, 5000], 2) == [450, 200, 0, -150], "pile = 450, plus du double = 0 %"
    assert gains(tour, [320, 300, 200, 90], 2) == [300, 180, 120, -110], "à 4, un seul perd"
    assert gains(tour, [300, 100], 2) == [300, -100], "à deux : un premier, un dernier"
    assert gains(tour, [329, 328, 327, 326, 325, 324, 323, 322, 321], 2)[6:] == [-10, -20, -30], "tous très proches : presque rien"
    assert gains(tour, [900, 5000, 6000, 7000, 8000, 9000, 10000, 11000, 12000], 2)[6:] == [-50, -100, -150], "tous très loin"
    assert gains(tour, [320, 340, 200], 2)[:2] == [300, 300], "premiers ex æquo"
    assert gains(seine, neuf[:8] + [None], 2)[5:] == [130, -20, -50, -150], "un muet prend la dernière place"
    assert gains(seine, neuf[:5] + [None] * 4, 2)[4:] == [150] + [-150] * 4, "tous les muets perdent, personne d'autre"
    assert gains(seine, neuf[:7] + [1500, 1500], 2)[6:] == [-20, -120, -120], "derniers ex æquo : la moyenne de leurs tarifs"
    assert gains(tour, [320] + [300] * 4 + [200] * 3 + [100], 2)[4:] == [180, 120, 120, 120, -100], "ex æquo de trop : épargnés"
    assert len(set(gains(tour, [320] + [100] * 3)[1:])) == 1 and gains(tour, [320] + [100] * 3)[1] < 0, "derniers ex æquo : tous"
    assert gains(tour, [None, None], 2) == [-150, -150] and gains(tour, [300, 300], 2) == [300, 300]
    print("1. barème : ok")

    recente = {"q": "En quelle année la France a-t-elle gagné sa première Coupe du monde ?", "answer": 1998, "unit": ""}
    ancienne = {"q": "En quelle année la tour de Pise a-t-elle commencé à être construite ?", "answer": 1173, "unit": ""}
    r, a = (server.precision_pesee(20, q) for q in (recente, ancienne))
    assert 0.5 < r < 0.7 and a > 0.9, "20 ans d'écart : %s et %s" % (r, a)
    print("2. dates jugées à leur ancienneté : ok (20 ans d'écart : 1998 -> %d %%, 1173 -> %d %%)" % (100 * r, 100 * a))

    h = random.Random(4)
    for _ in range(600):
        q, n = h.choice(BANQUES["pesee"]), h.randint(2, 20)
        reps = [None if h.random() < 0.04 else round(q["answer"] * h.uniform(0, 2.5), 1) for _ in range(n)]
        g = gains(q, reps, 2)
        rang = sorted((abs(x - q["answer"]), y) for x, y in zip(reps, g) if x is not None)
        assert all(a[1] >= b[1] and (a[1] > b[1] or a[0] == b[0] or a[1] >= 0) for a, b in zip(rang, rang[1:])), (q, reps, g)
        assert not rang or rang[0][1] >= 300, (q, reps, g)
        assert all(x == -150 for x, r in zip(g, reps) if r is None) and all(-150 <= x <= 200 or x in (300, 450) for x in g)
        if len(set(reps)) == n and None not in reps and len({a for a, _ in rang}) == n:
            assert sum(x < 0 for x in g) == server.n_defis(n), (q, reps, g)
    print("3. 600 questions tirées de la banque : plus près = jamais moins de points, un tiers perd, le dernier toujours le plus : ok")


if __name__ == "__main__":
    main()
    print("La Pesée : tout est bon.")
