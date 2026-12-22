"""« Jean-Mi lit les règles » changé en pleine partie (menu ⚙ de la télé, POST /api/config {explications}), avec une fausse horloge.

Usage : python outils/test_regles.py
Cas : pendant la présentation d'une manche, décocher raccourcit la phase, recocher la rallonge ; ailleurs, seul le réglage change ;
les autres réglages restent refusés en cours de partie.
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
    print("Les règles : cochées ou décochées en pleine partie, la présentation suit.")


if __name__ == "__main__":
    main()
