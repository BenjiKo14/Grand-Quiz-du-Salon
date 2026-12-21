"""Point d'entrée de l'exécutable « Grand Quiz du Salon » (voir outils/exe/).

Ce que fait le lanceur en plus de server.py :
- si le jeu tourne déjà sur cet ordinateur, il rouvre simplement l'écran télé ;
- sinon il prend le premier port libre à partir de 8000 et démarre le serveur ;
- il ouvre l'écran télé dans Edge, Chrome, Chromium ou Brave, en mode application plein écran et avec le son
  autorisé sans clic (profil séparé, pour que ces réglages s'appliquent même si le navigateur est déjà ouvert) ;
  à défaut, dans le navigateur par défaut ;
- en cas d'erreur, la fenêtre reste ouverte pour qu'on puisse lire le message.

On peut aussi le lancer sans l'exécutable : python lanceur.py
"""
import os
import shutil
import socket
import subprocess
import sys
import urllib.request
import webbrowser

import server

PORTS = range(8000, 8020)


def quiz_deja_lance(port):
    """Vrai si notre jeu répond déjà sur ce port (lancé deux fois par erreur)."""
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/" % port, timeout=1.5) as r:
            return "Grand Quiz" in r.read(20000).decode("utf-8", "replace")
    except (OSError, ValueError):
        return False


def port_libre(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("0.0.0.0", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def navigateurs():
    """Navigateurs de la famille Chromium connus, du plus probable au moins probable, selon le système."""
    if sys.platform == "win32":
        dossiers = [os.environ.get(v) for v in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA")]
        relatifs = [r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe",
                    r"BraveSoftware\Brave-Browser\Application\brave.exe", r"Chromium\Application\chrome.exe"]
        return [os.path.join(d, r) for r in relatifs for d in dossiers if d]
    if sys.platform == "darwin":
        return ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
                "/Applications/Chromium.app/Contents/MacOS/Chromium"]
    noms = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "brave-browser"]
    return [p for p in (shutil.which(n) for n in noms) if p]


def ouvrir_ecran(url):
    for chemin in navigateurs():
        if not os.path.isfile(chemin):
            continue
        profil = server.DONNEES / "navigateur"
        try:
            subprocess.Popen([chemin, "--app=" + url, "--start-fullscreen", "--user-data-dir=" + str(profil),
                              "--autoplay-policy=no-user-gesture-required", "--no-first-run", "--no-default-browser-check",
                              "--disable-features=Translate"],   # pas de « Traduire cette page ? » sur un navigateur en anglais
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print("  Écran télé ouvert en plein écran (F11 pour en sortir).")
            return
        except OSError:
            continue
    webbrowser.open(url)


def lancer():
    for port in PORTS:
        if quiz_deja_lance(port):
            print("Le jeu tourne déjà : j'ouvre l'écran télé.")
            ouvrir_ecran("http://localhost:%d/" % port)
            return
        if port_libre(port):
            server.PORT = port
            server.EN_LIGNE = False            # l'exécutable joue toujours en local (une salle, wifi de la maison)
            server.OUVRIR_ECRAN = ouvrir_ecran
            server.main()
            return
    raise SystemExit("Aucun port libre entre %d et %d." % (PORTS[0], PORTS[-1]))


if __name__ == "__main__":
    for flux in (sys.stdout, sys.stderr):      # un caractère que la console ne sait pas afficher ne doit rien arrêter
        try:
            flux.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    try:
        lancer()
    except (Exception, SystemExit) as e:
        if isinstance(e, SystemExit) and not e.code:
            raise
        print("\nLe jeu n'a pas pu démarrer :", e if isinstance(e, SystemExit) else repr(e))
        if server.EMBALLE:
            input("Appuyez sur Entrée pour fermer cette fenêtre.")
        sys.exit(1)
