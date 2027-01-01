"""Essais de voix pour Jean-Mi Paillettes (synthèse vocale Gemini).

Bibliothèque standard uniquement. La clé est lue dans la variable d'environnement
GEMINI_API_KEY, sinon dans le fichier .env à la racine (ignoré par git), sinon dans les
variables utilisateur Windows. Elle n'est jamais affichée.

Usage :
  python outils/essais_voix.py --test    un seul appel, pour vérifier que l'API répond
  python outils/essais_voix.py --voix    affiche les voix masculines connues de l'API
  python outils/essais_voix.py           génère tous les essais (reprend là où il s'est arrêté)
  python outils/essais_voix.py --jeu [préfixes]  génère dans web/voix/ les voix du jeu (toutes par défaut)

Les fichiers vont dans essais-voix/ (ignoré par git), avec une page ecoute.html.
"""
import base64
import html
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = 'https://generativelanguage.googleapis.com/v1beta'
MODELE = 'gemini-3.8-flash-tts'
MODELE_LEGER = 'gemini-3.8-flash-lite-tts'
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = os.path.join(RACINE, 'essais-voix')

ANIMATEUR = ('French TV game show host from the 1980s, hammy and very sure of himself, '
             'fast pace, big smile in the voice, speaking French from France')
VOIX_OFF = ('Deep, solemn French TV announcer introducing the star of the show, '
            'slow build-up with rising excitement')

ACCUEIL = ('Merci, merci ! Arrêtez… Non, continuez. Bienvenue au Grand Quiz du Salon, '
           'le seul jeu télé qui se joue en chaussettes !')
ANNONCE = ('Mesdames et messieurs… en direct de votre salon… la star du samedi soir… '
           'JEAN-MI… PAILLETTES !')

# Timbres supposés masculins (à confirmer avec --voix, sinon à l'oreille).
TIMBRES = ['Puck', 'Fenrir', 'Sadachbia', 'Orus', 'Achird', 'Algenib']
VOIX_JEU = 'Fenrir'  # timbre utilisé pour comparer les indications de jeu

# (groupe, nom de fichier, modèle, voix, style, texte)
ESSAIS = [('1. Même réplique, six timbres', 'timbre_' + v.lower(), MODELE, v, ANIMATEUR, ACCUEIL)
          for v in TIMBRES]
ESSAIS += [
    ('2. Indications de jeu (voix ' + VOIX_JEU + ')', 'jeu_suspense', MODELE, VOIX_JEU,
     'Whispered suspense, slow, holding his breath, French game show host',
     'Attention… la jauge s\'affole…'),
    ('2. Indications de jeu (voix ' + VOIX_JEU + ')', 'jeu_joie', MODELE, VOIX_JEU,
     'Overjoyed, almost shouting, mock outrage, French game show host',
     'Tout le monde a bon ! Je vais devoir durcir le ton.'),
    ('2. Indications de jeu (voix ' + VOIX_JEU + ')', 'jeu_consternation', MODELE, VOIX_JEU,
     'Dismayed, deadpan, theatrical disappointment, French game show host',
     'Personne ?! Je ne dirai rien. Mais je n\'en pense pas moins.'),
    ('2. Indications de jeu (voix ' + VOIX_JEU + ')', 'jeu_balises', MODELE, VOIX_JEU, ANIMATEUR,
     'Merci, merci ! <laugh> Arrêtez… <short pause> Non, continuez.'),
    ('3. Voix off du générique', 'voixoff_charon', MODELE, 'Charon', VOIX_OFF, ANNONCE),
    ('3. Voix off du générique', 'voixoff_alnilam', MODELE, 'Alnilam', VOIX_OFF, ANNONCE),
    ('4. Modèle léger (même réplique, voix Puck)', 'leger_puck', MODELE_LEGER, 'Puck', ANIMATEUR, ACCUEIL),
]
# Voix françaises natives de la bibliothèque étendue (GET /voices, genre masculin, fr-FR).
G5 = '5. Voix françaises natives (Paris)'
ESSAIS += [(G5, 'natif_' + v.replace('fr-fr-', '').replace('-', ''), MODELE, v, ANIMATEUR, ACCUEIL)
           for v in ['fr-fr-podcaster-2', 'fr-fr-training-2', 'fr-fr-concierge-2', 'fr-fr-tutor-8']]
