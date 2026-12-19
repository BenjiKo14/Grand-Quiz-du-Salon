"""Matières sonores de la séquence d'ouverture, rangées dans essais-voix/sons/ (ignoré par git).

- musique : générique (lyria-4) et boucle de salle d'attente (lyria-3-clip-preview), payants ;
- public : voix isolées (synthèse vocale) qui acclament, rient ou bavardent ; elles sont
  superposées en foule par outils/monter_ouverture.py.

Usage : python outils/sons_ouverture.py [musique] [public]   (sans argument : les deux)
Reprend là où il s'est arrêté : un fichier déjà présent n'est pas régénéré.
"""
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import essais_voix as ev  # noqa: E402

SONS = os.path.join(ev.SORTIE, 'sons')

MUSIQUES = {
    'generique': ('lyria-4',
                  'A 75-second instrumental opening theme for a 1980s French TV game show: big brass '
                  'section, funky slap bass, disco drums, glittery synthesizers, cheesy and joyful, 126 BPM. '
                  '[0:00 - 0:08] suspenseful intro: snare drum roll and rising brass swell building tension. '
                  '[0:08] huge brass fanfare hit with cymbal crash. '
                  '[0:08 - 1:15] the full upbeat main theme, catchy brass melody, ending on a big final chord. '
                  'Instrumental only, no vocals.'),
    'attente': ('lyria-3-clip-preview',
                'Instrumental waiting-room loop for a 1980s TV game show: light bossa-nova lounge groove, '
                'vibraphone, soft electric piano, playful and slightly cheesy, relaxed tempo. '
                'Instrumental only, no vocals.'),
}

FOULE = 'Member of the audience at a live French TV game show. '
PUBLIC = {
    'acclame': (FOULE + 'Cheering and screaming with joy, very loud, long drawn-out shouts',
                ['Ouaaaaais ! Wouhouuuu ! Bravooo !', 'Wouhouuuu ! Ouaaais ! Bravo, bravo !'],
                ['Puck', 'Kore', 'Fenrir', 'Leda', 'Orus', 'Aoede', 'Zephyr', 'Sadachbia', 'Laomedeia', 'Autonoe']),
    'rit': (FOULE + 'Bursting out laughing heartily at a joke, long natural laughter, no words',
            ['<laugh> Ha ha ha ha ha ! <laugh> Oh là là… <laugh>'],
            ['Puck', 'Kore', 'Leda', 'Orus', 'Aoede', 'Umbriel', 'Callirrhoe', 'Achernar']),
    'bavarde': ('Chatting casually with a friend in a noisy hall before a show starts, relaxed, natural',
                ['Tu crois que ça va commencer bientôt ? Moi j\'ai pris des chips, au cas où. On est bien placés, non ? '
                 'Regarde, il y a encore des gens qui arrivent. J\'espère qu\'il y aura des questions faciles.',
                 'Franchement, la dernière fois j\'ai perdu de peu. Cette fois je me suis préparé. Tu as vu le décor ? '
                 'C\'est drôlement bien fait. Bon, on verra bien, l\'important c\'est de s\'amuser.'],
                ['Zephyr', 'Iapetus', 'Despina', 'Schedar', 'Sulafat', 'Algieba']),
}


def musique(nom, modele, consigne):
    chemin = os.path.join(SONS, 'musique_' + nom + '.mp3')
    if os.path.exists(chemin):
        return print('déjà fait  ', os.path.basename(chemin))
    req = urllib.request.Request(
        ev.API + '/interactions', method='POST',
        data=json.dumps({'model': modele, 'input': consigne}).encode('utf-8'),
        headers={'x-goog-api-key': ev.lire_cle(), 'Content-Type': 'application/json',
                 'Api-Revision': '2026-05-20'})
    try:
        with urllib.request.urlopen(req, timeout=320) as r:
            rep = json.loads(r.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        return print('REFUS %s pour %s (%s) : %s' % (e.code, nom, modele, e.read().decode('utf-8', 'replace')[:600]))
    sons = [c for s in rep.get('steps', []) if s.get('type') == 'model_output'
            for c in s.get('content', []) if c.get('type') == 'audio' and c.get('data')]
    if not sons:
        return print('Réponse sans audio pour', nom, ':', json.dumps(rep, ensure_ascii=False)[:600])
    with open(chemin, 'wb') as f:
        f.write(base64.b64decode(sons[-1]['data']))
    print('généré     ', os.path.basename(chemin), sons[-1].get('mime_type', ''))


def public():
    cle = ev.lire_cle()
    for genre, (style, textes, voix) in PUBLIC.items():
        for i, v in enumerate(voix):
            nom = 'public_%s_%02d_%s' % (genre, i, v.lower())
            if os.path.exists(os.path.join(SONS, nom + '.mp3')):
                print('déjà fait  ', nom)
                continue
            ev.enregistrer(nom, ev.synthese(cle, ev.MODELE, v, style, textes[i % len(textes)]), SONS)
            print('généré     ', nom)
            time.sleep(1.2)


if __name__ == '__main__':
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding='utf-8')
    os.makedirs(SONS, exist_ok=True)
    quoi = sys.argv[1:] or ['musique', 'public']
    if 'musique' in quoi:
        for n, (m, c) in MUSIQUES.items():
            musique(n, m, c)
    if 'public' in quoi:
        public()
