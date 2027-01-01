"""Vérifie le temps de lecture des questions directement sur la classe Jeu (sans navigateur, fausse horloge).

Usage : python3 outils/test_lecture.py
Règle (demande du propriétaire, 20 décembre 2026) : la question s'affiche SEULE pendant T_LECTURE (2 à 3,5 s selon sa
longueur), puis les propositions apparaissent (Jeu.t_choix, envoyé aux écrans). Cas :
1. durée de lecture selon la longueur du texte, bornée ;
2. pour chaque manche de server.LECTURE : la question dure T_LECTURE de plus (le temps pour répondre ne change pas),
   l'état envoie t_choix, toute réponse envoyée pendant la lecture est refusée, acceptée juste après ;
3. rapidité mesurée depuis l'apparition des choix (QCM : immédiat = maximum, bornage « ecoule » du téléphone ; duo : le
   plus lent des deux ; chronologie) ;
4. les robots n'anticipent jamais : aucun essai pendant la lecture, toutes les réponses après t_choix ;
5. Le Hold-up : duel lu d'abord, réponses refusées pendant la lecture, robots en attente ;
6. manches exclues (vf, plusmoins, intrus, lettres, pesee, tiroir) inchangées : pas de lecture, réponse immédiate acceptée ;
7. durée estimée de la partie rallongée de la lecture.
"""
import io
import os
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402

server.ANECDOTES = {}    # une anecdote allonge la révélation : voir test_anecdotes.py

horloge = [1000.0]
server.time.time = lambda: horloge[0]
ACC = server._ACC


def avancer_jusqua(jeu, phase, maxi=600, pas=0.1):
    for _ in range(int(maxi / pas)):
        if jeu.phase == phase:
            return
        horloge[0] += pas
        jeu.avancer()
    raise AssertionError("jamais arrivé en %s (bloqué en %s)" % (phase, jeu.phase))


def preparer(banques, type_, n=4, robots=(), numero=2):
    """Une partie lancée, n humains aux points différents, la manche type_ forcée, arrêtée au début de sa question."""
    jeu = server.Jeu(banques, memoire=False)
    jeu.config = {"manches": 6, "questions": 3, "explications": True}
    jetons = [jeu.rejoindre("J%d" % i, "")[0] for i in range(n)]
    for niveau in robots:
        assert jeu.api_robot({"action": "ajouter", "niveau": niveau})[0] is None
    assert jeu.lancer() is None
    ids = [jeu.jetons[t] for t in jetons]
    for k, jid in enumerate(jeu.joueurs):
        jeu.joueurs[jid]["points"] = 1000 - 100 * k
    jeu.i_manche = numero - 1
    jeu._intro(type_)
    if type_ == "menteur":                     # mensonges écrits, puis le vote (la phase « question » du Menteur)
        avancer_jusqua(jeu, "ecrire")
        for k, t in enumerate(jetons):
            assert jeu.repondre(t, "Faux %d" % k) is None   # court : la longueur maximale dépend de la vraie réponse
    avancer_jusqua(jeu, "question")
    return jeu, jetons, ids


def valeur(jeu, jid=None):
    """Une réponse valable pour la saisie en cours (la bonne quand il y en a une)."""
    s = jeu.saisie
    if s["type"] == "ordre":
        return list(jeu.q["bonne"])
    if s["type"] == "nombre":
        return 42
    if s["type"] == "texte":
        return jeu.q["brut"]["reponse"]
    if s.get("joueurs"):                       # Qui dans le salon ? : un autre joueur
        return next(o["id"] for o in s["options"] if o["id"] != jid)
    if jeu.type == "menteur":                  # jamais son propre mensonge
        return jeu.q["bonne"]
    return jeu._question_de(jid)["bonne"]