ESSAIS += [(G5, 'natif_voixoff_assistant4', MODELE, 'fr-fr-assistant-4', VOIX_OFF, ANNONCE)]

# Deuxième tour : les deux timbres préférés, avec une indication de jeu par réplique
# (champ de style) et des balises ponctuelles dans le texte (<laugh>, <short pause>, <sigh>).
BASE = 'French TV game show host from the 1980s, hammy, speaking French from France. '
JEUX = [
    ('merci', BASE + 'Basking in the applause, falsely modest, then cheeky and greedy for more',
     'Merci, merci ! <laugh> Arrêtez… <short pause> Non, continuez.'),
    ('bienvenue', BASE + 'Booming, triumphant show opening, rolling the words, big finish on the last word',
     'Bienvenue au Grand Quiz du Salon, le seul jeu télé qui se joue en chaussettes !'),
    ('presentation', BASE + 'Admiring at first, then a conspiratorial aside, then a deadpan punchline',
     'Regardez-moi cette star ! On me dit que ça a révisé toute la semaine. <short pause> On m\'a menti.'),
    ('suspense', BASE + 'Whispering, slow, unbearable suspense, almost holding his breath',
     'Attention… <short pause> la jauge s\'affole…'),
    ('consternation', BASE + 'Theatrically appalled, long-suffering, dry and disappointed',
     '<sigh> Personne ?! Je ne dirai rien. Mais je n\'en pense pas moins.'),
    ('final', BASE + 'Jubilant, shouting over the crowd, then mischievous teasing of the losers',
     'Et la victoire est là ! Félicitations ! Pour les autres… il reste la vaisselle. <laugh> On remet ça ?'),
]
G0 = 'Nouveau — Achird et Puck avec indications de jeu'
ESSAIS = [(G0, 'jeu2_%s_%s' % (nom, v.lower()), MODELE, v, style, texte)
          for nom, style, texte in JEUX for v in ('Achird', 'Puck')] + ESSAIS


# ── Première minute : du générique au lancement de la manche 1 (fichiers joués par le jeu) ──
VOIX_JEAN_MI = 'Achird'
VOIX_ANNONCE = 'Charon'  # voix off du générique (choix du propriétaire)
CLES_MINUTE = ['lobby.vide', 'lobby.arrivee', 'ouverture.voixoff', 'ouverture.nom', 'ouverture.merci', 'ouverture.bienvenue',
               'ouverture.candidats', 'ouverture.presentation', 'ouverture.programme',
               'ouverture.prets', 'ouverture.sans3d', 'intro.qcm']
VOIX_MINUTE = {
    # Même énergie que le cri du nom, sinon on croit entendre deux hommes ; dire le texte AVEC le nom, puis couper avant.
    'ouverture.voixoff': (VOIX_ANNONCE, 'Deep French TV announcer shouting the introduction of the star like a boxing ring '
                                        'announcer: loud, projected, full of energy and excitement from the very first word, '
                                        'drawn out, triumphant, then shouting the name of the star at the climax'),
    'ouverture.nom': (VOIX_ANNONCE, 'Deep French TV announcer shouting the name of the star '
                                    'at the climax of the introduction, drawn out, triumphant'),
}
VOIX_CLARI = 'fr-fr-podcaster-7'   # Clari-Minette (choix du propriétaire) : la plus proche de la voix Phonon qui lit les questions
CLARI = ('Clear, bright, high-pitched young female voice, control-room assistant of a TV show, speaking French from France, natural '
         'and funny; always keep the high pitch. ')
