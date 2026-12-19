# Le Grand Quiz du Salon — note de reprise

Jeu de quiz d'ambiance en français : un ordinateur branché sur la télé affiche le show, les joueurs
(2 à 6) jouent avec leur téléphone (page web, même wifi). Inspiré de la dynamique des party games
télévisés avec présentateur ; tout le contenu (nom, personnages, manches, répliques) est original et doit le rester.

Le propriétaire du projet parle français, code en Python, et dicte souvent ses messages à la voix.

## Contraintes fixées par le propriétaire
- L'ordinateur sur place est un i5 SANS carte graphique et SANS internet. Rien ne doit dépendre d'internet
  pendant la partie.
- Graphismes : le plateau three.js actuel est gardé tel quel (décision du 19 décembre 2026 : pas de Blender).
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
- `web/son.js` : moteur sonore de l'écran télé (voix avec priorités, musique de fond par phase, réactions du public).
- `web/voix/` : les répliques en MP3 (`<cle>.<n>.mp3`), `index.json` = {identifiant: durée}, `textes.json` = texte dit par chaque clip.
  `web/sons/` : musiques, public et petits effets, avec `index.json` des durées. Ces deux dossiers doivent être sur le PC de la soirée.
- `outils/` : scripts de test et de fabrication (voir « Son » ci-dessous). Les tests utilisent playwright-core et un Chromium ;
  ports et chemin du navigateur se règlent par variables d'environnement (QUIZ_PORT, CHROMIUM).
- `IDEES.md` : catalogue d'idées (22 manches, 16 rebondissements, 4 finales) ; rien n'en est encore réalisé.

