"""Vérifie les règles de « Chronologie express » directement sur la classe Jeu (sans navigateur, fausse horloge).

Usage : python outils/test_chrono.py
Cas : validation des entrées de la banque ; mélange jamais déjà dans le bon ordre, le même pour tous ; ordre juste tout de
suite (200) et à la dernière seconde (100) ; 2 ou 0 éléments bien placés (50, 0, sans prime de rapidité) ; réponse figée ;
réponses mal formées refusées ; pas de réponse = 0 ; fin anticipée quand tout le monde a validé ; multiplicateur ;
proposée au vote dès 2 joueurs, jamais en finale.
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
    for _ in range(int(maxi / 0.1)):
        if jeu.phase == phase:
            if phase in ("question", "holdup_duel"):   # la question est d'abord seule (T_LECTURE) : on saute la lecture
                horloge[0] = max(horloge[0], jeu.t_choix)
            return
        horloge[0] += 0.1
        jeu.avancer()
    raise AssertionError("jamais arrivé en %s (bloqué en %s)" % (phase, jeu.phase))


def preparer(banques, n=3, numero=2):
    """Une partie lancée, arrêtée juste avant une manche « chrono » forcée (manche 2 par défaut : ×mult de la manche 2)."""
    jeu = server.Jeu(banques, memoire=False)
    jeu.config = {"manches": 6, "questions": 3, "explications": True}
    jetons = [jeu.rejoindre("J%d" % i, "")[0] for i in range(n)]
    assert jeu.lancer() is None
    ids = [jeu.jetons[t] for t in jetons]
    jeu.i_manche = numero - 1
    jeu._intro("chrono")
    avancer_jusqua(jeu, "question")
    return jeu, jetons, ids


def faux2(bonne):
    """Un ordre avec exactement 2 éléments à leur place (les deux derniers échangés)."""
    return bonne[:2] + [bonne[3], bonne[2]]


def faux0(bonne):
    """Un ordre sans aucun élément à sa place (décalage circulaire)."""
    return bonne[1:] + bonne[:1]


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()
    G = lambda jeu, base: int(round(base * jeu.mult() / 5.0)) * 5

    # 0. Validation des entrées.
    bon = {"q": "Du plus ancien au plus récent", "ordre": ["A", "B", "C", "D"], "detail": ["1", "2", "3", "4"], "theme": "histoire"}
    assert server._valide("chrono", bon)
    assert not server._valide("chrono", dict(bon, ordre=["A", "B", "C"]))
    assert not server._valide("chrono", dict(bon, detail=["1", "2", "3"]))
    assert not server._valide("chrono", dict(bon, ordre=["A", "B", "C", "a"]))       # deux fois le même élément
    assert not server._valide("chrono", dict(bon, detail=["1", "2", "3", 4]))
    assert not server._valide("chrono", dict(bon, q=""))
    assert len(banques["chrono"]) >= 100, "les entrées de même énoncé doivent rester distinctes (identite)"
    print("0. validation de la banque : ok (%d entrées)" % len(banques["chrono"]))

    # 1. Le mélange : jamais déjà dans le bon ordre, le même pour tout le monde (une seule saisie partagée).
    for _ in range(40):
        jeu, jt, ids = preparer(banques)
        assert jeu.q["bonne"] != [0, 1, 2, 3] and sorted(jeu.q["bonne"]) == [0, 1, 2, 3]
        e1, e2 = jeu.etat(jt[0], "x"), jeu.etat(jt[1], "x")
        assert e1["saisie"] == e2["saisie"] and e1["saisie"]["type"] == "ordre" and len(e1["saisie"]["options"]) == 4
        brut = jeu.q["brut"]
        assert [jeu.saisie["options"][i]["texte"] for i in jeu.q["bonne"]] == brut["ordre"]
        assert "resultat" not in e1 or e1["resultat"] is None      # rien de la solution avant la révélation
    print("1. mélange jamais juste, identique pour tous : ok")

    # 2. Tout juste immédiatement = 200 ; tout juste à la dernière seconde = 100 ; 2 bien placés = 50 ; 0 = 0.
    jeu, jt, ids = preparer(banques, n=4)
    b = list(jeu.q["bonne"])
    assert jeu.repondre(jt[0], b) is None                                # tout de suite
    assert jeu.repondre(jt[2], faux2(b)) is None
    assert jeu.repondre(jt[3], faux0(b)) is None
    horloge[0] += server.MANCHES["chrono"]["t"] / server._ACC - 0.01     # le dernier valide à la dernière seconde
    assert jeu.repondre(jt[1], b) is None
    avancer_jusqua(jeu, "reveal")
    g = [jeu.joueurs[i]["gain"] for i in ids]
    assert g == [G(jeu, server.CHRONO_MAX), G(jeu, server.CHRONO_MIN), G(jeu, 50), 0], g
    r = jeu.resultat
    assert [r["bien"][i] for i in ids] == [4, 4, 2, 0] and r["detail"] == jeu.q["brut"]["detail"] and r["bonne"] == b
    assert jeu.joueurs[ids[0]]["stats"]["bonnes"] == 1 and jeu.joueurs[ids[2]]["stats"]["fausses"] == 1
    print("2. barème %d / %d / 50 / 0 (×%s) : ok" % (server.CHRONO_MAX, server.CHRONO_MIN, jeu.mult()), g)

    # 3. À ×1 (manche 1), un élément bien placé vaut bien 25 points ; 2 bien placés, rapides ou non, 50 sans prime.
    jeu, jt, ids = preparer(banques, n=2, numero=1)
    assert jeu.mult() == 1
    b = list(jeu.q["bonne"])
    un = [b[0], b[2], b[3], b[1]]                                         # seul le premier à sa place
    assert sum(x == y for x, y in zip(un, b)) == 1
    assert jeu.repondre(jt[0], un) is None and jeu.repondre(jt[1], faux2(b)) is None
    avancer_jusqua(jeu, "reveal")
    assert [jeu.joueurs[i]["gain"] for i in ids] == [25, 50]
    print("3. 25 points par élément à ×1, sans prime de rapidité : ok")

    # 4. Réponse figée et réponses mal formées refusées ; tout le monde a validé = fin anticipée.
    jeu, jt, ids = preparer(banques, n=2)
    b = list(jeu.q["bonne"])
    assert jeu.repondre(jt[0], [0, 1, 2]) == "Placez les quatre éléments, chacun une fois."
    assert jeu.repondre(jt[0], [0, 0, 1, 2]) == "Placez les quatre éléments, chacun une fois."
    assert jeu.repondre(jt[0], [0, 1, 2, 7]) == "Placez les quatre éléments, chacun une fois."
    assert jeu.repondre(jt[0], "abc") == "Ordre illisible."
    assert jeu.repondre(jt[0], 3) == "Ordre illisible."
    assert jeu.repondre(jt[0], faux0(b)) is None
    assert jeu.repondre(jt[0], b) == "Réponse déjà validée."
    assert jeu.joueurs[ids[0]]["reponse"] == faux0(b)
    e = jeu.etat(jt[1], "x")
    assert [j["a_repondu"] for j in e["joueurs"]] == [True, False]      # la télé sait qui a validé…
    assert e["moi"]["reponse"] is None                                  # …mais personne ne voit l'ordre des autres
    fin = jeu.fin
    assert jeu.repondre(jt[1], b) is None
    jeu.avancer()
    assert jeu.fin < fin and jeu.fin - horloge[0] <= server.T_COMPLET / server._ACC + 0.01
    avancer_jusqua(jeu, "reveal")
    assert jeu.repondre(jt[1], b) == "Trop tard !"
    print("4. réponse figée, refus, fin anticipée : ok")

    # 5. Personne ne valide : le chrono va au bout, 0 point, « sans réponse » dans les statistiques.
    jeu, jt, ids = preparer(banques, n=3)
    debut = horloge[0]
    avancer_jusqua(jeu, "reveal")
    assert horloge[0] - debut >= server.MANCHES["chrono"]["t"] / server._ACC - 0.2
    assert all(jeu.joueurs[i]["gain"] == 0 and jeu.joueurs[i]["stats"]["muet"] == 1 for i in ids)
    assert all(jeu.resultat["choix"][i] is None and jeu.resultat["bien"][i] == 0 for i in ids)
    print("5. pas de réponse = 0 : ok")

    # 6. Manche ordinaire : votable dès 2 joueurs, dès la manche 2, jamais en finale.
    jeu = server.Jeu(banques, memoire=False)
    for i in range(2):
        jeu.rejoindre("J%d" % i, "")
    assert "chrono" in server.VOTABLES and jeu._jouable("chrono", 2)
    assert jeu._plan()[-1] == "pesee" and "chrono" not in jeu._plan()
    assert jeu._secondes_manche("chrono") > 0
    print("6. votable à 2 joueurs, jamais en finale : ok")
    print("Chronologie express : toutes les règles sont respectées.")


if __name__ == "__main__":
    main()
