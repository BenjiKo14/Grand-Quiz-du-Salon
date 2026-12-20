"""Vérifie les règles de la manche « En duo » directement sur la classe Jeu (sans navigateur, fausse horloge).

Usage : python3 outils/test_duo.py
Cas : formation des paires à 4, 6 et 8 joueurs (1re + dernière, 2e + avant-dernière…), figées pour toute la manche ;
jamais tirée ni proposée au vote avec un nombre impair de joueurs ou moins de 4 ; barème (même bonne réponse = rapidité
du plus LENT des deux, pour chacun ; même mauvaise = DUO_ACCORD_FAUX ; différentes, ou une seule réponse = 0) ; la réponse
du partenaire n'est jamais montrée avant la révélation ; les robots jouent la manche, toujours au niveau « fort »
(leur niveau réglé reprend après la manche).
"""
import io
import json
import os
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402

horloge = [1000.0]
server.time.time = lambda: horloge[0]
server.MAX_JOUEURS = 8          # pour essayer les paires à 8 (le jeu de cette branche s'arrête à 6)


def avancer_jusqua(jeu, phase, maxi=600):
    for _ in range(int(maxi / 0.2)):
        if jeu.phase == phase:
            if phase in ("question", "holdup_duel"):   # la question est d'abord seule (T_LECTURE) : on saute la lecture
                horloge[0] = max(horloge[0], jeu.t_choix)
            return
        horloge[0] += 0.2
        jeu.avancer()
    raise AssertionError("jamais arrivé en %s (bloqué en %s)" % (phase, jeu.phase))


def preparer(banques, n=4, robots=()):
    """Une partie lancée, n humains aux points tous différents (J0 premier… dernier), puis la manche « duo » en manche 2."""
    jeu = server.Jeu(banques, memoire=False)
    jeu.config = {"manches": 6, "questions": 3, "explications": True}
    jetons = [jeu.rejoindre("J%d" % i, "")[0] for i in range(n)]
    for niveau in robots:
        assert jeu.api_robot({"action": "ajouter", "niveau": niveau})[0] is None
    assert jeu.lancer() is None
    ids = [jeu.jetons[t] for t in jetons]
    for k, jid in enumerate(ids):
        jeu.joueurs[jid]["points"] = 1000 - 100 * k
    jeu.i_manche = 1
    jeu._intro("duo")
    return jeu, jetons, ids


def arrondi(jeu, base):
    return int(round(base * jeu.mult() / 10.0)) * 10


