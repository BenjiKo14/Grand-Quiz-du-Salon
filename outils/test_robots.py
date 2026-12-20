"""Vérifie les joueurs robots directement sur la classe Jeu (sans navigateur, fausse horloge).

Usage : python outils/test_robots.py
Cas : ajout et retrait par l'API interne (POST /api/robot), limite de 6 joueurs, refus hors de l'accueil ; le robot
apparaît dans l'état avec son niveau ; la pause n'attend pas les robots ; Le Menteur (jamais la vérité, jamais un doublon,
jamais son propre mensonge au vote) ; Tous contre le roi (un robot de l'équipe se tait quand un humain y est) ; et le
GARDE-FOU : dans CHAQUE manche de MANCHES, chaque robot répond (sinon : ajouter son comportement dans _plan_robot).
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


def avancer_jusqua(jeu, phases, maxi=900):
    phases = (phases,) if isinstance(phases, str) else phases
    for _ in range(int(maxi / 0.2)):
        if jeu.phase in phases:
            return
        horloge[0] += 0.2
        jeu.avancer()
    raise AssertionError("jamais arrivé en %s (bloqué en %s)" % (phases, jeu.phase))


def nouveau(banques, humains=1, robots=(), questions=3):
    jeu = server.Jeu(banques, memoire=False)
    jeu.config = {"manches": 6, "questions": questions, "explications": True}
    jetons = [jeu.rejoindre("H%d" % i, "")[0] for i in range(humains)]
    ids = [jeu.api_robot({"action": "ajouter", "niveau": n})[1]["id"] for n in robots]
    return jeu, jetons, ids


def espionner(jeu):
    """Note chaque réponse ACCEPTÉE d'un robot : (id, phase, type de manche)."""
    essais, vrai = [], jeu._repondre

    def _repondre(j, v):
        phase, type_, err = jeu.phase, jeu.type, vrai(j, v)
        if j["robot"] and err is None:
            essais.append((j["id"], phase, type_))
        return err
    jeu._repondre = _repondre
    return essais


