"""Fabrique l'exécutable du jeu pour le système sur lequel on le lance (PyInstaller ne sait pas fabriquer pour un autre).

    pip install pyinstaller pillow
    python outils/exe/fabriquer.py

Résultat : dist/Grand-Quiz-du-Salon.exe sous Windows, dist/Grand-Quiz-du-Salon ailleurs. Un seul fichier, qui contient
Python, server.py, web/ (voix et sons compris, sauf les questions lues et les anecdotes) et questions/ : on l'envoie tel quel, il n'y a rien à installer.
GitHub le fabrique tout seul pour Windows, Mac et Linux à chaque étiquette v* (.github/workflows/exe.yml).
"""
import os
import shutil
import subprocess
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NOM = "Grand-Quiz-du-Salon"


def main():
    os.chdir(RACINE)
    icone = os.path.join("outils", "exe", "icone.ico" if sys.platform == "win32" else "icone.png")
    # Sans les questions lues (130 Mo) : la case « Lire les questions » n'est alors pas montrée (LUES, server.py). Pareil pour les
    # voix des anecdotes (SONS_ANECDOTES) : elles restent écrites à l'écran.
    web = os.path.join("build", "web")
    shutil.copytree("web", web, ignore=shutil.ignore_patterns("lues", "anecdotes"), dirs_exist_ok=True)
    commande = [sys.executable, "-m", "PyInstaller", "lanceur.py", "--onefile", "--console", "--noconfirm", "--clean",
                "--name", NOM, "--icon", icone,
                "--add-data", web + os.pathsep + "web", "--add-data", "questions" + os.pathsep + "questions",
                # inutiles au jeu : l'exécutable en est plus léger
                "--exclude-module", "tkinter", "--exclude-module", "unittest", "--exclude-module", "pydoc"]
    subprocess.run(commande, check=True)
    sortie = os.path.join("dist", NOM + (".exe" if sys.platform == "win32" else ""))
    print("Fabriqué : %s (%.0f Mo)" % (sortie, os.path.getsize(sortie) / 1e6))


if __name__ == "__main__":
    main()
