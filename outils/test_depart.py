"""Retirer un joueur entre deux manches (« Quelqu'un s'en va ? » sur la télé, POST /api/retirer), avec une fausse horloge.

Usage : python outils/test_depart.py
Cas : refusé dans toutes les phases sauf l'accueil et la pause ; il faut rester 2, dont un humain ; la pause enchaîne si l'on
n'attendait plus que lui ; des parties entières de 3 à 14 joueurs vont au bout en perdant des joueurs (premier, dernier,
celui qui tient le tableau, passage de la soirée au salon) ; en ligne, un téléphone n'a pas le droit.
"""
import io
import json
import os
import random
import sys
import threading
import urllib.error
import urllib.request
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402

vraie, horloge = server.time.time, [5000.0]
with redirect_stdout(io.StringIO()):
    banques = server.charger_banques()


def nouveau(humains, robots=0):
    jeu = server.Jeu(banques, memoire=False)
    jt = {}
    for k in range(humains):
        jeton, err = jeu.rejoindre("H%d" % k, "")
        assert not err, err
        jt[jeu.jetons[jeton]] = jeton
    for _ in range(robots):
        assert not jeu.api_robot({"action": "ajouter", "niveau": "moyen"})[0]
    return jeu, jt


def test_nom():
    jeu, jt = nouveau(2)
    a, b = sorted(jt)
    for voulu, eu in (("  Zoé ", "Zoé"), ("zoé", "zoé"), ("H1", "H1 2"), ("", "H1 2")):    # le sien n'est jamais « déjà pris »
        assert jeu.rejoindre(voulu, jt[a]) == (jt[a], None) and jeu.joueurs[a]["nom"] == eu, (voulu, jeu.joueurs[a]["nom"])
    assert len(jeu.joueurs) == 2
    jeu.phase = "question"
    assert jeu.rejoindre("Autre", jt[a])[1] and jeu.joueurs[a]["nom"] == "H1 2", "pas de changement de nom en pleine partie"
    assert jeu.rejoindre("H1 2", jt[a]) == (jt[a], None)
    print("ok  changer de nom : à l'accueil seulement, noms en double numérotés")


def test_regles():
    jeu, jt = nouveau(3)
    a, b, c = sorted(jt)
    for phase in ("ouverture", "vote", "intro", "theme", "annonce", "ecrire", "question", "reveal", "vedette", "scores", "intermede",
                  "holdup", "prix", "trophees", "final"):
        jeu.phase = phase
        assert jeu.retirer(a) and a in jeu.joueurs, phase
    jeu.phase = "scores"
    jeu._pause()
    assert jeu.retirer("abc") and jeu.retirer(None) and jeu.retirer([1])
    assert jeu.retirer(999) is None and len(jeu.joueurs) == 3
    jeu.repondre(jt[a], "ok")
    jeu.repondre(jt[b], "ok")
    horloge[0] += 5
    jeu.avancer()
    assert jeu.phase == "pause", "on attend encore le troisième"
    avant = jeu.i_manche
    assert jeu.retirer(c) is None and c not in jeu.joueurs and c not in jeu.scene
    assert jeu.etat(jt[c], "")["moi"] is None and jt[c] not in jeu.jetons
    jeu.plan = ["qcm"] * 4
    jeu.avancer()
    assert jeu.phase != "pause" and jeu.i_manche == avant + 1, "plus personne à attendre : on enchaîne"
    jeu._pause()
    assert jeu.retirer(a) and len(jeu.joueurs) == 2, "il faut rester à deux"
    jeu, jt = nouveau(1, 3)
    jeu._pause()
    assert "robots" in jeu.retirer(next(iter(jt)))
    r = next(i for i, j in jeu.joueurs.items() if j["robot"])
    assert jeu.retirer(r) is None and len(jeu.joueurs) == 3
    jeu.phase = "lobby"                                # à l'accueil, comme avant : sans minimum
    for i in list(jeu.joueurs):
        assert jeu.retirer(i) is None
    assert not jeu.joueurs