VOIX_MINUTE.update({
    'regie.tel': (VOIX_CLARI, CLARI + 'Thinking she is off the air, busy with something silly, chatty'),
    'regie.bonsoir': (VOIX_CLARI, CLARI + 'Caught off guard: startled, flustered, then a charming bright hello, then sly on the last sentence'),
    'regie.oups': (VOIX_CLARI, CLARI + 'Fake innocence, giggling, not sorry at all'),
    'adieu.clari': (VOIX_CLARI, CLARI + 'Warm cheerful goodbye, then a mischievous deadpan punchline'),
})   # « regie.coupe » : coupée ou déformée au montage, après la synthèse
ANIM = 'French TV game show host from the 1980s, hammy, speaking French from France. '
VOIX_MINUTE.update({
    'ouverture.merci': (VOIX_JEAN_MI, ANIM + 'Basking in the applause, falsely modest, then cheeky and greedy for more'),
    'ouverture.bienvenue': (VOIX_JEAN_MI, ANIM + 'Booming, triumphant show opening, rolling the words, big finish on the last word'),
    'ouverture.sans3d': (VOIX_JEAN_MI, ANIM + 'Booming, triumphant show opening, then whipping up the crowd'),
    'ouverture.presentation': (VOIX_JEAN_MI, ANIM + 'Admiring at first, then a teasing aside with a deadpan punchline'),
    'ouverture.prets': (VOIX_JEAN_MI, ANIM + 'Whipping up the crowd, shouting, explosive energy on the last words'),
})


def lire_cle():
    cle = os.environ.get('GEMINI_API_KEY', '').strip()
    if not cle:
        try:
            with open(os.path.join(RACINE, '.env'), encoding='utf-8-sig') as f:
                for ligne in f:
                    nom, _, valeur = ligne.partition('=')
                    if nom.strip() == 'GEMINI_API_KEY':
                        cle = valeur.strip().strip('"\'')
        except OSError:
            pass
    if not cle and sys.platform == 'win32':
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as k:
                cle = str(winreg.QueryValueEx(k, 'GEMINI_API_KEY')[0]).strip()
        except OSError:
            cle = ''
    if not cle:
        sys.exit('Clé absente : la mettre dans le fichier .env (GEMINI_API_KEY=...) '
                 'ou dans la variable d\'environnement GEMINI_API_KEY.')
    return cle


def appel(cle, chemin, corps=None):
    """Appelle l'API ; en cas d'erreur, affiche le message du serveur et s'arrête."""
    req = urllib.request.Request(
        API + chemin,
        data=json.dumps(corps).encode('utf-8') if corps is not None else None,
        headers={'x-goog-api-key': cle, 'Content-Type': 'application/json'},
        method='POST' if corps is not None else 'GET')
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.loads(r.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        detail = e.read().decode('utf-8', 'replace')[:1500]
        sys.exit('Erreur HTTP %s sur %s\n%s' % (e.code, chemin, detail))
    except urllib.error.URLError as e:
        sys.exit('Connexion impossible : %s' % e.reason)


def synthese(cle, modele, voix, style, texte):
    rep = appel(cle, '/interactions', {
        'model': modele,
        'input': [{'type': 'user_input', 'content': [{
            'type': 'text', 'text': texte,
            'annotations': [{'type': 'speech_metadata', 'style': style}]}]}],
        'response_format': {'type': 'audio'},
        'generation_config': {'speech_config': [{'voice': voix}]},
    })
    sons = [c for s in rep.get('steps', []) if s.get('type') == 'model_output'
            for c in s.get('content', []) if c.get('type') == 'audio' and c.get('data')]
    if not sons:
        sys.exit('Réponse sans audio :\n' + json.dumps(rep, ensure_ascii=False)[:1500])
    return base64.b64decode(sons[-1]['data'])


def enregistrer(nom, wav, dossier=SORTIE):
    """Écrit le WAV puis le convertit en MP3 si ffmpeg est présent. Renvoie le nom du fichier."""
    chemin_wav = os.path.join(dossier, nom + '.wav')
    with open(chemin_wav, 'wb') as f:
        f.write(wav)
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        return nom + '.wav'
    chemin_mp3 = os.path.join(dossier, nom + '.mp3')
    r = subprocess.run([ffmpeg, '-y', '-loglevel', 'error', '-i', chemin_wav,
                        '-codec:a', 'libmp3lame', '-q:a', '3', chemin_mp3])
    if r.returncode != 0 or not os.path.exists(chemin_mp3):
        return nom + '.wav'
    os.remove(chemin_wav)
    return nom + '.mp3'


def existant(nom):
    for ext in ('.mp3', '.wav'):
        if os.path.exists(os.path.join(SORTIE, nom + ext)):
            return nom + ext
    return None


def page_ecoute(faits, nom_page='ecoute.html'):
    lignes = ['<!doctype html><html lang="fr"><meta charset="utf-8"><title>Essais de voix</title>',
              '<style>body{font:16px/1.5 system-ui,sans-serif;max-width:820px;margin:2em auto;padding:0 1em}'
              'h2{margin-top:2em}.e{border:1px solid #ccc;border-radius:8px;padding:.7em 1em;margin:.7em 0}'
              '.t{font-style:italic}.s{color:#666;font-size:.85em}audio{width:100%;margin-top:.4em}</style>',
              '<h1>Essais de voix — Jean-Mi Paillettes</h1>']
    groupe = None
    for g, fichier, modele, voix, style, texte in faits:
        if g != groupe:
            lignes.append('<h2>%s</h2>' % html.escape(g))
            groupe = g
        # Le son est intégré dans la page (data:), pour qu'elle marche même ouverte en file://.
        with open(os.path.join(SORTIE, fichier), 'rb') as son:
            src = 'data:audio/%s;base64,%s' % ('mpeg' if fichier.endswith('.mp3') else 'wav',
                                               base64.b64encode(son.read()).decode('ascii'))
        lignes.append('<div class="e"><b>%s</b> <span class="s">%s — %s</span><div class="t">%s</div>'
                      '<div class="s">Style : %s</div><audio controls src="%s"></audio></div>'
                      % (html.escape(voix), html.escape(modele), html.escape(fichier), html.escape(texte),
                         html.escape(style), src))
    with open(os.path.join(SORTIE, nom_page), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lignes))


