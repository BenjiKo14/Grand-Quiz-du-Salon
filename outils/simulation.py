"""Joue des parties entières sans navigateur, avec une fausse horloge, pour vérifier l'enchaînement des étapes.

Usage : python outils/simulation.py [nombre de parties par configuration]
Contrôle : toutes les étapes s'enchaînent jusqu'à « final », chaque question est annoncée, « Qui dans le salon ? »
n'est jamais proposé à deux joueurs, « Tous contre le roi » jamais à deux, jamais avant la manche 4 ni en finale, les points montent de manche en manche, la remise des prix a lieu.
Plus ou moins : la bonne proposition suit l'ordre d'affichage tiré au sort, gains de 50 à 150 × mult ou 0.
Chronologie express : barème vérifié, mélange jamais déjà dans le bon ordre.
Le Tiroir à indices ne révèle rien avant la fin de la question et paie selon l'indice affiché à la validation.
Le Hold-up : au plus une fois par partie, à 3 joueurs et 4 manches au moins, jamais après la première manche ni juste avant
la finale, braqueur = dernière place, points conservés (le butin passe de la cible au braqueur), puis la pause.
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
HOLDUPS = []          # Le Hold-up : (joueurs, manches, réussi ou non) pour chaque braquage simulé


def partie(n_joueurs, manches, questions, banques):
    jeu = server.Jeu(banques, memoire=False)
    jeu.config = {"manches": manches, "questions": questions, "explications": True}
    jeu.plan = jeu._plan()
    jetons = [jeu.rejoindre("J%d" % i, "")[0] for i in range(n_joueurs)]
    assert jeu.lancer() is None
    phases, t0, prec, types, mults = [], horloge[0], None, [], []
    total_avant = None
    while jeu.phase != "final":
        horloge[0] += 0.4
        jeu.avancer()
        e = jeu.etat(jetons[0], "x")           # l'état doit toujours pouvoir être fabriqué
        cle = (jeu.phase, jeu.i_manche, jeu.i_q, (jeu.annonce or {}).get("genre") if jeu.phase == "annonce" else None)
        if cle != prec:
            if jeu.phase in ("question", "ecrire"):
                assert prec[0] == "annonce", "question non annoncée : %s après %s" % (cle, prec)
            if jeu.phase == "intro":
                types.append(jeu.type)
                mults.append(jeu.mult())
                assert n_joueurs >= server.MANCHES[jeu.type].get("min_joueurs", 2), "%s à %d joueurs" % (jeu.type, n_joueurs)
                assert jeu.i_manche + 1 >= server.MANCHES[jeu.type].get("min_manche", 1), "%s en manche %d" % (jeu.type, jeu.i_manche + 1)
                if jeu.type == "roi":
                    assert not jeu.finale() and jeu.roi == jeu.classement()[0]
            if jeu.phase == "vote":
                assert all("sous" in o for o in e["saisie"]["options"]) and e["vote"]["double"] == (n_joueurs >= 3)
                assert all(n_joueurs >= server.MANCHES[t].get("min_joueurs", 2) for t in jeu.vote["candidats"])
                assert all(jeu.i_manche + 1 >= server.MANCHES[t].get("min_manche", 1) for t in jeu.vote["candidats"])
            if jeu.phase == "theme" and jeu.type == "roi":
                assert jeu.decideur == jeu.roi
            if jeu.phase == "holdup":                 # Le Hold-up : une fois au plus, au bon endroit, la dernière place braque
                assert "holdup" not in phases and n_joueurs >= 3 and manches >= 4, (n_joueurs, manches)
                assert 1 <= jeu.i_manche <= len(jeu.plan) - 3 and jeu.i_manche == jeu.holdup_apres, (jeu.i_manche, jeu.plan)
                assert jeu.holdup["braqueur"] == jeu.classement()[-1] and e["holdup"]["braqueur"] == jeu.holdup["braqueur"]
                total_avant = sum(j["points"] for j in jeu.joueurs.values())
            if jeu.phase == "holdup_duel":
                h = jeu.holdup
                assert h["cible"] in jeu.joueurs and h["cible"] != h["braqueur"]
                q = e["holdup"]["question"]
                assert q and len(q["options"]) == 4 and e["holdup"]["verdict"] is None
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
                assert err is None or err.startswith(("Ce n'est pas à vous", "La cible est déjà", "Réponse déjà", "Choix inconnu")), err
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
                elif s["type"] == "ordre":        # Chronologie express : parfois le bon ordre, sinon au hasard
                    v = list(jeu.q["bonne"]) if random.random() < 0.3 else random.sample([o["id"] for o in s["options"]], 4)
                else:
                    v = random.choice(s["options"])["id"]
                err = jeu.repondre(jeton, v)
                if jeu.type == "roi" and jeu.phase == "question":
                    assert err is None or err.startswith(("Trop tard", "Un coéquipier", "Réponse déjà")), err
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
            partie.vu = cle                     # Tous contre le roi : toute l'équipe gagne autant, ou le roi seul
            g = {i: j["gain"] for i, j in jeu.joueurs.items()}
            equipe = {g[i] for i in jeu.joueurs if i != jeu.roi}
            gagnant = jeu.resultat["gagnant"]
            assert len(equipe) == 1 and (gagnant == "equipe") == (equipe.pop() > 0) and (gagnant == "roi") == (g[jeu.roi] > 0), (gagnant, g)
        if jeu.phase == "reveal" and jeu.type == "plusmoins" and cle != getattr(partie, "vu", None):
            partie.vu = cle                     # Plus ou moins : la bonne proposition affichée est celle de la banque, gains de 50 à 150 × mult
            brut, opts = jeu.q["brut"], jeu.saisie["options"]
            assert len(opts) == 2 and opts[jeu.resultat["bonne"]]["texte"] == brut[brut["bonne"]], (opts, brut)
            hausse = lambda x: int(round(x * jeu.mult() / 10.0)) * 10
            for j in jeu.joueurs.values():
                juste = j["reponse"] == jeu.resultat["bonne"]
                assert (j["gain"] == 0) if not juste else hausse(50) <= j["gain"] <= hausse(150), (j["reponse"], j["gain"])
        if jeu.phase == "question" and jeu.type == "chrono":       # jamais déjà dans le bon ordre
            assert jeu.q["bonne"] != [0, 1, 2, 3] and sorted(jeu.q["bonne"]) == [0, 1, 2, 3]
        if jeu.phase == "reveal" and jeu.type == "chrono" and cle != getattr(partie, "vu", None):
            partie.vu = cle                     # Chronologie express : 4 justes = 100 à 200, sinon 25 par élément bien placé
            r = jeu.resultat
            for i, j in jeu.joueurs.items():
                base = jeu.joueurs[i]["gain"] / jeu.mult()
                assert r["bien"][i] in (0, 1, 2, 4), r["bien"]
                assert (95 <= base <= 205) if r["bien"][i] == 4 else abs(base - 25 * r["bien"][i]) <= 5, (r["bien"][i], j["gain"])
        assert horloge[0] - t0 < 3 * 3600, "partie interminable, bloquée en " + jeu.phase
    e = jeu.etat(jetons[0], "x")
    assert sorted(e["prix"]["ordre"]) == sorted(jeu.joueurs) and "prix" in phases
    # remise des prix à suspense : places 4+ ensemble (si 5 ou 6 joueurs), puis 3e, 2e, 1re, chacune après son roulement
    x, n = e["prix"], len(jeu.joueurs)
    assert [len(g["ids"]) for g in x["etapes"]] == ([n - 3] if n > 3 else []) + [1] * min(n, 3), x["etapes"]
    assert [i for g in x["etapes"] for i in g["ids"]] == x["ordre"] and x["etapes"][-1]["rangs"] == [1]
    assert all(g["debut"] < g["roulement"] < g["revele"] for g in x["etapes"]) and x["etapes"][-1]["revele"] < x["classement"]
    assert sorted(x["id"] for x in e["trophees"]["liste"]) == sorted(jeu.joueurs) and "trophees" in phases   # un prix spécial chacun
    assert all(x["titre"] and server.duree_voix("trophee." + x["cle"], 0) >= 0 for x in e["trophees"]["liste"])
    assert mults == sorted(mults) and mults[0] == 1 and mults[-1] == server.MULT_FINALE, mults
    assert len(types) == manches, types
    assert all(a != b for a, b in zip(types, types[1:])), types      # jamais deux fois de suite la même manche
    return (horloge[0] - t0) / 60.0, types, phases.count("intermede"), jeu.plan.count("impose")


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()
    for nj in (2, 3, 4, 5, 6):
        for manches, questions, nom in ((4, 4, "Courte"), (6, 5, "Normale"), (8, 6, "Longue"), (12, 2, "12 manches")):
            r = [partie(nj, manches, questions, banques) for _ in range(n)]
            d = [x[0] for x in r]
            vues = sorted({t for x in r for t in x[1]})
            rois = [x[1].index("roi") + 1 for x in r if "roi" in x[1]]       # Tous contre le roi : au plus tôt en manche 4
            vues += ["(tiroir dans %d partie(s))" % sum("tiroir" in x[1] for x in r)]
            vues += ["(roi dans %d partie(s), dès la manche %s)" % (len(rois), min(rois) if rois else "-")]
            print("%d joueurs, %-8s : %4.1f à %4.1f min (moyenne %4.1f), %.1f intermède(s), %.1f manche(s) imposée(s) par partie ; manches vues : %s"
                  % (nj, nom, min(d), max(d), sum(d) / n, sum(x[2] for x in r) / n, sum(x[3] for x in r) / n, " ".join(vues)))
    print("Le Hold-up : %d braquage(s) dont %d réussi(s) ; jamais à 2 joueurs ni sous 4 manches : %s"
          % (len(HOLDUPS), sum(1 for x in HOLDUPS if x[2]), all(x[0] >= 3 and x[1] >= 4 for x in HOLDUPS)))
    print("Tout s'enchaîne sans erreur.")


if __name__ == "__main__":
    main()
