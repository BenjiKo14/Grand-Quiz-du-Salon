"""La foule qui crie « Hip hip hip… hourra ! » (fête « triomphe », remise des prix) : web/sons/hip.mp3 et hourra_1, hourra_2.
Des voix isolées (synthèse Gemini, gardées dans essais-voix/sons/), puis superposées avec ffmpeg : rien d'autre à installer.
    python outils/hourra.py"""
import json
import os
import random
import subprocess
import time

import essais_voix as ev

SONS = os.path.join(ev.SORTIE, "sons")
WEB = os.path.join(ev.RACINE, "web", "sons")
VOIX = ["Puck", "Kore", "Fenrir", "Leda", "Orus", "Aoede", "Zephyr", "Sadachbia"]
STYLE = "Member of a cheering crowd, shouting at the top of the lungs with joy, one single shout"
CRIS = {"hipipip": "Hipipip !", "hourra": "Hourraaa !"}
STYLE_HIP = ("Cheering crowd member shouting one single very fast, slurred, continuous word, like the French cheer run together, "
             "no pause at all inside, joyful, at the top of the lungs")
# Les prises où l'on compte bien trois « hip » d'un seul souffle (choix du propriétaire : « hipipip », jamais hip… hip… hip) : début du 1er et du 3e, en s.
PRISES_HIP = {"fenrir": (0.09, 0.37), "puck": (0, 0.24), "zephyr": (0.05, 0.41), "sadachbia": (0, 0.26)}
NET = "silenceremove=start_periods=1:start_threshold=-35dB,areverse,silenceremove=start_periods=1:start_threshold=-40dB,areverse"


def ff(*a):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *a], check=True)


def foule(cri, sortie, coups, long, volume):
    """coups : à quels instants (s) la foule crie ; chaque voix deux fois, plus grave et plus aiguë, à peine décalée."""
    entrees, filtres, n = [], [], 0
    for v in VOIX:
        for _ in range(2):
            for t in coups:
                entrees += ["-i", os.path.join(SONS, "foule_%s_%s.mp3" % (cri, v.lower()))]
                k = random.uniform(0.9, 1.14)
                filtres.append("[%d]aresample=44100,%s,asetrate=%d,aresample=44100,loudnorm=I=-20,aresample=44100,atrim=0:%.2f,afade=t=out:st=%.2f:d=0.12,adelay=%d:all=1,"
                               "pan=stereo|c0=%.2f*c0|c1=%.2f*c0[a%d]" % (n, NET, 44100 * k, long, long - 0.12, 1000 * (t + random.uniform(0, 0.05)), random.uniform(0.3, 1), random.uniform(0.3, 1), n))
                n += 1
    ff(*entrees, "-filter_complex", ";".join(filtres) + ";" + "".join("[a%d]" % i for i in range(n)) + "amix=inputs=%d:normalize=0,volume=0.25,aecho=0.8:0.6:45|80:0.25|0.15,"
       "loudnorm=I=%d:TP=-2,aresample=44100[s]" % (n, volume), "-map", "[s]", "-q:a", "4", os.path.join(WEB, sortie + ".mp3"))


def hipipip(sortie):
    """Chaque prise quatre fois, plus grave ou plus aiguë, étirée pour que les trois « hip » de tous tombent ensemble."""
    entrees, filtres, n = [], [], 0
    for v, (a, b) in PRISES_HIP.items():
        for k in (0.93, 1.0, 1.08, 1.14):
            entrees += ["-i", os.path.join(SONS, "foule_hipipip_%s.mp3" % v)]
            filtres.append("[%d]aresample=44100,pan=mono|c0=c0,atrim=start=%.3f,asetpts=PTS-STARTPTS,asetrate=%d,aresample=44100,atempo=%.3f,loudnorm=I=-20,aresample=44100,atrim=0:0.74,"
                           "afade=t=out:st=0.6:d=0.14,adelay=%d:all=1,pan=stereo|c0=%.2f*c0|c1=%.2f*c0[a%d]" % (n, a, 44100 * k, max(0.5, (b - a) / 0.28 / k), random.uniform(0, 18), random.uniform(0.4, 1), random.uniform(0.4, 1), n))
            n += 1
    ff(*entrees, "-filter_complex", ";".join(filtres) + ";" + "".join("[a%d]" % i for i in range(n)) + "amix=inputs=%d:normalize=0,volume=0.25,aecho=0.8:0.6:45|80:0.2|0.1,"
       "loudnorm=I=-18:TP=-2,aresample=44100[s]" % n, "-map", "[s]", "-q:a", "4", os.path.join(WEB, sortie + ".mp3"))


if __name__ == "__main__":
    random.seed(5)
    os.makedirs(SONS, exist_ok=True)
    cle = ev.lire_cle()
    for cri, texte in CRIS.items():
        for v in VOIX:
            nom = "foule_%s_%s" % (cri, v.lower())
            if not os.path.exists(os.path.join(SONS, nom + ".mp3")):
                ev.enregistrer(nom, ev.synthese(cle, ev.MODELE, v, STYLE_HIP if cri == "hipipip" else STYLE, texte), SONS)
                time.sleep(1.2)
    hipipip("hip")
    foule("hourra", "hourra_1", (0,), 1.15, -17)
    foule("hourra", "hourra_2", (0,), 1.15, -17)
    index = os.path.join(WEB, "index.json")
    d = json.load(open(index, encoding="utf-8"))
    for n in ("hip", "hourra_1", "hourra_2"):
        d[n] = round(float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", os.path.join(WEB, n + ".mp3")])), 2)
        print(n, d[n])
    with open(index, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1)
