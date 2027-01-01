"""Vérifie les joueurs robots directement sur la classe Jeu (sans navigateur, fausse horloge).

Usage : python outils/test_robots.py
Cas : ajout et retrait par l'API interne (POST /api/robot), limites (4 robots, 20 joueurs, paires avatar + couleur et noms
uniques), refus hors de l'accueil ; le robot
apparaît dans l'état avec son niveau ; la pause n'attend pas les robots ; Le Menteur (jamais la vérité, jamais un doublon,
jamais son propre mensonge au vote) ; Tous contre le roi (un robot de l'équipe se tait quand un humain y est) ; et le
GARDE-FOU : dans CHAQUE manche de MANCHES, chaque robot répond (sinon : ajouter son comportement dans _plan_robot).
Grand groupe : chaque manche à 8, 12 et 20 joueurs (4 robots + faux joueurs), Le Hold-up en duels parallèles (n // 3).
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

    # 2. Limites : MAX_ROBOTS robots, MAX_JOUEURS joueurs, humains et robots ensemble. Avatar + couleur : jamais deux pareils.
    jeu, jt, ids = nouveau(banques, humains=1, robots=("fort",) * server.MAX_ROBOTS)
    assert jeu.api_robot({"action": "ajouter", "niveau": "nul"})[0] == "Pas plus de %d robots." % server.MAX_ROBOTS
    for i in range(server.MAX_JOUEURS - len(jeu.joueurs)):
        assert jeu.rejoindre("Lou", "", avatar=i % 3)[1] is None
    assert len(jeu.joueurs) == server.MAX_JOUEURS
    assert jeu.rejoindre("Tard", "")[1] == "La partie est complète (%d joueurs)." % server.MAX_JOUEURS
    paires = [(j["avatar"], j["couleur"]) for j in jeu.joueurs.values()]
    assert len(set(paires)) == len(paires) and all(c in server.COULEURS for _, c in paires), paires
    noms = [j["nom"] for j in jeu.joueurs.values()]
    assert len({n.lower() for n in noms}) == len(noms) and "Lou 2" in noms, noms   # noms uniques (suffixe chiffre)
    assert len({a for a, _ in paires}) == len(paires), paires     # autant d'avatars que de joueurs : tous différents
    # les 8 premiers ont chacun leur couleur ; un avatar pris est donné au suivant libre, et refusé à qui veut en changer
    assert server.N_AVATARS >= server.MAX_JOUEURS
    j8 = server.Jeu(banques, memoire=False)
    for i in range(8):
        j8.rejoindre("P%d" % i, "", avatar=0)
    assert len({j["couleur"] for j in j8.joueurs.values()}) == 8
    assert [j["avatar"] for j in j8.joueurs.values()] == list(range(8))
    tj = j8.rejoindre("P9", "", avatar=15)[0]
    assert j8.joueurs[j8.jetons[tj]]["avatar"] == 15
    assert j8.rejoindre("", tj, avatar=0)[1] == "Cet avatar est déjà pris."
    assert j8.rejoindre("", tj, avatar=19)[1] is None and j8.joueurs[j8.jetons[tj]]["avatar"] == 19
    # 20 joueurs qui veulent tous le même avatar : 20 avatars différents, chacun avec une couleur
    j20 = server.Jeu(banques, memoire=False)
    for i in range(server.MAX_JOUEURS):
        j20.rejoindre("Q%d" % i, "", avatar=3)
    assert sorted(j["avatar"] for j in j20.joueurs.values()) == list(range(server.MAX_JOUEURS))
    assert all(j["couleur"] in server.COULEURS for j in j20.joueurs.values())
    print("2. limites (%d robots, %d joueurs), paires avatar + couleur uniques : ok" % (server.MAX_ROBOTS, server.MAX_JOUEURS))

    # 3. Hors de l'accueil : ni ajout ni retrait.
    jeu, jt, ids = nouveau(banques, humains=1, robots=("fort",) * 4)
    assert jeu.lancer() is None
    assert jeu.api_robot({"action": "ajouter", "niveau": "nul"})[0] == "On n'ajoute pas de robot en pleine émission !"
    assert jeu.api_robot({"action": "retirer", "id": ids[0]})[0] == "On ne retire personne en pleine émission !"
    assert len(jeu.joueurs) == 5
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
        assert jeu.rois == [ids[0]]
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
    # duel ; un robot peut aussi être la cible. Quand l'humain du duel a joué, le robot garde son rythme (jamais pressé).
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
        if h["cible"] == humain:               # l'humain joue dès l'apparition des choix : le robot ne se dépêche pas
            horloge[0] = max(horloge[0], jeu.t_choix)
            prevue = min(a[0] for a in jeu.actions_robots if a[1] == ids[2])
            assert jeu.repondre(jt[0], h["q"]["options"][0]["id"]) is None
            avancer_jusqua(jeu, "holdup_verdict")
            assert horloge[0] >= prevue and horloge[0] - prevue <= server.T_COMPLET + 0.5, (horloge[0], prevue)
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

    # 9. Grand groupe : chaque manche à 8, 12 et 20 joueurs (4 robots + faux joueurs qui répondent au hasard).
    server.ROBOTS["sur"] = sur
    try:
        for n in (8, 12, 20):
            for type_ in server.MANCHES:
                if type_ in banques:
                    grand_groupe(banques, n, type_)
            print("9. les %d manches à %d joueurs (4 robots) : ok" % (len(server.MANCHES), n))
    finally:
        del server.ROBOTS["sur"]

    # 10. Le Hold-up, règle du tiers : les k = max(1, n // 3) dernières places braquent chacune (robots compris), cibles
    # distinctes, une question par duel ; les robots braqueurs choisissent une cible libre et jouent leur propre question.
    for n in (5, 8, 12, 20):
        for essai in range(6):
            jeu, jt, ids = nouveau(banques, humains=n - 4, robots=("fort", "nul", "moyen", "fort"), questions=3)
            assert jeu.lancer() is None
            ordre = list(jeu.joueurs)
            random.shuffle(ordre)
            for k, jid in enumerate(ordre):
                jeu.joueurs[jid]["points"] = 3000 - 100 * k
            jeu.i_manche, jeu.type, jeu.holdup_apres = 1, "qcm", 1
            jeu.points_debut_manche = {i: j["points"] for i, j in jeu.joueurs.items()}
            jeu._phase("scores", server.T_SCORES)
            avancer_jusqua(jeu, "holdup_cible")
            bande = [d["braqueur"] for d in jeu.holdup["duels"]]
            assert bande == list(reversed(jeu.classement()))[:server.n_defis(n)], bande
            assert jeu.holdup["braqueur"] == bande[0] == jeu.classement()[-1]
            e = jeu.etat(jt[0], "x")["holdup"]
            assert len(e["duels"]) == len(bande) and not set(bande) & {o["id"] for o in e["options"]}
            humains_b = [b for b in bande if not jeu.joueurs[b]["robot"]]
            for k, b in enumerate(humains_b):                # les humains de la bande visent ; les robots visent seuls
                jet = next(t for t, i in jeu.jetons.items() if i == b)
                autre = [i for i in bande if i != b]
                if autre:
                    assert jeu.repondre(jet, autre[0]) == "Choix inconnu."    # pas un autre braqueur
                if k == 1:
                    continue                                  # celui-là laisse filer le chrono : la meilleure place libre
                libre = next(i for i in ordre if i not in jeu._holdup_joueurs())
                deja = jeu._holdup_cibles()
                if deja:
                    assert jeu.repondre(jet, deja[0]) == "Cette cible est déjà visée : choisissez quelqu'un d'autre."
                assert jeu.repondre(jet, libre) is None
            avancer_jusqua(jeu, "holdup_duel")
            horloge[0] = max(horloge[0], jeu.t_choix)         # la question est d'abord seule (T_LECTURE)
            h = jeu.holdup
            cibles = [d["cible"] for d in h["duels"]]
            assert None not in cibles and len(set(cibles)) == len(cibles) and not set(cibles) & set(bande), (cibles, bande)
            qs = [d["q"]["empreinte"] for d in h["duels"]]
            assert len(set(qs)) == len(qs), "une question différente par duel"
            total = sum(j["points"] for j in jeu.joueurs.values())
            for b in jeu._holdup_joueurs():                   # les humains des duels répondent à LEUR question
                if not jeu.joueurs[b]["robot"]:
                    jet = next(t for t, i in jeu.jetons.items() if i == b)
                    q = jeu.etat(jet, "x")["holdup"]["question"]
                    assert q["texte"] == jeu._duel_holdup(b)["q"]["texte"]
                    assert jeu.repondre(jet, random.choice(q["options"])["id"]) is None
            dehors = [t for t, i in jeu.jetons.items() if i not in jeu._holdup_joueurs()]
            if dehors:
                assert jeu.repondre(dehors[0], 0) == "Ce n'est pas à vous de jouer : regardez le duel !"
                assert (jeu.etat(dehors[0], "x")["holdup"]["question"] is None) == (len(bande) > 1)
            assert (jeu.etat(None, "x")["holdup"]["question"] is None) == (len(bande) > 1)   # télé : pas de question à plusieurs
            avancer_jusqua(jeu, "holdup_verdict")
            robots_b = [d for d in h["duels"] if jeu.joueurs[d["braqueur"]]["robot"]]
            assert all(d["braqueur"] in h["reponses"] for d in robots_b), "un robot braqueur n'a pas joué son duel"
            assert sum(j["points"] for j in jeu.joueurs.values()) == total, "le butin change seulement de poche"
            assert h["succes"] == h["duels"][0]["succes"] and all(d["succes"] in (True, False) for d in h["duels"])
            assert all((d["butin"] > 0) == d["succes"] or jeu.joueurs[d["cible"]]["points"] == 0 for d in h["duels"])
            avancer_jusqua(jeu, "pause")
    print("10. Le Hold-up en duels parallèles (règle du tiers), robots compris : ok")
    # 11. Les robots ne se dépêchent pas quand tous les humains ont répondu (21 décembre 2026) : chacun répond à
    # l'heure qu'il avait prévue, et la question ne s'abrège qu'ensuite.
    jeu, jt, ids = nouveau(banques, humains=1, robots=("nul", "moyen"), questions=2)
    assert jeu.lancer() is None
    jeu.i_manche = 1
    jeu._intro("qcm")
    avancer_jusqua(jeu, "question")
    horloge[0] = max(horloge[0], jeu.t_choix)
    plans = {a[1]: a[0] for a in jeu.actions_robots}
    assert set(plans) == set(ids)
    quand = {}
    vrai = jeu._repondre
    jeu._repondre = lambda j, v: (quand.setdefault(j["id"], horloge[0]), vrai(j, v))[1]
    assert jeu.repondre(jt[0], jeu.saisie["options"][0]["id"]) is None
    avancer_jusqua(jeu, "reveal")
    for i in ids:
        assert quand[i] >= plans[i] - 0.01, (quand[i], plans[i])
    assert horloge[0] - max(plans.values()) <= server.T_COMPLET + 0.5
    print("11. robots jamais pressés par les humains : ok")

    # 12. « Qui dans le salon ? » : les robots ne comptent pas, il faut 3 humains.
    for humains, robots, ok in ((2, ("fort",) * 4, False), (3, (), True), (3, ("nul",), True), (1, ("fort",) * 4, False),
                               (8, (), True), (4, ("nul",) * 4, True), (9, (), False), (5, ("nul",) * 4, False), (20, (), False)):
        jeu, jt, ids = nouveau(banques, humains=humains, robots=robots)
        assert jeu._jouable("qui", 2) is ok, (humains, robots)
    print("12. Qui dans le salon : 3 humains au moins (robots non comptés), 8 joueurs au plus : ok")
    print("Les robots : toutes les règles sont respectées.")


def grand_groupe(banques, n, type_):
    """Une manche de 2 questions à n joueurs : 4 robots « sûrs » + n - 4 faux joueurs qui répondent au hasard (parfois pas).
    Contrôles : les robots jouent, l'état se fabrique pour chacun, Qui dans le salon ? propose tous les noms, Le Menteur affiche au
    plus 5 mensonges (jamais le sien sur son téléphone), les 3 plus rapides sont bien triés."""
    jeu, jt, ids = nouveau(banques, humains=n - 4, robots=("sur",) * 4, questions=2)
    assert len(jeu.joueurs) == n and jeu.lancer() is None
    essais = espionner(jeu)
    jeu.i_manche = 3
    jeu._intro(type_)
    vu = None
    for _ in range(int(3600 / 0.4)):
        if jeu.phase in ("vedette", "scores", "prix"):
            break
        horloge[0] += 0.4
        jeu.avancer()
        cle = (jeu.phase, jeu.i_q)
        etats = [jeu.etat(t, "x") for t in jt[:3]]
        if jeu.phase in ("question", "ecrire", "theme") and random.random() < 0.3:
            s = jeu.saisie
            for t in jt:
                if random.random() < 0.3:
                    continue
                if jeu.phase == "theme":
                    v = 0
                elif s["type"] == "nombre":
                    v = random.choice([3, 50, 1200])
                elif s["type"] == "texte":
                    v = "Mensonge %s" % t[:4] if not s.get("tiroir") else jeu.q["brut"]["reponse"]
                elif s["type"] == "course":          # Paillettes : le doigt se pose ou se lève, au hasard
                    v = random.choice(["appui", "lache"])
                elif s["type"] == "ordre":
                    v = random.sample([o["id"] for o in s["options"]], 4)
                else:
                    v = random.choice((jeu.etat(t, "x")["saisie"] if type_ == "solo" else s)["options"])["id"]
                jeu.repondre(t, v)
        if cle == vu:
            continue
        vu = cle
        if jeu.phase == "question" and type_ == "qui":
            assert sorted(o["id"] for o in jeu.saisie["options"]) == sorted(jeu.joueurs), n
        if jeu.phase == "question" and type_ == "menteur":
            mensonges = [o for o in jeu.q["options"] if not o["vrai"]]
            ecrits = len({server.normaliser(j["mensonge"]) for j in jeu.joueurs.values() if j["mensonge"]})
            if n > server.SEUIL_MENTEUR:
                assert len(mensonges) <= max(server.MENSONGES_MAX, 3) and len(mensonges) <= max(ecrits, 3), (len(mensonges), ecrits)
            for t in jt:
                e = jeu.etat(t, "x")
                if e["moi"]["interdit"] is not None:
                    assert e["moi"]["cacher"] == (n > server.SEUIL_MENTEUR)
        if jeu.phase == "reveal":
            r = jeu.resultat["rapides"]
            assert len(r) <= 3 and [x["t"] for x in r] == sorted(x["t"] for x in r) and all(x["gain"] > 0 for x in r), r
            if type_ == "menteur" and jeu.q.get("ecartes"):
                for a in jeu.q["ecartes"]:                    # un mensonge non tiré ne rapporte rien à son auteur
                    assert jeu.joueurs[a]["reponse"] == jeu.q["bonne"] or jeu.joueurs[a]["gain"] == 0
    assert jeu.phase in ("vedette", "scores", "prix"), (type_, jeu.phase)
    repondu = {x[0] for x in essais if x[1] in ("question", "ecrire")}
    if type_ == "roi":                                       # robots muets quand un humain est dans leur camp
        assert all(not any(not jeu.joueurs[i]["robot"] for i in jeu.joueurs if jeu.camp(i) == jeu.camp(r)) for r in repondu)
    elif type_ not in ("tiroir",):
        assert set(ids) <= repondu, ("manche %s à %d joueurs : un robot n'a pas joué" % (type_, n), set(ids) - repondu)
    e = jeu.etat(jt[0], "x")
    assert e["scene"] and len(e["scene"]) == (n if n <= server.PALIER_SALON else server.SUR_SCENE)
    assert e["moi"]["rang"] == jeu.classement().index(jeu.jetons[jt[0]]) + 1


if __name__ == "__main__":
    random.seed(7)
    main()