def repliques():
    """Lit web/repliques.js et renvoie {clé: [variantes]}."""
    with open(os.path.join(RACINE, 'web', 'repliques.js'), encoding='utf-8') as f:
        source = f.read()
    chaine = r"'((?:[^'\\]|\\.)*)'"
    resultat = {}
    for m in re.finditer(r"^\s*'([\w.]+)':\s*\[(.*?)\],\s*$", source, re.M | re.S):
        resultat[m.group(1)] = [v.replace("\\'", "'") for v in re.findall(chaine, m.group(2))]
    return resultat


# Indication de jeu par famille de répliques (le premier préfixe qui correspond gagne).
STYLES_JEU = [
    ('autre.montre', 'Hushed, teasing, drawing out the last word, about to flip over a hidden card, suspense'),
    ('paillettes.mot.paillettes', 'One single word shouted suddenly, explosive, short, like a trap snapping shut'),
    ('paillettes.mot.paillasson', 'One single word shouted suddenly, explosive, exactly like a false alarm, short'),
    ('paillettes.mot.patisserie', 'One single word shouted suddenly, explosive, exactly like a false alarm, short'),
    ('paillettes.mot.atchoum', 'A sudden, loud, comical sneeze'),
    ('paillettes.mot.euh', 'Suddenly lost, hesitating, mumbling to himself, comic, quick'),
    ('paillettes.mot', 'Counting out loud in a children\'s playground game, one very short crisp word, loud and clear, steady pitch, no trailing'),
    ('intro.flou', 'Bursting in with a surprise picture game, cheeky, mock-serious about the blurry screen, quick'),
    ('flou.place', 'Conspiratorial ringmaster, quick and playful, the picture is about to appear'),
    ('reveal.flou', 'Reacting to the answers of a picture game, teasing, warm, quick'),
    ('paillettes.surprise', 'Bursting in, interrupting everything, wildly excited, a mischievous surprise announcement, fast and loud'),
    ('paillettes.pris', 'Whipping around and catching a cheater red-handed, triumphant, barking the punishment, short'),
    ('paillettes.personne', 'Suspicious, scanning the crowd slowly, muttering, a little disappointed to catch nobody'),
    ('paillettes.arrive', 'Startled, a comical yelp as somebody touches his jacket, mock outrage'),
    ('paillettes.place', 'Ringmaster placing the runners on the starting line, playful, conspiratorial on the last words'),
    ('regle', 'Explaining the rules of the round clearly and warmly, articulate, a little slower than usual so everyone understands, still playful'),
    ('annonce.ecrire', 'Giving a clear instruction to the players, like a ringmaster giving the signal, energetic and articulate'),
    ('annonce.voter', 'Calling a halt then giving a clear instruction to the players, energetic and articulate'),
    ('annonce', 'Short, punchy call announcing the next question, energetic'),
    ('vedette', 'Jubilant, celebrating the best player of the round, whipping up the applause'),
    ('impose', 'Mischievous, bossy for comic effect, delighted to decide for everyone'),
    ('blague', 'Telling a little joke about himself between two rounds, relaxed, self-satisfied, perfect comic timing on the punchline'),
    ('farce.prevenir', 'Mischievous warning to the leader, mock-stern then delighted with his own plan, quick pace, playful'),
    ('intermede.farceur', 'Mischievous and conspiratorial, a delighted troublemaker sharing a dangerous secret, quick pace, cheeky punchline'),
    ('scores.farceur', 'Mock detective closing a case, playful suspense then a cheeky punchline, quick pace'),
    ('intermede.premier', 'Teasing the leader with mock concern, conspiratorial with the other players'),
    ('intermede', 'Mock compassion, tender and over the top, like comforting a child, then delighted with his own idea'),
    ('regarde', 'Teasing with deadpan irony, mock-offended, playful and affectionate, quick comic timing, no pauses'),
    ('pause', 'Relaxed and friendly, giving one simple instruction, no hurry'),
    ('pesee.pile', 'Amazed and thrilled, shouting with admiration'),
    ('bebe', 'Melting with tenderness over an adorable baby, soft cooing voice, then a playful showman wink'),
    ('numero.magie', 'Flabbergasted, watching trophy after trophy come out of a magician\'s hat, fast, incredulous, voice rising'),
    ('numero.jongle', 'Watching a clown juggle with his precious trophy, comic panic, excited and amazed, fast'),
    ('coupe.magie', 'Amazed and thrilled by a wonderful magic trick, big admiration, clapping, then a cheeky punchline'),
    ('coupe.jongle', 'Bursting with admiration for a spectacular juggling act, big bravo, then slowly noticing something on his head, comic timing'),
    ('numero.vampire', 'Startled and ducking, a giant bat flies around with his trophy, comic panic, protecting his hair, fast'),
    ('numero.robot', 'Alarmed, a robot has just swallowed his trophy and is overheating, comic panic, fast'),
    ('numero.pirate', 'Relieved and pleased with himself, reassured, then a hint of suspicion, dry comic timing'),
    ('numero.astronaute', 'Floating helplessly in zero gravity, his toupee has flown away, comic panic, wobbly, fast'),
    ('numero.poule', 'Puzzled, speaking low so as not to disturb a hen brooding on his trophy, comic timing'),
    ('coupe.vampire', 'Impressed and theatrical, big bravo, then slightly nervous about vampires, comic timing'),
    ('coupe.robot', 'Delighted, trophies raining everywhere like a jackpot, big admiration, then a cheeky punchline'),
    ('coupe.pirate', 'Frozen, a parrot has just landed on his toupee, careful and dignified, deadpan comic timing'),
    ('coupe.astronaute', 'Back on the ground, his toupee crooked over one eye, pretending nothing happened, wounded dignity, comic timing'),
    ('coupe.ninja', 'Baffled, the winner has vanished in a puff of smoke with the trophy, looking around, incredulous, comic timing'),
    ('coupe.poule', 'Melting with tenderness over a newborn golden chick, joyful announcement, then a playful wink'),
    ('numero.triomphe', 'Looking up at the ceiling, somebody was thrown far too high, tiny worried voice, very short and quick'),
    ('numero.danse', 'Joining a silly dance, breathless, overexcited, clapping along, short and fast'),
    ('numero.paillettes', 'Worried, somebody is shaking a trophy like a champagne bottle right next to him, rising comic panic, fast'),
    ('numero.photo', 'Running to be in the group photo, breathless, delighted, vain, fast'),
    ('coupe.triomphe', 'Cheering the winner in triumph, big and joyful, then a cheeky punchline'),
    ('coupe.danse', 'Out of breath, caught dancing alone after the music stopped, dignified, deadpan comic timing'),
    ('coupe.paillettes', 'Covered in gold glitter from head to toe like a statue, stunned, then very proud of himself, comic timing'),
    ('coupe.photo', 'Admiring a group photo where everybody makes a funny face, proud and tender, cheeky punchline'),
    ('coupe.fairplay', 'Genuinely moved, voice cracking with emotion, then a warm proud showman'),
    ('coupe.jeanmi', 'Outraged and comically hurt, clutching his toupee, exaggerated'),
    ('coupe', 'Stunned and offended by a cat who just threw the trophy away, mock outrage, comic timing'),
    ('chatchien', 'Amused and amazed to see a cat and a dog side by side on his stage, warm, mischievous punchline'),
    ('chat', 'Melting over an adorable cat that clearly ignores him, tender cooing, then mock-offended and playful'),
    ('chien', 'Melting over an adorable dog that adores him, delighted, warm and bouncy, then a cheeky punchline'),
    ('cadeau.coulisse', 'Mock dismay at a crash offstage, comic, then a cheeky shrug'),
    ('cadeau.candidat', 'Startled, wincing at an accident, then laughing it off like a showman'),
    ('cadeau.jeanmi', 'Outraged and comically hurt, clutching his toupee, exaggerated'),
    ('prix.coupe', 'Triumphant, handing over a trophy with a flourish, then a cheeky aside'),
    ('trophee', 'Award ceremony host announcing a funny special prize, playful, teasing but kind, punchy'),
    ('prix.debut', 'Solemn and grand, opening an award ceremony, building excitement'),
    ('prix.annonce', 'Slow, hushed, building unbearable suspense, trailing off on the last words as if a drumroll is about to start'),
    ('prix.1', 'Explosive, triumphant joy, shouting over the crowd'),
    ('prix.classement', 'Warm and proud, wrapping up the ceremony, inviting applause'),
    ('prix', 'Award ceremony host, mock-solemn, teasing but kind'),
    ('pesee.jauge', 'Whispering, slow, unbearable suspense, almost holding his breath'),
    ('reveal.personne', 'Theatrically appalled, long-suffering, dry and disappointed'),
    ('menteur.personne', 'Delighted by the disaster, gloating, savouring every word'),
    ('qui.personne', 'Mock disappointment, teasing'),
    ('pesee.personne', 'Theatrically appalled, long-suffering, dry and disappointed'),
    ('tiroir', 'Game show host building suspense: the last clue has just come out of the drawer, teasing, a little urgent'),
    ('roi.horsJeu', 'Dramatic sports commentator: one side just blundered, the other side gets all the time it needs, teasing'),
    ('reveal.tous', 'Overjoyed, almost shouting, then mock outrage'),
    ('reveal.unSeul', 'Impressed, admiring, slightly incredulous'),
    ('intrus.raison', 'Short, natural reaction, a slap-on-the-forehead realisation, amused'),
    ('intrus.personne', 'Amused and teasing, a little exasperated, warm'),
    ('reveal', 'Lively and teasing, congratulating then mocking gently'),
    ('menteur', 'Relishing the lies, mischievous, conspiratorial'),
    ('qui', 'Gossipy, mischievous, enjoying the drama'),
    ('pesee', 'Showman announcing a verdict, playful'),
    ('question.presse', 'Urgent, hurrying people up, fast, a little panicked for comic effect'),
    ('question.complet', 'Crisp, decisive, like closing the bets at a casino'),
    ('question', 'Light, quick, teasing aside while the players think'),
    ('commentaire', 'Offhand, amused aside muttered into the microphone while the players think, dry humour, relaxed pace'),
    ('intro', 'Announcing the next round like a big event, energetic, building excitement'),
    ('vote.clos', 'Solemn announcer delivering a verdict, then a wink'),
    ('vote.egalite', 'Delighted by the twist, announcing a draw like a lottery host, playful'),
    ('vote', 'Rallying the audience, energetic, a bit conspiratorial'),
    ('theme', 'Teasing, mischievous, enjoying the suspense'),
    ('scores.fin', 'Jubilant, triumphant announcement'),
    ('scores', 'Sports commentator recapping the ranking, lively and teasing'),
    ('antenne', 'Signing off at the very end of the live show: warm, grateful, grand and emotional, then a cheeky wink, big finish on the last words'),
    ('lobby', 'Warm, welcoming, cheeky, greeting guests as they arrive'),
    ('panne', 'Embarrassed, apologetic, quiet'),
]


