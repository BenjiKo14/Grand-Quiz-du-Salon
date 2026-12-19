"""Monte la vidéo de la séquence d'ouverture : images de outils/enregistrer_ouverture.js
+ bande-son fabriquée ici (voix du jeu, musiques, public), calée sur le journal de la capture.

Usage : python outils/monter_ouverture.py [dossier de capture] [fichier de sortie .mp4]
Dépendances : numpy, scipy, ffmpeg. Les sons viennent de web/voix/ et de essais-voix/sons/
(voir outils/sons_ouverture.py). Les applaudissements sont synthétisés ; acclamations, rires
et brouhaha sont des voix de synthèse superposées. Tout cela est provisoire.
"""
import glob
import json
import os
import subprocess
import sys
import wave

import numpy as np
from scipy import signal

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SONS = os.path.join(RACINE, 'essais-voix', 'sons')
SR = 48000
alea = np.random.default_rng(1987)


def db(x):
    return 10 ** (x / 20)


def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(np.square(x))) + 1e-9)


def lire(chemin, mono=False):
    """Décode un fichier audio en tableau flottant (n, 2), ou (n,) si mono."""
    brut = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', chemin, '-ac', '1' if mono else '2',
                           '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    x = np.frombuffer(brut, dtype=np.float32).astype(np.float64)
    return x if mono else x.reshape(-1, 2)


def niveau(x, cible_db):
    """Ramène le son au niveau moyen voulu (mesuré sur ses passages non silencieux)."""
    m = np.abs(x).reshape(len(x), -1).max(axis=1)
    actif = x[m > db(-45)] if (m > db(-45)).any() else x
    gain = min(cible_db - rms_db(actif), 20.0)             # borné : on ne remonte pas un quasi-silence
    niveau.maxi = max(getattr(niveau, 'maxi', -99.0), gain)
    return x * db(gain)


def fondu(x, entree=0.0, sortie=0.0):
    x = x.copy()
    a, b = int(entree * SR), int(sortie * SR)
    forme = (lambda r: r[:, None]) if x.ndim == 2 else (lambda r: r)
    if a:
        x[:a] *= forme(np.linspace(0, 1, a))
    if b:
        x[-b:] *= forme(np.linspace(1, 0, b))
    return x


def stereo(x, pan=0.0):
    """Mono vers stéréo, pan de -1 (gauche) à 1 (droite)."""
    a = (pan + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)], axis=1)


def vitesse(x, facteur):
    """Rejoue plus vite ou plus lentement (change aussi la hauteur) : une autre « personne »."""
    n = int(len(x) / facteur)
    return np.interp(np.arange(n) * facteur, np.arange(len(x)), x)


def salle(x, duree=0.9, dose=0.35):
    """Réverbération simple : convolution par un bruit qui s'éteint."""
    n = int(duree * SR)
    ri = alea.standard_normal((n, 2)) * np.exp(-np.arange(n) / (duree * SR / 5))[:, None]
    ri /= np.sqrt((ri ** 2).sum(axis=0))
    mouille = np.stack([np.append(signal.fftconvolve(x[:, c], ri[:, c]), 0.0) for c in (0, 1)], axis=1)
    sec = np.vstack([x, np.zeros((n, 2))])
    return sec * (1 - dose) + mouille * dose


def filtre(x, bas=None, haut=None):
    if bas and haut:
        sos = signal.butter(2, [bas, haut], 'bandpass', fs=SR, output='sos')
    elif haut:
        sos = signal.butter(2, haut, 'lowpass', fs=SR, output='sos')
    else:
        sos = signal.butter(2, bas, 'highpass', fs=SR, output='sos')
    return signal.sosfilt(sos, x, axis=0)


def applaudissements(duree, mains):
    """Chaque spectateur claque à son rythme ; un claquement est un souffle de bruit très bref."""
    n = int(duree * SR)
    sortie = np.zeros((n, 2))
    t_clap = np.arange(int(0.03 * SR))
    for _ in range(mains):
        cadence = alea.uniform(3.2, 5.2)
        instants = np.cumsum(alea.normal(1 / cadence, 0.02, int(duree * cadence) + 2)) - alea.uniform(0, 0.3)
        train = np.zeros(n)
        for t in instants:
            i = int(t * SR)
            if 0 <= i < n - len(t_clap):
                train[i:i + len(t_clap)] += alea.standard_normal(len(t_clap)) * np.exp(-t_clap / (alea.uniform(0.004, 0.008) * SR)) * alea.uniform(0.6, 1)
        centre = alea.uniform(900, 2600)
        sortie += stereo(filtre(train, centre * 0.6, centre * 1.8), alea.uniform(-0.9, 0.9))
    t = np.arange(n) / SR
    enveloppe = np.minimum(1, t / 0.35) * np.minimum(1, np.maximum(0, (duree - t) / (duree * 0.45))) ** 1.5
    return salle(sortie * enveloppe[:, None], 0.8, 0.3)


