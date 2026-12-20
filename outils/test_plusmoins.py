"""Vérifie les règles de « Plus ou moins » directement sur la classe Jeu (sans navigateur, fausse horloge).

Usage : python outils/test_plusmoins.py
Cas : validation du format de la banque ; deux propositions affichées, l'ordre échangé au hasard mais la bonne réponse
suit ; points de 20 à 180 selon la rapidité (au carré) (× mult), 0 si faux ou sans réponse ; une seule réponse par joueur ; chrono
de 8 s et révélation pas plus longue que celle du Vrai ou Faux ; manche votable dès 2 joueurs, jamais en finale.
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


def preparer(banques, n=3, numero=2):
    """Une partie lancée, arrêtée juste avant une manche « plusmoins » forcée."""
    jeu = server.Jeu(banques, memoire=False)
    jeu.config = {"manches": 6, "questions": 5, "explications": True}
    jetons = [jeu.rejoindre("J%d" % i, "")[0] for i in range(n)]
    assert jeu.lancer() is None
    jeu.i_manche = numero - 1
    jeu._intro("plusmoins")
    avancer_jusqua(jeu, "question")
    return jeu, jetons, [jeu.jetons[t] for t in jetons]


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()
    assert "plusmoins" in banques, "banque questions/plusmoins.json absente ou trop petite"
    m = server.MANCHES["plusmoins"]

    # 1. Validation du format.
    ok = {"q": "Lequel est le plus haut ?", "a": "Le mont Blanc", "b": "Le Kilimandjaro", "bonne": "b", "info": "A : 4 806 m ; B : 5 895 m.", "theme": "géographie"}
    assert server._valide("plusmoins", ok)
    assert server._valide("plusmoins", dict(ok, info=None)) and server._valide("plusmoins", {k: v for k, v in ok.items() if k != "info"})
    for faux in (dict(ok, bonne="c"), dict(ok, bonne=1), dict(ok, a=""), {k: v for k, v in ok.items() if k != "b"},
                 dict(ok, b="le Mont-Blanc", a="Le mont blanc"), dict(ok, q=""), dict(ok, a=3), dict(ok, info=12), "texte seul"):
        assert not server._valide("plusmoins", faux), faux
    # le même énoncé revient souvent : deux duels différents sont deux questions différentes
    assert server.identite(ok) != server.identite(dict(ok, a="L'Everest"))
    assert server.identite(ok) == server.identite(dict(ok, a=ok["b"], b=ok["a"], bonne="a"))
    assert len(banques["plusmoins"]) > 54, "les questions de même énoncé ne doivent pas être fusionnées"
    print("1. format : ok,", len(banques["plusmoins"]), "questions")

    # 2. Réglages : chrono 8 s, révélation pas plus longue que le Vrai ou Faux, votable, manche courte.
    assert m["t"] == 8 and m["t_reveal"] <= server.MANCHES["vf"]["t_reveal"] and "banque" not in m
    assert "plusmoins" in server.VOTABLES
    jeu = server.Jeu(banques, memoire=False)
    for i in range(2):
        jeu.rejoindre("J%d" % i, "")
    assert jeu._jouable("plusmoins", 2), "jouable dès 2 joueurs, dès la manche 2"
    assert jeu._plan()[-1] == "pesee"
    secs = {t: jeu._secondes_manche(t) for t in server.VOTABLES if jeu._jouable(t)}
    assert secs["plusmoins"] <= secs["vf"] and secs["plusmoins"] == min(secs.values()), secs
    print("2. réglages : ok, manche de %.0f s chronos complets (Vrai ou Faux : %.0f s)" % (secs["plusmoins"], secs["vf"]))

    # 3. L'ordre d'affichage est échangé au hasard, la bonne réponse suit ; le même pour tous les téléphones.
    vus = set()
    for _ in range(40):
        jeu, jt, ids = preparer(banques)
        brut, opts = jeu.q["brut"], jeu.saisie["options"]
        assert [o["id"] for o in opts] == [0, 1] and jeu.phase == "question"
        assert opts[jeu.q["bonne"]]["texte"] == brut[brut["bonne"]] and {o["texte"] for o in opts} == {brut["a"], brut["b"]}
        assert jeu.etat(jt[0], "x")["saisie"] == jeu.etat(jt[1], "x")["saisie"]
        assert abs(jeu.fin - jeu.debut - 8) < 1e-6
        vus.add(opts[0]["texte"] == brut["a"])
    assert vus == {True, False}, "l'ordre doit parfois être échangé"
    print("3. ordre tiré au sort, bonne réponse suivie : ok")

    # 4. Points : immédiat = 180, dernière seconde = 20, faux = 0, sans réponse = 0 ; × mult ; une seule réponse.
    jeu, jt, ids = preparer(banques, n=4, numero=2)
    bonne = jeu.q["bonne"]
    assert jeu.repondre(jt[0], bonne) is None                     # tout de suite
    assert jeu.repondre(jt[0], 1 - bonne) == "Réponse déjà validée."
    assert jeu.repondre(jt[1], 1 - bonne) is None                 # faux
    assert jeu.repondre(jt[2], 7) == "Choix inconnu."
    horloge[0] += 8 - 0.001
    assert jeu.repondre(jt[2], bonne) is None                     # à la dernière seconde
    avancer_jusqua(jeu, "reveal")                                 # jt[3] ne répond pas
    g = [jeu.joueurs[i]["gain"] for i in ids]
    hausse = lambda x: int(round(x * jeu.mult() / 10.0)) * 10
    mini, maxi = server.POINTS_RAPIDE["plusmoins"]
    assert jeu.mult() > 1 and g == [hausse(maxi), 0, hausse(mini), 0], (g, jeu.mult())
    r = jeu.etat(jt[0], "x")["resultat"]
    assert r["bonne"] == bonne and r["info"] == jeu.q["brut"]["info"] and r["choix"][ids[1]] == 1 - bonne and r["gains"][ids[0]] == g[0]
    st = [jeu.joueurs[i]["stats"] for i in ids]
    assert (st[0]["bonnes"], st[1]["fausses"], st[2]["bonnes"], st[3]["muet"]) == (1, 1, 1, 1)
    assert abs(jeu.fin - jeu.debut - m["t_reveal"]) < 1e-6
    print("4. points de %d à %d × %s, 0 si faux ou muet : ok" % (mini, maxi, jeu.mult()), g)

    # 5. Tout le monde a répondu : on n'attend pas la fin du chrono ; la manche va au bout et s'enchaîne.
    jeu, jt, ids = preparer(banques, n=2, numero=1)
    for t in jt:
        assert jeu.repondre(t, 0) is None
    jeu.avancer()
    assert jeu.fin - horloge[0] <= server.T_COMPLET + 0.01
    for _ in range(jeu.n_questions() - 1):
        avancer_jusqua(jeu, "reveal")
        avancer_jusqua(jeu, "question")
    avancer_jusqua(jeu, "reveal")
    horloge[0] += m["t_reveal"] + 0.1
    jeu.avancer()
    assert jeu.phase in ("vedette", "scores"), jeu.phase
    print("5. réponses complètes et fin de manche : ok")
    print("Plus ou moins : toutes les règles sont respectées.")


if __name__ == "__main__":
    main()