def style_pour(nom_cle):
    if nom_cle in VOIX_MINUTE:
        return VOIX_MINUTE[nom_cle]
    for prefixe, style in STYLES_JEU:
        if nom_cle == prefixe or nom_cle.startswith(prefixe + '.') or nom_cle.startswith(prefixe):
            return VOIX_JEAN_MI, ANIM + style
    return VOIX_JEAN_MI, ANIMATEUR


def mesure(chemin, quoi):
    """Durée (s) ou volume moyen (dB) d'un fichier audio."""
    if quoi == 'duree':
        r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', chemin],
                           capture_output=True, text=True)
        return round(float(r.stdout.strip()), 2)
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', chemin, '-af', 'volumedetect', '-f', 'null', '-'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    return float(re.search(r'mean_volume:\s*(-?[\d.]+)', r.stderr).group(1))


def normaliser(chemin, cible=-20.0):
    """Ramène un MP3 au volume moyen voulu, pour que toutes les répliques aient la même force."""
    try:
        volume = mesure(chemin, 'volume')
    except (AttributeError, ValueError):
        sys.exit('Fichier son illisible : %s (le mettre à la corbeille puis relancer pour le régénérer)' % chemin)
    if volume < -50:
        sys.exit('Clip muet : %s (le mettre à la corbeille puis relancer pour le régénérer)' % chemin)
    gain = cible - volume
    if abs(gain) < 0.7:
        return 0.0
    tmp = chemin + '.tmp.mp3'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', chemin, '-af',
                    'volume=%.1fdB,alimiter=limit=0.89:level=false' % gain,
                    '-codec:a', 'libmp3lame', '-q:a', '3', tmp], check=True)
    os.replace(tmp, chemin)
    return gain


