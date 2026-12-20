"""Vérifie qu'un jeu lancé (l'exécutable, en général) répond : écran télé, voix, API. Utilisé par .github/workflows/exe.yml.

    python outils/exe/verifier.py http://127.0.0.1:8000
"""
import sys
import time
import urllib.request


def lire(url):
    with urllib.request.urlopen(url, timeout=5) as r:
        return r.read().decode("utf-8", "replace")


def main(base):
    for _ in range(90):                    # l'exécutable se décompresse d'abord : jusqu'à 90 s
        try:
            lire(base + "/")
            break
        except OSError:
            time.sleep(1)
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
