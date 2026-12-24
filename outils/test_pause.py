"""Vérifie la pause du jeu (menu ⚙ de la télé, POST /api/pause) sur la classe Jeu, avec une fausse horloge.

Usage : python outils/test_pause.py
Cas : refusée à l'accueil ; en pause, rien n'avance (ni la phase, ni les robots) et les réponses sont refusées ; l'heure
envoyée aux écrans s'arrête ; à la reprise, le chrono repart exactement où il en était ; retour à l'accueil = plus de pause.
"""
import io
import os
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402

server.ANECDOTES = {}    # une anecdote allonge la révélation : voir test_anecdotes.py

horloge = [5000.0]
server.time.time = lambda: horloge[0]


def avancer_jusqua(jeu, phase, maxi=900):
    for _ in range(int(maxi / 0.2)):
        if jeu.phase == phase:
            return
        horloge[0] += 0.2
        jeu.avancer()
    raise AssertionError("jamais arrivé en %s (bloqué en %s)" % (phase, jeu.phase))


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()
    jeu = server.Jeu(banques, memoire=False)
    jt = [jeu.rejoindre("H%d" % i, "")[0] for i in range(2)]
    robot = jeu.api_robot({"action": "ajouter", "niveau": "nul"})[1]["id"]
    assert jeu.pause(True) == "La partie n'a pas commencé."
    assert jeu.lancer() is None
    jeu.i_manche = 1
    jeu._intro("qcm")
    avancer_jusqua(jeu, "question")
    horloge[0] = jeu.t_choix + 1.0

    # 1. En pause : rien ne bouge, même longtemps après la fin prévue ; les réponses sont refusées.
    reste = jeu.fin - jeu.horloge()
    actions = [a[0] for a in jeu.actions_robots]
    assert jeu.pause(True) is None
    e = jeu.etat(jt[0], "x")
    assert e["en_pause"] and e["maintenant"] == jeu.horloge()
    horloge[0] += 600
    jeu.avancer()
    assert jeu.phase == "question" and jeu.etat(jt[0], "x")["maintenant"] == e["maintenant"]
    assert jeu.repondre(jt[0], jeu.saisie["options"][0]["id"]) == "Le jeu est en pause."
    assert jeu.joueurs[robot]["reponse"] is None
    print("1. en pause, rien n'avance et les réponses sont refusées : ok")

    # 2. Reprise : le chrono repart où il en était, les robots aussi, et la réponse est acceptée.
    assert jeu.pause(False) is None
    assert abs((jeu.fin - jeu.horloge()) - reste) < 1e-6
    assert [a[0] for a in jeu.actions_robots] == actions
    assert not jeu.etat(jt[0], "x")["en_pause"]
    assert jeu.repondre(jt[0], jeu.saisie["options"][0]["id"]) is None
    assert jeu.joueurs[jeu.jetons[jt[0]]]["t_reponse"] - jeu.t_choix < 2.0   # le temps de pause ne compte pas
    avancer_jusqua(jeu, "reveal")
    print("2. reprise au même endroit : ok")

    # 2 bis. Révélation : la télé signale la fin de la réaction de Jean-Mi -> on enchaîne, mais jamais avant le minimum.
    fin_prevue, debut = jeu.fin, jeu.debut
    jeu.voix_finie("reveal", debut + 1)                        # une autre révélation : ignoré
    assert jeu.fin == fin_prevue
    horloge[0] = debut + jeu.decale + 1.0             # (horloge du jeu = heure - temps passé en pause)
    jeu.voix_finie("reveal", debut)
    assert abs(jeu.fin - (debut + server.T_REVEAL_MIN + jeu._t_lire())) < 1e-6 and jeu.fin < fin_prevue
    horloge[0] = debut + jeu.decale + server.T_REVEAL_MIN + 2
    jeu.fin = fin_prevue
    jeu.voix_finie("reveal", debut)
    assert abs(jeu.fin - (jeu.horloge() + server.T_REVEAL_APRES + jeu._t_lire())) < 1e-6
    jeu.voix_finie("vedette", debut)                  # pas l'écran en cours : ignoré
    assert abs(jeu.fin - (jeu.horloge() + server.T_REVEAL_APRES + jeu._t_lire())) < 1e-6
    print("2 bis. fin de la réaction de Jean-Mi : on enchaîne (minimum respecté) : ok")

    # 3. Retour à l'accueil pendant une pause : la pause s'arrête.
    assert jeu.pause(True) is None
    jeu.retour_lobby()
    assert jeu.t_pause is None and not jeu.etat(jt[0], "x")["en_pause"]
    print("3. retour à l'accueil : plus de pause : ok")
    print("La pause : tout est figé puis repart au bon endroit.")


if __name__ == "__main__":
    main()
