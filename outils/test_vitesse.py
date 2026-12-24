"""« Lecture des résultats » (réglage « vitesse » : rapide, normale, lente), avec une fausse horloge.

Usage : python outils/test_vitesse.py
Cas : chaque manche garde ses chronos et sa révélation dure 0, 3 ou 6 s de plus, avec ou sans la fin de voix de Jean-Mi ;
changement en pleine partie (la révélation à l'écran suit) ; autres réglages refusés en partie ; valeur illisible refusée ;
durée estimée ; choix retenu par la télé pour la salle suivante (jeu en ligne).
"""
import io
import os
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402

horloge = [5000.0]
server.time.time = lambda: horloge[0]
ACC = server._ACC
server.ANECDOTES = {}    # une anecdote allonge la révélation : voir test_anecdotes.py


def reveler(banques, type_, vitesse):
    """Une partie à 4, la manche type_ forcée, avancée jusqu'à sa première révélation."""
    jeu = server.Jeu(banques, memoire=False)
    for i in range(4):
        jeu.rejoindre("H%d" % i, "")
    assert jeu.regler({"manches": 6, "questions": 2, "vitesse": vitesse}) is None and jeu.lancer() is None
    jeu.i_manche = 1
    jeu._intro(type_)
    durees = {}
    for _ in range(6000):
        if jeu.phase == "reveal":
            return jeu, durees
        durees[jeu.phase] = round((jeu.fin - jeu.t_choix) * ACC, 3) if jeu.phase in ("question", "ecrire") else 0
        horloge[0] += 0.1
        jeu.avancer()
    raise AssertionError("pas de révélation pour " + type_)


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()
    assert server.VITESSES == {"rapide": 0, "normale": 3, "lente": 6} and server.CONFIG_DEFAUT["vitesse"] == "normale"

    for type_, m in server.MANCHES.items():
        for vitesse, plus in server.VITESSES.items():
            jeu, durees = reveler(banques, type_, vitesse)
            assert durees["question"] == m["t"], (type_, durees)                              # le chrono ne change pas
            assert abs((jeu.fin - jeu.debut) * ACC - m["t_reveal"] - plus) < 1e-6, type_      # sans son
            horloge[0] = max(jeu.debut, (jeu.resultat or {}).get("t_verdict") or 0) + 0.2     # la voix finit tôt : le minimum
            jeu.voix_finie("reveal", jeu.debut)
            mini = server.T_VERDICT + 1.5 if type_ == "pesee" else server.T_AUTRE_VERDICT + 3 if type_ == "autre" else server.T_REVEAL_MIN_LIRE.get(type_, server.T_REVEAL_MIN)
            if type_ == "menteur":
                mini += server.T_LIRE_MENSONGE * len(jeu.resultat["options"])
            assert abs((jeu.fin - jeu.debut) * ACC - mini - plus) < 1e-6, (type_, vitesse, (jeu.fin - jeu.debut) * ACC)
    print("1. %d manches : 0, 3 ou 6 s de plus aux résultats, chronos inchangés : ok" % len(server.MANCHES))

    jeu, _ = reveler(banques, "qcm", "rapide")
    fin = jeu.fin
    assert jeu.regler({"vitesse": "lente"}) is None and abs(jeu.fin - fin - 6 / ACC) < 1e-6
    assert jeu.regler({"vitesse": "normale"}) is None and abs(jeu.fin - fin - 3 / ACC) < 1e-6
    assert jeu.regler({"vitesse": "normale", "manches": 3}) and jeu.config["manches"] == 6      # le reste est refusé en partie
    for faux in ("turbo", 3, None, ["normale"], {}):
        assert jeu.regler({"vitesse": faux}) == "Réglage illisible.", faux
    assert jeu.config["vitesse"] == "normale"
    print("2. changée en pleine partie : la révélation à l'écran suit : ok")

    jeu = server.Jeu(banques, memoire=False)
    assert jeu.config["vitesse"] == "normale"
    court = jeu.minutes_estimees()
    assert jeu.regler({"vitesse": "lente"}) is None and jeu.minutes_estimees()[1] > court[1]
    assert jeu.regler({"manches": 4}) is None and jeu.config["vitesse"] == "lente"       # gardée avec les autres réglages
    server.BANQUES = banques
    salles = server.Salles()
    for k, (envoye, attendu) in enumerate((("normale", "normale"), (None, "normale"), ("turbo", "normale"), ({"a": 1}, "normale"), ("rapide", "rapide"), ("tres_lente", "lente"))):
        code = salles.creer("9.9.9.%d" % k, "", None, ["Sport"], envoye)[0]
        assert salles.trouver(code).jeu.config["vitesse"] == attendu and salles.trouver(code).jeu.config["themes_off"] == ["Sport"]
    print("3. durée estimée, réglage gardé, choix retenu d'une salle à l'autre : ok")
    print("La vitesse : seuls les résultats s'allongent.")


if __name__ == "__main__":
    main()
