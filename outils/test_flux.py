"""Vérifie le flux d'état poussé (Server-Sent Events, GET /api/flux et /api/s/CODE/flux). Vrai serveur HTTP dans un fil,
vraie horloge (on mesure des délais).

Usage : python3 outils/test_flux.py
Cas : en-têtes anti-tampon, premier état tout de suite et identique à /api/etat, mise à jour en moins de 150 ms après un
POST (rejoindre, repondre) et après un changement de phase dû au seul temps (aucune requête), battement « : ping » + état
toutes les ~2 s, plafonds (503 → la page sonde /etat), connexion morte libérée, minuteur arrêté sans flux, en ligne : jeton
du téléphone (moi), salle inconnue, fermée ou expirée → {"ferme": true} et fin du flux, un flux ne garde pas la salle en vie.
"""
import http.client
import io
import json
import os
import queue
import socket
import sys
import threading
import time
from contextlib import redirect_stdout
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402

DELAI_MAX = 0.150


def demarrer():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Requete)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv.server_address[1]


class Flux:
    """Un client SSE minimal : chaque événement reçu va dans une file avec son heure d'arrivée."""

    def __init__(self, port, chemin):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=10)
        self.sock.sendall(("GET %s HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nAccept: text/event-stream\r\n\r\n" % (chemin, port)).encode())
        self.f = self.sock.makefile("rb")
        self.statut = int(self.f.readline().split()[1])
        self.entetes = {}
        while True:
            ligne = self.f.readline().decode().strip()
            if not ligne:
                break
            k, v = ligne.split(":", 1)
            self.entetes[k.strip().lower()] = v.strip()
        self.file, self.ferme = queue.Queue(), threading.Event()
        if self.statut == 200:
            threading.Thread(target=self._lire, daemon=True).start()
        else:
            self.corps = json.loads(self.f.read(int(self.entetes.get("content-length", 0))) or b"{}")

    def _lire(self):
        ping = False
        try:
            for brut in self.f:
                ligne = brut.decode("utf-8").rstrip("\n")
                if ligne.startswith(": ping"):
                    ping = True
                elif ligne.startswith("data: "):
                    self.file.put((time.time(), json.loads(ligne[6:]), ping))
                    ping = False
        except (OSError, ValueError):
            pass
        self.ferme.set()

    def suivant(self, cond=lambda e: True, maxi=5.0):
        """Le prochain état qui vérifie cond : (heure d'arrivée, état, précédé d'un ping)."""
        fin = time.time() + maxi
        while True:
            try:
                t, e, ping = self.file.get(timeout=max(0.01, fin - time.time()))
            except queue.Empty:
                raise AssertionError("aucun état attendu reçu en %.1f s" % maxi)
            if cond(e):
                return t, e, ping

    def vider(self):
        while not self.file.empty():
            self.file.get()

    def fermer(self):
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.sock.close()