def partie(n, graine):
    """Une partie entière ; à chaque pause, quelqu'un s'en va (tant qu'on est plus de 2)."""
    random.seed(graine)
    jeu, _ = nouveau(1, 0)
    for _ in range(min(n - 1, server.MAX_ROBOTS)):
        jeu.api_robot({"action": "ajouter", "niveau": "moyen"})
    k = 0
    while len(jeu.joueurs) < n:
        jeu.rejoindre("Z%d" % k, "")
        k += 1
    jeu.regler({"manches": 7, "questions": 2})
    assert jeu.lancer() is None
    departs, vues, vu = 0, set(), None
    for _ in range(60000):
        horloge[0] += 0.25
        jeu.avancer()
        vues.add(jeu.type)
        e = jeu.etat("", "")
        ids = {j["id"] for j in e["joueurs"]}
        assert set(e["scene"]) <= ids and set(e["classement"]) == ids
        if jeu.phase == "final":
            break
        if jeu.phase == "pause" and vu != jeu.debut:
            vu = jeu.debut
            c = jeu.classement()
            humains = [i for i in c if not jeu.joueurs[i]["robot"]]
            for cible in [c[0], c[-1], (jeu.cadeau or {}).get("id"), random.choice(c)][departs % 4:][:1] + ([c[1]] if n > 10 else []):
                if cible in jeu.joueurs and len(jeu.joueurs) > 2 and not (len(humains) == 1 and cible == humains[0]):
                    assert jeu.retirer(cible) is None
                    humains = [i for i in humains if i != cible]
                    departs += 1
            json.dumps(jeu.etat("", ""))
            jeu.passer()
    assert jeu.phase == "final", (n, graine, jeu.phase)
    assert set(jeu.prix["ordre"]) == set(jeu.joueurs)
    return departs


def test_en_ligne():
    """La télé (jeton d'animateur) peut retirer, un téléphone non."""
    server.EN_LIGNE, server.BANQUES = True, banques
    srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Requete)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d/api/" % srv.server_address[1]
    ouvrir = urllib.request.build_opener(urllib.request.ProxyHandler({})).open

    def post(route, corps, proprio=""):
        r = urllib.request.Request(base + route, json.dumps(corps).encode(), {"Content-Type": "application/json", server.EN_TETE_PROPRIO: proprio})
        try:
            with ouvrir(r, timeout=10) as x:
                return x.status, json.loads(x.read())
        except urllib.error.HTTPError as x:
            return x.code, json.loads(x.read())
    salle = post("salle", {})[1]
    s = "s/%s/" % salle["code"]
    jetons = [post(s + "rejoindre", {"nom": x})[1]["jeton"] for x in ("Milo", "Lulu", "Zoé")]
    jeu = server.SALLES.trouver(salle["code"]).jeu
    ids = [jeu.jetons[j] for j in jetons]
    jeu._pause()
    assert post(s + "retirer", {"id": ids[0]})[0] == 403
    assert post(s + "retirer", {"id": ids[0], "jeton": jetons[1]}, jetons[1])[0] == 403 and len(jeu.joueurs) == 3
    assert post(s + "retirer", {"id": ids[0]}, salle["proprio"])[0] == 200 and ids[0] not in jeu.joueurs
    code, r = post(s + "retirer", {"id": ids[1]}, salle["proprio"])
    assert code == 400 and "2 joueurs" in r["erreur"]
    srv.shutdown()


if __name__ == "__main__":
    test_en_ligne()
    server.EN_LIGNE = False
    server.time.time = lambda: horloge[0]
    test_nom()
    test_regles()
    total = sum(partie(n, g) for n in (3, 5, 7, 9, 14) for g in range(3))
    print("OK : départs entre deux manches (%d départs sur 15 parties entières)" % total)