def jouer_manche(jeu, type_):
    """Lance directement la manche type_ (après le générique) et la joue jusqu'au classement."""
    jeu.i_manche = 1
    jeu._intro(type_)
    avancer_jusqua(jeu, ("vedette", "scores", "prix"), maxi=3600)


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()

    # 1. Ajout et retrait par l'API interne ; le robot est dans l'état envoyé aux écrans.
    jeu, jt, ids = nouveau(banques, humains=1, robots=("nul", "moyen", "fort"))
    e = jeu.etat(jt[0], "x")
    robots = {j["id"]: j["robot"] for j in e["joueurs"]}
    assert robots == {jeu.jetons[jt[0]]: None, ids[0]: "nul", ids[1]: "moyen", ids[2]: "fort"}, robots
    noms = [jeu.joueurs[i]["nom"] for i in ids]
    assert all(n in server.NOMS_ROBOTS for n in noms) and len(set(noms)) == 3, noms
    assert len({j["avatar"] for j in jeu.joueurs.values()}) == 4 and all(j["couleur"] in server.COULEURS for j in jeu.joueurs.values())
    assert jeu.api_robot({"action": "ajouter", "niveau": "génie"})[0] == "Niveau de robot inconnu."
    assert jeu.api_robot({"action": "danser"})[0] == "Action inconnue."
    assert jeu.api_robot({"action": "retirer", "id": jeu.jetons[jt[0]]})[0] == "Robot inconnu."   # un humain : non
    assert jeu.api_robot({"action": "retirer", "id": 999})[0] == "Robot inconnu."
    assert jeu.api_robot({"action": "retirer", "id": str(ids[1])}) == (None, {})
    assert ids[1] not in jeu.joueurs and len(jeu.joueurs) == 3
    print("1. ajout et retrait : ok")

    # 2. Limite de 6 joueurs, humains et robots ensemble.
    jeu, jt, ids = nouveau(banques, humains=1, robots=("fort",) * 5)
    assert len(jeu.joueurs) == server.MAX_JOUEURS
    assert jeu.api_robot({"action": "ajouter", "niveau": "nul"})[0] == "La partie est complète (6 joueurs)."
    assert jeu.rejoindre("Tard", "")[1] == "La partie est complète (6 joueurs)."
    print("2. limite de 6 joueurs : ok")

    # 3. Hors de l'accueil : ni ajout ni retrait.
    assert jeu.lancer() is None
    assert jeu.api_robot({"action": "ajouter", "niveau": "nul"})[0] == "On n'ajoute pas de robot en pleine émission !"
    assert jeu.api_robot({"action": "retirer", "id": ids[0]})[0] == "On ne retire personne en pleine émission !"
    assert len(jeu.joueurs) == 6
    print("3. refus hors de l'accueil : ok")

    # 4. La pause n'attend jamais un robot ; elle attend toujours les humains.
    jeu._pause()
    horloge[0] += 5
    jeu.avancer()
    assert jeu.phase == "pause"
    assert jeu.repondre(jt[0], "ok") is None
    horloge[0] += 0.5
    jeu.avancer()
    assert jeu.phase != "pause", jeu.phase
    print("4. pause : ok")

    # 5. Le Menteur : mensonges des robots tous différents, jamais la vérité ni un leurre ; au vote, jamais le sien.
    q = {"q": "Question de test ?", "vrai": "La vérité", "leurres": ["Leurre un", "Leurre deux", "Leurre trois"],
         "mensonges_robot": ["la vérité", "Leurre un", "Mensonge A", "Mensonge B", "mensonge a", "Mensonge C"]}
    for essai in range(40):
        jeu, jt, ids = nouveau(dict(banques, menteur=[q]), humains=1, robots=("fort", "moyen", "nul", "fort"))
        assert jeu.lancer() is None
        jeu.i_manche, jeu.type = 1, "menteur"
        jeu._question()
        assert jeu.phase == "ecrire"
        if essai % 2:                          # un humain écrit tout de suite un des mensonges prévus pour les robots
            assert jeu.repondre(jt[0], "Mensonge B") is None
        avancer_jusqua(jeu, "annonce")
        m = [jeu.joueurs[i]["mensonge"] for i in ids]
        # 3 mensonges propres (2 si l'humain a déjà pris « Mensonge B »), puis les leurres en partant du dernier
        assert all(m) and len({server.normaliser(x) for x in m}) == 4, m
        assert all(server.normaliser(x) not in ("laverite", "mensongeb" if essai % 2 else "-") for x in m), m
        assert sum(server.normaliser(x) in ("leurreun", "leurredeux", "leurretrois") for x in m) == 1 + essai % 2, m
        assert "Leurre trois" in m, m          # repli sur les leurres : on part du dernier
        essais = espionner(jeu)
        avancer_jusqua(jeu, "reveal")
        textes = [server.normaliser(o["texte"]) for o in jeu.q["options"]]
        assert len(textes) == len(set(textes)), textes                       # aucun doublon affiché
        for i in ids:
            r = jeu.joueurs[i]["reponse"]
            assert r is not None and i not in jeu.q["options"][r]["auteurs"], (i, r)
        assert {x[0] for x in essais} == set(ids)
    # Sans mensonges_robot : les leurres ; sans rien d'utilisable : le robot n'écrit pas.
    for leurres, attendu in ((["Alpha", "Bêta"], {"Bêta", "Alpha"}), (["La vérité", "la Vérité !"], set())):
        q2 = {"q": "Autre ?", "vrai": "La vérité", "leurres": leurres}
        jeu, jt, ids = nouveau(dict(banques, menteur=[q2]), humains=1, robots=("fort", "nul", "moyen"))
        assert jeu.lancer() is None
        jeu.i_manche, jeu.type = 1, "menteur"
        jeu._question()
        avancer_jusqua(jeu, "annonce")
        m = {jeu.joueurs[i]["mensonge"] for i in ids} - {None}
        assert m == attendu, m
    print("5. Le Menteur sans doublon : ok")

    # 6. Tous contre le roi : un robot de l'équipe se tait quand un humain y est ; le robot roi répond.
    for _ in range(10):
        jeu, jt, ids = nouveau(banques, humains=1, robots=("fort", "nul", "moyen"), questions=4)
        assert jeu.lancer() is None
        jeu.joueurs[ids[0]]["points"] = 1000                    # le robot fort est roi
        essais = espionner(jeu)
        jouer_manche(jeu, "roi")
        assert jeu.roi == ids[0]
        assert {x[0] for x in essais if x[1] == "question"} == {ids[0]}, essais
        assert any(x[1] == "theme" and x[0] == ids[0] for x in essais)     # le robot roi choisit le thème
    # Équipe sans humain : un seul robot joue pour elle. Roi humain qui ne répond jamais : la manche va au bout.
    jeu, jt, ids = nouveau(banques, humains=1, robots=("fort", "nul", "moyen"), questions=3)
    assert jeu.lancer() is None
    jeu.joueurs[jeu.jetons[jt[0]]]["points"] = 1000
    essais = espionner(jeu)
    jouer_manche(jeu, "roi")
    assert {x[0] for x in essais if x[1] == "question"} == {min(ids)}, essais
    print("6. Tous contre le roi : ok")

    # 7. Le Hold-up : un robot en dernière place braque (le fort vise la première place, le nul au hasard) et joue le
    # duel ; un robot peut aussi être la cible. Le jeu n'attend pas le robot quand l'humain du duel a joué.
    vises = {"fort": set(), "nul": set()}
    for essai in range(30):
        niveau = "fort" if essai % 2 else "nul"
        jeu, jt, ids = nouveau(banques, humains=1, robots=("moyen", "moyen", niveau), questions=3)
        assert jeu.lancer() is None
        humain = jeu.jetons[jt[0]]
        for jid, p in zip([humain] + ids, (500, 300, 200, 100)):   # le robot testé est dernier
            jeu.joueurs[jid]["points"] = p
        jeu.i_manche, jeu.type, jeu.holdup_apres = 1, "qcm", 1
        jeu.points_debut_manche = {i: j["points"] for i, j in jeu.joueurs.items()}
        jeu._phase("scores", server.T_SCORES)
        essais = espionner(jeu)
        avancer_jusqua(jeu, "holdup_cible")
        assert jeu.holdup["braqueur"] == ids[2]
        debut = horloge[0]
        avancer_jusqua(jeu, "holdup_duel")
        h = jeu.holdup
        assert not h["auto"] and horloge[0] - debut <= server.T_ROBOT_RAPIDE[1] + server.T_HOLDUP_CHOISI + 0.5
        vises[niveau].add(h["cible"] == humain)       # la première place est l'humain
        if h["cible"] == humain:               # l'humain joue tout de suite : le robot se dépêche
            assert jeu.repondre(jt[0], h["q"]["options"][0]["id"]) is None
            debut = horloge[0]
            avancer_jusqua(jeu, "holdup_verdict")
            assert horloge[0] - debut <= 1.5 + server.T_COMPLET + 0.5, horloge[0] - debut
        else:                                  # robot contre robot : les deux répondent
            avancer_jusqua(jeu, "holdup_verdict")
            assert set(h["reponses"]) == {ids[2], h["cible"]}, h["reponses"]
        assert ids[2] in h["reponses"] and (ids[2], "holdup_duel", "qcm") in essais
    assert vises["fort"] == {True}, vises      # le fort vise toujours la première place
    assert vises["nul"] == {True, False}, vises    # le nul vise au hasard (un robot est donc parfois la cible)
    print("7. Le Hold-up avec un robot braqueur et un robot cible : ok")

    # 8. GARDE-FOU : dans chaque manche de MANCHES, chaque robot répond au moins une fois (robots « sûrs » : ils savent
    # tout et trouvent au premier indice, pour que le test ne dépende pas du hasard).
    sur = dict(server.ROBOTS["fort"], sait=1.0, tiroir=(1.0, 0, 0, 0))
    server.ROBOTS["sur"] = sur
    try:
        for type_ in server.MANCHES:
            if type_ not in banques:
                continue
            n = 4 if server.MANCHES[type_].get("pair") else 3          # En duo : un nombre pair de joueurs
            jeu, jt, ids = nouveau(banques, humains=0, robots=("sur",) * n, questions=2)
            assert jeu.lancer() is None
            essais = espionner(jeu)
            jouer_manche(jeu, type_)
            repondu = {x[0] for x in essais if x[1] in ("question", "ecrire")}
            # Tous contre le roi : un camp qui sait tout gagne la question et l'autre est refusé (« Trop tard ») ;
            # il suffit qu'un des deux robots qui jouent (le roi, ou le robot qui répond pour l'équipe) soit accepté.
            muets = set(ids) - repondu if type_ != "roi" else (set() if repondu else {"roi"})
            assert not muets, ("La manche %s n'a pas de comportement robot : voir ROBOTS / _plan_robot dans server.py"
                               % type_)
    finally:
        del server.ROBOTS["sur"]
    print("8. garde-fou : les robots jouent dans les %d manches : ok" % len(server.MANCHES))
    print("Les robots : toutes les règles sont respectées.")


if __name__ == "__main__":
    random.seed(7)
    main()
