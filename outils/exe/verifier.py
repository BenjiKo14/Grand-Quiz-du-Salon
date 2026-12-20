"""Vérifie qu'un jeu lancé (l'exécutable, en général) répond : écran télé, voix, API. Utilisé par .github/workflows/exe.yml.

    python outils/exe/verifier.py http://127.0.0.1
"""
import sys
import time
import urllib.request


def lire(url):
    with urllib.request.urlopen(url, timeout=5) as r:
        return r.read().decode("utf-8", "replace")


def trouver(hote):
    """Le jeu prend le premier port libre à partir de 8000 : on cherche celui où il répond (jusqu'à 90 s)."""
    for _ in range(90):
        for port in range(8000, 8020):
            try:
                if "Grand Quiz" in lire("%s:%d/" % (hote, port)):
                    return "%s:%d" % (hote, port)
            except (OSError, ValueError):
                pass
        time.sleep(1)
    sys.exit("Le jeu ne répond sur aucun port de 8000 à 8019.")


def main(hote):
    base = trouver(hote)
    print("jeu trouvé sur", base)
    controles = [("/", "Grand Quiz"), ("/jouer", "<html"), ("/web/voix/index.json", "holdup.annonce.1"),
                 ("/web/repliques.js", "REPLIQUES"), ("/api/etat", "lobby")]
    for chemin, attendu in controles:
        texte = lire(base + chemin)
        if attendu not in texte:
            sys.exit("%s ne contient pas %r" % (chemin, attendu))
        print("ok", chemin)
    print("L'exécutable répond.")


if __name__ == "__main__":
    main(sys.argv[1].rstrip("/"))
