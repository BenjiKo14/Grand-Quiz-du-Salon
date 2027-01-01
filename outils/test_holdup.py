"""Vérifie les règles du « Hold-up » directement sur la classe Jeu (sans navigateur, fausse horloge).

Usage : python outils/test_holdup.py
Cas : où il peut tomber (jamais après la première manche, ni juste avant la finale, ni à 2 joueurs, ni sous 4 manches) ;
il remplace l'intermède ; pas de braquage si la dernière et la première place sont à égalité ; braqueur = dernière place
(à égalité : le dernier de classement()) ; cible au choix, ou la première place sans choix ; seuls le braqueur et la cible
répondent ; réussi / raté selon les réponses et leur ordre ; calcul du butin (20 %, dizaine, au moins 100, plafonné) ;
la question est sans image, à 4 propositions, marquée comme posée, hors statistiques ; une seule fois par partie ;
le prix spécial du casse ; la règle du tiers (duels parallèles, cibles distinctes, une question par duel).
"""
import io
import os
import random
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402

horloge = [1000.0]
server.time.time = lambda: horloge[0]


def avancer_jusqua(jeu, phase, maxi=600):
    for _ in range(int(maxi / 0.2)):
        if jeu.phase == phase:
            if phase in ("question", "holdup_duel"):   # la question est d'abord seule (T_LECTURE) : on saute la lecture
                horloge[0] = max(horloge[0], jeu.t_choix)
            return
        horloge[0] += 0.2
        jeu.avancer()
    raise AssertionError("jamais arrivé en %s (bloqué en %s)" % (phase, jeu.phase))


def preparer(banques, points=(500, 300, 200, 100), manches=6):
    """Une partie lancée, arrêtée sur le classement de la manche 2 (indice 1), où le Hold-up est prévu."""
    jeu = server.Jeu(banques, memoire=False)
    jeu.config = {"manches": manches, "questions": 5, "explications": True}
    jetons = [jeu.rejoindre("J%d" % i, "")[0] for i in range(len(points))]
    assert jeu.lancer() is None
    ids = [jeu.jetons[t] for t in jetons]
    for jid, p in zip(ids, points):
        jeu.joueurs[jid]["points"] = p
    jeu.i_manche = 1
    jeu.type = "qcm"
    jeu.holdup_apres = 1
    jeu.points_debut_manche = {i: jeu.joueurs[i]["points"] for i in ids}
    jeu._phase("scores", server.T_SCORES)
    return jeu, jetons, ids