def serrer(chemin):
    """Coupe les silences du début et de la fin : les mots du compte (Paillettes) doivent tomber à l'instant."""
    tmp = chemin + '.tmp.mp3'
    bord = 'silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.01'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', chemin, '-af', bord + ',areverse,' + bord + ',areverse',
                    '-codec:a', 'libmp3lame', '-q:a', '3', tmp], check=True)
    os.replace(tmp, chemin)


# Dit autrement qu'écrit : « Hip hip hip » d'un seul souffle, « hipipip », jamais hip… hip… hip (demande du propriétaire, prise choisie par lui).
A_DIRE = {'coupe.triomphe.1': ('Hipipip… aïe ! La coupe aussi, elle est bien redescendue.', '. The first word is one single fast word without any pause')}


def voix_du_jeu(cle, seulement=None):
    """Génère dans web/voix/ toutes les répliques de web/repliques.js (ou seulement certaines clés),
    les met au même volume et écrit index.json : {identifiant: durée en secondes}."""
    dossier = os.path.join(RACINE, 'web', 'voix')
    os.makedirs(dossier, exist_ok=True)
    toutes = repliques()
    # textes.json garde le texte dit par chaque clip : si une réplique est réécrite, sa voix est refaite.
    f_textes = os.path.join(dossier, 'textes.json')
    textes = json.load(open(f_textes, encoding='utf-8')) if os.path.exists(f_textes) else {}
    try:
        for nom_cle, variantes in toutes.items():
            if seulement and not any(nom_cle.startswith(p) for p in seulement):
                continue
            voix, style = style_pour(nom_cle)
            for n, texte in enumerate(variantes, 1):
                ident = '%s.%d' % (nom_cle, n)
                if os.path.exists(os.path.join(dossier, ident + '.mp3')):
                    if textes.setdefault(ident, texte) == texte:
                        continue
                    print('texte changé', ident)
                dit, en_plus = A_DIRE.get(ident, (texte, ''))
                fichier = enregistrer(ident, synthese(cle, MODELE, voix, style + en_plus, dit), dossier)
                if not fichier.endswith('.mp3'):
                    sys.exit('Conversion MP3 impossible (ffmpeg absent ?) pour ' + ident)
                if nom_cle.startswith('paillettes.mot.'):
                    serrer(os.path.join(dossier, ident + '.mp3'))
                textes[ident] = texte
                print('généré     ', ident, '(' + voix + ')', flush=True)
                time.sleep(1.2)
    finally:   # même si la génération s'arrête (quota, réseau), les clips déjà payés sont indexés
        _indexer(dossier, toutes, textes, f_textes)


