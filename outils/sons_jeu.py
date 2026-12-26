"""Fabrique les sons que le jeu joue (web/sons/) : musiques de fond et réactions du public.

Matières premières dans essais-voix/sons/ (ignoré par git) : musiques Lyria (payantes) et voix
isolées du public (synthèse vocale), générées ici si elles manquent. Le rendu final, lui, est
entièrement local : boucles sans couture, foule superposée, applaudissements synthétisés.

Usage : python outils/sons_jeu.py            tout (ne régénère pas les matières déjà présentes)
        python outils/sons_jeu.py rendu      seulement le rendu local dans web/sons/
"""
import json
import os
import subprocess
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import monter_ouverture as mo  # noqa: E402
import sons_ouverture as so    # noqa: E402

SORTIE = os.path.join(mo.RACINE, 'web', 'sons')
SR = mo.SR

SANS_VOIX = ' Instrumental only, no vocals.'
MUSIQUES = {
    'reflexion': 'Instrumental thinking-time music for a TV quiz show: steady ticking-clock percussion, pizzicato '
                 'strings, soft marimba, light playful tension, curious mood, 100 BPM, constant energy, seamless loop.',
    'tension': 'Instrumental suspense music for the final round of a TV game show: low pulsing synth bass, timpani '
               'heartbeat, tremolo strings, slowly rising tension, dramatic but fun, constant energy, seamless loop.',
    'entracte': 'Instrumental 1980s TV game show bumper music: upbeat funky brass riff, slap bass, disco drums, '
                'handclaps, joyful and cheesy, 120 BPM, constant energy, seamless loop.',
    'victoire': 'Instrumental victory celebration theme for a 1980s TV game show: triumphant brass fanfare, timpani, '
                'glittery synthesizers, fast and joyful, constant energy.',
}
so.PUBLIC['decu'] = (so.FOULE + 'Long disappointed groan, sympathetic and amused, drawn out, no words',
                     ['Ooooooooh… Aaaah non…', 'Oooooh… Oh là là…'],
                     ['Puck', 'Kore', 'Leda', 'Orus', 'Aoede', 'Umbriel'])


def ecrire(nom, x, cible_db):
    """Met au niveau, limite doucement et encode en MP3 dans web/sons/."""
    x = mo.niveau(x, cible_db)
    x = np.tanh(x / 0.9) * 0.9
    tmp = os.path.join(SORTIE, nom + '.wav')
    with wave.open(tmp, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype('<i2').tobytes())
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', tmp, '-codec:a', 'libmp3lame', '-q:a', '4',
                    os.path.join(SORTIE, nom + '.mp3')], check=True)
    os.remove(tmp)
    return round(len(x) / SR, 2)


def boucle(x, fondu=2.0):
    """Rend un morceau bouclable : sa fin est fondue dans son début."""
    f = int(fondu * SR)
    r = np.linspace(0, 1, f)[:, None]
    y = x[:len(x) - f].copy()
    y[:f] = x[:f] * np.sqrt(r) + x[len(x) - f:] * np.sqrt(1 - r)
    return y


def sans_silences(x):
    m = np.abs(x).max(axis=1) > mo.db(-50)
    i = np.flatnonzero(m)
    return x[i[0]:i[-1] + 1]


def cloche(notes, pas=0.11, tenue=0.5):
    n = int((pas * len(notes) + tenue + 0.4) * SR)
    x = np.zeros(n)
    for k, f in enumerate(notes):
        t = np.arange(n - int(k * pas * SR)) / SR
        x[int(k * pas * SR):] += (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(4 * np.pi * f * t)) * np.exp(-t / (tenue / 2))
    return mo.stereo(mo.fondu(x, 0.002, 0.2))


def roulement(duree=3.0):
    """Roulement de tambour qui enfle, terminé par un coup de cymbale."""
    n = int(duree * SR)
    x = np.zeros(n + SR * 2)
    t_coup = np.arange(int(0.05 * SR))
    for i in np.arange(0, duree, 1 / 28.0):
        d = int((i + mo.alea.uniform(-0.004, 0.004)) * SR)
        if d < 0:
            continue
        x[d:d + len(t_coup)] += mo.alea.standard_normal(len(t_coup)) * np.exp(-t_coup / (0.012 * SR)) * (0.25 + 0.75 * i / duree)
    x = mo.filtre(x, 180, 5000)
    tc = np.arange(SR * 2) / SR
    cymbale = mo.filtre(mo.alea.standard_normal(SR * 2), 3500, None) * np.exp(-tc / 0.5) * 1.3
    grosse = np.sin(2 * np.pi * 70 * tc) * np.exp(-tc / 0.15) * 2.5
    x[n:] += cymbale + grosse
    return mo.salle(mo.stereo(x), 0.6, 0.2)


