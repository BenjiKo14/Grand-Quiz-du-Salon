"""Vérifie que les questions déjà posées ne reviennent pas, même en ligne et d'une salle à l'autre.

Usage : python3 outils/test_memoire.py
Cas : aucune répétition tant qu'il reste du neuf ; banque épuisée : on ne revoit d'abord que les plus anciennes ; en ligne,
la télé relit la mémoire (route « memoire », jeton de l'animateur obligatoire) et la renvoie en créant la salle suivante ;
mémoire illisible ou bricolée ignorée ; grosse mémoire acceptée ; dix soirées de suite sans question répétée.
"""
import http.client
import io
import json
import os
import sys
import threading
from collections import Counter
from contextlib import redirect_stdout
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402


def main():
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()

    # 1. Tirages sans répétition, puis les plus anciennes d'abord.
    for type_, qs in server.banques_distinctes(banques).items():
        jeu = server.Jeu(banques, memoire=False)
        vues = []
        for _ in qs:
            jeu.themes_vus = set()
            vues.append(server.empreinte(jeu._tirer(type_)))
        assert len(set(vues)) == len(qs), "%s : répétition avant la fin de la banque" % type_
        moitie = set(vues[:(len(vues) + 1) // 2])
        for _ in range(len(moitie)):
            jeu.themes_vus = set()
            e = server.empreinte(jeu._tirer(type_))
            assert e in moitie, "%s : une question récente revient avant les anciennes" % type_
            moitie.discard(e)
    print("1. aucune répétition, puis les plus anciennes d'abord : ok")

    # 2. Un thème choisi épuisé n'efface pas la mémoire des autres thèmes.
    jeu = server.Jeu(banques, memoire=False)
    groupes = jeu._par_theme()
    a, b = sorted(groupes, key=lambda t: len(groupes[t]))[:2]
    jeu.theme = b
    autre = server.empreinte(jeu._tirer("carte"))
    jeu.theme = a
    for _ in range(len(groupes[a]) + 1):
        jeu._tirer("carte")
    assert autre in jeu.deja["qcm"]
    print("2. thème épuisé, les autres restent retenus : ok")

    # 3. En ligne : la mémoire suit la télé d'une salle à l'autre.
    server.BANQUES, server.EN_LIGNE, server.CREATIONS_IP = banques, True, (100, 600)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Requete)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def post(route, corps, jeton=""):
        c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
        c.request("POST", route, json.dumps(corps), {"Content-Type": "application/json", "X-Quiz-Proprio": jeton})
        rep = c.getresponse()
        return rep.status, json.loads(rep.read())

    memoire, posees = {}, Counter()
    for soiree in range(10):                     # dix parties normales : 25 QCM, deux manches votées, la Pesée
        code, d = post("/api/salle", {"deja": memoire})
        assert code == 200, d
        jeu = server.SALLES.trouver(d["code"]).jeu
        for type_, n in (("qcm", 25), ("vf", 5), ("intrus", 5), ("menteur", 5), ("tiroir", 5), ("chrono", 5), ("pesee", 5)):
            for _ in range(n):
                posees[server.empreinte(jeu._tirer(type_))] += 1
        assert post("/api/s/%s/memoire" % d["code"], {})[0] == 403, "sans jeton, pas de mémoire"
        code, r = post("/api/s/%s/memoire" % d["code"], {}, d["proprio"])
        assert code == 200
        memoire = r["deja"]
    assert max(posees.values()) == 1, "une question est revenue en dix parties"
    for mauvais in ([], "x", {"qcm": "abc", "zzz": ["0123456789"], "vf": [1, None, "<script>", "0123456789"]}):
        code, d = post("/api/salle", {"deja": mauvais})
        assert code == 200
        assert server.SALLES.trouver(d["code"]).jeu.deja in ({}, {"vf": ["0123456789"]})
    tout = {t: [server.empreinte(q) for q in qs] for t, qs in server.banques_distinctes(banques).items()}
    code, d = post("/api/salle", {"deja": tout})
    assert code == 200 and server.SALLES.trouver(d["code"]).jeu.deja == tout
    srv.shutdown()
    print("3. en ligne : dix parties, %d questions, aucune répétée ; mémoire bricolée ignorée ; mémoire pleine (%d Ko) : ok"
          % (sum(posees.values()), len(json.dumps(tout)) // 1000))


if __name__ == "__main__":
    main()
    print("Mémoire des questions : tout est bon.")
