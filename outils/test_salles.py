"""Vérifie le jeu en ligne (salles) et ce qui vaut pour les deux modes : temps de réponse mesuré par le téléphone, pas de
fuite de la bonne réponse avant la révélation. Vrai serveur HTTP dans un fil (port libre), fausse horloge.

Usage : python3 outils/test_salles.py
Cas : création (code, jeton), pages et redirections, pilotage refusé sans le jeton (chaque route de ROUTES_PILOTAGE),
routes des joueurs ouvertes, noms filtrés, suppression par le seul propriétaire, nouvelle salle qui ferme l'ancienne,
plafond de 20 salles, limite par adresse IP (qui ne ferme rien), expiration après 2 h sans action (le sondage ne compte
pas), mode local inchangé, temps de réponse borné, aucune bonne réponse dans /api/etat avant la révélation.
"""
import http.client
import io
import json
import os
import random
import sys
import threading
from contextlib import redirect_stdout
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402

horloge = [1000.0]
server.time.time = lambda: horloge[0]


def demarrer():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Requete)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


class Client:
    def __init__(self, port, ip="203.0.113.1"):
        self.port, self.ip = port, ip

    def req(self, methode, chemin, corps=None, proprio=None, ip=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Content-Type": "application/json", "X-Forwarded-For": "%s, 10.0.0.1" % (ip or self.ip)}
        if proprio:
            h[server.EN_TETE_PROPRIO] = proprio
        c.request(methode, chemin, body=json.dumps(corps).encode() if corps is not None else None, headers=h)
        r = c.getresponse()
        brut = r.read()
        c.close()
        try:
            d = json.loads(brut)
        except ValueError:
            d = brut.decode("utf-8", "replace")
        return r.status, d, r.getheader("Location")

    def post(self, chemin, corps=None, **kw):
        return self.req("POST", chemin, corps if corps is not None else {}, **kw)

    def get(self, chemin, **kw):
        return self.req("GET", chemin, **kw)

    def creer(self, ancien=None, ip=None):
        s, d, _ = self.post("/api/salle", proprio=ancien, ip=ip)
        assert s == 200, (s, d)
        return d["code"], d["proprio"]


def cles(obj, trouve=None):
    """Toutes les clés d'un JSON, à toute profondeur."""
    trouve = set() if trouve is None else trouve
    if isinstance(obj, dict):
        for k, v in obj.items():
            trouve.add(k)
            cles(v, trouve)
    elif isinstance(obj, list):
        for v in obj:
            cles(v, trouve)
    return trouve


def avancer_jusqua(jeu, phases, maxi=900, chaque=None):
    phases = (phases,) if isinstance(phases, str) else phases
    for _ in range(int(maxi / 0.2)):
        if jeu.phase in phases:
            if jeu.phase in ("question", "holdup_duel"):   # la question est d'abord seule (T_LECTURE) : on saute la lecture
                horloge[0] = max(horloge[0], jeu.t_choix)
            return
        if chaque:
            chaque()
        horloge[0] += 0.2
        jeu.avancer()
    raise AssertionError("jamais arrivé en %s (bloqué en %s)" % (phases, jeu.phase))


# Ce qui trahirait la bonne réponse (ou l'auteur d'un mensonge, ou la valeur de la Pesée) avant la révélation.
INTERDITES = {"bonne", "vrai", "juste", "auteurs", "accepte", "answer", "raison", "detail", "brut", "verdict", "resultat",
              "succes", "butin", "choix_braqueur", "choix_cible"}


def sans_fuite(jeu, jetons, ou):
    for jeton in [""] + jetons:                                     # la télé (sans jeton) et chaque téléphone
        e = json.loads(json.dumps(jeu.etat(jeton, "http://x/r/ABCD")))
        mauvaises = {k for k in cles(e) & INTERDITES if not (k in ("resultat", "verdict") and _vide(e, k))}
        assert not mauvaises, "%s : %s dans /api/etat en phase %s" % (ou, mauvaises, jeu.phase)


def _vide(e, k):
    """« resultat » / « verdict » présents mais nuls (état de base) : pas une fuite."""
    if k == "resultat":
        return e.get("resultat") is None
    return (e.get("holdup") or {}).get("verdict") is None


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()
    server.BANQUES = banques
    srv, port = demarrer()
    cl = Client(port)

    # ── Mode local : rien ne change ──
    server.EN_LIGNE = False
    server.JEU = server.Jeu(banques, memoire=False)
    server.ADRESSE = "http://192.168.1.2:8000/jouer"
    s, d, _ = cl.get("/")
    assert s == 200 and "Grand Quiz" in d and "ecran" not in d[:0]
    assert cl.get("/jouer")[0] == 200 and cl.get("/demo")[0] == 200 and cl.get("/web/son.js")[0] == 200
    s, e, _ = cl.get("/api/etat")
    assert s == 200 and e["phase"] == "lobby" and e["adresse"] == server.ADRESSE and "salle" not in e
    jt = [cl.post("/api/rejoindre", {"nom": "Lou %d" % i})[1]["jeton"] for i in range(2)]
    assert cl.post("/api/robot", {"action": "ajouter", "niveau": "nul"})[0] == 200, "en local, pas de jeton d'animateur"
    assert cl.post("/api/config", {"manches": 2})[0] == 200
    assert cl.post("/api/supprimer")[0] == 404 and cl.post("/api/salle")[0] == 404
    assert cl.get("/s/ABCD")[0] == 404 and cl.get("/api/s/ABCD/etat")[0] == 404
    assert cl.post("/api/lancer")[0] == 200 and server.JEU.phase == "ouverture"
    assert jt[0] in server.JEU.jetons
    print("1. mode local inchangé (mêmes adresses, aucun jeton) : ok")

    # ── En ligne ──
    server.EN_LIGNE = True
    server.SALLES = server.Salles()
    s, d, _ = cl.get("/")
    assert s == 200 and "Créer une salle" in d
    code, proprio = cl.creer()
    assert len(code) == server.LONGUEUR_CODE and all(c in server.LETTRES_CODE for c in code), code
    assert not set(code) & set("0O1I") and len(proprio) >= 24
    assert cl.get("/s/" + code)[0] == 200 and "plateau" in cl.get("/s/" + code)[1]
    assert cl.get("/r/" + code)[0] == 200 and "Votre prénom" in cl.get("/r/" + code)[1]
    s, _, ou = cl.get("/r/" + code.lower())
    assert s == 302 and ou == "/r/" + code
    s, _, ou = cl.get("/s/ZZZZ" if code != "ZZZZ" else "/s/YYYY")
    assert s == 302 and ou.startswith("/?introuvable=")
    assert cl.get("/jouer")[0] == 302 and cl.get("/api/etat")[0] == 404 and cl.get("/demo")[0] == 404
    s, e, _ = cl.get("/api/s/%s/etat" % code)
    assert s == 200 and e["salle"] == code and e["adresse"] == "http://127.0.0.1:%d/r/%s" % (port, code), e["adresse"]
    server.URL_PUBLIQUE = "https://quiz.exemple.fr"
    assert cl.get("/api/s/%s/etat" % code)[1]["adresse"] == "https://quiz.exemple.fr/r/" + code
    server.URL_PUBLIQUE = ""
    codes = set()
    for i in range(300):
        codes.add(server.Salles().creer("ip%d" % i)[0])
    assert all(len(c) == 4 and not set(c) & set("0O1I") for c in codes) and len(codes) > 290
    print("2. création : code %s, jeton secret, pages /s/ et /r/, redirections, QR code public : ok" % code)

    # Pilotage : chaque route de ROUTES_PILOTAGE refusée sans le jeton, ou avec le jeton d'une autre salle.
    autre_code, autre = cl.creer(ip="198.51.100.7")
    corps = {"memoire": {}, "lancer": {}, "config": {"manches": 3}, "passer": {}, "finir_manche": {}, "lobby": {}, "retirer": {"id": 1},
             "robot": {"action": "ajouter", "niveau": "fort"}, "supprimer": {}, "pause": {"pause": True}, "voix_finie": {"phase": "reveal", "debut": 0}}
    assert set(corps) == set(server.ROUTES_PILOTAGE), "une route de pilotage n'est pas testée"
    jeu = server.SALLES.trouver(code).jeu
    for route, c in corps.items():
        for mauvais in (None, "", autre, proprio[:-1] + ("A" if proprio[-1] != "A" else "B"), "x" * 32, "jéton-été"):
            s, d, _ = cl.post("/api/s/%s/%s" % (code, route), dict(c, proprio=mauvais) if mauvais else c)
            assert s == 403, (route, mauvais, s, d)
            if mauvais and mauvais.isascii():          # en-tête HTTP : ASCII seulement
                assert cl.post("/api/s/%s/%s" % (code, route), c, proprio=mauvais)[0] == 403, (route, mauvais)
    assert jeu.config["manches"] == server.CONFIG_DEFAUT["manches"] and not jeu.joueurs and server.SALLES.trouver(code)
    # Les joueurs, eux, n'ont besoin d'aucun jeton d'animateur.
    s, d, _ = cl.post("/api/s/%s/rejoindre" % code, {"nom": "Anne"})
    assert s == 200 and d["jeton"]
    j1 = d["jeton"]
    j2 = cl.post("/api/s/%s/rejoindre" % code, {"nom": "Bob"})[1]["jeton"]
    assert cl.post("/api/s/%s/repondre" % code, {"jeton": j1, "valeur": 0})[1] == {"erreur": "Trop tard !"}
    # Avec le jeton : tout passe (en-tête ou corps).
    assert cl.post("/api/s/%s/config" % code, {"manches": 1, "questions": 1}, proprio=proprio)[0] == 200
    assert cl.post("/api/s/%s/robot" % code, {"action": "ajouter", "niveau": "nul", "proprio": proprio})[0] == 200
    rid = next(j["id"] for j in jeu.joueurs.values() if j["robot"])
    assert cl.post("/api/s/%s/robot" % code, {"action": "retirer", "id": rid}, proprio=proprio)[0] == 200
    assert cl.post("/api/s/%s/lancer" % code, {}, proprio=autre)[0] == 403 and jeu.phase == "lobby"
    assert cl.post("/api/s/%s/lancer" % code, {}, proprio=proprio)[0] == 200 and jeu.phase == "ouverture"
    assert cl.post("/api/s/%s/passer" % code, {}, proprio=proprio)[0] == 200
    assert cl.post("/api/s/%s/lobby" % code, {}, proprio=proprio)[0] == 200 and jeu.phase == "lobby"
    assert cl.post("/api/s/%s/inconnu" % code, {}, proprio=proprio)[0] == 404
    assert server.SALLES.trouver(autre_code).jeu.phase == "lobby", "l'autre salle n'a pas bougé"
    assert j2 not in server.SALLES.trouver(autre_code).jeu.jetons, "un jeton de joueur ne vaut que dans sa salle"
    print("3. pilotage (%s) refusé sans le jeton ou avec celui d'une autre salle ; joueurs libres : ok"
          % ", ".join(server.ROUTES_PILOTAGE))

    # Noms : longueur bornée, petit filtre.
    for mauvais in ("Connard", "s@lope", "Gros cul", "FDP", "Nique ta"):
        s, d, _ = cl.post("/api/s/%s/rejoindre" % code, {"nom": mauvais})
        assert s == 400 and "télé" in d["erreur"], (mauvais, d)
    assert cl.post("/api/s/%s/rejoindre" % code, {"nom": "x" * 41})[0] == 400
    s, d, _ = cl.post("/api/s/%s/rejoindre" % code, {"nom": "Dominique-Constance"})
    assert s == 200 and len(jeu.joueurs[jeu.jetons[d["jeton"]]]["nom"]) <= server.NOM_MAX
    assert cl.post("/api/s/%s/rejoindre" % code, {"nom": "Pascal"})[0] == 200
    assert not server.nom_grossier("Nazim") and not server.nom_grossier("Monique")
    print("4. noms : 14 lettres au plus, grossièretés refusées (Dominique, Pascal acceptés) : ok")

    # Suppression : jamais par un autre ; par le propriétaire, et la salle disparaît pour tout le monde.
    assert cl.post("/api/s/%s/supprimer" % code, {}, proprio=autre)[0] == 403 and server.SALLES.trouver(code)
    assert cl.post("/api/s/%s/supprimer" % code)[0] == 403 and server.SALLES.trouver(code)
    assert cl.post("/api/s/%s/supprimer" % code, {}, proprio=proprio)[0] == 200
    assert not server.SALLES.trouver(code) and server.SALLES.trouver(autre_code)
    assert cl.get("/api/s/%s/etat" % code)[1] == {"ferme": True}
    s, d, _ = cl.post("/api/s/%s/repondre" % code, {"jeton": j1, "valeur": 0})
    assert s == 404 and d.get("ferme")
    assert cl.get("/s/" + code)[0] == 302
    print("5. suppression par le seul propriétaire ; ensuite « ferme » pour la télé et les téléphones : ok")

    # Une nouvelle salle depuis le même navigateur ferme l'ancienne (et rien d'autre).
    server.SALLES = server.Salles()
    a, ja = cl.creer(ip="192.0.2.1")
    b, jb = cl.creer(ip="192.0.2.2")
    a2, ja2 = cl.creer(ancien=ja, ip="192.0.2.1")
    assert not server.SALLES.trouver(a) and server.SALLES.trouver(a2) and server.SALLES.trouver(b) and ja2 != ja
    assert cl.post("/api/s/%s/lancer" % a2, {}, proprio=ja)[0] == 403, "l'ancien jeton ne vaut plus rien"
    c3, _ = cl.creer(ancien="jeton-invente-par-le-client", ip="192.0.2.3")
    assert len(server.SALLES.salles) == 3 and server.SALLES.trouver(c3)
    print("6. nouvelle salle depuis le même navigateur : l'ancienne est fermée, les autres restent : ok")

    # Plafond de 20 salles, puis limite de créations par adresse IP (qui ne ferme jamais rien).
    server.SALLES = server.Salles()
    jetons = [cl.creer(ip="10.1.0.%d" % i) for i in range(server.MAX_SALLES)]
    s, d, _ = cl.post("/api/salle", ip="10.2.0.1")
    assert s == 503 and "20" in d["erreur"] and len(server.SALLES.salles) == 20, d
    neuf, _ = cl.creer(ancien=jetons[0][1], ip="10.1.0.0")         # remplacer la sienne reste possible au plafond
    assert len(server.SALLES.salles) == 20 and not server.SALLES.trouver(jetons[0][0])
    server.SALLES = server.Salles()
    meme = [cl.creer(ip="10.9.9.9") for _ in range(server.CREATIONS_IP[0])]
    s, d, _ = cl.post("/api/salle", ip="10.9.9.9")
    assert s == 429 and "connexion" in d["erreur"]
    s, d, _ = cl.post("/api/salle", proprio=meme[0][1], ip="10.9.9.9")
    assert s == 429 and all(server.SALLES.trouver(c) for c, _ in meme), "la limite par IP ne ferme rien"
    assert cl.creer(ip="10.9.9.10")[0]
    horloge[0] += server.CREATIONS_IP[1] + 1
    assert cl.creer(ip="10.9.9.9")[0]
    print("7. plafond de %d salles (message clair) ; %d créations par IP en %d min, sans rien fermer : ok"
          % (server.MAX_SALLES, server.CREATIONS_IP[0], server.CREATIONS_IP[1] // 60))

    # Expiration : 2 h sans action ; le sondage seul ne garde pas une salle en vie, une action si.
    server.SALLES = server.Salles()
    vieille, _ = cl.creer(ip="10.3.0.1")
    vive, _ = cl.creer(ip="10.3.0.2")
    for _ in range(12):
        horloge[0] += server.T_INACTIF / 12 - 1
        assert cl.get("/api/s/%s/etat" % vieille)[1].get("salle") == vieille
        cl.post("/api/s/%s/rejoindre" % vive, {"nom": "Zoé"})
    horloge[0] += 30
    assert cl.get("/api/s/%s/etat" % vieille)[1] == {"ferme": True} and server.SALLES.trouver(vive)
    horloge[0] += server.T_INACTIF + 1
    assert not server.SALLES.trouver(vive) and not server.SALLES.salles
    print("8. salle inactive depuis 2 h supprimée (le sondage ne compte pas) : ok")
    srv.shutdown()

    # ── Temps de réponse mesuré par le téléphone, borné par le serveur (les deux modes) ──
    jeu = server.Jeu(banques, memoire=False)
    jt = [jeu.rejoindre("J%d" % i, "")[0] for i in range(6)]
    assert jeu.lancer() is None
    jeu.i_manche = 0
    jeu._intro("qcm")
    avancer_jusqua(jeu, "question")
    d0, bonne = jeu.t_choix, jeu.q["bonne"]
    horloge[0] = d0 + 5.0                               # arrivée au serveur 5 s après l'apparition des choix
    cas = [(None, 5.0), (4.0, 4.0), (0.0, 5.0 - server.RATTRAPAGE_MAX), (3.0, 5.0 - server.RATTRAPAGE_MAX),
           (9.0, 5.0), ("nan", 5.0), (-1, 5.0)]
    for (ecoule, attendu), jeton in zip(cas, jt):
        assert jeu.repondre(jeton, bonne, ecoule) is None
        t = jeu.joueurs[jeu.jetons[jeton]]["t_reponse"] - d0
        assert abs(t - attendu) < 1e-6, (ecoule, t, attendu)
    jeu = server.Jeu(banques, memoire=False)
    jt = [jeu.rejoindre("J%d" % i, "")[0] for i in range(2)]
    assert jeu.lancer() is None
    jeu.i_manche = 0
    jeu._intro("qcm")
    avancer_jusqua(jeu, "question")
    horloge[0] = jeu.t_choix + 0.1                        # arrivée quasi immédiate : jamais avant l'arrivée…
    assert jeu.repondre(jt[0], jeu.q["bonne"], 0.0) is None
    assert abs(jeu.joueurs[jeu.jetons[jt[0]]]["t_reponse"] - (jeu.t_choix + 0.1)) < 1e-6
    horloge[0] = jeu.t_choix + 1.0                        # … ni plus tôt que le minimum plausible
    assert jeu.repondre(jt[1], jeu.q["bonne"], 0.0) is None
    assert abs(jeu.joueurs[jeu.jetons[jt[1]]]["t_reponse"] - (jeu.t_choix + server.T_REPONSE_MIN)) < 1e-6
    # La 4G n'est plus pénalisée : même temps vu par le téléphone = mêmes points, malgré 1,2 s de réseau en plus.
    jeu = server.Jeu(banques, memoire=False)
    jt = [jeu.rejoindre("J%d" % i, "")[0] for i in range(2)]
    assert jeu.lancer() is None
    jeu.i_manche = 0
    jeu._intro("qcm")
    avancer_jusqua(jeu, "question")
    horloge[0] = jeu.t_choix + 3.3
    jeu.repondre(jt[0], jeu.q["bonne"], 3.0)          # wifi
    horloge[0] = jeu.t_choix + 4.5
    jeu.repondre(jt[1], jeu.q["bonne"], 3.0)          # 4G
    avancer_jusqua(jeu, "reveal")
    g = [jeu.joueurs[jeu.jetons[t]]["gain"] for t in jt]
    assert g[0] == g[1] > 0, g
    # Chronologie : la même mesure.
    jeu = server.Jeu(banques, memoire=False)
    jt = [jeu.rejoindre("J%d" % i, "")[0] for i in range(2)]
    assert jeu.lancer() is None
    jeu.i_manche = 1
    jeu._intro("chrono")
    avancer_jusqua(jeu, "question")
    horloge[0] = jeu.t_choix + 6.0
    assert jeu.repondre(jt[0], jeu.q["bonne"], 5.5) is None
    assert abs(jeu.joueurs[jeu.jetons[jt[0]]]["t_reponse"] - (jeu.t_choix + 5.5)) < 1e-6
    print("9. temps de réponse : mesure du téléphone, bornée (minimum %.1f s, rattrapage %.1f s au plus, jamais après "
          "l'arrivée) ; 4G et wifi à égalité : ok" % (server.T_REPONSE_MIN, server.RATTRAPAGE_MAX))

    # ── Aucune bonne réponse dans /api/etat avant la révélation, pour la télé comme pour les téléphones ──
    types = [t for t in server.MANCHES]
    for type_ in types:
        jeu = server.Jeu(banques, memoire=False)
        jeu.config = {"manches": 6, "questions": 2, "explications": True}
        jt = [jeu.rejoindre("J%d" % i, "")[0] for i in range(4)]
        assert jeu.lancer() is None
        for k, jid in enumerate(jeu.jetons.values()):
            jeu.joueurs[jid]["points"] = 400 - 100 * k
        jeu.i_manche = 3
        jeu._intro(type_)

        def jouer():
            sans_fuite(jeu, jt, type_)
            if jeu.phase == "ecrire":
                for i, t in enumerate(jt):
                    jeu.repondre(t, "Mensonge numéro %d" % i)
            elif jeu.phase == "question" and random.random() < 0.3:
                t = random.choice(jt)
                if jeu.saisie["type"] == "nombre":
                    jeu.repondre(t, 42)
                elif jeu.saisie["type"] == "texte":
                    jeu.repondre(t, "Une idée")
                elif jeu.saisie["type"] == "course":          # Paillettes : le doigt se pose ou se lève, au hasard
                    jeu.repondre(t, random.choice(["appui", "lache"]))
                elif jeu.saisie["type"] == "ordre":
                    jeu.repondre(t, [o["id"] for o in jeu.saisie["options"]])
                else:
                    jeu.repondre(t, random.choice(jeu.etat(t, "x")["saisie"]["options"])["id"], random.random() * 3)   # Chacun son thème : à chacun les siennes
        avancer_jusqua(jeu, "reveal", chaque=jouer)
        e = jeu.etat("", "")
        assert e["resultat"], "%s : la révélation montre bien la réponse (le contrôle sait la voir)" % type_
    # Le Hold-up, jusqu'au verdict.
    jeu = server.Jeu(banques, memoire=False)
    jeu.config = {"manches": 6, "questions": 5, "explications": True}
    jt = [jeu.rejoindre("J%d" % i, "")[0] for i in range(4)]
    assert jeu.lancer() is None
    ids = [jeu.jetons[t] for t in jt]
    for jid, p in zip(ids, (500, 300, 200, 100)):
        jeu.joueurs[jid]["points"] = p
    jeu.i_manche, jeu.type, jeu.holdup_apres = 1, "qcm", 1
    jeu.points_debut_manche = {i: jeu.joueurs[i]["points"] for i in ids}
    jeu._phase("scores", server.T_SCORES)

    def duel():
        sans_fuite(jeu, jt, "holdup")
        if jeu.phase == "holdup_duel" and jeu.holdup["braqueur"] not in jeu.holdup["reponses"]:
            b = jt[ids.index(jeu.holdup["braqueur"])]
            jeu.repondre(b, jeu.holdup["q"]["options"][0]["id"])
    avancer_jusqua(jeu, "holdup_verdict", chaque=duel)
    assert jeu.etat("", "")["holdup"]["verdict"]["bonne"] is not None
    print("10. aucune fuite de la bonne réponse avant la révélation (%d manches + Hold-up, télé et téléphones) : ok"
          % len(types))
    print("Salles en ligne : toutes les règles sont respectées.")


if __name__ == "__main__":
    main()