def rendu():
    os.makedirs(SORTIE, exist_ok=True)
    brut = lambda nom: mo.lire(os.path.join(mo.SONS, 'musique_%s.mp3' % nom))
    durees = {}
    # musiques : le générique tel quel (non bouclé), les autres en boucle
    durees['musique_generique'] = ecrire('musique_generique', brut('generique'), -20)
    for nom in ('attente', 'reflexion', 'tension', 'entracte', 'victoire'):
        durees['musique_' + nom] = ecrire('musique_' + nom, boucle(sans_silences(brut(nom))), -20)
    # public
    durees['brouhaha'] = ecrire('brouhaha', boucle(mo.foule('bavarde', 14, 26, 6, 1800), 3.0), -30)
    for i in (1, 2, 3):
        durees['applaudissements_court_%d' % i] = ecrire('applaudissements_court_%d' % i, mo.applaudissements(2.4, 30), -22)
    for i in (1, 2):
        durees['applaudissements_moyen_%d' % i] = ecrire('applaudissements_moyen_%d' % i, mo.applaudissements(4.5, 50), -21)
        ovation = mo.niveau(mo.applaudissements(8.5, 70), -22)
        cris = mo.niveau(mo.foule('acclame', 22, 4.5), -23)
        ovation[:len(cris)] += cris[:len(ovation)]
        durees['ovation_%d' % i] = ecrire('ovation_%d' % i, ovation, -20)
        durees['acclamations_%d' % i] = ecrire('acclamations_%d' % i, mo.foule('acclame', 8, 2.0), -24)
        durees['deception_%d' % i] = ecrire('deception_%d' % i, mo.foule('decu', 12, 2.2, 0.3), -24)
    for i in (1, 2, 3, 4):
        durees['rires_%d' % i] = ecrire('rires_%d' % i, mo.foule('rit', 11, 1.8, 0.25), -24)
    # petits sons
    durees['ding'] = ecrire('ding', mo.ding(), -24)
    durees['bonne'] = ecrire('bonne', cloche([523.25, 659.25, 783.99, 1046.5]), -22)
    durees['roulement'] = ecrire('roulement', roulement(3.0), -20)
    durees['cymbale'] = ecrire('cymbale', roulement(3.0)[int(2.99 * SR):], -20)   # la fin du roulement, seule (remise des prix)
    t = np.arange(int(0.07 * SR)) / SR                    # petit « tic » du tirage au sort
    durees['tic'] = ecrire('tic', mo.stereo(np.sin(2 * np.pi * 1500 * t) * np.exp(-t / 0.012)), -22)
    # les « areuh », « miaou » et « waf » viennent d'ailleurs : on garde ceux qui sont dans web/sons/
    ancien = os.path.join(SORTIE, 'index.json')
    if os.path.exists(ancien):
        durees.update({k: v for k, v in json.load(open(ancien, encoding='utf-8')).items() if k.startswith(('areuh_', 'miaou_', 'waf_', 'hip', 'hourra'))})
    with open(os.path.join(SORTIE, 'index.json'), 'w', encoding='utf-8') as f:
        json.dump(durees, f, indent=1)
    print('%d sons dans %s' % (len(durees), SORTIE))
    for k, v in durees.items():
        print('  %-28s %6.2f s' % (k, v))


if __name__ == '__main__':
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding='utf-8')
    os.makedirs(mo.SONS, exist_ok=True)
    # La génération est PAYANTE (Lyria) : il faut la demander avec --generer. Par défaut, rendu local seulement.
    if '--generer' in sys.argv[1:]:
        for nom, consigne in MUSIQUES.items():
            so.musique(nom, 'lyria-3-clip-preview', consigne + SANS_VOIX)
        so.public()
    rendu()
