"""« Jean-Mi lit les règles » changé en pleine partie (menu ⚙ de la télé, POST /api/config {explications}), avec une fausse horloge.

Usage : python outils/test_regles.py
Cas : pendant la présentation d'une manche, décocher raccourcit la phase, recocher la rallonge ; ailleurs, seul le réglage change ;
les autres réglages restent refusés en cours de partie. Et « pas de vote cette fois » n'est jamais dit avant un premier vote.
"""
import io
import os
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402

horloge = [5000.0]
server.time.time = lambda: horloge[0]


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()
    jeu = server.Jeu(banques, memoire=False)
    for i in range(3):
        jeu.rejoindre("H%d" % i, "")
    assert jeu.regler({"explications": True, "manches": 4, "questions": 2}) is None
    assert jeu.lancer() is None
    assert jeu.regler({"manches": 3}) and jeu.regler({"explications": False, "manches": 3})
    assert jeu.config["explications"] and jeu.config["manches"] == 4
    jeu._intro("qcm")
    longue = jeu.fin
    horloge[0] = jeu.debut + 1
    assert jeu.regler({"explications": False}) is None
    assert jeu.phase == "intro" and jeu.fin < longue - 3 and not jeu.etat(None, "x")["manche"]["explications"]
    assert jeu.regler({"explications": True}) is None and abs(jeu.fin - longue) < 1e-6
    horloge[0] = jeu.debut + 14                                  # en pleine règle : la phase se termine tout de suite
    assert horloge[0] < longue
    jeu.regler({"explications": False})
    assert jeu.fin <= horloge[0] + server.APRES_VOIX + 1e-6
    jeu.avancer(); horloge[0] += 0.3; jeu.avancer()
    assert jeu.phase == "annonce"
    fin = jeu.fin
    jeu.regler({"explications": True})
    assert jeu.fin == fin and jeu.config["explications"] and jeu.config["manches"] == 4

    # « Pas de vote, c'est moi qui choisis » : seulement si les joueurs ont déjà voté dans la partie.
    jeu = server.Jeu(banques, memoire=False)
    for i in range(3):
        jeu.rejoindre("H%d" % i, "")
    assert jeu.regler({"manches": 6, "questions": 1}) is None and jeu.lancer() is None
    jeu.plan = ["qcm", "impose", "vote", "impose", "vote", "pesee"]
    vus = {}
    for _ in range(40000):
        if jeu.phase == "intro" and jeu.i_manche not in vus:
            vus[jeu.i_manche] = jeu.etat(None, "x")["manche"]["impose"]
        if len(vus) == 6:
            break
        horloge[0] += 0.5
        if jeu.phase == "pause":                                 # tout le monde touche « Continuer »
            for jeton in list(jeu.jetons):
                jeu.repondre(jeton, "ok")
        jeu.avancer()
    assert vus == {0: False, 1: False, 2: False, 3: True, 4: False, 5: False}, vus
    jeu.retour_lobby()
    assert jeu.lancer() is None and not jeu.deja_vote            # une nouvelle partie repart de zéro
    print("Manche choisie par Jean-Mi : « pas de vote » n'est dit qu'après un premier vote.")
    print("Les règles : cochées ou décochées en pleine partie, la présentation suit.")


if __name__ == "__main__":
    main()
