"""Vérifie les règles du « Tiroir à indices » directement sur la classe Jeu (sans navigateur, fausse horloge).

Usage : python outils/test_tiroir.py
Cas : comparaison tolérante des réponses tapées ; format de la banque ; indices qui sortent toutes les T_INDICE s ;
points 250/200/150/100 × mult selon l'indice affiché à la validation ; une seule tentative ; réponse vide ou trop
longue refusée ; faux = 0 (jamais négatif) ; personne ne répond ; tout le monde a répondu = on abrège ; rien n'est
révélé avant la fin ; votable dès 2 joueurs, jamais en finale ; durée estimée plus longue par question.
"""
import io
import os
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402

horloge = [1000.0]
server.time.time = lambda: horloge[0]
ACC = server._ACC
ENTREE = {"categorie": "un personnage de la Bible", "reponse": "Jean-Baptiste", "accepte": ["Jean le Baptiste", "Baptiste"],
          "indices": ["Il mangeait des sauterelles.", "Il vivait au désert.", "Il baptisait dans le Jourdain.", "Il baptisa Jésus."],
          "theme": "bible", "info": "Une info pour la révélation."}


def avancer_jusqua(jeu, phase, maxi=600):
    for _ in range(int(maxi / 0.2)):
        if jeu.phase == phase:
            return
        horloge[0] += 0.2
        jeu.avancer()
    raise AssertionError("jamais arrivé en %s (bloqué en %s)" % (phase, jeu.phase))


def preparer(banques, n=4, i_manche=2):
    """Une partie lancée, arrêtée juste avant une manche « tiroir » forcée, dont la première question est ENTREE."""
    jeu = server.Jeu(dict(banques, tiroir=[ENTREE] * 8), memoire=False)
    jeu.config = {"manches": 6, "questions": 3, "explications": True}
    jetons = [jeu.rejoindre("J%d" % i, "")[0] for i in range(n)]
    assert jeu.lancer() is None
    jeu.i_manche = i_manche
    jeu._intro("tiroir")
    avancer_jusqua(jeu, "question")
    assert jeu.q["brut"] is ENTREE
    return jeu, jetons, [jeu.jetons[t] for t in jetons]


def attendre(jeu, secondes):
    horloge[0] += secondes / ACC
    jeu.avancer()