def req(port, methode, chemin, corps=None, h=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request(methode, chemin, body=json.dumps(corps).encode() if corps is not None else None,
              headers=dict({"Content-Type": "application/json"}, **(h or {})))
    r = c.getresponse()
    d = json.loads(r.read() or b"{}")
    c.close()
    return r.status, d


def sans_heure(e):
    return {k: v for k, v in e.items() if k != "maintenant"}


def attendre(cond, maxi=5.0, msg="condition jamais vraie"):
    fin = time.time() + maxi
    while time.time() < fin:
        if cond():
            return
        time.sleep(0.02)
    raise AssertionError(msg)


def jusqua_question(jeu):
    """Saute les étapes (ouverture, intro, annonce…) en avançant leur fin, sous le verrou du jeu."""
    for _ in range(50):
        with jeu.verrou:
            if jeu.phase == "question":
                # temps de lecture : les propositions apparaissent à t_choix ; on les fait apparaître tout de suite
                if getattr(jeu, "t_choix", None) and jeu.t_choix > time.time():
                    decalage = jeu.t_choix - time.time() + 0.01
                    jeu.t_choix -= decalage
                    jeu.debut -= decalage
                    jeu.fin -= decalage
                return
            jeu.fin = time.time() - 0.01
            jeu.avancer()
    raise AssertionError("jamais arrivé en question (%s)" % jeu.phase)


def main():
    with redirect_stdout(io.StringIO()):
        server.BANQUES = server.charger_banques()
    port = demarrer()

    # ── Mode local ──
    server.EN_LIGNE = False
    server.JEU = jeu = server.Jeu(server.BANQUES, memoire=False)
    server.ADRESSE = "http://192.168.1.2:8000/jouer"
    tv = Flux(port, "/api/flux")
    assert tv.statut == 200, tv.statut
    assert tv.entetes["content-type"].startswith("text/event-stream")
    assert "no-cache" in tv.entetes["cache-control"] and tv.entetes["x-accel-buffering"] == "no", tv.entetes
    t0 = time.time()
    t, e, _ = tv.suivant(maxi=1)
    assert t - t0 < 0.5, "premier état en %.3f s" % (t - t0)
    s, etat = req(port, "GET", "/api/etat")
    assert s == 200 and sans_heure(e) == sans_heure(etat), "le flux doit envoyer exactement l'objet de /api/etat"
    assert abs(e["maintenant"] - time.time()) < 1
    print("1. flux reçu : en-têtes anti-tampon, premier état en %.0f ms, identique à /api/etat : ok" % ((t - t0) * 1000))

    t0 = time.time()
    s, d = req(port, "POST", "/api/rejoindre", {"nom": "Lou"})
    jeton = d["jeton"]
    t, e, _ = tv.suivant(lambda e: len(e["joueurs"]) == 1, maxi=1)
    assert t - t0 < DELAI_MAX, "rejoindre → flux en %.0f ms" % ((t - t0) * 1000)
    d1 = t - t0
    req(port, "POST", "/api/rejoindre", {"nom": "Max"})
    tel = Flux(port, "/api/flux?jeton=" + jeton)
    _, e, _ = tel.suivant(maxi=1)
    assert e["moi"] and e["moi"]["id"] == jeu.jetons[jeton], "le téléphone reçoit son propre état (moi)"
    req(port, "POST", "/api/config", {"manches": 2, "questions": 2, "explications": False})
    req(port, "POST", "/api/lancer")
    jusqua_question(jeu)
    tv.vider()
    t0 = time.time()
    s, d = req(port, "POST", "/api/repondre", {"jeton": jeton, "valeur": 0})
    assert s == 200, d
    t, e, _ = tv.suivant(lambda e: any(j["a_repondu"] for j in e["joueurs"]), maxi=1)
    assert t - t0 < DELAI_MAX, "repondre → flux en %.0f ms" % ((t - t0) * 1000)
    _, e2, _ = tel.suivant(lambda e: e["moi"] and e["moi"].get("reponse") is not None, maxi=1)
    print("2. mise à jour après un POST : rejoindre %.0f ms, repondre %.0f ms (< %d) ; le téléphone voit sa réponse : ok"
          % (d1 * 1000, (t - t0) * 1000, DELAI_MAX * 1000))

    # Changement de phase par le seul temps : aucune requête, le minuteur fait avancer le jeu.
    with jeu.verrou:
        phase = jeu.phase
        jeu.fin = fin = time.time() + 0.4
    tv.vider()
    t, e, _ = tv.suivant(lambda e: e["phase"] != phase, maxi=3)
    assert 0 <= t - fin < DELAI_MAX, "fin de phase → flux en %.0f ms" % ((t - fin) * 1000)
    print("3. %s → %s par le temps, sans requête : reçu %.0f ms après la fin : ok" % (phase, e["phase"], (t - fin) * 1000))

    # Battement : rien ne change pendant 2 s → « : ping » puis l'état complet, « maintenant » à neuf.
    with jeu.verrou:
        jeu.fin = time.time() + 60
    time.sleep(0.2)
    tv.vider()
    t0 = time.time()
    t, e, ping = tv.suivant(maxi=3)
    assert ping and t - t0 <= server.T_BATTEMENT + 0.3, (ping, t - t0)
    assert abs(e["maintenant"] - t) < 0.2
    print("4. battement : « : ping » + état complet en %.2f s sans changement : ok" % (t - t0))

    # Plafond par jeu : 503 au-delà, la page sonde /etat ; une place se libère à la fermeture d'un flux.
    server.MAX_FLUX_JEU = 3
    tiers = Flux(port, "/api/flux")
    refuse = Flux(port, "/api/flux")
    assert refuse.statut == 503 and "erreur" in refuse.corps, refuse.statut
    assert req(port, "GET", "/api/etat")[0] == 200, "repli : /api/etat répond toujours"
    tiers.fermer()        # fermeture brutale : le serveur s'en aperçoit à la prochaine écriture (battement au plus tard)
    attendre(lambda: server.DIFFUSIONS[jeu].n == 2, server.T_BATTEMENT + 1, "connexion morte jamais libérée")
    encore = Flux(port, "/api/flux")
    assert encore.statut == 200
    encore.fermer()
    server.MAX_FLUX_JEU = 30
    server.MAX_FLUX, n_avant = 2, server.N_FLUX[0]
    assert n_avant >= 2 and Flux(port, "/api/flux").statut == 503, "plafond global"
    server.MAX_FLUX = 400
    print("5. limites : 503 au-delà du plafond par jeu et global, /api/etat toujours là, connexion morte libérée : ok")

    tv.fermer()
    tel.fermer()
    attendre(lambda: jeu not in server.DIFFUSIONS, server.T_BATTEMENT + 1, "minuteur jamais arrêté")
    assert server.N_FLUX[0] == 0, server.N_FLUX
    attendre(lambda: not any(t.name == "minuteur" for t in threading.enumerate()), 1, "fil du minuteur encore vivant")
    print("6. plus aucun flux : le minuteur s'arrête : ok")

    # ── En ligne ──
    server.EN_LIGNE = True
    server.SALLES = server.Salles()
    s, d = req(port, "POST", "/api/salle")
    code, proprio = d["code"], d["proprio"]
    sa = server.SALLES.salles[code]
    _, d = req(port, "POST", "/api/s/%s/rejoindre" % code, {"nom": "Zoé"})
    tv = Flux(port, "/api/s/%s/flux" % code)
    tel = Flux(port, "/api/s/%s/flux?jeton=%s" % (code, d["jeton"]))
    _, e, _ = tv.suivant(maxi=1)
    s, etat = req(port, "GET", "/api/s/%s/etat" % code)
    assert e["salle"] == code and sans_heure(e) == sans_heure(etat)
    _, e, _ = tel.suivant(maxi=1)
    assert e["moi"] and e["moi"]["id"] == sa.jeu.jetons[d["jeton"]]
    t0 = time.time()
    req(port, "POST", "/api/s/%s/rejoindre" % code, {"nom": "Léo"})
    t, _, _ = tv.suivant(lambda e: len(e["joueurs"]) == 2, maxi=1)
    assert t - t0 < DELAI_MAX, "en ligne : rejoindre → flux en %.0f ms" % ((t - t0) * 1000)
    vu = sa.vu
    time.sleep(server.T_BATTEMENT + 0.5)
    assert sa.vu == vu, "un flux ouvert ne compte pas comme une activité"
    print("7. en ligne : même état que /etat (salle, moi), mise à jour en %.0f ms, vu inchangé par le flux : ok"
          % ((t - t0) * 1000))

    f = Flux(port, "/api/s/ZZZZ/flux")
    _, e, _ = f.suivant(maxi=1)
    assert f.statut == 200 and e == {"ferme": True} and f.ferme.wait(2), "salle inconnue : ferme puis fin"
    # Salle expirée (2 h sans POST) : le flux le voit lui-même, dit « ferme » et se termine.
    sa.vu = time.time() - server.T_INACTIF - 1
    t0 = time.time()
    _, e, _ = tv.suivant(lambda e: e.get("ferme"), maxi=2)
    assert tv.ferme.wait(2) and tel.ferme.wait(2), "le flux doit se fermer"
    assert code not in server.SALLES.salles
    print("8. salle inconnue ou expirée : {\"ferme\": true} en %.0f ms puis fin du flux : ok" % ((time.time() - t0) * 1000))

    s, d = req(port, "POST", "/api/salle")
    code, proprio = d["code"], d["proprio"]
    tv = Flux(port, "/api/s/%s/flux" % code)
    tv.suivant(maxi=1)
    t0 = time.time()
    assert req(port, "POST", "/api/s/%s/supprimer" % code, {}, {server.EN_TETE_PROPRIO: proprio})[0] == 200
    t, e, _ = tv.suivant(lambda e: e.get("ferme"), maxi=2)
    assert t - t0 < DELAI_MAX and tv.ferme.wait(2), "salle fermée → flux en %.0f ms" % ((t - t0) * 1000)
    attendre(lambda: not server.DIFFUSIONS and server.N_FLUX[0] == 0, 3, "flux ou minuteur restés ouverts")
    print("9. salle fermée par l'animateur : {\"ferme\": true} en %.0f ms, plus aucun flux ni minuteur : ok"
          % ((t - t0) * 1000))

    racine = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for page in ("ecran.html", "telephone.html"):
        texte = open(os.path.join(racine, "web", page), encoding="utf-8").read()
        assert "new EventSource(API + '/flux" in texte and "fetch(API + '/etat" in texte and "T_FLUX_MUET" in texte, page
    print("10. les deux pages ouvrent le flux et gardent le sondage en repli : ok")
    print("Tout est bon.")


if __name__ == "__main__":
    main()
