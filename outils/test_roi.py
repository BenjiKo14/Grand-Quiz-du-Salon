"""Vérifie les règles de « Tous contre le roi » directement sur la classe Jeu (sans navigateur, fausse horloge).

Usage : python outils/test_roi.py
Cas : roi juste en premier ; équipe juste en premier (chaque membre reçoit tout) ; premier camp faux puis l'autre juste ;
les deux faux ; personne ne répond ; un coéquipier qui veut répondre après un autre est refusé. Plus : jamais avant
la manche 4, jamais à deux joueurs, jamais en finale.
"""
import io
import os
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402

horloge = [1000.0]
server.time.time = lambda: horloge[0]


def avancer_jusqua(jeu, phase, maxi=600):
    for _ in range(int(maxi / 0.2)):
        if jeu.phase == phase:
            return
        horloge[0] += 0.2
        jeu.avancer()
    raise AssertionError("jamais arrivé en %s (bloqué en %s)" % (phase, jeu.phase))


def preparer(banques, n=4, points=(500, 300, 200, 100)):
    """Une partie lancée, arrêtée juste avant une manche « roi » forcée en manche 4."""
    jeu = server.Jeu(banques, memoire=False)
    jeu.config = {"manches": 6, "questions": 5, "explications": True}
    jetons = [jeu.rejoindre("J%d" % i, "")[0] for i in range(n)]
    assert jeu.lancer() is None
    ids = [jeu.jetons[t] for t in jetons]
    for jid, p in zip(ids, points):
        jeu.joueurs[jid]["points"] = p
    jeu.i_manche = 3                          # la manche 4
    jeu._intro("roi")
    return jeu, jetons, ids


def question(jeu, jetons, ids):
    """Choix du thème par le roi, puis la première question."""
    avancer_jusqua(jeu, "theme")
    assert jeu.decideur == jeu.roi == ids[0], "c'est le roi (la première place) qui choisit le thème"
    assert jeu.repondre(jetons[1], 0) == "Ce n'est pas à vous de choisir."
    assert jeu.repondre(jetons[0], 0) is None
    avancer_jusqua(jeu, "question")
    return jeu.q["bonne"], [o["id"] for o in jeu.saisie["options"] if o["id"] != jeu.q["bonne"]][0]


