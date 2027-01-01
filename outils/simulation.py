"""Joue des parties entières sans navigateur, avec une fausse horloge, pour vérifier l'enchaînement des étapes.

Usage : python outils/simulation.py [nombre de parties par configuration] [grand]   (grand : seulement 8, 12 et 20 joueurs)
Contrôle : toutes les étapes s'enchaînent jusqu'à « final », chaque question est annoncée, « Qui dans le salon ? »
n'est jamais proposé à deux joueurs, « Tous contre le roi » jamais à deux, jamais avant la manche 4 ni en finale, les points montent de manche en manche, la remise des prix a lieu.
Plus ou moins : la bonne proposition suit l'ordre d'affichage tiré au sort, gains de 20 à 180 × mult (POINTS_RAPIDE) ou 0.
Chronologie express : barème vérifié, mélange jamais déjà dans le bon ordre.
En duo : seulement à nombre pair de joueurs (4 au moins), paires figées (1re + dernière…), les deux membres gagnent autant.
Le Tiroir à indices ne révèle rien avant la fin de la question et paie selon l'indice affiché à la validation.
Le Hold-up : au plus une fois par partie, à 3 joueurs et 4 manches au moins, jamais après la première manche ni juste avant
la finale, braqueur = dernière place, points conservés (le butin passe de la cible au braqueur), puis la pause.
Grand groupe : 8, 12 et 20 joueurs (4 robots + faux joueurs) : scène, Qui à 4 noms, Menteur à 5 mensonges, rois et braqueurs selon la règle du tiers (n // 3),
duels parallèles, prix spéciaux limités, les 3 plus rapides.
Temps de lecture : T_LECTURE (2 à 3,5 s) pour les manches de server.LECTURE, aucun ailleurs ; personne ne répond avant
l'apparition des propositions (t_choix).
Joueurs robots (2 humains + 1 robot de chaque niveau, puis 1 humain + 4 robots) : le jeu ne les attend jamais (question
abrégée dès que les humains ont répondu, pause, vote, thème, cible du Hold-up), chaque robot répond dans chaque type de
manche, et sur l'ensemble les robots forts marquent nettement plus que les nuls.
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
SURPRISES = []        # les surprises (course, image floue) : (type, joueurs, manches) de chaque partie où il y en a une
HOLDUPS = []          # Le Hold-up : (joueurs, manches, réussi ou non) pour chaque braquage simulé
POINTS_ROBOTS = {}    # niveau -> points de fin de partie de chaque robot simulé
REPONSES_ROBOTS = {}  # (niveau, type de manche) -> nombre de réponses (sert au Tiroir, où un robot peut se taire)
MARGE = 0.8           # tolérance (secondes) due au pas de la fausse horloge


def partie(n_joueurs, manches, questions, banques, robots=()):
    """n_joueurs humains simulés, plus un robot par niveau de « robots »."""
    jeu = server.Jeu(banques, memoire=False)
    jeu.config = {"manches": manches, "questions": questions, "explications": True}
    jeu.plan = jeu._plan()
    jetons = [jeu.rejoindre("J%d" % i, "")[0] for i in range(n_joueurs)]
    for niveau in robots:
        assert jeu.api_robot({"action": "ajouter", "niveau": niveau})[0] is None
    ids_robots = [i for i, j in jeu.joueurs.items() if j["robot"]]
    humains = [j for j in jeu.joueurs.values() if not j["robot"]]
    repondu = {}          # (id du robot, type de manche) : le robot a répondu au moins une fois
    attente = None        # (phase, heure) depuis laquelle plus aucun humain n'est attendu
    n_joueurs += len(robots)
    assert jeu.lancer() is None
    phases, t0, prec, types, mults = [], horloge[0], None, [], []
    total_avant = None
    while jeu.phase != "final":
        horloge[0] += 0.4
        jeu.avancer()
        e = jeu.etat(jetons[0], "x")           # l'état doit toujours pouvoir être fabriqué
        cle = (jeu.phase, jeu.i_manche, jeu.i_q, (jeu.annonce or {}).get("genre") if jeu.phase == "annonce" else None)
        if ids_robots:
            # Les robots prennent leur temps (jamais pressés par les humains), mais dès que plus personne n'est attendu
            # (humains répondus, plus aucun robot qui réfléchit), la phase finit vite.
            ph = jeu.phase
            libre = None
            if ph in ("vote", "ecrire") or (ph == "question" and jeu.type not in ("roi", "paillettes")):
                libre = all(j["reponse"] is not None for j in humains) and not jeu.actions_robots and server.T_COMPLET
            elif ph == "holdup_duel":                       # tous les duels ont joué
                libre = all(i in jeu.holdup["reponses"] for i in jeu._holdup_joueurs()) and server.T_COMPLET
            elif ph == "pause":
                libre = all(j["id"] in jeu.prets for j in humains) and 1.2
            elif ph == "theme" and jeu.decideur in ids_robots:
                libre = server.T_ROBOT_RAPIDE[1] + server.duree_voix("theme.choisi", 2.5) + server.APRES_VOIX   # (sans télé : pas de voix_finie)
            elif ph == "holdup_cible" and all(b in ids_robots for b in jeu._holdup_braqueurs()):
                libre = server.T_ROBOT_RAPIDE[1] + server.T_HOLDUP_CHOISI
            if libre:
                tour = jeu.solo["tour"] if jeu.solo else 0      # Chacun son thème : une phase « theme » par joueur
                attente = attente if attente and attente[0] == (ph, jeu.i_manche, jeu.i_q, tour) else ((ph, jeu.i_manche, jeu.i_q, tour), horloge[0], libre)
                assert horloge[0] - attente[1] <= attente[2] + MARGE, "le jeu attend un robot en %s (%s)" % (ph, jeu.type)
            if jeu.phase == "reveal" and cle != prec:
                for i in ids_robots:
                    j = jeu.joueurs[i]
                    if j["reponse"] is not None or (jeu.type == "tiroir" and i in jeu.q["reponses"]):
                        repondu[(i, jeu.type)] = True
                        cle_n = (j["robot"], jeu.type)
                        REPONSES_ROBOTS[cle_n] = REPONSES_ROBOTS.get(cle_n, 0) + 1
                    if jeu.type == "roi":
                        camp = [x for x in jeu.joueurs.values() if jeu.camp(x["id"]) == jeu.camp(i)]
                        if any(not x["robot"] for x in camp):
                            assert j["reponse"] is None, "un robot a répondu alors qu'un humain est dans son camp"
                        # il se tait exprès (il laisse les humains, ou un autre robot, répondre pour son camp),
                        # ou il a été devancé : l'autre camp a trouvé, ou un coéquipier a répondu
                        d = jeu.duel
                        if any(not x["robot"] for x in camp) or i != min(x["id"] for x in camp):
                            repondu[(i, jeu.type)] = True
                        if d["gagnant"] or d["camps"][jeu.camp(i)]["par"] is not None:
                            repondu[(i, jeu.type)] = True
        if cle != prec:
            if jeu.phase in ("question", "ecrire"):
                assert prec[0] == "annonce", "question non annoncée : %s après %s" % (cle, prec)
            if jeu.phase == "intro" and jeu.surprise:  # une surprise : chacune une fois au plus, jamais là où tombe le Hold-up
                assert jeu.type in server.SURPRISES and prec[0] == "scores" and "surprise." + jeu.type not in phases and not jeu.finale(), (prec, phases)
                assert jeu.i_manche != jeu.holdup_apres
                phases.append("surprise." + jeu.type)
                SURPRISES.append((jeu.type, n_joueurs, manches))
            elif jeu.phase == "intro":
                assert jeu.type not in server.SURPRISES
                types.append(jeu.type)
                mults.append(jeu.mult())
                assert n_joueurs >= server.MANCHES[jeu.type].get("min_joueurs", 2), "%s à %d joueurs" % (jeu.type, n_joueurs)
                assert jeu.i_manche + 1 >= server.MANCHES[jeu.type].get("min_manche", 1), "%s en manche %d" % (jeu.type, jeu.i_manche + 1)
                if jeu.type == "roi":
                    k = server.n_defis(n_joueurs)       # règle du tiers : max(1, n // 3) rois
                    assert not jeu.finale() and jeu.rois == jeu.classement()[:k], (jeu.rois, k)
                if jeu.type == "duo":                 # En duo : nombre pair, 1re avec dernière, 2e avec avant-dernière…
                    c = jeu.classement()
                    assert n_joueurs % 2 == 0 and jeu.duos == [[c[k], c[-1 - k]] for k in range(n_joueurs // 2)], jeu.duos
            if jeu.phase == "vote":
                assert all("sous" in o for o in e["saisie"]["options"]) and (not e["vote"]["double"] or n_joueurs >= 3)
                # la voix du dernier ne compte double qu'à un seul vote par partie
                assert not e["vote"]["double"] or jeu.i_manche == jeu.vote_double
                assert all(n_joueurs >= server.MANCHES[t].get("min_joueurs", 2) for t in jeu.vote["candidats"])
                assert all(jeu.i_manche + 1 >= server.MANCHES[t].get("min_manche", 1) for t in jeu.vote["candidats"])
                assert n_joueurs % 2 == 0 or not any(server.MANCHES[t].get("pair") for t in jeu.vote["candidats"])
            if jeu.phase == "theme" and jeu.type == "roi":
                assert jeu.decideur == jeu.rois[0]
            if jeu.phase == "holdup":                 # Le Hold-up : une fois au plus, au bon endroit, la dernière place braque
                assert "holdup" not in phases and n_joueurs >= 3 and manches >= 4, (n_joueurs, manches)
                assert 1 <= jeu.i_manche <= len(jeu.plan) - 3 and jeu.i_manche == jeu.holdup_apres, (jeu.i_manche, jeu.plan)
                assert jeu.holdup["braqueur"] == jeu.classement()[-1] and e["holdup"]["braqueur"] == jeu.holdup["braqueur"]
                k = server.n_defis(n_joueurs)           # règle du tiers : max(1, n // 3) braqueurs, chacun son duel
                assert [d["braqueur"] for d in jeu.holdup["duels"]] == list(reversed(jeu.classement()))[:k]
                total_avant = sum(j["points"] for j in jeu.joueurs.values())
            if jeu.phase == "holdup_duel":
                h = jeu.holdup
                assert h["cible"] in jeu.joueurs and h["cible"] != h["braqueur"]
                cibles = [d["cible"] for d in h["duels"]]
                assert all(c in jeu.joueurs and c not in jeu._holdup_braqueurs() for c in cibles) and len(set(cibles)) == len(cibles)
                assert len({d["q"]["empreinte"] for d in h["duels"]}) == len(cibles)       # une question par duel
                assert all(len(d["q"]["options"]) == 4 for d in h["duels"]) and e["holdup"]["verdict"] is None
                # le téléphone 0 voit SA question s'il est dans un duel ; spectateur : seulement quand il n'y a qu'un duel
                dans = jeu._duel_holdup(jeu.jetons[jetons[0]]) is not None
                assert (e["holdup"]["question"] is not None) == (dans or len(h["duels"]) == 1)
            if jeu.phase == "holdup_verdict":
                h = jeu.holdup
                assert sum(j["points"] for j in jeu.joueurs.values()) == total_avant, "le butin doit seulement changer de poche"
                assert (h["butin"] > 0) == bool(h["succes"]) or jeu.joueurs[h["cible"]]["points"] == 0
                HOLDUPS.append((n_joueurs, manches, h["succes"]))
            if prec and prec[0] == "holdup_verdict":
                assert jeu.phase == "pause", jeu.phase
            phases.append(jeu.phase)
            prec = cle
        if jeu.phase == "pause" and random.random() < 0.05:      # tout le monde touche « Continuer »
            assert jeu.phase == "pause" and all(jeu.repondre(jeton, "ok") is None for jeton in jetons)
        if jeu.phase in ("holdup_cible", "holdup_duel") and random.random() < 0.08:   # Le Hold-up : tout le monde essaie
            for jeton in jetons:
                if random.random() < 0.2:
                    continue
                h = e["holdup"]
                opts = h["options"] if jeu.phase == "holdup_cible" else (h["question"] or {}).get("options", [])
                err = jeu.repondre(jeton, random.choice(opts)["id"]) if opts else None
                assert err is None or err.startswith(("Ce n'est pas à vous", "La cible est déjà", "Cette cible est déjà", "Réponse déjà", "Choix inconnu", server.MSG_LECTURE)), err
        if jeu.phase in ("vote", "theme", "ecrire", "question") and random.random() < 0.08:
            for k, jeton in enumerate(jetons):
                if random.random() < 0.15:
                    continue                    # un joueur distrait
                s = jeu.saisie
                if s["type"] == "nombre":
                    v = random.choice([3, 40, 500, 6000, -5])
                elif s.get("tiroir"):            # Tiroir à indices : la bonne réponse (en minuscules, sans accent…) ou une erreur
                    v = random.choice([jeu.q["brut"]["reponse"].lower(), "le " + jeu.q["brut"]["reponse"], "Mauvaise réponse %d" % k])
                elif s["type"] == "texte":
                    v = "Mensonge %d" % k
                    assert s["forme"] and s["max"] >= 12
                elif s["type"] == "course":          # Paillettes : le doigt se pose ou se lève, au hasard
                    v = random.choice(["appui", "lache"])
                elif s["type"] == "ordre":        # Chronologie express : parfois le bon ordre, sinon au hasard
                    v = list(jeu.q["bonne"]) if random.random() < 0.3 else random.sample([o["id"] for o in s["options"]], 4)
                else:                            # « Chacun son thème » : à chacun ses propositions
                    v = random.choice((jeu.etat(jeton, "x")["saisie"] if jeu.type == "solo" else s)["options"])["id"]
                err = jeu.repondre(jeton, v)
                if jeu.type == "roi" and jeu.phase == "question":
                    assert err is None or err.startswith(("Trop tard", "Un coéquipier", "Un autre roi", "Réponse déjà", server.MSG_LECTURE)), err
                if jeu.type == "tiroir" and jeu.phase == "question":   # une seule tentative
                    assert err in (None, "Réponse déjà validée."), err
        if jeu.phase == "question" and jeu.type == "tiroir":
            t = e["tiroir"]                     # Tiroir : jamais la réponse ni « juste » avant la révélation
            assert "reponse" not in t and "lignes" not in t and 1 <= t["n"] <= 4 and len(t["indices"]) == t["n"]
            assert t["points"] == jeu.points_tiroir(t["n"]) and jeu.n_indices() == t["n"]
        if jeu.phase == "reveal" and jeu.type == "tiroir" and cle != getattr(partie, "vu", None):
            partie.vu = cle                     # Tiroir : 250, 200, 150 ou 100 (× mult) si juste, sinon 0, jamais négatif
            for l in jeu.resultat["lignes"]:
                attendu = jeu.points_tiroir(l["indice"]) if l["juste"] else 0
                assert jeu.joueurs[l["id"]]["gain"] == attendu and (l["texte"] is None) == (l["indice"] is None), (l, attendu)
        if jeu.phase == "reveal" and jeu.type == "roi" and cle != getattr(partie, "vu", None):
            partie.vu = cle                     # Tous contre le roi : tout un camp gagne autant, l'autre rien
            g = {i: j["gain"] for i, j in jeu.joueurs.items()}
            equipe = {g[i] for i in jeu.joueurs if i not in jeu.rois}
            couronne = {g[i] for i in jeu.rois}
            gagnant = jeu.resultat["gagnant"]
            assert len(equipe) == len(couronne) == 1 and (gagnant == "equipe") == (equipe.pop() > 0) and (gagnant == "roi") == (couronne.pop() > 0), (gagnant, g)
        if jeu.phase == "question" and cle != getattr(partie, "vu_q", None):
            partie.vu_q = cle                   # grand groupe : Qui dans le salon ? à 8 au plus et avec tous les noms, Le Menteur à 5 mensonges
            if jeu.type == "qui":
                assert len(jeu.saisie["options"]) == n_joueurs <= 8
            if jeu.type == "menteur" and n_joueurs > server.SEUIL_MENTEUR:
                assert sum(not o["vrai"] for o in jeu.q["options"]) <= server.MENSONGES_MAX
            # temps de lecture : la question seule d'abord (manches de server.LECTURE), les propositions ensuite
            partie.t_choix = jeu.t_choix
            lecture = (jeu.t_choix - jeu.debut) * server._ACC
            if jeu.type in server.LECTURE:
                assert server.T_LECTURE_MIN - 1e-6 <= lecture <= server.T_LECTURE_MAX + 1e-6, (jeu.type, lecture)
            else:
                assert lecture == 0, (jeu.type, lecture)
        if jeu.phase == "reveal" and cle != getattr(partie, "vu_r", None):
            partie.vu_r = cle
            # personne (humain ou robot) n'a répondu avant l'apparition des propositions
            assert all(j["t_reponse"] is None or j["t_reponse"] >= partie.t_choix for j in jeu.joueurs.values()), jeu.type
            r = jeu.resultat["rapides"]
            assert len(r) <= 3 and [x["t"] for x in r] == sorted(x["t"] for x in r), r
        if jeu.phase in ("scores", "pause"):     # la scène : tout le monde jusqu'à 8, sinon les 6 premiers du classement
            assert len(e["scene"]) == min(n_joueurs, server.SUR_SCENE if n_joueurs > server.PALIER_SALON else n_joueurs)
            if n_joueurs > server.PALIER_SALON:
                assert e["scene"] == jeu.classement()[:server.SUR_SCENE] or jeu.phase == "pause"
        if jeu.phase == "reveal" and jeu.type == "plusmoins" and cle != getattr(partie, "vu", None):
            partie.vu = cle                     # Plus ou moins : la bonne proposition affichée est celle de la banque, gains de 20 à 180 × mult (POINTS_RAPIDE)
            brut, opts = jeu.q["brut"], jeu.saisie["options"]
            assert len(opts) == 2 and opts[jeu.resultat["bonne"]]["texte"] == brut[brut["bonne"]], (opts, brut)
            hausse = lambda x: int(round(x * jeu.mult() / 10.0)) * 10
            for j in jeu.joueurs.values():
                juste = j["reponse"] == jeu.resultat["bonne"]
                mini, maxi = server.POINTS_RAPIDE["plusmoins"]
                assert (j["gain"] == 0) if not juste else hausse(mini) <= j["gain"] <= hausse(maxi), (j["reponse"], j["gain"])
        if jeu.phase == "reveal" and jeu.type == "duo" and cle != getattr(partie, "vu", None):
            partie.vu = cle                     # En duo : les deux gagnent autant ; d'accord et juste > 0, d'accord mais faux = petit lot, sinon 0
            hausse = lambda x: int(round(x * jeu.mult() / 10.0)) * 10
            for d in jeu.resultat["duos"]:
                g = {jeu.joueurs[i]["gain"] for i in d["ids"]}
                assert len(g) == 1, d
                g = g.pop()
                mini, maxi = server.POINTS_RAPIDE_DEFAUT
                attendu = {"faux": (hausse(server.DUO_ACCORD_FAUX),) * 2, "juste": (hausse(mini), hausse(maxi))}.get(d["verdict"], (0, 0))
                assert attendu[0] <= g <= attendu[1], (d, g)
                assert e["duo"]["duos"] == jeu.duos
        if jeu.phase == "question" and jeu.type == "lettres":      # Lettre par lettre : un mode, toutes les lettres des textes dévoilés
            d = jeu.saisie["devoile"]
            assert d["mode"] in server.DEVOILE_MODES and d["lettres"] and d["depart"] + d["pas"] * len(d["lettres"]) <= server.T_DEVOILE + 0.01, d
            textes = ([jeu.q["texte"]] if d["mode"] != "reponses" else []) + ([o["texte"] for o in jeu.saisie["options"]] if d["mode"] != "question" else [])
            assert {server.base_lettre(c) for t in textes for c in t if c.isalnum()} == set(d["lettres"]), d
        if jeu.phase == "question" and jeu.type == "chrono":       # jamais déjà dans le bon ordre
            assert jeu.q["bonne"] != [0, 1, 2, 3] and sorted(jeu.q["bonne"]) == [0, 1, 2, 3]
        if jeu.phase == "reveal" and jeu.type == "chrono" and cle != getattr(partie, "vu", None):
            partie.vu = cle                     # Chronologie express : 4 justes = 100 à 200, sinon 25 par élément bien placé
            r = jeu.resultat
            for i, j in jeu.joueurs.items():
                base = jeu.joueurs[i]["gain"] / jeu.mult()
                assert r["bien"][i] in (0, 1, 2, 4), r["bien"]
                assert (75 <= base <= 255) if r["bien"][i] == 4 else abs(base - 25 * r["bien"][i]) <= 5, (r["bien"][i], j["gain"])
        assert horloge[0] - t0 < 3 * 3600, "partie interminable, bloquée en " + jeu.phase
    e = jeu.etat(jetons[0], "x")
    assert sorted(e["prix"]["ordre"]) == sorted(jeu.joueurs) and "prix" in phases
    # remise des prix à suspense : places 4+ ensemble (si 5 ou 6 joueurs), puis 3e, 2e, 1re, chacune après son roulement
    x, n = e["prix"], len(jeu.joueurs)
    assert [len(g["ids"]) for g in x["etapes"]] == ([n - 3] if n > 3 else []) + [1] * min(n, 3), x["etapes"]
    assert [i for g in x["etapes"] for i in g["ids"]] == x["ordre"] and x["etapes"][-1]["rangs"] == [1]
    assert all(g["debut"] < g["roulement"] <= g["revele"] for g in x["etapes"]) and x["etapes"][-1]["revele"] < x["classement"]
    assert all(g["debut"] < g["roulement"] <= g["revele"] for g in x["etapes"]) and x["etapes"][-1]["revele"] < x["classement"]
    if n > server.PALIER_SALON:                # soirée : la file d'attente du podium = les 6 premiers, rangés par id (rien n'est révélé)
        assert e["scene"] == sorted(jeu.classement()[:server.SUR_SCENE]), e["scene"]
    trophees = [x["id"] for x in e["trophees"]["liste"]]
    if n <= server.PALIER_SALON:               # un prix spécial chacun
        assert sorted(trophees) == sorted(jeu.joueurs) and "trophees" in phases
    else:                                      # soirée : seulement les mérités, 6 au plus, jamais deux au même
        assert len(trophees) == len(set(trophees)) <= server.TROPHEES_MAX_GRAND and "trophees" in phases
    assert all(x["titre"] and server.duree_voix("trophee." + x["cle"], 0) >= 0 for x in e["trophees"]["liste"])
    assert mults == sorted(mults) and mults[0] == 1 and mults[-1] == server.MULT_FINALE, mults
    assert len(types) == manches, types
    assert all(a != b for a, b in zip(types, types[1:])), types      # jamais deux fois de suite la même manche
    for i in ids_robots:                       # chaque robot a répondu dans chaque type de manche joué (Tiroir : voir main)
        for t in set(types) - {"tiroir"}:
            assert repondu.get((i, t)), "le robot %s n'a jamais répondu dans la manche %s" % (jeu.joueurs[i]["robot"], t)
        POINTS_ROBOTS.setdefault(jeu.joueurs[i]["robot"], []).append(jeu.joueurs[i]["points"])
    return (horloge[0] - t0) / 60.0, types, phases.count("intermede"), jeu.plan.count("impose")


ROBOTS_NIVEAUX = ("fort", "moyen", "nul")


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()
    for nj in (() if "grand" in sys.argv else (2, 3, 4, 5, 6)):   # « grand » : seulement les parties à 8, 12 et 20
        for manches, questions, nom in ((4, 4, "Courte"), (6, 5, "Normale"), (8, 6, "Longue"), (12, 2, "12 manches")):
            r = [partie(nj, manches, questions, banques) for _ in range(n)]
            d = [x[0] for x in r]
            vues = sorted({t for x in r for t in x[1]})
            rois = [x[1].index("roi") + 1 for x in r if "roi" in x[1]]       # Tous contre le roi : au plus tôt en manche 4
            vues += ["(tiroir dans %d partie(s))" % sum("tiroir" in x[1] for x in r)]
            vues += ["(roi dans %d partie(s), dès la manche %s)" % (len(rois), min(rois) if rois else "-")]
            vues += ["(duo dans %d partie(s))" % sum("duo" in x[1] for x in r)]
            print("%d joueurs, %-8s : %4.1f à %4.1f min (moyenne %4.1f), %.1f intermède(s), %.1f manche(s) imposée(s) par partie ; manches vues : %s"
                  % (nj, nom, min(d), max(d), sum(d) / n, sum(x[2] for x in r) / n, sum(x[3] for x in r) / n, " ".join(vues)))
    print("Le Hold-up : %d braquage(s) dont %d réussi(s) ; jamais à 2 joueurs ni sous 4 manches : %s"
          % (len(HOLDUPS), sum(1 for x in HOLDUPS if x[2]), all(x[0] >= 3 and x[1] >= 4 for x in HOLDUPS)))
    print("Les surprises : " + ", ".join("%s dans %d partie(s)" % (t, sum(x[0] == t for x in SURPRISES)) for t in server.SURPRISES))
    # Grand groupe : 8, 12 et 20 joueurs (4 robots + faux joueurs), parties Normales et Longues.
    for humains in (4, 8, 16):
        for manches, questions, nom in ((6, 5, "Normale"), (8, 6, "Longue")):
            r = [partie(humains, manches, questions, banques, ("fort", "moyen", "nul", "fort")) for _ in range(max(1, n // 3))]
            d = [x[0] for x in r]
            print("%d joueurs (4 robots), %-8s : %4.1f à %4.1f min ; manches vues : %s"
                  % (humains + 4, nom, min(d), max(d), " ".join(sorted({t for x in r for t in x[1]}))))
    print("Le Hold-up à 6 joueurs et plus : %d braquage(s) en duels parallèles" % sum(1 for x in HOLDUPS if x[0] >= 6))
    # Joueurs robots : 2 humains + un robot de chaque niveau, puis 1 humain + 4 robots, sur des parties Normales et Longues.
    types_vus, n_parties = set(), 0
    for humains, robots in ((2, ("nul", "moyen", "fort")), (1, ("fort", "moyen", "nul", "fort"))):
        for manches, questions in ((6, 5), (8, 6), (12, 4)):
            for _ in range(max(2, n)):
                types_vus |= set(partie(humains, manches, questions, banques, robots)[1])
                n_parties += 1
    moy = {k: sum(v) / float(len(v)) for k, v in POINTS_ROBOTS.items()}
    print("Robots : points moyens en fin de partie : %s (%d parties)" % (
        ", ".join("%s %d" % (k, moy[k]) for k in ("fort", "moyen", "nul")), n_parties))
    assert moy["fort"] > 1.5 * moy["nul"] and moy["fort"] > moy["moyen"] > moy["nul"], moy
    if "tiroir" in types_vus:                  # au Tiroir un robot peut se taire, mais chaque niveau y répond
        assert all(REPONSES_ROBOTS.get((k, "tiroir")) for k in ROBOTS_NIVEAUX), REPONSES_ROBOTS
    print("Tout s'enchaîne sans erreur.")


if __name__ == "__main__":
    main()
