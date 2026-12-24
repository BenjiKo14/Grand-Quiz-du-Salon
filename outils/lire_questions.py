"""Enregistre la lecture des questions (réglage « lecture ») par la voix de Clari-Minette, en régie.

Usage : python outils/lire_questions.py [--max N]
La voix vient de Phonon (Gradium, licence CC BY-NC 4.0 : jeu gratuit seulement, à citer), sur le serveur du propriétaire :
API compatible OpenAI sur http://127.0.0.1:8880 (ou variable PHONON_URL). Gratuit, environ 1 s par question.
Un fichier par texte : web/voix/lues/<empreinte>.mp3 (empreinte : server.py), et index.json {empreinte: durée}. Reprend là où il
s'est arrêté ; une question corrigée change d'empreinte : relancer, le son de l'ancienne est signalé (rien n'est supprimé).
"""
import io
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from contextlib import redirect_stdout

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.append(os.path.join(RACINE, 'outils'))   # à la fin : outils/stats.py n'est pas le stats.py du jeu
import essais_voix  # noqa: E402
import server  # noqa: E402

URL = os.environ.get('PHONON_URL', 'http://127.0.0.1:8880') + '/v1/audio/speech'
VOIX = 'Ninon'
DOSSIER = os.path.join(RACINE, 'web', 'voix', 'lues')
FILTRE = 'silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.02'


def textes():
    """Tous les textes lus, tels que le jeu les affiche (« Dans la Bible, … » compris)."""
    with redirect_stdout(io.StringIO()):
        banques = server.charger_banques()
    vus = {}
    for type_ in server.LISIBLES:
        for q in banques.get(server.MANCHES[type_].get('banque', type_), []):
            brut = q.get('q') if isinstance(q, dict) else q
            if brut:
                for texte in {brut, server.dans_la_bible(brut, q, None)}:
                    vus[server.empreinte_lue(texte)] = texte
    return vus


def dire(texte, chemin):
    corps = json.dumps({'model': 'gradium/phonon-40m-fr', 'voice': VOIX, 'input': texte, 'response_format': 'wav'}).encode('utf-8')
    req = urllib.request.Request(URL, corps, {'Content-Type': 'application/json'})
    for essai in range(60):
        try:
            wav = urllib.request.urlopen(req, timeout=120).read()
            break
        except urllib.error.HTTPError as e:            # 429 : il est occupé par une autre demande
            if e.code != 429 or essai == 59:
                raise
            time.sleep(1)
    part = chemin + '.part.mp3'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', '-', '-af', FILTRE, '-ac', '1', '-ar', '24000',
                    '-codec:a', 'libmp3lame', '-b:a', '40k', part], input=wav, check=True)
    essais_voix_normaliser(part)
    os.replace(part, chemin)
    return essais_voix.mesure(chemin, 'duree')


def essais_voix_normaliser(chemin, cible=-20.0):
    """Même volume que les autres voix, sans passer en débit variable (les fichiers sont nombreux : 40 kbit/s)."""
    gain = cible - essais_voix.mesure(chemin, 'volume')
    if abs(gain) > 0.8:
        tmp = chemin + '.vol.mp3'
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', chemin, '-af', 'volume=%.1fdB,alimiter=limit=0.95' % gain,
                        '-codec:a', 'libmp3lame', '-b:a', '40k', tmp], check=True)
        os.replace(tmp, chemin)


def main():
    maxi = int(sys.argv[sys.argv.index('--max') + 1]) if '--max' in sys.argv[:-1] else 0
    os.makedirs(DOSSIER, exist_ok=True)
    f_index = os.path.join(DOSSIER, 'index.json')
    index = json.load(open(f_index, encoding='utf-8')) if os.path.exists(f_index) else {}
    tous = textes()
    manquent = [k for k in tous if k not in index or not os.path.exists(os.path.join(DOSSIER, k + '.mp3'))]
    print('%d textes, %d à enregistrer' % (len(tous), len(manquent)), flush=True)
    try:
        for n, k in enumerate(manquent[:maxi or None], 1):
            index[k] = dire(tous[k], os.path.join(DOSSIER, k + '.mp3'))
            if n % 100 == 0:
                essais_voix._ecrire_json(f_index, index)
                print(n, 'faites', flush=True)
    finally:
        essais_voix._ecrire_json(f_index, index)
    vieux = [k for k in index if k not in tous]
    print('%d questions lues, %.0f min%s' % (len(index), sum(index.values()) / 60, ', %d sons ne servent plus' % len(vieux) if vieux else ''))


if __name__ == '__main__':
    main()