## État
Fait et testé en simulation (parties complètes sans erreur, jamais sur de vrais téléphones ni sur l'i5) :
- 7 manches : QCM Éclair, Vrai ou Faux Express, L'Intrus, Le Menteur, Qui dans le salon ?, QCM à la carte
  (le dernier choisit le thème), La Pesée (finale, points doublés). Vote des joueurs entre les manches ;
  en cas d'égalité, tirage au sort animé sur la télé (`vote.egalite`, `T_TIRAGE` dans server.py, `majTirage` dans ecran.html).
- Environ 1 280 questions. Écrites par des agents ; relues par un second agent pour qcm, vf, intrus, menteur, pesee.
  PAS de seconde relecture pour qcm_bible, vf_bible, pesee_bible, qcm_plus, qcm_actu (ce dernier vieillira).
- Show : générique, entrée du présentateur « Jean-Mi Paillettes », présentation des candidats (gros plan, candidat à droite,
  carton du prénom à gauche), zoom sur l'écran, sous-titres, avatars au choix. Le candidat en gros plan a une aura, les autres sont estompés (`vedette` dans plateau.js).
- Durée : Courte (4 manches), Normale (6 manches, 6 questions en manche 1, 17 à 21 min), Longue (6 manches, 9 questions) ;
  réglage fin sur l'accueil. Le propriétaire a trouvé 12 questions par manche trop long. `minutes_estimees` additionne les
  chronos complets du serveur et donne une fourchette (manches votées courtes ou longues) ; vérifié par une partie
  chronométrée sans réponses (20,3 min mesurées en Normale).
- QCM : de 2 à 5 propositions (`fausses` : 1 à 4), image facultative (`"image": "fichier"`, rangé dans `web/images/`, affiché
  sur la télé seulement). `questions/qcm_images.json` : 16 drapeaux dessinés en SVG et 11 questions à 2, 3 ou 5 propositions.
- Menu ⚙ de la télé : son, « Finir la manche maintenant » (`/api/finir_manche`), retour à l'accueil.
- La partie se lance uniquement depuis l'écran de l'ordinateur (plus de bouton sur les téléphones).
- Son (19 décembre 2026) : 153 répliques dites, 6 musiques, public, effets. Voir ci-dessous.

## Son : comment ça marche
- Le son est activé par défaut, mais les navigateurs ne le laissent démarrer qu'après un premier clic sur l'écran télé
  (n'importe où). Bouton ⚙ en haut à droite : couper / remettre le son (choix gardé dans le navigateur) et revenir à l'accueil.
- `dire('cle', graine)` (ecran.html) choisit la variante la moins entendue et la confie à `Son.dire` (son.js). Priorités
  (table `PRIORITES`) : 3 = annonce, peut couper une réplique moins importante ; 2 = attend son tour ; 1 = commentaire, jamais en attente.
  Le sous-titre s'affiche quand la voix démarre. Une réplique qui attend est abandonnée si l'écran a changé.
- `meubler()` : pendant les questions, votes et choix de thème, après 2,5 s de silence, Jean-Mi dit un commentaire tout fait
  (familles `commentaire`, `commentaire.choix`, `commentaire.attente`) s'il reste le temps de le finir. On ne lit PAS les questions.
- `ambiance()` choisit la musique selon la phase (attente, generique, reflexion, tension pour La Pesée, entracte, victoire) ;
  elle baisse sous la voix. Le public réagit dans les vues (applaudir, rires, deception, ding, roulement, tic).
- ATTENTION, couplage : le minutage du générique (`T1…T4, tE, PAR, T_PROG` dans `majOuverture`) est calé sur la durée des voix
  `ouverture.*` et doit rester égal à `duree_ouverture(n)` de server.py. Si ces voix sont refaites, revérifier les durées.
  Conséquence connue : sans le son, le générique dure aussi 50 à 75 s (bouton « Passer »).
- Répliques : toujours sans prénom ni genre, et sans affirmation sur l'état du jeu dans les commentaires tout faits.

## Son : comment le fabriquer (PC du propriétaire, avec internet)
- Clé Gemini dans la variable d'environnement GEMINI_API_KEY ou dans `.env` (ignoré par git). Ne jamais l'écrire ailleurs,
  ne jamais la mettre dans une URL : seulement l'en-tête `x-goog-api-key`.
- API « Interactions » : POST https://generativelanguage.googleapis.com/v1beta/interactions. Voix : modèle
  `gemini-3.8-flash-tts` (le plus récent au 19 décembre 2026), `response_format: {type: audio}`, voix dans
  `generation_config.speech_config`, consigne de jeu en anglais dans `annotations[].style` (pas entre crochets), balises
  dans le texte du type `<laugh>`, `<short pause>`. L'ancien point d'entrée compatible OpenAI ne renvoie pas l'audio.
- Voix retenues par le propriétaire : Achird pour Jean-Mi (il aimait aussi Puck), Charon pour la voix off.
- `python outils/essais_voix.py --jeu [préfixes]` : génère les répliques manquantes ou dont le texte a changé, égalise le
  volume, réécrit les index. Styles par famille dans `STYLES_JEU`. Coût : quelques centimes pour tout.
- Musique : Lyria par la même API (en-tête `Api-Revision: 2026-05-20`), payant : environ 0,10 $ le morceau avec `lyria-4`,
  0,04 $ les 30 s avec `lyria-3-clip-preview`. Il n'existe pas de modèle de bruitages : applaudissements synthétisés
  (numpy), rires et acclamations faits de voix superposées.
- `python outils/sons_jeu.py` : rendu local de `web/sons/` à partir des bruts de `essais-voix/sons/` (dossier ignoré par git,
  à conserver). `--generer` relance les générations PAYANTES manquantes.
- `outils/partie_son.js` : partie complète avec 4 téléphones robots, bilan sonore (répliques coupées, chevauchements,
  silences par écran, musiques, erreurs). `outils/enregistrer_ouverture.js` + `monter_ouverture.py` : vidéo de l'ouverture.
- Personne n'a encore écouté toute une partie : les tests vérifient les enchaînements, pas la qualité à l'oreille.

## Plus tard
- PAS de Blender : le propriétaire garde le plateau et les animations three.js actuels.
- Réaliser des idées de IDEES.md. Priorité évoquée : « tous contre le meilleur » (règles du propriétaire notées dans IDEES.md :
  pas à 2 joueurs, le joueur seul choisit le thème, les autres répondent par un vote commun ; barème à valider) et les équipes.
- Essayer sur de vrais téléphones et sur l'i5 sans carte graphique (charge du plateau 3D + son).