def _ecrire_json(chemin, donnees):
    with open(chemin + '.part', 'w', encoding='utf-8') as f:
        json.dump(donnees, f, ensure_ascii=False, indent=1)
    os.replace(chemin + '.part', chemin)


def _indexer(dossier, toutes, textes, f_textes):
    _ecrire_json(f_textes, textes)
    index = {}
    for nom_cle, variantes in toutes.items():
        for n in range(1, len(variantes) + 1):
            chemin = os.path.join(dossier, '%s.%d.mp3' % (nom_cle, n))
            if os.path.exists(chemin):
                g = normaliser(chemin)
                if g:
                    print('volume %+5.1f dB  %s.%d' % (g, nom_cle, n))
                index['%s.%d' % (nom_cle, n)] = mesure(chemin, 'duree')
    _ecrire_json(os.path.join(dossier, 'index.json'), index)
    manquantes = sum(len(v) for v in toutes.values()) - len(index)
    print('%d répliques dans index.json, %d sans voix, %.0f s au total' % (len(index), manquantes, sum(index.values())))


def main():
    for flux in (sys.stdout, sys.stderr):
        try:
            flux.reconfigure(encoding='utf-8')
        except Exception:
            pass
    cle = lire_cle()
    os.makedirs(SORTIE, exist_ok=True)

    if '--voix' in sys.argv:
        rep = appel(cle, '/voices?' + urllib.parse.urlencode({'gender': 'male'}))
        print(json.dumps(rep, ensure_ascii=False, indent=1)[:6000])
        return

    if '--jeu' in sys.argv:
        voix_du_jeu(cle, [a for a in sys.argv[1:] if not a.startswith('--')])
        return

    if '--test' in sys.argv:
        wav = synthese(cle, MODELE, 'Puck', ANIMATEUR, 'Les jeux sont faits !')
        fichier = enregistrer('test', wav)
        print('OK : %s (%d octets de WAV reçus, en-tête %r)' % (fichier, len(wav), wav[:4]))
        return

    faits = []
    for g, nom, modele, voix, style, texte in ESSAIS:
        fichier = existant(nom)
        if fichier:
            print('déjà fait  ', fichier)
        else:
            fichier = enregistrer(nom, synthese(cle, modele, voix, style, texte))
            print('généré     ', fichier)
            time.sleep(1.5)
        faits.append((g, fichier, modele, voix, style, texte))
    # Deux pages, pour rester sous la taille qu'accepte le panneau navigateur.
    page_ecoute([f for f in faits if f[0] == G0], 'ecoute.html')
    page_ecoute([f for f in faits if f[0] != G0], 'ecoute_tour1.html')
    print('Pages d\'écoute : ecoute.html (indications de jeu) et ecoute_tour1.html, dans', SORTIE)


if __name__ == '__main__':
    main()