def rapidite(jeu, secondes):
    """Points d'une bonne réponse donnée « secondes » après le début de la question (barème du QCM), multiplicateur compris."""
    mini, maxi = server.POINTS_RAPIDE_DEFAUT
    r = max(0.0, min(1.0, 1 - secondes / server.MANCHES["duo"]["t"]))
    base = int(round((mini + (maxi - mini) * r ** 2) / 10.0)) * 10
    return arrondi(jeu, max(base, server.DUO_ACCORD_FAUX + 10))   # juste paie toujours plus que « d'accord mais faux »


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()
    assert "duo" in banques and "duo" in server.VOTABLES

    # 1. Les paires à 4, 6 et 8 : 1re + dernière, 2e + avant-dernière… figées, même si le classement bouge.
    for n in (4, 6, 8):
        jeu, jt, ids = preparer(banques, n)
        attendu = [[ids[k], ids[n - 1 - k]] for k in range(n // 2)]
        assert jeu.duos == attendu, (n, jeu.duos, attendu)
        jeu.joueurs[ids[-1]]["points"] = 5000                    # le dernier passe premier : les paires ne bougent pas
        avancer_jusqua(jeu, "question")
        assert jeu.duos == attendu
        e = jeu.etat(jt[0], "x")
        assert e["duo"]["duos"] == attendu and e["duo"]["partenaires"] == [ids[-1]], e["duo"]
        assert jeu.etat(jt[1], "x")["duo"]["partenaires"] == [ids[n - 2]]
        assert jeu.etat("", "x")["duo"].get("partenaires") is None   # la télé n'a pas de partenaire
    print("1. paires à 4, 6 et 8 joueurs : ok")

    # 2. Jamais avec un nombre impair de joueurs (robots compris), ni à moins de 4 ; ni au vote, ni imposée.
    for n, ok in ((2, False), (3, False), (4, True), (5, False), (6, True), (7, False), (8, True)):
        jeu = server.Jeu(banques, memoire=False)
        for i in range(n):
            jeu.rejoindre("J%d" % i, "")
        assert jeu._jouable("duo", 2) is ok, n
    jeu = server.Jeu(banques, memoire=False)
    jeu.rejoindre("H", "")
    for niveau in ("nul", "moyen", "fort"):
        jeu.api_robot({"action": "ajouter", "niveau": niveau})
    assert jeu._jouable("duo", 2)                          # 1 humain + 3 robots = 4 : oui
    jeu.api_robot({"action": "ajouter", "niveau": "nul"})
    assert not jeu._jouable("duo", 2)                      # 5 : non
    for n in (3, 5):                                        # au vote et en manche imposée, sur de nombreux tirages
        for _ in range(150):
            jeu = server.Jeu(banques, memoire=False)
            jeu.config = {"manches": 4, "questions": 2, "explications": True}
            for i in range(n):
                jeu.rejoindre("J%d" % i, "")
            assert jeu.lancer() is None
            jeu.i_manche = 0
            jeu.plan = ["qcm", "vote", "impose", "pesee"]
            jeu._manche_suivante()
            assert jeu.type != "duo" and "duo" not in (jeu.vote or {}).get("candidats", []), n
            jeu.i_manche = 1
            jeu._manche_suivante()
            assert jeu.type != "duo" and "duo" not in (jeu.vote or {}).get("candidats", []), n
    # Durée estimée : la manche compte parmi les votables à 4 joueurs, pas à 5.
    jeu = server.Jeu(banques, memoire=False)
    for i in range(4):
        jeu.rejoindre("J%d" % i, "")
    secondes = jeu._secondes_manche("duo")
    assert secondes > 0 and "duo" in [t for t in server.VOTABLES if jeu._jouable(t)]
    print("2. jamais à nombre impair ni sous 4 joueurs, durée estimée : ok (%d s la manche)" % secondes)

    # 3. Barème. Joueurs J0..J3 : duos (J0, J3) et (J1, J2).
    jeu, jt, ids = preparer(banques, 4)
    avancer_jusqua(jeu, "question")
    debut = horloge[0]
    bonne = jeu.q["bonne"]
    fausses = [o["id"] for o in jeu.saisie["options"] if o["id"] != bonne]
    assert jeu.repondre(jt[0], bonne) is None                # J0 tout de suite
    horloge[0] += 2
    e = jeu.etat(jt[3], "x")                                  # le partenaire ne voit jamais la réponse de J0
    assert e["resultat"] is None and e["moi"]["reponse"] is None and e["duo"]["repondus"] == [1, 0], e["duo"]
    assert all("reponse" not in j for j in e["joueurs"]) and "resultat" not in json.dumps(e["duo"])
    horloge[0] += 6
    assert jeu.repondre(jt[3], bonne) is None                # J3, 8 s après le début : le plus lent
    assert jeu.repondre(jt[1], fausses[0]) is None           # J1 et J2 d'accord… sur une mauvaise réponse
    assert jeu.repondre(jt[2], fausses[0]) is None
    assert jeu.repondre(jt[0], fausses[1]) == "Réponse déjà validée."
    avancer_jusqua(jeu, "reveal")
    g = [jeu.joueurs[i]["gain"] for i in ids]
    attendu = rapidite(jeu, 8.0)
    assert g[0] == g[3] == attendu and attendu < rapidite(jeu, 0), (g, attendu)
    assert g[1] == g[2] == arrondi(jeu, server.DUO_ACCORD_FAUX) > 0, g
    v = {tuple(d["ids"]): d["verdict"] for d in jeu.resultat["duos"]}
    assert v == {(ids[0], ids[3]): "juste", (ids[1], ids[2]): "faux"}, v
    assert jeu.resultat["choix"][ids[3]] == bonne             # à la révélation, les choix sont montrés
    print("3a. d'accord et juste (rapidité du plus lent, 8 s) : %d chacun ; d'accord mais faux : %d chacun : ok"
          % (attendu, g[1]))

    # Question suivante : réponses différentes (l'un juste), puis une seule réponse dans l'autre duo.
    avancer_jusqua(jeu, "question")
    bonne = jeu.q["bonne"]
    fausses = [o["id"] for o in jeu.saisie["options"] if o["id"] != bonne]
    assert jeu.repondre(jt[0], bonne) is None
    assert jeu.repondre(jt[3], fausses[0]) is None
    assert jeu.repondre(jt[1], bonne) is None                # J2 ne répond pas
    avancer_jusqua(jeu, "reveal")
    g = [jeu.joueurs[i]["gain"] for i in ids]
    assert g == [0, 0, 0, 0], g
    v = {tuple(d["ids"]): d["verdict"] for d in jeu.resultat["duos"]}
    assert v == {(ids[0], ids[3]): "desaccord", (ids[1], ids[2]): "muet"}, v
    # Personne ne répond : 0 (deux silences ne sont pas « d'accord »).
    avancer_jusqua(jeu, "question")
    avancer_jusqua(jeu, "reveal")
    assert [jeu.joueurs[i]["gain"] for i in ids] == [0, 0, 0, 0]
    assert {d["verdict"] for d in jeu.resultat["duos"]} == {"muet"}
    # Statistiques : chacun compte sa propre bonne ou fausse réponse ; le silence compte « sans réponse ».
    s = [jeu.joueurs[i]["stats"] for i in ids]
    assert (s[0]["bonnes"], s[3]["bonnes"], s[3]["fausses"], s[1]["fausses"], s[2]["muet"]) == (2, 1, 1, 1, 2), s
    print("3b. pas d'accord, une seule réponse, aucune réponse : 0 : ok")

    # 3c. Même bonne réponse, la même seconde : le maximum (rapidité au plus tôt) ; plus tard = moins.
    jeu, jt, ids = preparer(banques, 4)
    avancer_jusqua(jeu, "question")
    bonne = jeu.q["bonne"]
    for k in (0, 3):
        assert jeu.repondre(jt[k], bonne) is None
    horloge[0] += 15
    for k in (1, 2):
        assert jeu.repondre(jt[k], bonne) is None
    avancer_jusqua(jeu, "reveal")
    g = [jeu.joueurs[i]["gain"] for i in ids]
    assert g[0] == g[3] == rapidite(jeu, 0) and g[1] == g[2] == rapidite(jeu, 15) and g[1] < g[0], g
    print("3c. rapidité : %d au plus tôt, %d à 15 s : ok" % (g[0], g[1]))

    # 3d. Bonne réponse commune à la dernière seconde (19 s) : jamais moins que « d'accord mais faux ».
    jeu, jt, ids = preparer(banques, 4)
    avancer_jusqua(jeu, "question")
    bonne = jeu.q["bonne"]
    faux = [o["id"] for o in jeu.saisie["options"] if o["id"] != bonne][0]
    horloge[0] += 19
    for k, v in ((0, bonne), (3, bonne), (1, faux), (2, faux)):
        assert jeu.repondre(jt[k], v) is None
    avancer_jusqua(jeu, "reveal")
    g = [jeu.joueurs[i]["gain"] for i in ids]
    assert g[0] == g[3] == rapidite(jeu, 19) and g[0] > g[1] == g[2] == arrondi(jeu, server.DUO_ACCORD_FAUX), g
    print("3d. juste à la dernière seconde (%d) > d'accord mais faux (%d) : ok" % (g[0], g[1]))

    # 4. Les robots jouent la manche (1 humain + 3 robots, puis 4 robots) et ne la font jamais attendre.
    for humains, robots in ((1, ("nul", "moyen", "fort")), (0, ("fort", "fort", "moyen", "nul"))):
        jeu, jt, ids = preparer(banques, humains, robots)
        repondu = set()
        while jeu.phase not in ("vedette", "scores"):
            horloge[0] += 0.2
            jeu.avancer()
            if jeu.phase == "question" and jt and jeu.joueurs[ids[0]]["reponse"] is None:
                jeu.repondre(jt[0], jeu.saisie["options"][0]["id"])
            if jeu.phase == "reveal":
                repondu |= {i for i, j in jeu.joueurs.items() if j["robot"] and j["reponse"] is not None}
        assert repondu == {i for i, j in jeu.joueurs.items() if j["robot"]}, repondu
        assert all(len(d) == 2 for d in jeu.duos) and len(jeu.duos) == 2
    print("4. les robots jouent la manche : ok")

    # 4b. En duo, un robot joue toujours au niveau « fort » (vitesse et chances), quel que soit son réglage ; son niveau
    # réglé reprend après la manche. Robots « nul » : 10 s au moins au QCM ; en duo, 6 s au plus (délai du fort).
    jeu, jt, ids = preparer(banques, 0, ("nul",) * 4)
    justes = total = 0
    for _ in range(5):                                        # 5 manches de 3 questions, 4 robots « nul »
        jeu, jt, ids = preparer(banques, 0, ("nul",) * 4)
        vus = set()
        while jeu.phase not in ("vedette", "scores"):
            horloge[0] += 0.1
            jeu.avancer()
            if jeu.phase == "question":
                assert jeu._duo_niveau_robot(next(iter(jeu.joueurs.values()))) is server.ROBOTS["fort"]
            if jeu.phase == "reveal" and jeu.i_q not in vus:
                vus.add(jeu.i_q)
                for j in jeu.joueurs.values():
                    total += 1
                    justes += j["reponse"] == jeu.q["bonne"]
        assert all(j["robot"] == "nul" for j in jeu.joueurs.values())     # le niveau réglé ne change pas
        assert jeu._duo_niveau_robot(next(iter(jeu.joueurs.values()))) is server.ROBOTS["nul"]   # après la manche
    # Mesure directe du délai prévu : les plans d'une question de duo, pour 4 robots « nul », sur de nombreux tirages.
    jeu, jt, ids = preparer(banques, 0, ("nul",) * 4)
    avancer_jusqua(jeu, "question")
    plans = []
    for _ in range(200):
        jeu._planifier_robots()
        plans += [a[0] - jeu.t_choix for a in jeu.actions_robots]
    assert plans and max(plans) <= server.ROBOTS["fort"]["delai"][1] + 0.01, max(plans)
    jeu.type = "qcm"                                          # hors du duo : le niveau réglé reprend
    jeu._planifier_robots()
    assert min(a[0] - jeu.debut for a in jeu.actions_robots) >= server.ROBOTS["nul"]["delai"][0] - 0.01
    assert justes >= 0.5 * total, (justes, total)            # « nul » sait 25 % ; joué en « fort », 75 % (et le hasard)
    print("4b. en duo, un robot « nul » joue en « fort » (%d/%d justes, délai ≤ %.1f s), puis reprend son niveau : ok"
          % (justes, total, max(plans)))

    # 5. Nombre impair forcé (jamais en partie) : pas de plantage, le joueur du milieu rejoint le dernier duo.
    jeu, jt, ids = preparer(banques, 5)
    assert jeu.duos == [[ids[0], ids[4]], [ids[1], ids[3], ids[2]]], jeu.duos
    avancer_jusqua(jeu, "question")
    for k in range(5):
        assert jeu.repondre(jt[k], jeu.q["bonne"]) is None
    avancer_jusqua(jeu, "reveal")
    assert len({jeu.joueurs[i]["gain"] for i in ids}) == 1 and jeu.joueurs[ids[0]]["gain"] > 0
    print("5. nombre impair forcé : trio, sans plantage : ok")
    print("En duo : toutes les règles sont respectées.")


if __name__ == "__main__":
    main()
