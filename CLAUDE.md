# Le Grand Quiz du Salon — note de reprise

Jeu de quiz d'ambiance en français : un ordinateur branché sur la télé affiche le show, les joueurs
(2 à 6) jouent avec leur téléphone (page web, même wifi). Inspiré de la dynamique des party games
télévisés avec présentateur ; tout le contenu (nom, personnages, manches, répliques) est original et doit le rester.

Le propriétaire du projet parle français, code en Python, et dicte souvent ses messages à la voix.

## Contraintes fixées par le propriétaire
- L'ordinateur sur place est un i5 SANS carte graphique et SANS internet. Rien ne doit dépendre d'internet
  pendant la partie. À terme, les séquences 3D seront des vidéos précalculées (Blender, sur son PC avec GPU).
- Ordre de travail voulu : d'abord un jeu qui fonctionne avec des graphismes provisoires, le beau (Blender) à la fin.
- Le jeu doit donner l'impression de participer à un show télé, pas de passer un examen.
- Répliques du présentateur : JAMAIS de prénom de joueur, jamais de genre supposé (voix pré-enregistrées).
  Les prénoms s'affichent seulement à l'écran.
- Durée visée d'une partie : 30 à 40 minutes, réglable sur l'écran d'accueil.
- Public : adultes chrétiens ; il y a un thème Bible de niveau relevé. Il faut des questions pour tous les profils.
- Il encourage l'usage de sous-agents moins coûteux pour les tâches longues (banques de questions, relectures).

## Lancer
`python server.py` (bibliothèque standard uniquement), ou `lancer.bat` sous Windows.
Écran télé : http://localhost:8000/ — téléphones : /jouer — démonstration côte à côte : /demo
Variables utiles pour les tests : QUIZ_PORT, QUIZ_ACCELERE (accélère les minuteries), QUIZ_N_MAX (limite les
questions par manche), options `--sans-navigateur --sans-memoire`.

## Fichiers
- `server.py` : tout le moteur (classe Jeu, machine à états par phases, calcul des points, API JSON, sondage toutes les 400 ms).
  Phases : lobby → ouverture → [vote →] intro → [theme|ecrire →] question → reveal → … → scores → … → final.
- `web/ecran.html` : écran télé (vues HTML + orchestration du plateau 3D, sous-titres, générique).
- `web/plateau.js` : plateau 3D provisoire en three.js (décor, présentateur, candidats, public, caméras).
- `web/telephone.html` : page des joueurs. `web/avatars.js` : les 6 avatars (2D). `web/repliques.js` : toutes les répliques.
- `questions/*.json` : les banques ; tous les fichiers `type.json` et `type_xxx.json` sont fusionnés au chargement.
- `outils/` : scripts Playwright de test (partie simulée avec téléphones robots, enregistrement d'une vidéo de démo).
  Ils visent les ports 8138/8139 et un Chromium headless ; à adapter à la machine.
- `IDEES.md` : catalogue d'idées (22 manches, 16 rebondissements, 4 finales) ; rien n'en est encore réalisé.

## État
Fait et testé en simulation (parties complètes sans erreur, jamais sur de vrais téléphones ni sur l'i5) :
- 7 manches : QCM Éclair, Vrai ou Faux Express, L'Intrus, Le Menteur, Qui dans le salon ?, QCM à la carte
  (le dernier choisit le thème), La Pesée (finale, points doublés). Vote des joueurs entre les manches.
- Environ 1 280 questions. Écrites par des agents ; relues par un second agent pour qcm, vf, intrus, menteur, pesee.
  PAS de seconde relecture pour qcm_bible, vf_bible, pesee_bible, qcm_plus, qcm_actu (ce dernier vieillira).
- Show : générique, entrée du présentateur « Jean-Mi Paillettes », présentation des candidats, zoom sur l'écran,
  sous-titres, avatars au choix, réglage de la durée (Courte / Normale / Longue).
- Applaudissements : son synthétique provisoire (WebAudio), à remplacer.

## Prochaine étape : la voix et l'ambiance sonore
Décision : synthèse vocale Gemini (Google). Budget prudent : d'abord des essais, puis SEULEMENT la première minute
(générique jusqu'au lancement de la manche 1, une douzaine de répliques) avec jingle et bruits de foule, puis avis du propriétaire.
- Volume total : 95 répliques, 1 045 mots, environ 7 minutes. Lire aussi les questions ferait environ 2 heures.
- Mécanisme déjà en place : `dire('cle', graine)` dans ecran.html joue `web/voix/<cle>.<n>.mp3` si l'identifiant
  figure dans `web/voix/index.json` (liste JSON d'identifiants), sinon affiche seulement le sous-titre.
  Le son exige un clic sur « Activer le son » (blocage des navigateurs).
- Ce qui a été constaté avec la clé du propriétaire (19 décembre 2026) :
  - Modèles visibles : gemini-3.8-flash-tts, gemini-3.8-flash-lite-tts, gemini-3.1-flash-tts-preview,
    gemini-2.5-flash-preview-tts, gemini-2.5-pro-preview-tts ; musique : lyria-4, lyria-3.5, lyria-3-pro-preview.
  - Le point d'entrée compatible OpenAI (/v1beta/openai/chat/completions) accepte la clé mais NE RENVOIE PAS l'audio.
  - Il faut l'API native (models/<modèle>:generateContent, responseModalities AUDIO) avec la clé dans l'en-tête
    `x-goog-api-key`. Jamais testée avec succès ici : vérifier le format de requête dans la documentation actuelle.
  - Prix et capacités exactes non vérifiés sur les pages officielles.
- Idées pour la voix : animateur télé des années 80, cabotin, sûr de lui, débit rapide, sourire dans la voix ;
  comparer plusieurs timbres masculins sur la même réplique ; tester des indications de jeu entre crochets
  (suspense chuchoté, joie, consternation) ; la « voix off » du générique a un autre timbre, plus grave.
- Sons à produire (environ 25, 5 minutes) : générique, boucles d'attente et de réflexion, tension de La Pesée, fanfare ;
  applaudissements courts/longs, ovation, rires, « oooh » ; bonne/mauvaise réponse, buzzer, tic-tac, roulement de tambour, transitions.
  Lyria pour la musique reste à essayer ; pour les bruitages, banques libres de droits ou autre générateur.
- La clé ne doit jamais être écrite dans un fichier du projet : la lire dans une variable d'environnement.

## Plus tard
- Blender (MCP fourni par le propriétaire) : refaire plateau, présentateur et avatars, rendre les séquences en vidéos
  1080p 30 i/s H.264, avec prénoms, scores et réponses affichés par-dessus en HTML.
- Réaliser des idées de IDEES.md (dont « tous contre le premier » et les équipes, évoqués par le propriétaire).
- Faire lire les questions par le présentateur.
