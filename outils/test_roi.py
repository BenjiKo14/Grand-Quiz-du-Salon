"""Vérifie les règles de « Tous contre le roi » directement sur la classe Jeu (sans navigateur, fausse horloge).

Usage : python outils/test_roi.py
Cas : roi juste en premier ; équipe juste en premier (chaque membre reçoit tout) ; premier camp faux puis l'autre juste ;
les deux faux ; personne ne répond ; un coéquipier qui veut répondre après un autre est refusé. Plus : jamais avant
la manche 4, jamais à deux joueurs, jamais en finale. Règle du tiers : les max(1, n // 3) premières places forment le camp
des rois (self.rois est une liste), robots rois, égalités départagées au temps de réponse cumulé.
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
            if phase in ("question", "holdup_duel"):   # la question est d'abord seule (T_LECTURE) : on saute la lecture
                horloge[0] = max(horloge[0], jeu.t_choix)
            return
        horloge[0] += 0.2
        jeu.avancer()
    raise AssertionError("jamais arrivé en %s (bloqué en %s)" % (phase, jeu.phase))


def preparer(banques, n=4, points=(500, 300, 200, 100)):
    """Une partie lancée, arrêtée juste avant une manche « roi » forcée en manche 4."""
    jeu = server.Jeu(banques, memoire=False)
    jeu.config = {"manches": 6, "questions": 5, "explications": True}
    jetons = [jeu.rejoindre("J%d" % i, "")[0] for i in range(n)]
    assert jeu.lancer() is None
    ids = [jeu.jetons[t] for t in jetons]
    for jid, p in zip(ids, points):
        jeu.joueurs[jid]["points"] = p
    jeu.i_manche = 3                          # la manche 4
    jeu._intro("roi")
    return jeu, jetons, ids


def question(jeu, jetons, ids):
    """Choix du thème par le roi, puis la première question."""
    avancer_jusqua(jeu, "theme")
    assert jeu.decideur == jeu.rois[0] == ids[0] and jeu.rois == ids[:len(jeu.rois)], "c'est le roi (la première place) qui choisit le thème"
    assert jeu.repondre(jetons[1], 0) == "Ce n'est pas à vous de choisir."
    assert jeu.repondre(jetons[0], 0) is None
    avancer_jusqua(jeu, "question")
    return jeu.q["bonne"], [o["id"] for o in jeu.saisie["options"] if o["id"] != jeu.q["bonne"]][0]


def gains(jeu, ids):
    avancer_jusqua(jeu, "reveal")
    return [jeu.joueurs[i]["gain"] for i in ids], jeu.resultat


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()
    roi, eq1, eq2, eq3 = 0, 1, 2, 3
    G = lambda jeu: int(round(server.GAIN_ROI * jeu.mult() / 10.0)) * 10

    # 1. Le roi répond juste en premier : lui seul marque, l'équipe ne peut plus répondre.
    jeu, jt, ids = preparer(banques)
    bonne, fausse = question(jeu, jt, ids)
    assert jeu.etat(jt[eq1], "x")["moi"]["camp"] == "equipe" and jeu.etat(jt[roi], "x")["moi"]["camp"] == "roi"
    assert jeu.repondre(jt[roi], bonne) is None
    e = jeu.etat(jt[eq1], "x")
    assert e["moi"]["peut"] is False and "roi" in e["moi"]["pourquoi"], e["moi"]
    assert jeu.repondre(jt[eq1], bonne) == "Trop tard : le roi a été plus rapide !"
    g, res = gains(jeu, ids)
    assert g == [G(jeu), 0, 0, 0] and res["gagnant"] == "roi", (g, res)
    print("1. roi juste en premier : ok", g)

    # 2. L'équipe répond juste en premier : chaque membre reçoit les points entiers, même sans avoir touché son téléphone.
    jeu, jt, ids = preparer(banques)
    bonne, fausse = question(jeu, jt, ids)
    assert jeu.repondre(jt[eq2], bonne) is None
    assert jeu.repondre(jt[roi], bonne) == "Trop tard : l'équipe a été plus rapide !"
    g, res = gains(jeu, ids)
    assert g == [0, G(jeu), G(jeu), G(jeu)] and res["gagnant"] == "equipe", (g, res)
    assert jeu.joueurs[ids[eq1]]["stats"]["muet"] == 0       # pas « distrait » : un coéquipier a répondu
    print("2. équipe juste en premier : ok", g)

    # 3a. Le roi se trompe en premier, l'équipe répond juste ensuite (tranquillement, avant la fin du chrono).
    jeu, jt, ids = preparer(banques)
    bonne, fausse = question(jeu, jt, ids)
    assert jeu.repondre(jt[roi], fausse) is None
    e_roi, e_eq = jeu.etat(jt[roi], "x"), jeu.etat(jt[eq3], "x")
    assert e_roi["duel"]["camps"]["roi"]["hors_jeu"] and e_roi["moi"]["peut"] is False and "hors jeu" in e_roi["moi"]["pourquoi"]
    assert e_eq["moi"]["peut"] is True and e_eq["moi"]["info"]
    assert jeu.phase == "question" and jeu.fin - horloge[0] > 5   # le chrono continue
    horloge[0] += 8
    jeu.avancer()
    assert jeu.repondre(jt[eq3], bonne) is None
    g, res = gains(jeu, ids)
    assert g == [0, G(jeu), G(jeu), G(jeu)] and res["gagnant"] == "equipe", (g, res)
    print("3a. roi faux puis équipe juste : ok", g)

    # 3b. L'équipe se trompe en premier, le roi répond juste ensuite.
    jeu, jt, ids = preparer(banques)
    bonne, fausse = question(jeu, jt, ids)
    assert jeu.repondre(jt[eq1], fausse) is None
    e = jeu.etat(jt[eq2], "x")
    assert e["moi"]["peut"] is False and "raté" in e["moi"]["pourquoi"], e["moi"]
    assert jeu.repondre(jt[roi], bonne) is None
    g, res = gains(jeu, ids)
    assert g == [G(jeu), 0, 0, 0] and res["gagnant"] == "roi", (g, res)
    print("3b. équipe fausse puis roi juste : ok", g)

    # 4. Les deux camps se trompent : personne ne marque, et la question s'arrête tout de suite.
    jeu, jt, ids = preparer(banques)
    bonne, fausse = question(jeu, jt, ids)
    assert jeu.repondre(jt[roi], fausse) is None and jeu.repondre(jt[eq1], fausse) is None
    assert jeu.fin - horloge[0] <= server.T_COMPLET + 0.01
    g, res = gains(jeu, ids)
    assert g == [0, 0, 0, 0] and res["gagnant"] is None
    print("4. les deux faux : ok", g)

    # 5. Personne ne répond : personne ne marque, le chrono va au bout.
    jeu, jt, ids = preparer(banques)
    question(jeu, jt, ids)
    g, res = gains(jeu, ids)
    assert g == [0, 0, 0, 0] and res["gagnant"] is None
    assert all(jeu.joueurs[i]["stats"]["muet"] == 1 for i in ids)
    print("5. personne ne répond : ok", g)

    # 6. Un deuxième membre de l'équipe qui veut répondre après son coéquipier est refusé (même avec la bonne réponse).
    jeu, jt, ids = preparer(banques)
    bonne, fausse = question(jeu, jt, ids)
    assert jeu.repondre(jt[eq1], fausse) is None
    assert jeu.repondre(jt[eq2], bonne) == "Un coéquipier a déjà répondu pour l'équipe."
    assert jeu.repondre(jt[eq1], bonne) == "Réponse déjà validée."
    assert jeu.duel["camps"]["equipe"]["choix"] == fausse
    print("6. coéquipier refusé : ok")

    # 7. Jamais avant la manche 4, jamais à 2 joueurs, jamais en finale (la finale reste La Pesée).
    jeu = server.Jeu(banques, memoire=False)
    for i in range(3):
        jeu.rejoindre("J%d" % i, "")
    assert not jeu._jouable("roi", 3) and jeu._jouable("roi", 4)
    jeu2 = server.Jeu(banques, memoire=False)
    for i in range(2):
        jeu2.rejoindre("J%d" % i, "")
    assert not jeu2._jouable("roi", 6)
    assert jeu._plan()[-1] == "pesee" and "roi" not in jeu._plan()
    print("7. manche 4 au plus tôt, 3 joueurs au moins : ok")

    # 8. Règle du tiers : les k = max(1, n // 3) premières places forment le camp des rois (self.rois est une liste),
    # contre tous les autres ; toujours deux camps et une seule question. La première place choisit le thème ; dans
    # chaque camp la première réponse engage tout le camp ; chaque membre du camp gagnant reçoit tout.
    for n, k in ((3, 1), (5, 1), (6, 2), (8, 2), (9, 3), (12, 4), (20, 6)):
        jeu, jt, ids = preparer(banques, n=n, points=[100 * (n - i) for i in range(n)])
        assert server.n_defis(n) == k and jeu.rois == ids[:k], (n, jeu.rois)
    n = 9
    pts = [100 * (n - k) for k in range(n)]
    jeu, jt, ids = preparer(banques, n=n, points=pts)
    assert jeu.rois == ids[:3] and [jeu.camp(i) for i in ids[:4]] == ["roi", "roi", "roi", "equipe"], jeu.rois
    bonne, fausse = question(jeu, jt, ids)
    assert jeu.decideur == ids[0]
    e = jeu.etat(jt[1], "x")
    assert e["moi"]["camp"] == "roi" and e["manche"]["rois"] == ids[:3] and e["duel"]["rois"] == ids[:3]
    assert "premières places" in e["manche"]["regle"]
    assert jeu.etat(jt[5], "x")["moi"]["camp"] == "equipe"
    assert jeu.repondre(jt[2], bonne) is None                    # la 3e place répond pour toute la couronne
    assert jeu.repondre(jt[1], bonne) == "Un autre roi a déjà répondu pour la couronne."
    assert jeu.repondre(jt[7], bonne) == "Trop tard : les rois ont été plus rapides !"
    assert "couronne" in jeu.etat(jt[0], "x")["moi"]["pourquoi"]
    g, res = gains(jeu, ids)
    assert g == [G(jeu)] * 3 + [0] * (n - 3) and res["gagnant"] == "roi" and res["rois"] == ids[:3], (g, res)
    assert jeu.joueurs[ids[0]]["stats"]["muet"] == 0             # son camp a répondu : pas « distrait »
    print("8a. les rois justes en premier : les 3 marquent : ok")

    jeu, jt, ids = preparer(banques, n=n, points=pts)
    bonne, fausse = question(jeu, jt, ids)
    assert jeu.repondre(jt[0], fausse) is None                   # les rois se trompent : hors jeu, l'équipe a tout son temps
    e = jeu.etat(jt[8], "x")
    assert e["moi"]["peut"] and e["moi"]["info"].startswith("Les rois se sont trompés"), e["moi"]
    assert "hors jeu" in jeu.etat(jt[1], "x")["moi"]["pourquoi"]
    assert jeu.repondre(jt[8], bonne) is None
    g, res = gains(jeu, ids)
    assert g == [0] * 3 + [G(jeu)] * (n - 3) and res["gagnant"] == "equipe", g
    print("8b. les rois faux puis l'équipe juste : les %d membres marquent : ok" % (n - 3))

    # 9. Robots rois (9 joueurs, 3 rois) : un robot se tait si un humain est dans son camp ; rois 100 % robots : un seul joue.
    for robots_en_tete in (1, 3):
        jeu = server.Jeu(banques, memoire=False)
        jeu.config = {"manches": 6, "questions": 3, "explications": True}
        rob = [jeu.api_robot({"action": "ajouter", "niveau": "fort"})[1]["id"] for _ in range(3)]
        hum = [jeu.jetons[jeu.rejoindre("H%d" % i, "")[0]] for i in range(n - 3)]
        assert jeu.lancer() is None
        tete = rob[:robots_en_tete] + hum[:3 - robots_en_tete]
        for k, jid in enumerate(tete + [i for i in rob + hum if i not in tete]):
            jeu.joueurs[jid]["points"] = 5000 - 100 * k
        vus, vrai = set(), jeu._repondre

        def espion(j, v, vrai=vrai, vus=vus):
            err = vrai(j, v)
            if j["robot"] and err is None and jeu.phase == "question":
                vus.add(j["id"])
            return err
        jeu._repondre = espion
        jeu.i_manche = 3
        jeu._intro("roi")
        assert jeu.rois == tete
        avancer_jusqua(jeu, "scores", maxi=900)
        attendu = {min(rob)} if robots_en_tete == 3 else set()   # l'équipe (que des humains muets) ne joue jamais de robot
        assert vus == attendu, (robots_en_tete, vus, rob)
    print("9. robots rois : muets avec un humain dans le camp, un seul sinon : ok")

    # 10. Égalité de points : le plus rapide sur la partie (temps de réponse cumulé) passe devant, donc devient roi.
    jeu, jt, ids = preparer(banques, n=4, points=(500, 500, 200, 100))
    jeu.joueurs[ids[0]]["stats"]["t_cumul"] = 40.0
    jeu.joueurs[ids[1]]["stats"]["t_cumul"] = 25.0
    assert jeu.classement()[:2] == [ids[1], ids[0]]
    jeu._intro("roi")
    assert jeu.rois == [ids[1]]
    print("10. égalité départagée au temps cumulé : ok")
    print("Tous contre le roi : toutes les règles sont respectées.")


if __name__ == "__main__":
    main()