def jusquau_duel(jeu, jetons, ids, cible=None):
    """Annonce, puis la dernière place choisit sa cible (ou laisse filer le chrono), jusqu'au duel."""
    avancer_jusqua(jeu, "holdup")
    avancer_jusqua(jeu, "holdup_cible")
    b = ids.index(jeu.holdup["braqueur"])
    if cible is not None:
        autre = next(k for k in range(len(ids)) if k not in (b, cible))
        assert jeu.repondre(jetons[autre], ids[cible]) == "Ce n'est pas à vous de choisir."
        assert jeu.repondre(jetons[b], ids[b]) == "Choix inconnu."            # pas soi-même
        assert jeu.repondre(jetons[b], ids[cible]) is None
        assert jeu.repondre(jetons[b], ids[0]) == "La cible est déjà choisie."
    avancer_jusqua(jeu, "holdup_duel")
    q = jeu.holdup["q"]
    return q["bonne"], [o["id"] for o in q["options"] if o["id"] != q["bonne"]][0]


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()

    # 1. Tirage au lancement : jamais après la première manche, ni juste avant la finale ; 3 joueurs et 4 manches au moins.
    for manches, attendus in ((4, {1}), (5, {1, 2}), (6, {1, 2, 3}), (12, set(range(1, 10)))):
        vus = set()
        for _ in range(300):
            jeu = server.Jeu(banques, memoire=False)
            jeu.config = {"manches": manches, "questions": 3, "explications": True}
            for i in range(3):
                jeu.rejoindre("J%d" % i, "")
            jeu.lancer()
            vus.add(jeu.holdup_apres)
        assert vus == attendus, (manches, vus)
    for manches, n in ((3, 4), (2, 4), (1, 4), (6, 2)):
        jeu = server.Jeu(banques, memoire=False)
        jeu.config = {"manches": manches, "questions": 3, "explications": True}
        for i in range(n):
            jeu.rejoindre("J%d" % i, "")
        jeu.lancer()
        assert jeu.holdup_apres is None, (manches, n)
    print("1. tirage : ok")

    # 2. Il remplace l'intermède ; braqueur = dernière place ; sans choix, la cible est la première place.
    server.P_INTERMEDE = 1.0
    jeu, jt, ids = preparer(banques)
    bonne, fausse = jusquau_duel(jeu, jt, ids)
    assert jeu.intermede is None and jeu.holdup["braqueur"] == ids[3] and jeu.holdup["cible"] == ids[0] and jeu.holdup["auto"]
    e = jeu.etat(jt[1], "x")["holdup"]
    assert e["braqueur"] == ids[3] and ids[3] not in [o["id"] for o in e["options"]] and len(e["options"]) == 3
    # seuls le braqueur et la cible répondent
    assert jeu.repondre(jt[1], bonne) == "Ce n'est pas à vous de jouer : regardez le duel !"
    stats_avant = {i: dict(jeu.joueurs[i]["stats"]) for i in ids}
    assert jeu.repondre(jt[3], bonne) is None
    assert jeu.repondre(jt[3], fausse) == "Réponse déjà validée."
    assert jeu.etat(jt[3], "x")["holdup"]["moi_reponse"] == bonne and jeu.etat(jt[0], "x")["holdup"]["moi_reponse"] is None
    horloge[0] += 1
    assert jeu.repondre(jt[0], bonne) is None            # juste, mais après le braqueur
    jeu.avancer()
    assert jeu.fin - horloge[0] <= server.T_COMPLET + 0.01, "fin anticipée quand les deux ont répondu"
    avancer_jusqua(jeu, "holdup_verdict")
    v = jeu.etat(jt[1], "x")["holdup"]["verdict"]
    assert v["succes"] and v["butin"] == 100 and v["premier"] == ids[3], v          # 20 % de 500 = 100
    assert [jeu.joueurs[i]["points"] for i in ids] == [400, 300, 200, 200]
    assert {i: {k: x for k, x in jeu.joueurs[i]["stats"].items() if k != "braquage"} for i in ids} == stats_avant, "hors statistiques"
    assert jeu.joueurs[ids[3]]["stats"]["braquage"] == 100
    avancer_jusqua(jeu, "pause")
    assert jeu.etat(jt[0], "x")["gains_manche"][ids[0]] == 0, "le butin ne compte pas dans les gains de la manche"
    print("2. cible par défaut, braqueur juste en premier, cible juste après : réussi", [jeu.joueurs[i]["points"] for i in ids])

    # 3. La question : sans image, 4 propositions, marquée comme posée (banque qcm).
    q = jeu.holdup["q"]
    brut = next(x for x in banques["qcm"] if server.dans_la_bible(x["q"], x) == q["texte"] and not x.get("image"))
    assert len(q["options"]) == 4 and server.empreinte(brut) in jeu.deja["qcm"]
    print("3. question sans image, 4 propositions, marquée posée : ok")

    # 4. Une seule fois par partie.
    jeu.i_manche = 1
    jeu.surprise_apres = jeu.flou_apres = None                            # tirée au hasard : la course surprise tombait parfois ici
    jeu._phase("scores", server.T_SCORES)
    horloge[0] += server.T_SCORES + 1
    jeu.avancer()
    assert jeu.phase in ("intermede", "pause"), jeu.phase
    print("4. une seule fois par partie : ok")

    # 5. Cible choisie : la cible répond juste en premier -> raté, rien ne bouge.
    jeu, jt, ids = preparer(banques)
    bonne, fausse = jusquau_duel(jeu, jt, ids, cible=1)
    assert jeu.holdup["cible"] == ids[1] and not jeu.holdup["auto"]
    assert jeu.repondre(jt[1], bonne) is None
    horloge[0] += 1
    assert jeu.repondre(jt[3], bonne) is None
    avancer_jusqua(jeu, "holdup_verdict")
    assert not jeu.holdup["succes"] and [jeu.joueurs[i]["points"] for i in ids] == [500, 300, 200, 100]
    print("5. cible plus rapide : raté, rien ne bouge")

    # 6. Braqueur faux -> raté ; braqueur juste et cible fausse -> réussi ; braqueur juste, cible muette -> réussi ; personne -> raté.
    for rep_b, rep_c, attendu in (("f", "b", False), ("f", None, False), ("b", "f", True), ("b", None, True), (None, None, False), (None, "b", False)):
        jeu, jt, ids = preparer(banques)
        bonne, fausse = jusquau_duel(jeu, jt, ids, cible=2)
        val = {"b": bonne, "f": fausse}
        if rep_c:                                       # la cible répond en premier, ça ne change rien si elle se trompe
            assert jeu.repondre(jt[2], val[rep_c]) is None
        horloge[0] += 0.5
        if rep_b:
            assert jeu.repondre(jt[3], val[rep_b]) is None
        avancer_jusqua(jeu, "holdup_verdict")
        assert jeu.holdup["succes"] == attendu, (rep_b, rep_c)
        # 20 % de 200 = 40 -> au moins 100
        assert [jeu.joueurs[i]["points"] for i in ids] == ([500, 300, 100, 200] if attendu else [500, 300, 200, 100]), (rep_b, rep_c)
    print("6. toutes les combinaisons de réponses : ok")

    # 7. Butin : 20 % arrondi à la dizaine (1234 -> 250), plafonné à ce que la cible possède (60 -> 60).
    for pts_cible, butin in ((1234, 250), (60, 60), (0, 0), (555, 110)):
        jeu, jt, ids = preparer(banques, points=(2000, pts_cible, 0, 0))
        k = ids.index(jeu.classement()[-1])
        bonne, _ = jusquau_duel(jeu, jt, ids, cible=1 if k != 1 else 0)
        assert jeu.repondre(jt[k], bonne) is None
        avancer_jusqua(jeu, "holdup_verdict")
        if jeu.holdup["cible"] == ids[1]:
            assert jeu.holdup["butin"] == butin, (pts_cible, jeu.holdup["butin"])
    print("7. calcul du butin : ok")

    # 8. Égalité de points entre la dernière et la première place : pas de Hold-up.
    jeu, jt, ids = preparer(banques, points=(200, 200, 200))
    avancer_jusqua(jeu, "pause")
    assert jeu.holdup is None
    # À égalité en bas du classement : le braqueur est le dernier de classement().
    jeu, jt, ids = preparer(banques, points=(500, 100, 100))
    avancer_jusqua(jeu, "holdup")
    assert jeu.holdup["braqueur"] == jeu.classement()[-1] == ids[2]
    print("8. égalités : ok")

    # 9. Le prix spécial du casse va au braqueur qui a réussi.
    jeu, jt, ids = preparer(banques)
    bonne, _ = jusquau_duel(jeu, jt, ids, cible=0)
    assert jeu.repondre(jt[3], bonne) is None
    avancer_jusqua(jeu, "holdup_verdict")
    for j in jeu.joueurs.values():
        j["stats"].update(bonnes=0, fausses=0, t_n=0, muet=0, manche=0)
    random.seed(1)
    jeu._prix_speciaux()
    prix = {x["id"]: x["cle"] for x in jeu.trophees["liste"]}
    assert prix[ids[3]] == "casse", prix
    print("9. prix du casse du siècle : ok")

    # 10. Règle du tiers : k = max(1, n // 3) braqueurs (les k dernières places), cibles distinctes (jamais un braqueur),
    # un duel par braqueur avec SA question, tous en parallèle ; verdict et butin duel par duel.
    for n, k in ((3, 1), (5, 1), (6, 2), (8, 2), (9, 3), (20, 6)):
        jeu, jt, ids = preparer(banques, points=[100 * (n - i) for i in range(n)])
        avancer_jusqua(jeu, "holdup")
        assert [d["braqueur"] for d in jeu.holdup["duels"]] == ids[::-1][:k], (n, jeu.holdup["duels"])
    jeu, jt, ids = preparer(banques, points=[900, 800, 700, 600, 500, 400, 300, 200, 100])
    avancer_jusqua(jeu, "holdup_cible")
    b0, b1, b2 = ids[8], ids[7], ids[6]
    assert [d["braqueur"] for d in jeu.holdup["duels"]] == [b0, b1, b2]
    assert jeu.repondre(jt[8], ids[7]) == "Choix inconnu."                    # pas un autre braqueur
    assert jeu.repondre(jt[8], ids[0]) is None
    assert jeu.repondre(jt[7], ids[0]) == "Cette cible est déjà visée : choisissez quelqu'un d'autre."
    assert jeu.repondre(jt[7], ids[1]) is None
    assert ids[0] not in [o["id"] for o in jeu.etat(jt[6], "x")["holdup"]["options"]]   # le téléphone ne propose que les libres
    avancer_jusqua(jeu, "holdup_duel")                                       # b2 n'a pas choisi : la meilleure place libre
    h = jeu.holdup
    assert [d["cible"] for d in h["duels"]] == [ids[0], ids[1], ids[2]] and h["duels"][2]["auto"] and not h["duels"][0]["auto"]
    assert len({d["q"]["empreinte"] for d in h["duels"]}) == 3, "une question différente par duel"
    assert jeu.etat(None, "x")["holdup"]["question"] is None
    for d, x in zip(jeu.etat(None, "x")["holdup"]["duels"], h["duels"]):      # la télé montre les questions, jamais les propositions ni la réponse
        assert d["texte"] == x["q"]["texte"] and set(d) == {"braqueur", "cible", "auto", "repondu_braqueur", "repondu_cible", "texte"}
    assert jeu.etat(jt[4], "x")["holdup"]["question"] is None                 # ni le téléphone d'un spectateur
    for t, jid in ((jt[8], b0), (jt[0], ids[0])):
        assert jeu.etat(t, "x")["holdup"]["question"]["texte"] == jeu._duel_holdup(jid)["q"]["texte"]
    assert jeu.repondre(jt[4], 0) == "Ce n'est pas à vous de jouer : regardez le duel !"
    q0, q1 = h["duels"][0]["q"], h["duels"][1]["q"]
    faux = lambda q: next(o["id"] for o in q["options"] if o["id"] != q["bonne"])
    assert jeu.repondre(jt[8], q0["bonne"]) is None                          # duel 1 : braqueur juste, cible fausse
    assert jeu.repondre(jt[0], faux(q0)) is None
    assert jeu.repondre(jt[1], q1["bonne"]) is None                          # duel 2 : la cible juste la première
    horloge[0] += 1
    assert jeu.repondre(jt[7], q1["bonne"]) is None
    assert jeu.repondre(jt[2], h["duels"][2]["q"]["bonne"]) is None          # duel 3 : le braqueur ne répond pas
    avancer_jusqua(jeu, "holdup_verdict")
    assert [d["succes"] for d in h["duels"]] == [True, False, False] and h["duels"][0]["butin"] == 180
    assert [jeu.joueurs[i]["points"] for i in ids] == [720, 800, 700, 600, 500, 400, 300, 200, 280]
    e = jeu.etat(None, "x")["holdup"]
    assert all(d["reponse"] == next(o["texte"] for o in x["q"]["options"] if o["id"] == x["q"]["bonne"]) for d, x in zip(e["duels"], h["duels"]))
    assert [d["succes"] for d in e["duels"]] == [True, False, False] and e["duels"][0]["butin"] == 180
    print("10. duels parallèles (règle du tiers) : braqueurs, cibles distinctes, une question par duel, butins : ok")
    print("Le Hold-up : toutes les règles sont respectées.")


if __name__ == "__main__":
    main()