def gains(jeu, ids):
    avancer_jusqua(jeu, "reveal")
    return [jeu.joueurs[i]["gain"] for i in ids], jeu.resultat


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()
    roi, eq1, eq2, eq3 = 0, 1, 2, 3
    G = lambda jeu: int(round(server.GAIN_ROI * jeu.mult() / 10.0)) * 10

    # 1. Le roi répond juste en premier : lui seul marque, l'équipe ne peut plus répondre.
    jeu, jt, ids = preparer(banques)
    bonne, fausse = question(jeu, jt, ids)
    assert jeu.etat(jt[eq1], "x")["moi"]["camp"] == "equipe" and jeu.etat(jt[roi], "x")["moi"]["camp"] == "roi"
    assert jeu.repondre(jt[roi], bonne) is None
    e = jeu.etat(jt[eq1], "x")
    assert e["moi"]["peut"] is False and "roi" in e["moi"]["pourquoi"], e["moi"]
    assert jeu.repondre(jt[eq1], bonne) == "Trop tard : le roi a été plus rapide !"
    g, res = gains(jeu, ids)
    assert g == [G(jeu), 0, 0, 0] and res["gagnant"] == "roi", (g, res)
    print("1. roi juste en premier : ok", g)

    # 2. L'équipe répond juste en premier : chaque membre reçoit les points entiers, même sans avoir touché son téléphone.
    jeu, jt, ids = preparer(banques)
    bonne, fausse = question(jeu, jt, ids)
    assert jeu.repondre(jt[eq2], bonne) is None
    assert jeu.repondre(jt[roi], bonne) == "Trop tard : l'équipe a été plus rapide !"
    g, res = gains(jeu, ids)
    assert g == [0, G(jeu), G(jeu), G(jeu)] and res["gagnant"] == "equipe", (g, res)
    assert jeu.joueurs[ids[eq1]]["stats"]["muet"] == 0       # pas « distrait » : un coéquipier a répondu
    print("2. équipe juste en premier : ok", g)

    # 3a. Le roi se trompe en premier, l'équipe répond juste ensuite (tranquillement, avant la fin du chrono).
    jeu, jt, ids = preparer(banques)
    bonne, fausse = question(jeu, jt, ids)
    assert jeu.repondre(jt[roi], fausse) is None
    e_roi, e_eq = jeu.etat(jt[roi], "x"), jeu.etat(jt[eq3], "x")
    assert e_roi["duel"]["camps"]["roi"]["hors_jeu"] and e_roi["moi"]["peut"] is False and "hors jeu" in e_roi["moi"]["pourquoi"]
    assert e_eq["moi"]["peut"] is True and e_eq["moi"]["info"]
    assert jeu.phase == "question" and jeu.fin - horloge[0] > 5   # le chrono continue
    horloge[0] += 8
    jeu.avancer()
    assert jeu.repondre(jt[eq3], bonne) is None
    g, res = gains(jeu, ids)
    assert g == [0, G(jeu), G(jeu), G(jeu)] and res["gagnant"] == "equipe", (g, res)
    print("3a. roi faux puis équipe juste : ok", g)

    # 3b. L'équipe se trompe en premier, le roi répond juste ensuite.
    jeu, jt, ids = preparer(banques)
    bonne, fausse = question(jeu, jt, ids)
    assert jeu.repondre(jt[eq1], fausse) is None
    e = jeu.etat(jt[eq2], "x")
    assert e["moi"]["peut"] is False and "raté" in e["moi"]["pourquoi"], e["moi"]
    assert jeu.repondre(jt[roi], bonne) is None
    g, res = gains(jeu, ids)
    assert g == [G(jeu), 0, 0, 0] and res["gagnant"] == "roi", (g, res)
    print("3b. équipe fausse puis roi juste : ok", g)

    # 4. Les deux camps se trompent : personne ne marque, et la question s'arrête tout de suite.
    jeu, jt, ids = preparer(banques)
    bonne, fausse = question(jeu, jt, ids)
    assert jeu.repondre(jt[roi], fausse) is None and jeu.repondre(jt[eq1], fausse) is None
    assert jeu.fin - horloge[0] <= server.T_COMPLET + 0.01
    g, res = gains(jeu, ids)
    assert g == [0, 0, 0, 0] and res["gagnant"] is None
    print("4. les deux faux : ok", g)

    # 5. Personne ne répond : personne ne marque, le chrono va au bout.
    jeu, jt, ids = preparer(banques)
    question(jeu, jt, ids)
    g, res = gains(jeu, ids)
    assert g == [0, 0, 0, 0] and res["gagnant"] is None
    assert all(jeu.joueurs[i]["stats"]["muet"] == 1 for i in ids)
    print("5. personne ne répond : ok", g)

    # 6. Un deuxième membre de l'équipe qui veut répondre après son coéquipier est refusé (même avec la bonne réponse).
    jeu, jt, ids = preparer(banques)
    bonne, fausse = question(jeu, jt, ids)
    assert jeu.repondre(jt[eq1], fausse) is None
    assert jeu.repondre(jt[eq2], bonne) == "Un coéquipier a déjà répondu pour l'équipe."
    assert jeu.repondre(jt[eq1], bonne) == "Réponse déjà validée."
    assert jeu.duel["camps"]["equipe"]["choix"] == fausse
    print("6. coéquipier refusé : ok")

    # 7. Jamais avant la manche 4, jamais à 2 joueurs, jamais en finale (la finale reste La Pesée).
    jeu = server.Jeu(banques, memoire=False)
    for i in range(3):
        jeu.rejoindre("J%d" % i, "")
    assert not jeu._jouable("roi", 3) and jeu._jouable("roi", 4)
    jeu2 = server.Jeu(banques, memoire=False)
    for i in range(2):
        jeu2.rejoindre("J%d" % i, "")
    assert not jeu2._jouable("roi", 6)
    assert jeu._plan()[-1] == "pesee" and "roi" not in jeu._plan()
    print("7. manche 4 au plus tôt, 3 joueurs au moins : ok")
    print("Tous contre le roi : toutes les règles sont respectées.")


if __name__ == "__main__":
    main()
