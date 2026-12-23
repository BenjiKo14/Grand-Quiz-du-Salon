"""Des joueurs robots, sans navigateur : ils rejoignent la partie et répondent par l'API, comme des téléphones.

Pratique pour regarder seul l'écran télé (http://localhost:8000/) pendant une vraie partie.
Usage : python outils/robots.py [nombre de joueurs, 2 à 6] [--lancer]
  --lancer : démarre la partie tout de suite (sinon, cliquer « Lancer la partie » sur l'écran télé).
Variable QUIZ_PORT comme pour le serveur. Le journal des étapes s'affiche avec leur durée.
"""
import json
import os
import random
import sys
import time
import urllib.request

U = "http://localhost:%s" % os.environ.get("QUIZ_PORT", "8000")
PRENOMS = ["Camille", "Lulu", "Tonton Marc", "Zoé", "Mamie Jo", "Sacha"]
MENSONGES = ["Un fromage", "Le maire", "Des chaussettes", "Un perroquet", "Le facteur", "Une valise"]
# Le Tiroir à indices : les robots ne connaissent pas la réponse, ils tentent leur chance (et tombent juste de temps en temps).
DEVINETTES = ["Moïse", "Paris", "Napoléon", "Le chat", "Mars", "Mozart"]


def appel(chemin, corps=None):
    req = urllib.request.Request(U + chemin, data=json.dumps(corps).encode() if corps is not None else None,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return json.loads(e.read().decode("utf-8") or "{}")


def main():
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding="utf-8")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    n = max(2, min(6, int(args[0]) if args else 4))
    jetons = []
    for i in range(n):
        d = appel("/api/rejoindre", {"nom": PRENOMS[i], "jeton": "", "avatar": i})
        if d.get("erreur"):
            sys.exit("Impossible de rejoindre : " + d["erreur"])
        jetons.append(d["jeton"])
        time.sleep(0.3)
    print("%d robots sur le plateau." % n)
    if "--lancer" in sys.argv:
        print(appel("/api/lancer", {}))
    prec, t_prec, t0, prevu, erreurs = None, time.time(), None, {}, []
    while True:
        e = appel("/api/etat?jeton=" + jetons[0])
        m = e.get("manche") or {}
        ecran = (e["phase"], m.get("type"), m.get("numero"), m.get("i_q"), (e.get("annonce") or {}).get("genre"))
        now = time.time()
        # temps de lecture : la question est seule jusqu'à t_choix (horloge du serveur) ; on compte les délais de là
        lecture = max(0.0, (e.get("t_choix") or 0) - e["maintenant"])
        if ecran != prec:
            if prec and prec[0] != "lobby":
                print("%6.1f s  %-10s %s" % (now - t_prec, prec[0], " ".join(str(x) for x in prec[1:] if x is not None)), flush=True)
            if e["phase"] != "lobby" and t0 is None:
                t0 = now
            prec, t_prec = ecran, now
            if e["phase"] == "final":
                break
        if e["phase"] == "pause":                     # entre deux manches : tout le monde touche « Continuer »
            for i, jeton in enumerate(jetons):
                k = (i, ecran)
                prevu.setdefault(k, now + 2 + i)
                if now >= prevu[k]:
                    prevu[k] = now + 1e9
                    appel("/api/repondre", {"jeton": jeton, "valeur": "ok"})
        h = e.get("holdup")
        if h and e["phase"] in ("holdup_cible", "holdup_duel"):
            # Le Hold-up : chaque robot tente sa chance ; le serveur refuse ceux qui ne sont ni le braqueur ni la cible
            opts = [o["id"] for o in (h["options"] if e["phase"] == "holdup_cible" else (h.get("question") or {}).get("options", []))]
            for i, jeton in enumerate(jetons):
                k = (i, ecran)
                prevu.setdefault(k, now + lecture + 2 + random.random() * 6)
                if now < prevu[k] or not opts:
                    continue
                prevu[k] = now + 1e9
                r = appel("/api/repondre", {"jeton": jeton, "valeur": random.choice(opts)})
                if r.get("erreur") and not r["erreur"].startswith(("Ce n'est pas à vous", "La cible est déjà", "Choix inconnu", "Trop tard")):
                    erreurs.append("%s : %s" % (ecran, r["erreur"]))
        s = e.get("saisie")
        if s and e["phase"] in ("vote", "theme", "ecrire", "question"):
            for i, jeton in enumerate(jetons):
                k = (i, ecran)
                if k not in prevu:   # chacun répond à son rythme ; le dernier robot laisse parfois filer une question
                    prevu[k] = now + (1e9 if i == n - 1 and random.random() < 0.25 else lecture + 2 + random.random() * 9 + i)
                    if m.get("type") == "tiroir" and e["phase"] == "question" and prevu[k] < 1e8:
                        prevu[k] = now + 3 + random.random() * 30          # Tiroir : certains attendent plusieurs indices
                if now < prevu[k]:
                    continue
                prevu[k] = now + 1e9
                if s["type"] == "nombre":
                    v = [10, 200, 3000, 50000, 7, 99999][i]
                elif s.get("tiroir"):
                    v = random.choice(DEVINETTES)
                elif s["type"] == "texte":
                    v = MENSONGES[i][:s.get("max", 40)]
                elif s["type"] == "course":          # Paillettes : le doigt se pose ou se lève, au hasard
                    v = random.choice(["appui", "lache"])
                elif s["type"] == "ordre":            # Chronologie express : un ordre complet, au petit bonheur
                    v = random.sample([o["id"] for o in s["options"]], len(s["options"]))
                else:
                    v = random.choice(s["options"])["id"]
                if m.get("type") == "roi" and e["phase"] == "question":
                    # Tous contre le roi : chaque robot regarde son propre téléphone ; inutile d'insister s'il ne peut plus répondre
                    moi = (appel("/api/etat?jeton=" + jeton).get("moi") or {})
                    if not moi.get("peut"):
                        continue
                r = appel("/api/repondre", {"jeton": jeton, "valeur": v})
                if r.get("erreur") and r["erreur"] not in ("Ce n'est pas à vous de choisir.", "C'est votre propre mensonge !", "Réponse déjà validée.", "Trop tard !") \
                        and not r["erreur"].startswith(("Trop tard", "Un coéquipier")):   # Tous contre le roi : l'autre camp ou un coéquipier a été plus rapide
                    erreurs.append("%s : %s" % (ecran, r["erreur"]))
        time.sleep(0.3)
    print("Partie finie en %.1f minutes. Refus inattendus : %s" % ((time.time() - t0) / 60, erreurs or "aucun"))
    print("Classement :", [(j["nom"], j["points"]) for i in e["classement"] for j in e["joueurs"] if j["id"] == i])


if __name__ == "__main__":
    main()