def foule(genre, personnes, duree, etalement=0.35, coupe=3500):
    """Superpose des voix isolées (et leurs variantes plus aiguës ou plus graves) en une foule."""
    fichiers = sorted(glob.glob(os.path.join(SONS, 'public_%s_*.mp3' % genre)))
    if not fichiers:
        return np.zeros((int(duree * SR), 2))
    n = int(duree * SR)
    sortie = np.zeros((n + SR, 2))
    for k in range(personnes):
        x = lire(fichiers[alea.integers(len(fichiers))], mono=True)
        x = vitesse(x, alea.uniform(0.88, 1.15))
        if len(x) < n:                                   # son trop court : on le fait tourner en boucle
            x = np.roll(np.tile(x, n // len(x) + 2), int(alea.integers(len(x))))
        debut = 0
        if len(x) > n:                                   # parmi quelques extraits au hasard, le plus sonore
            essais = [int(alea.uniform(0, len(x) - n)) for _ in range(6)]
            debut = max(essais, key=lambda d: np.square(x[d:d + n]).sum())
        x = fondu(niveau(x[debut:debut + n], -20), 0.05, min(0.5, duree / 3))
        i = int(alea.uniform(0, etalement) * SR)
        sortie[i:i + len(x)] += stereo(x, alea.uniform(-0.9, 0.9))[:len(sortie) - i]
    sortie = filtre(sortie[:n], 180, coupe)
    return salle(fondu(sortie, 0.02, min(0.6, duree / 3)), 1.0, 0.45)


def ding():
    t = np.arange(int(0.9 * SR)) / SR
    x = sum(np.sin(2 * np.pi * f * t) * np.exp(-t / d) * g for f, d, g in ((1318.5, 0.25, 1), (1975.5, 0.18, 0.5), (2637, 0.1, 0.3)))
    return stereo(fondu(x, 0.002, 0.1))


def main():
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding='utf-8')
    capture = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(RACINE, 'essais-voix', 'capture'))
    sortie = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.path.join(RACINE, 'essais-voix', 'ouverture.mp4'))
    with open(os.path.join(capture, 'journal.json'), encoding='utf-8') as f:
        j = json.load(f)
    images, t0 = j['images'], j['images'][0]['t']
    ev = [dict(e, t=e['t'] - t0) for e in j['journal']]
    quand = lambda k, **c: [e['t'] for e in ev if e['k'] == k and all(e.get(a) == b for a, b in c.items())]
    t_son, t_lancement = quand('son')[0], quand('lancement')[0]
    t_fin = quand('phase', phase='intro')[0] - 0.15       # on coupe juste avant la manche 1
    n = int(t_fin * SR)
    pistes = {k: np.zeros((n + 8 * SR, 2)) for k in ('voix', 'musique', 'public')}

    def poser(piste, x, t):
        i = max(0, int(t * SR))
        x = x[:len(pistes[piste]) - i]
        pistes[piste][i:i + len(x)] += x

    # ── les voix du jeu, là où le jeu les a lancées ──
    voix = []
    for e in ev:
        if e['k'] != 'voix' or e['t'] >= t_fin - 0.5:
            continue
        x = niveau(lire(os.path.join(RACINE, e['src'].lstrip('/').replace('/', os.sep)), mono=True), -18)
        poser('voix', stereo(x), e['t'] + 0.05)
        voix.append((os.path.basename(e['src']), e['t'] + 0.05, e['t'] + 0.05 + len(x) / SR))
    fin_de = lambda prefixe: [f for nom, d, f in voix if nom.startswith(prefixe)]
    for (a, _, fa), (b, db_, _) in zip(voix, voix[1:]):
        if fa > db_:
            print('ATTENTION : %s déborde de %.2f s sur %s' % (a, fa - db_, b))

    # ── les musiques ──
    attente = lire(os.path.join(SONS, 'musique_attente.mp3'))
    attente = attente[:int((t_lancement - t_son + 0.3) * SR)]
    poser('musique', fondu(niveau(attente, -27), 1.0, 1.5), t_son)
    t_nom = [d for nom, d, f in voix if nom.startswith('ouverture.nom')][0]
    generique = lire(os.path.join(SONS, 'musique_generique.mp3'))
    t_gen = t_nom - 9.0                                    # la fanfare (9 s dans le fichier) tombe sur le nom
    generique = generique[:int((t_fin - t_gen) * SR)]
    poser('musique', fondu(niveau(generique, -21), 0.0, 1.2), t_gen)

    # ── le public ──
    poser('public', fondu(niveau(foule('bavarde', 14, t_lancement + 1.5, 6, 1800), -36), 1.5, 2.5), 0)
    for t in quand('arrivee'):
        poser('public', ding() * db(-22), t + 0.1)
        poser('public', niveau(applaudissements(1.6, 14), -34), t + 0.3)
    for e in ev:
        if e['k'] != 'applaudir':
            continue
        d, grand = e['duree'], e['duree'] >= 4
        poser('public', niveau(applaudissements(d + (1.5 if grand else 0.6), 70 if grand else 30), -23 if grand else -28), e['t'])
        poser('public', niveau(foule('acclame', 22 if grand else 5, min(d, 4.5) if grand else 1.6), -24 if grand else -31), e['t'] + 0.05)
    for cle, taille, force in (('ouverture.merci', 9, -29), ('ouverture.presentation', 12, -27), ('ouverture.programme', 8, -30)):
        for f in fin_de(cle):
            poser('public', niveau(foule('rit', taille, 1.7, 0.25), force), f - 0.15)
    for f in fin_de('ouverture.bienvenue'):
        poser('public', niveau(foule('rit', 10, 1.4, 0.25), -28), f - 0.2)
    for f in fin_de('ouverture.merci'):                    # « Non, continuez. » : les applaudissements repartent
        poser('public', niveau(applaudissements(1.8, 45), -26), f - 0.3)

    # ── musique et public s'effacent sous la voix ──
    # L'atténuation suit les répliques entières (journal), pas l'enveloppe de la voix :
    # la musique ne remonte donc pas dans les silences d'une phrase.
    gain = np.zeros(len(pistes['voix']))
    for _, d, f in voix:
        gain[max(0, int((d - 0.3) * SR)):int((f + 0.4) * SR)] = 1
    rampe = int(0.3 * SR)
    gain = np.convolve(gain, np.ones(rampe) / rampe, 'same')[:, None]
    pistes['musique'] *= db(-15 * gain)
    pistes['public'] *= db(-7 * gain)

    mix = sum(pistes.values())[:n]
    mix = fondu(mix, 0.4, 1.2)
    mix = np.tanh(mix * db(3) / 0.95) * 0.95               # +3 dB puis limiteur doux, crête sous -0,4 dB
    chemin_wav = os.path.join(capture, 'bande_son.wav')
    with wave.open(chemin_wav, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype('<i2').tobytes())

    # ── contrôle chiffré (personne n'a écouté) ──
    m = (gain[:n, 0] > 0.9)
    fond = (pistes['musique'] + pistes['public'])[:n]
    print('gain maximal appliqué à un son : %+.1f dB' % niveau.maxi)
    print('durée %.1f s ; crête du mixage %.1f dB ; niveau moyen %.1f dB' % (t_fin, 20 * np.log10(np.abs(mix).max()), rms_db(mix)))
    print('pendant les répliques : voix %.1f dB, musique + public %.1f dB (écart %.1f dB)'
          % (rms_db(pistes['voix'][:n][m]), rms_db(fond[m]), rms_db(pistes['voix'][:n][m]) - rms_db(fond[m])))
    print('entre les répliques : musique + public %.1f dB' % rms_db(fond[~m]))
    for k, p in pistes.items():
        print('  piste %-8s niveau moyen %.1f dB, crête %.1f dB' % (k, rms_db(p[:n]), 20 * np.log10(np.abs(p[:n]).max() + 1e-9)))

    # ── les images, à leur vraie cadence, puis l'assemblage ──
    liste = os.path.join(capture, 'images.txt')
    with open(liste, 'w', encoding='utf-8') as f:
        f.write('ffconcat version 1.0\n')
        for a, b in zip(images, images[1:] + [dict(images[-1], t=images[-1]['t'] + 0.04)]):
            f.write('file images/%s\nduration %.4f\n' % (a['f'], max(0.001, b['t'] - a['t'])))
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', 'images.txt', '-i', chemin_wav,
                    '-vf', 'fps=30,fade=t=in:st=0:d=0.5,fade=t=out:st=%.2f:d=0.9,format=yuv420p' % (t_fin - 0.9),
                    '-t', '%.2f' % t_fin, '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
                    '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11', '-ar', '48000', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', sortie], check=True, cwd=capture)
    print('vidéo :', sortie)


if __name__ == '__main__':
    main()
