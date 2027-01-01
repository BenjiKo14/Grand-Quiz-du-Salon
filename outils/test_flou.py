"""L'Image floue : la surprise où une photo devient nette (fausse horloge, sans navigateur).

Usage : python3 outils/test_flou.py
"""
import json
import os
import random

from test_depart import horloge, nouveau, server

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def en_cours(n=3):
    """Une partie dont la 2e manche vient de finir, puis l'image floue, à sa question."""
    jeu, jt = nouveau(n, 0)
    jeu.plan, jeu.i_manche = ["qcm", "vote", "vote", "vote", "pesee"], 1
    jeu._intro("vf")
    jeu.holdup_apres, jeu.surprise_apres, jeu.flou_apres = None, None, 1
    avant = (jeu.type, list(jeu.jouees))
    jeu._phase("scores", 1)
    suite(jeu)
    assert jeu.phase == "intro" and jeu.type == "flou" and jeu.flou_apres is None
    suite(jeu)
    assert jeu.phase == "annonce" and jeu.annonce["cle"] == "flou.place"
    suite(jeu)
    return jeu, jt, avant


def suite(jeu):
    horloge[0] = jeu.fin + 0.01
    jeu.avancer()


def main():
    server.time.time = lambda: horloge[0]
    # 1. La banque : chaque image existe, n'est à personne d'autre, et sa source est notée.
    banque = json.load(open(os.path.join(RACINE, "questions", "flou.json"), encoding="utf-8"))
    sources = open(os.path.join(RACINE, "web", "images", "SOURCES-images-floues.txt"), encoding="utf-8").read()
    images = [q["image"] for q in banque]
    assert len(set(images)) == len(images) and all(server._valide("flou", q) and len(q["fausses"]) == 3 for q in banque)
    assert not server._valide("flou", {k: v for k, v in banque[0].items() if k != "image"}), "sans image : refusée"
    dossier = os.path.join(RACINE, "web", "images")
    assert {f for f in os.listdir(dossier) if f.startswith("flou_")} == set(images), "une image sans question, ou l'inverse"
    for q in banque:
        assert q["image"] in sources and os.path.getsize(os.path.join(dossier, q["image"])) < 400000, q
        assert q["bonne"].split()[-1].lower() not in q["image"], "le nom du fichier ne dit rien"
    print("1. %d images, toutes avec leur source : ok" % len(banque))

    # 2. Une surprise : jamais votée ni imposée, tirée à part, jamais au même endroit que le Hold-up ou la course.
    assert "flou" not in server.IMPOSABLES and "flou" in server.SURPRISES
    jeu, _ = nouveau(4, 0)
    tirees = []
    for _ in range(3000):
        jeu.phase = "lobby"
        jeu.config["manches"] = 5
        assert jeu.lancer() is None
        assert jeu.flou_apres is None or (0 <= jeu.flou_apres < 4 and jeu.flou_apres not in (jeu.holdup_apres, jeu.surprise_apres))
        tirees.append(jeu.flou_apres)
    part = sum(x is not None for x in tirees) / len(tirees)
    assert abs(part - server.P_FLOU) < 0.05 and {0, 1, 2, 3} <= set(tirees), part
    print("2. dans %d %% des parties, une fois au plus : ok" % round(100 * part))

    # 3. Une seule image ; plus tôt = plus de points ; faux ou rien = 0 ; puis la partie reprend où elle en était.
    for _ in range(40):
        jeu, jt, avant = en_cours()
        a, b, c = sorted(jt)
        e = jeu.etat(jt[a], "")
        assert e["phase"] == "question" and e["manche"]["surprise"] and e["manche"]["n_q"] == 1 and e["question"]["image"] in images
        assert e["saisie"]["flou"] == server.T_FLOU < server.MANCHES["flou"]["t"] and len(e["saisie"]["options"]) == 4
        assert "bonne" not in json.dumps(e), "la réponse ne part pas avant la fin"
        bonne = jeu.q["bonne"]
        horloge[0] = jeu.debut + 3
        assert jeu.repondre(jt[a], bonne) is None
        assert jeu.repondre(jt[a], bonne), "une seule réponse"
        horloge[0] = jeu.debut + 15
        assert jeu.repondre(jt[b], bonne) is None and jeu.repondre(jt[c], (bonne + 1) % 4) is None
        suite(jeu)
        g = jeu.resultat["gains"]
        assert jeu.phase == "reveal" and g[a] > g[b] > 0 == g[c], g
        suite(jeu)
        assert jeu.phase == "pause" and (jeu.type, jeu.jouees) == avant and jeu.surprise is None
    print("3. plus tôt = plus de points, puis la partie reprend : ok")

    # 4. Les robots attendent que l'image soit un peu nette, et répondent avant la fin.
    for niveau, r in server.ROBOTS.items():
        for _ in range(60):
            jeu, jt, _ = en_cours(2)
            delai, action = jeu._plan_robot(jeu.joueurs[sorted(jt)[0]], r)
            assert 0.39 * server.T_FLOU <= delai < server.MANCHES["flou"]["t"] and action() in range(4), (niveau, delai)
    print("4. les robots : ok")

    # 5. Chaque réplique existe.
    rep = open(os.path.join(RACINE, "web", "repliques.js"), encoding="utf-8").read()
    for cle in ("intro.flou", "regle.flou", "flou.place", "reveal.flouPersonne", "reveal.flouTous", "reveal.flouCertains"):
        assert "'%s':" % cle in rep, cle
    print("L'Image floue : tout est bon.")


if __name__ == "__main__":
    random.seed(7)
    main()
