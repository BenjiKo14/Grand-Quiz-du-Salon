"""Résumés des statistiques anonymes des parties (base SQLite écrite par le jeu, voir stats.py à la racine).

Usage :
  python3 outils/stats.py                      # base : QUIZ_STATS, sinon stats.sqlite à la racine du projet
  python3 outils/stats.py --base chemin.sqlite
  python3 outils/stats.py --min 5 --limite 30  # questions posées au moins 5 fois, 30 lignes par tableau
  python3 outils/stats.py --csv dossier/       # un fichier CSV par résumé (ouvrable dans un tableur)

Récupérer la base de Railway : voir outils/en-ligne.md (section « Statistiques »).
Résumés : vue d'ensemble (parties, taux de parties terminées, durée et joueurs moyens), questions les plus ratées et les
plus réussies (réponses humaines seulement), trop faciles ou trop dures, pièges les plus choisis, Pesée la plus mal estimée,
temps et réussite par type de manche, manches au vote (plus votées, moins choisies).
"""
import argparse
import csv
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
import stats  # noqa: E402  (le module stats.py de la racine, pas ce script)


def texte(x):
    if x is None:
        return ""
    if isinstance(x, float):
        return ("%g" % x).replace(".", ",")
    return str(x)


def afficher(titre, cols, lignes, coupe=60):
    print()
    print(titre)
    print("─" * min(100, len(titre)))
    if not lignes:
        print("  (rien pour l'instant)")
        return
    lignes = [[texte(x)[:coupe] for x in l] for l in lignes]
    tailles = [max(len(c), *(len(l[i]) for l in lignes)) for i, c in enumerate(cols)]
    print("  " + "  ".join(c.ljust(t) for c, t in zip(cols, tailles)))
    for l in lignes:
        print("  " + "  ".join(x.ljust(t) for x, t in zip(l, tailles)))


def main():
    a = argparse.ArgumentParser(description="Résumés des statistiques du Grand Quiz du Salon.")
    a.add_argument("--base", default=os.environ.get("QUIZ_STATS") or os.path.join(RACINE, stats.NOM_FICHIER))
    a.add_argument("--min", type=int, default=3, help="nombre minimal de fois qu'une question a été posée (défaut 3)")
    a.add_argument("--limite", type=int, default=20, help="lignes par tableau (défaut 20)")
    a.add_argument("--csv", metavar="DOSSIER", help="exporter chaque résumé dans DOSSIER/<résumé>.csv")
    o = a.parse_args()
    if not os.path.exists(o.base):
        raise SystemExit("Pas de base de statistiques : %s" % o.base)
    tables = stats.ouvrir_resumes(o.base, min_poses=o.min, limite=o.limite)
    if o.csv:
        os.makedirs(o.csv, exist_ok=True)
        for cle, _, cols, lignes in tables:
            with open(os.path.join(o.csv, cle + ".csv"), "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f, delimiter=";")
                w.writerow(cols)
                w.writerows([[texte(x) for x in l] for l in lignes])
        print("%d fichiers CSV écrits dans %s" % (len(tables), o.csv))
        return
    print("Base : %s" % o.base)
    for _, titre, cols, lignes in tables:
        afficher(titre, cols, lignes)


if __name__ == "__main__":
    main()
