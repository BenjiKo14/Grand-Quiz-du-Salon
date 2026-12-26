"""Vérifie la boîte à idées de l'accueil (avis.py) avec un vrai serveur HTTP et une base temporaire.

Usage : python3 outils/test_avis.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_salles import Client, demarrer, horloge, server  # noqa: E402
import avis  # noqa: E402
import stats  # noqa: E402


def main():
    server.EN_LIGNE = True
    srv, port = demarrer()
    c = Client(port)
    n = [0]

    def envoyer(texte, appareil=None, ip="203.0.113.1", **plus):
        n[0] += 1
        return c.post("/api/avis", dict({"appareil": appareil or "%032x" % n[0], "genre": "idee", "texte": texte}, **plus), ip=ip)[:2]

    with tempfile.TemporaryDirectory() as dossier:
        assert avis.configurer(None) is None and c.get("/api/avis")[1] == {"ouverte": False}
        assert envoyer("Bonjour à tous")[0] == 404
        print("ok  sans base : boîte fermée")

        avis.configurer(os.path.join(dossier, "stats.sqlite"))
        assert c.get("/api/avis")[1] == {"ouverte": True} and avis.liste() == []
        for t in ("", "  \n ", "ok", "x" * 501, "Voir https://spam.example", "allez sur www.truc", "achetez sur truc.com", 12, None):
            assert envoyer(t)[0] == 400, t
        assert envoyer("Un message correct", appareil="abc")[0] == 400
        assert envoyer("Un message correct", genre="autre")[0] == 400
        assert envoyer("Je suis un robot", site="x") == (200, {"ok": True}) and avis.liste() == []
        print("ok  vides, trop longs, liens, illisibles refusés ; robot piégé")

        assert envoyer("Une manche <b>musicale</b>\n\nen équipe\x00 !", appareil="a" * 32) == (200, {"ok": True})
        assert avis.liste()[0][1:] == ("Idée d'ajout", "Une manche <b>musicale</b>\nen équipe !"), avis.liste()
        s, d = envoyer("Encore moi, bonjour", appareil="a" * 32, ip="203.0.113.9")
        assert s == 409 and d["deja"]                               # même depuis une autre connexion
        assert envoyer("Une manche <b>musicale</b>\nen équipe !")[0] == 409
        assert [envoyer("Message du salon %d" % i)[0] for i in range(4)] == [200, 200, 429, 429]
        horloge[0] += avis.JOUR
        assert envoyer("Le lendemain, ça repart")[0] == 200
        print("ok  un par appareil, doublon refusé, trois par connexion et par jour")

        codes = [envoyer("Foule numéro %d" % i, ip="198.51.100.%d" % i)[0] for i in range(avis.PAR_JOUR)]
        assert codes == [200] * (avis.PAR_JOUR - 1) + [429]
        print("ok  plafond du site par jour")

        with open(os.path.join(dossier, "avis.sqlite"), "rb") as f:
            assert b"203.0.113" not in f.read()
        os.environ["QUIZ_STATS_CLE"] = "cle-de-test"
        assert "musicale" not in str(c.get("/stats")[1])
        page = stats._rapport()
        assert "Une manche &lt;b&gt;musicale&lt;/b&gt;" in page and "<b>musicale" not in page
        print("ok  aucune adresse écrite ; lu seulement avec la clé, balises neutralisées")

        avis.configurer(os.path.join(dossier, "absent", "stats.sqlite"))
        assert envoyer("Disque en panne ici")[0] == 503 and "Illisibles" in stats._rapport()
        print("ok  base en panne : message clair, rien ne plante")
    srv.shutdown()


if __name__ == "__main__":
    main()