def main():
    # 1. Comparaison tolérante.
    j = server.tiroir_juste
    for tape in ["jean-baptiste", "JEAN BAPTISTE", "Jéan Baptiste !", "le Jean-Baptiste", "jean baptist", "jan baptise",
                 "jean le baptiste", "Baptiste", "baptise", "  jean   baptiste  ", "Jeanbaptiste"]:
        assert j(tape, ENTREE), tape
    for tape in ["", "   ", "Jean", "jn bptst", "Jésus", "le", "Paul"]:
        assert not j(tape, ENTREE), tape
    court = {"reponse": "Mars", "accepte": []}             # moins de 5 lettres : aucune faute tolérée
    assert j("mars", court) and j("la Mars", court) and not j("mar", court) and not j("mard", court)
    cinq = {"reponse": "Samson", "accepte": []}            # 5 à 8 lettres : une faute
    assert j("samsom", cinq) and j("sampson", cinq) and not j("sanpsom", cinq)
    neuf = {"reponse": "Michel-Ange", "accepte": []}       # 9 lettres et plus : deux fautes
    assert j("mikel ange", neuf) and j("michelanje", neuf) and not j("mikelanje", neuf)
    assert j("l'Everest", {"reponse": "Everest", "accepte": []}) and j("L’everest", {"reponse": "l'Everest", "accepte": []})
    assert j("saint pierre", {"reponse": "Saint Pierre", "accepte": []}) and not j("pierre", {"reponse": "Saint-Pierre-et-Miquelon", "accepte": []})
    assert j("oedipe", {"reponse": "Œdipe", "accepte": []}) and j("des Misérables", {"reponse": "Les Misérables", "accepte": []})
    assert server.forme_tiroir("Le Seigneur des Anneaux") == "seigneur des anneaux" and server.forme_tiroir("d'Artagnan") == "artagnan"
    print("1. comparaison tolérante : ok")

    # 2. Format de la banque.
    v = server._valide_tiroir
    assert v(ENTREE) and v(dict(ENTREE, accepte=[])) and v({k: x for k, x in ENTREE.items() if k not in ("accepte", "theme", "info")})
    for mauvais in [dict(ENTREE, indices=ENTREE["indices"][:3]), dict(ENTREE, indices=ENTREE["indices"] + ["x"]),
                    dict(ENTREE, reponse=""), dict(ENTREE, reponse="!!"), dict(ENTREE, categorie=None), dict(ENTREE, accepte="jean"),
                    dict(ENTREE, accepte=[""]), dict(ENTREE, indices=["a", "b", "", "d"]), dict(ENTREE, info=3), "texte", None]:
        assert not v(mauvais), mauvais
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()
    if "tiroir" in banques:
        assert all(v(q) for q in banques["tiroir"])
        assert len({server.identite(q) for q in banques["tiroir"]}) == len(banques["tiroir"])   # pas de doublon par catégorie
        print("2. format de la banque : ok (%d entrées dans questions/tiroir.json)" % len(banques["tiroir"]))
    else:
        print("2. format de la banque : ok (questions/tiroir.json absent : manche désactivée)")

    # 3. Les indices sortent un par un, le barème baisse, rien n'est révélé pendant la question.
    jeu, jt, ids = preparer(banques)
    e = jeu.etat(jt[0], "x")
    assert e["tiroir"]["n"] == 1 and e["tiroir"]["indices"] == ENTREE["indices"][:1] and e["tiroir"]["categorie"] == ENTREE["categorie"]
    assert "Jean" not in str(e["tiroir"]) and "Jean" not in str(e["question"]) and e["resultat"] is None
    pts = []
    for k in range(1, 5):
        assert jeu.n_indices() == k, (k, jeu.n_indices())
        pts.append(jeu.etat(jt[0], "x")["tiroir"]["points"])
        attendre(jeu, server.T_INDICE)
    assert pts == [jeu.points_tiroir(k) for k in (1, 2, 3, 4)] and pts == sorted(pts, reverse=True)
    assert jeu.phase == "question" and jeu.n_indices() == 4 and jeu.etat(jt[0], "x")["tiroir"]["t_suivant"] is None
    attendre(jeu, 10.5)                                    # environ 10 s après le dernier indice : fin du chrono
    assert jeu.phase == "reveal"
    print("3. un indice toutes les %d s, barème %s : ok" % (server.T_INDICE, pts))

    # 4. Points selon l'indice affiché à la validation (manche 3 : multiplicateur > 1), faux = 0, une seule tentative.
    jeu, jt, ids = preparer(banques)
    m = jeu.mult()
    assert m > 1
    assert jeu.repondre(jt[0], "jean baptiste") is None                 # indice 1, juste
    assert jeu.repondre(jt[0], "autre chose") == "Réponse déjà validée."  # figé
    e = jeu.etat(jt[0], "x")
    assert e["moi"]["reponse"] == "jean baptiste" and e["moi"]["indice"] == 1 and "juste" not in str(e["moi"])
    assert [x["a_repondu"] for x in e["joueurs"]] == [True, False, False, False]
    assert "jean baptiste" not in str(jeu.etat(jt[1], "x"))             # les autres ne voient pas ce qui a été tapé
    attendre(jeu, server.T_INDICE)
    assert jeu.repondre(jt[1], "Jésus") is None                         # indice 2, faux
    attendre(jeu, server.T_INDICE)
    assert jeu.repondre(jt[2], "") == "Écrivez quelque chose !" and jeu.repondre(jt[2], "x" * 41).startswith("Trop long")
    attendre(jeu, server.T_INDICE)
    assert jeu.repondre(jt[2], "Le Baptiste") is None                   # indice 4, juste
    avant = {i: jeu.joueurs[i]["points"] for i in ids}
    avancer_jusqua(jeu, "reveal")
    g = [jeu.joueurs[i]["gain"] for i in ids]
    assert g == [int(round(250 * m / 10.0)) * 10, 0, int(round(100 * m / 10.0)) * 10, 0], g
    assert all(jeu.joueurs[i]["points"] >= avant[i] for i in ids)       # jamais de points négatifs
    res = jeu.resultat
    assert res["reponse"] == "Jean-Baptiste" and res["info"] == ENTREE["info"]
    assert [(l["texte"], l["indice"], l["juste"]) for l in res["lignes"]] == [("jean baptiste", 1, True), ("Jésus", 2, False), ("Le Baptiste", 4, True), (None, None, False)]
    st = [jeu.joueurs[i]["stats"] for i in ids]
    assert (st[0]["bonnes"], st[1]["fausses"], st[3]["muet"]) == (1, 1, 1)
    assert jeu.repondre(jt[3], "jean baptiste") == "Trop tard !"
    print("4. points %s (×%s), une seule tentative, rien de négatif : ok" % (g, m))

    # 5. Tout le monde a répondu : on abrège (petit délai habituel). Personne : tout le chrono, 0 partout.
    jeu, jt, ids = preparer(banques, n=2, i_manche=1)
    assert jeu.repondre(jt[0], "baptiste") is None and jeu.repondre(jt[1], "Moïse") is None
    jeu.avancer()
    assert jeu.fin - horloge[0] <= server.T_COMPLET / ACC + 0.01
    avancer_jusqua(jeu, "reveal")
    jeu, jt, ids = preparer(banques, n=3)
    debut = horloge[0]
    avancer_jusqua(jeu, "reveal")
    assert abs((horloge[0] - debut) * ACC - server.MANCHES["tiroir"]["t"]) < 1
    assert [jeu.joueurs[i]["gain"] for i in ids] == [0, 0, 0]
    print("5. fin anticipée quand tout le monde a répondu, chrono complet sinon : ok")

    # 6. La manche s'enchaîne jusqu'au classement (plusieurs questions), proposée dès 2 joueurs, jamais en finale.
    jeu, jt, ids = preparer(banques, n=2)
    for _ in range(jeu.n_questions()):
        avancer_jusqua(jeu, "reveal")
        avancer_jusqua(jeu, "annonce" if jeu.i_q + 1 < jeu.n_questions() else "scores", maxi=900)
    assert jeu.phase == "scores"
    assert "tiroir" in server.VOTABLES and jeu._jouable("tiroir", 2) and jeu._plan()[-1] == "pesee"
    jeu2 = server.Jeu(banques, memoire=False)
    jeu2.rejoindre("A", "")
    jeu2.rejoindre("B", "")
    assert jeu2._jouable("tiroir", 2) == ("tiroir" in banques)
    # Durée : plus longue par question que le QCM, et prise en compte dans l'estimation.
    assert jeu2._secondes_manche("tiroir") > jeu2._secondes_manche("vf") and jeu2._secondes_manche("tiroir") > jeu2._secondes_manche("qcm")
    print("6. enchaînement de la manche, dès 2 joueurs, jamais en finale, durée estimée : ok")
    print("Le Tiroir à indices : toutes les règles sont respectées.")


if __name__ == "__main__":
    main()