def tester_revelations(banques):
    """Le Menteur et Qui dans le salon ? : Jean-Mi a fini de parler, mais on laisse le temps de lire qui a inventé quoi."""
    for type_, n in (("menteur", 3), ("menteur", 6), ("menteur", 9), ("qui", 4), ("qui", 8)):
        jeu, jetons, ids = preparer(banques, type_, n)
        while horloge[0] < jeu.t_choix:
            horloge[0] += 0.1
        for t, jid in zip(jetons, ids):
            jeu.repondre(t, valeur(jeu, jid))
        avancer_jusqua(jeu, "reveal")
        mini = 8.0 if type_ == "qui" else 4.0 + 1.5 * len(jeu.resultat["options"])
        assert mini >= (8.0 if type_ == "qui" else 10.0) and mini <= server.MANCHES[type_]["t_reveal"], (type_, n, mini)
        horloge[0] += 1.0
        jeu.voix_finie("reveal", jeu.debut)
        assert abs((jeu.fin - jeu.debut) * ACC - mini) < 1e-6, (type_, n, (jeu.fin - jeu.debut) * ACC, mini)


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()

    tester_revelations(banques)
    print("0. Menteur et Qui dans le salon ? : la révélation reste assez longtemps pour tout lire : ok")

    # 1. Durée de lecture selon la longueur
    assert server.t_lecture("") == server.T_LECTURE_MIN == server.t_lecture("x" * server.LECTURE_BASE)
    assert server.t_lecture("x" * 500) == server.T_LECTURE_MAX
    lg = [server.t_lecture("x" * n) for n in range(0, 200, 5)]
    assert lg == sorted(lg) and 2.0 <= server.T_LECTURE_MIN < server.T_LECTURE_MAX <= 3.5
    print("1. lecture de %.1f à %.1f s selon la longueur : ok" % (server.T_LECTURE_MIN, server.T_LECTURE_MAX))

    # 2. Chaque manche concernée : question seule, refus pendant la lecture, chrono complet ensuite
    assert set(server.LECTURE) == {"qcm", "carte", "roi", "duo", "qui", "chrono", "autre", "solo"}   # Menteur : plus de lecture (21 déc.)
    for type_ in server.LECTURE:
        jeu, jt, ids = preparer(banques, type_, numero=5 if type_ == "roi" else 2)
        siennes = jeu.q.get("solo")                    # Chacun son thème : le temps de la plus longue, et à chacun son texte
        lecture = max(server.t_lecture(x["texte"]) for x in (siennes.values() if siennes else [jeu.q]))
        assert abs((jeu.t_choix - jeu.debut) * ACC - lecture) < 1e-6, (type_, jeu.t_choix - jeu.debut, lecture)
        assert abs((jeu.fin - jeu.t_choix) * ACC - server.MANCHES[type_]["t"]) < 1e-6, type_   # le temps pour répondre ne diminue pas
        e = jeu.etat(jt[0], "x")
        assert e["t_choix"] == jeu.t_choix and e["saisie"] and e["question"]["texte"] == (siennes[ids[0]] if siennes else jeu.q)["texte"], type_
        horloge[0] = jeu.t_choix - 0.05
        for t, jid in zip(jt, ids):
            assert jeu.repondre(t, valeur(jeu, jid), 0.5) == server.MSG_LECTURE, type_
            assert jeu.joueurs[jid]["reponse"] is None, type_
        if type_ == "roi":
            assert all(c["par"] is None for c in jeu.duel["camps"].values())
        horloge[0] = jeu.t_choix
        assert jeu.repondre(jt[0], valeur(jeu, ids[0])) is None, type_
        assert jeu.joueurs[ids[0]]["t_reponse"] >= jeu.t_choix, type_
        e = jeu.etat(jt[0], "x")
        assert e["t_choix"] == jeu.t_choix
        avancer_jusqua(jeu, "reveal")
        assert jeu.etat(jt[0], "x")["t_choix"] is None              # plus de lecture hors de la question
    print("2. %s : question seule, réponses refusées pendant la lecture, chrono complet ensuite : ok" % ", ".join(server.LECTURE))

    # 3. Rapidité mesurée depuis l'apparition des choix
    jeu, jt, ids = preparer(banques, "qcm", numero=1)
    assert jeu.mult() == 1 and jeu.t_choix > jeu.debut
    mini, maxi = server.POINTS_RAPIDE_DEFAUT
    horloge[0] = jeu.t_choix                                       # dès l'apparition : le maximum
    assert jeu.repondre(jt[0], jeu.q["bonne"]) is None
    horloge[0] = jeu.t_choix + 5.0 / ACC                           # 5 s après l'apparition (arrivée)
    assert jeu.repondre(jt[1], jeu.q["bonne"]) is None
    horloge[0] = jeu.t_choix + 2.0 / ACC                           # téléphone : 1,5 s mesurée depuis l'apparition des boutons
    assert jeu.repondre(jt[2], jeu.q["bonne"], 1.5) is None
    assert abs(jeu.joueurs[ids[2]]["t_reponse"] - (jeu.t_choix + 1.5)) < 1e-6
    avancer_jusqua(jeu, "reveal")
    t = server.MANCHES["qcm"]["t"]
    pts = lambda s: int(round((mini + (maxi - mini) * max(0.0, 1 - s / t) ** 2) / 10.0)) * 10
    g = [jeu.joueurs[i]["gain"] for i in ids]
    assert g[:3] == [maxi, pts(5.0), pts(1.5 * ACC)] and g[3] == 0, g
    r = jeu.resultat["rapides"]
    assert r[0]["id"] == ids[0] and r[0]["t"] == 0.0, r
    assert abs(jeu.joueurs[ids[0]]["stats"]["t_cumul"]) < 1e-6    # temps cumulé compté depuis l'apparition
    # En duo : le plus lent des deux, depuis l'apparition
    jeu, jt, ids = preparer(banques, "duo")
    a, b = jeu.duos[0]
    ta, tb = next(t for t, i in jeu.jetons.items() if i == a), next(t for t, i in jeu.jetons.items() if i == b)
    horloge[0] = jeu.t_choix + 1.0 / ACC
    assert jeu.repondre(ta, jeu.q["bonne"]) is None
    horloge[0] = jeu.t_choix + 4.0 / ACC
    assert jeu.repondre(tb, jeu.q["bonne"]) is None
    avancer_jusqua(jeu, "reveal")
    base = max(pts(4.0), server.DUO_ACCORD_FAUX + 10)
    attendu = int(round(base * jeu.mult() / 10.0)) * 10
    assert jeu.joueurs[a]["gain"] == jeu.joueurs[b]["gain"] == attendu, (jeu.joueurs[a]["gain"], attendu)
    # Chronologie : tout juste dès l'apparition = CHRONO_MAX
    jeu, jt, ids = preparer(banques, "chrono", numero=1)
    horloge[0] = jeu.t_choix
    assert jeu.repondre(jt[0], list(jeu.q["bonne"])) is None
    avancer_jusqua(jeu, "reveal")
    assert jeu.joueurs[ids[0]]["gain"] == server.CHRONO_MAX
    print("3. rapidité depuis l'apparition des choix (QCM %d au plus, duo sur le plus lent, chronologie %d) : ok"
          % (maxi, server.CHRONO_MAX))

    # 4. Les robots n'anticipent pas : aucun essai pendant la lecture
    essais_lecture, reponses = [], 0
    for type_ in ("qcm", "carte", "qui", "chrono", "menteur", "duo", "roi"):
        for _ in range(6):
            jeu = server.Jeu(banques, memoire=False)
            jeu.config = {"manches": 6, "questions": 2, "explications": True}
            for niveau in ("fort", "fort", "moyen", "nul"):
                assert jeu.api_robot({"action": "ajouter", "niveau": niveau})[0] is None
            assert jeu.lancer() is None
            vrai = jeu._repondre

            def espion(j, v, ecoule=None, jeu=jeu, vrai=vrai):
                if jeu.phase == "question" and server.time.time() < jeu.t_choix:
                    essais_lecture.append((jeu.type, j["id"]))
                return vrai(j, v, ecoule)
            jeu._repondre = espion
            jeu.i_manche = 4
            jeu._intro(type_)
            vus = set()
            for _ in range(int(900 / 0.1)):
                if jeu.phase in ("vedette", "scores"):
                    break
                horloge[0] += 0.1
                jeu.avancer()
                if jeu.phase == "question" and (jeu.i_q, "q") not in vus:
                    vus.add((jeu.i_q, "q"))
                    assert all(a[0] >= jeu.t_choix for a in jeu.actions_robots), type_   # plans : après l'apparition
                if jeu.phase == "reveal" and (jeu.i_q, "r") not in vus:
                    vus.add((jeu.i_q, "r"))
                    for j in jeu.joueurs.values():
                        if j["t_reponse"] is not None:
                            reponses += 1
            assert jeu.phase in ("vedette", "scores"), (type_, jeu.phase)
    assert not essais_lecture, essais_lecture
    assert reponses > 50, reponses
    print("4. robots : %d réponses, toutes après l'apparition des choix, aucun essai pendant la lecture : ok" % reponses)

    # 5. Le Hold-up : la question du duel d'abord seule
    jeu = server.Jeu(banques, memoire=False)
    jeu.config = {"manches": 6, "questions": 5, "explications": True}
    jt = [jeu.rejoindre("J%d" % i, "")[0] for i in range(3)]
    assert jeu.api_robot({"action": "ajouter", "niveau": "fort"})[0] is None
    assert jeu.lancer() is None
    ids = list(jeu.joueurs)
    for jid, p in zip(ids, (500, 300, 200, 100)):                  # le robot est dernier : il braque
        jeu.joueurs[jid]["points"] = p
    jeu.i_manche, jeu.type, jeu.holdup_apres = 1, "qcm", 1
    jeu.points_debut_manche = {i: jeu.joueurs[i]["points"] for i in ids}
    jeu._phase("scores", server.T_SCORES)
    avancer_jusqua(jeu, "holdup_duel")
    h = jeu.holdup
    lecture = max(server.t_lecture(d["q"]["texte"]) for d in h["duels"])
    assert abs((jeu.t_choix - jeu.debut) * ACC - lecture) < 1e-6 and abs((jeu.fin - jeu.t_choix) * ACC - server.T_HOLDUP_DUEL) < 1e-6
    assert all(a[0] >= jeu.t_choix for a in jeu.actions_robots)
    cible = h["cible"]
    tc = next(t for t, i in jeu.jetons.items() if i == cible)
    assert jeu.etat(tc, "x")["t_choix"] == jeu.t_choix and jeu.etat(tc, "x")["holdup"]["question"]
    horloge[0] = jeu.t_choix - 0.05
    jeu.avancer()
    assert jeu.repondre(tc, h["q"]["options"][0]["id"]) == server.MSG_LECTURE and not h["reponses"]
    horloge[0] = t_choix = jeu.t_choix
    assert jeu.repondre(tc, h["q"]["options"][0]["id"]) is None
    avancer_jusqua(jeu, "holdup_verdict")
    assert h["braqueur"] in h["reponses"] and all(r["t"] >= t_choix for r in h["reponses"].values()), h["reponses"]
    print("5. Hold-up : duel lu d'abord (%.1f s), réponses refusées pendant la lecture, robot en attente : ok" % lecture)

    # 6. Manches exclues : rien ne change
    for type_ in ("vf", "plusmoins", "intrus", "lettres", "pesee", "tiroir"):
        assert type_ not in server.LECTURE
        jeu, jt, ids = preparer(banques, type_)
        assert jeu.t_choix == jeu.debut and abs((jeu.fin - jeu.debut) * ACC - server.MANCHES[type_]["t"]) < 1e-6, type_
        assert jeu.etat(jt[0], "x")["t_choix"] == jeu.debut
        assert jeu.repondre(jt[0], valeur(jeu, ids[0])) is None, type_      # tout de suite
    print("6. vf, plusmoins, intrus, lettres, pesee, tiroir : pas de lecture, réponse immédiate acceptée : ok")

    # 7. La durée estimée compte la lecture
    jeu = server.Jeu(banques, memoire=False)
    avec = jeu._secondes_manche("qcm"), jeu._secondes_manche("vf")
    garde, server.LECTURE = server.LECTURE, ()
    sans = jeu._secondes_manche("qcm"), jeu._secondes_manche("vf")
    server.LECTURE = garde
    n = jeu._n("qcm")
    assert abs(avec[0] - sans[0] - n * jeu._lecture_moyenne("qcm")) < 1e-6 and avec[1] == sans[1], (avec, sans)
    assert server.T_LECTURE_MIN <= jeu._lecture_moyenne("qcm") <= server.T_LECTURE_MAX
    print("7. durée estimée : +%.1f s par question de QCM (moyenne de la banque) : ok" % jeu._lecture_moyenne("qcm"))
    print("Temps de lecture : toutes les règles sont respectées.")


if __name__ == "__main__":
    main()
