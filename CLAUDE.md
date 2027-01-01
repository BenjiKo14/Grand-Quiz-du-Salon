# Le Grand Quiz du Salon — note de reprise

Jeu de quiz d'ambiance en français : un ordinateur branché sur la télé affiche le show, les joueurs
(2 à 20) jouent avec leur téléphone (page web, même wifi), jusqu'à 20 depuis le palier « soirée » (voir plus bas). Inspiré de la dynamique des party games
télévisés avec présentateur ; tout le contenu (nom, personnages, manches, répliques) est original et doit le rester.

Le propriétaire du projet parle français, code en Python, et dicte souvent ses messages à la voix.

## Contraintes fixées par le propriétaire
- L'ordinateur sur place est un i5 SANS carte graphique et SANS internet. Rien ne doit dépendre d'internet
  pendant la partie.
- Graphismes : plateau three.js (pas de Blender), refait en « rendu doux » le 22 décembre 2026 (choix du propriétaire sur démo).
  RÈGLE DU PROPRIÉTAIRE : le jeu sera en ligne et il n'y aura JAMAIS de carte graphique ; toujours raisonner ainsi (c'est le
  navigateur qui dessine, le serveur ne calcule aucune 3D). Exigence : « méga optimisé », pour n'importe quel navigateur, même celui d'une télé. Voir « Plateau 3D, version 2 ».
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
questions par manche), options `--sans-navigateur --sans-memoire --sans-stats`.

## Fichiers
- `server.py` : tout le moteur (classe Jeu, machine à états par phases, calcul des points, API JSON, état poussé par flux SSE, sondage en repli).
  Phases : lobby → ouverture → [vote →] intro → [theme →] annonce → [ecrire → annonce →] question → reveal → … → vedette → scores
  → [intermede | holdup → holdup_cible → holdup_duel → holdup_verdict →] pause → … → prix → trophees → final. Toute nouvelle phase doit avoir sa vue dans ecran.html (`VUES`) ET dans telephone.html.
- Exécutable (20 décembre 2026, demande du propriétaire : « envoyer un fichier à un ami qui lance le jeu simplement ») :
  `lanceur.py` = point d'entrée (réutilise le jeu déjà lancé, sinon premier port libre 8000-8019, ouvre l'écran dans
  Edge/Chrome/Chromium/Brave en `--app` plein écran avec `--autoplay-policy=no-user-gesture-required` et un profil séparé,
  sinon navigateur par défaut). `outils/exe/fabriquer.py` (PyInstaller `--onefile --console`, ~33 Mo, icône `outils/exe/icone.*`).
  Emballé (`server.EMBALLE`), web/ et questions/ sont lus dans `sys._MEIPASS` et config.json / deja_posees.json écrits dans
  `DONNEES` = %APPDATA%\Grand-Quiz-du-Salon (Windows), ~/Library/Application Support/Grand-Quiz-du-Salon (Mac), ~/.local/share/Grand-Quiz-du-Salon (Linux) ;
  l'ancien dossier Super-Quiz (avant la v1.5) est renommé tout seul au démarrage.
  GitHub Actions (`.github/workflows/exe.yml`) fabrique Windows, Mac (puce Apple) et Linux à chaque étiquette `v*`, teste que
  l'exe sert le jeu, et publie une Release (notes : `outils/exe/NOTES.md`). Exe non signé : avertissement SmartScreen / Gatekeeper.
  L'écran télé tente un son muet au chargement : si le navigateur l'autorise, le son s'active sans clic.
  Release v1.0 publiée le 20 décembre 2026 (https://github.com/BenjiKo14/Le-Grand-Quiz-du-Salon/releases/latest). Testé : les trois exe
  démarrent et servent le jeu sur les machines de GitHub ; jamais essayé sur un vrai PC avec l'écran télé et des téléphones.
  Exe Linux de la Release essayé le 20 décembre 2026 sur le serveur du propriétaire : il ouvre bien Chromium en `--app` plein écran
  avec le son sans clic ; partie complète (4 manches, Hold-up compris) avec 4 téléphones robots Playwright : 0 erreur, 55 voix jouées.
  Piège corrigé : `BASE` doit être résolu (`.resolve()`), sinon `_fichier` renvoie 404 à tout quand le dossier temporaire
  passe par un lien (Mac : /var → /private/var) ou un nom court (Windows : RUNNER~1).
  Nouvelle version : `git tag v1.1 && git push origin v1.1` (ne jamais modifier une version publiée).
- `web/ecran.html` : écran télé (vues HTML + orchestration du plateau 3D, sous-titres, générique).
- `web/plateau.js` : plateau 3D en three.js (décor, présentateur, candidats, public, caméras). Voir « Plateau 3D, version 2 ».
- `web/telephone.html` : page des joueurs. `web/avatars.js` : les 35 avatars (peau, 2D, `avatarSVG(i, couleur)`) et les récompenses
  de la remise des prix (`recompense(place, n)`). `web/repliques.js` : toutes les répliques.
- `questions/*.json` : les banques ; tous les fichiers `type.json` et `type_xxx.json` sont fusionnés au chargement.
- `web/son.js` : moteur sonore de l'écran télé (Web Audio, préchargement, voix avec priorités, musique de fond par phase, public).
- `web/voix/` : les répliques en MP3 (`<cle>.<n>.mp3`), `index.json` = {identifiant: durée}, `textes.json` = texte dit par chaque clip.
  `web/sons/` : musiques, public et petits effets, avec `index.json` des durées. Ces deux dossiers doivent être sur le PC de la soirée.
- `outils/` : scripts de test et de fabrication (voir « Son » ci-dessous). Les tests utilisent playwright-core et un Chromium ;
  ports et chemin du navigateur se règlent par variables d'environnement (QUIZ_PORT, CHROMIUM).
- Jeu en ligne (20 décembre 2026, branche `salles-en-ligne`, docs/idees/grand-groupe.md partie 2) : même server.py, activé par
  `QUIZ_EN_LIGNE=1` ou `--en-ligne` (`EN_LIGNE`) ; sinon tout est comme avant (JEU unique, `/`, `/jouer`, `/api/…`, mémoire sur
  disque, aucun jeton). En ligne : accueil `web/accueil.html` sur `/`, une `Salle` (un `Jeu(memoire=False)`, rien sur disque) par
  code de 4 caractères (`LETTRES_CODE`, sans 0/O/1/I), télé `/s/CODE`, téléphones `/r/CODE`, API `/api/s/CODE/<route>` ;
  `ecran.html`/`telephone.html` déduisent `API` de l'adresse (seuls `envoyer`, `sonder` et `ouvrirFlux` le préfixent). Le créateur reçoit un
  jeton (`localStorage` quiz_proprio + quiz_salle, en-tête `X-Quiz-Proprio`), seul à pouvoir utiliser `ROUTES_PILOTAGE`
  (lancer, config, passer, finir_manche, lobby, retirer, robot, supprimer) ; les téléphones n'ont que `ROUTES_JOUEURS`
  (rejoindre, repondre). Toute nouvelle route POST doit entrer dans l'une des deux listes, sinon 404. Créer une salle avec un
  ancien jeton ferme l'ancienne. `MAX_SALLES` 20, `CREATIONS_IP` 6 par IP en 10 min (premier X-Forwarded-For, ne ferme rien),
  `T_INACTIF` 2 h sans POST (le sondage ne compte pas), noms filtrés (`nom_grossier`). Salle fermée : `/api/s/CODE/etat` (et le flux) rend
  `{"ferme": true}` et les pages vont à l'accueil. QR code : `QUIZ_URL_PUBLIQUE`, sinon `RAILWAY_PUBLIC_DOMAIN`, sinon Host.
  Déploiement préparé, PAS fait : `railway.json`, `Procfile`, `.railwayignore`, `outils/en-ligne.md`. lanceur.py force le local.
  Testé : `outils/test_salles.py` + deux salles en même temps dans Chromium headless (télé + 2-3 téléphones chacune), pas en vrai.
- Temps de réponse (les deux modes) : le téléphone envoie `ecoule` (secondes depuis l'apparition des propositions, `tAffiche`, voir « Temps de lecture ») ;
  `_repondre` le borne : jamais après l'arrivée, jamais avant `T_REPONSE_MIN` (0,3 s), au plus `RATTRAPAGE_MAX` (1,5 s) de
  rendu. Choix, nombre et Chronologie seulement ; roi, tiroir et Hold-up gardent l'heure d'arrivée (l'ordre y décide du jeu).
- Temps de lecture (20 décembre 2026, branche `lecture-question`, demande du propriétaire : « on perdrait des points en
  lisant ») : la question s'affiche SEULE pendant `t_lecture(texte)` = 2 s jusqu'à 30 caractères, +1 s par 40 caractères,
  au plus 3,5 s (`T_LECTURE_MIN/MAX`, `LECTURE_BASE`, `LECTURE_VITESSE` ; QCM : 2,6 s en moyenne), puis les propositions
  apparaissent à `Jeu.t_choix` (envoyé dans l'état, phases question et holdup_duel ; ailleurs `t_choix` = `debut`).
  `_phase(nom, duree, lecture)` : la phase dure lecture + duree (le temps pour répondre ne diminue pas). TOUT ce qui
  mesure la rapidité part de `t_choix`, pas de `debut` : `_reveler` (POINTS_RAPIDE, CHRONO_MIN/MAX), `_duo_reveler`
  (le plus lent), `_temps_reponse` (t_cumul), `_rapides`, `t_total`, le bornage `ecoule`, et les robots (`_planifier_robots`).
  Réponse pendant la lecture : refusée (`MSG_LECTURE`), humains comme robots. Manches : `LECTURE` = qcm, carte, roi, duo,
  menteur (phase de choix seulement : la question a déjà été lue pendant `ecrire`, on la relit avant les mensonges), qui,
  chrono ; + le duel du Hold-up (lecture = la plus longue des questions des duels). Exclues : lettres (son dévoilement), vf
  et plusmoins (rythme rapide), intrus (pas de question), pesee, tiroir. `minutes_estimees` ajoute la lecture moyenne de
  la banque (`_lecture_moyenne`, en cache). Télé : classe `lecture` sur #vue (`majLecture`, boucle de 100 ms et
  `afficher`) qui masque tuiles, chrono et « qui a répondu », question en grand + « Lisez bien… », puis `choix-arrivent`
  (tuiles une à une, petit « tic ») ; pas de `meubler` pendant la lecture. Téléphone : `vueLecture` (« Lisez bien… », bandeau
  du camp / du duo / du Hold-up gardé), clé d'affichage avec `enLecture()`, `afficher` rappelé toutes les 250 ms tant que
  `t_choix` existe ; `tAffiche` (donc `ecoule`) part de l'apparition des boutons. Test : `outils/test_lecture.py` ; les autres
  tests sautent la lecture (`avancer_jusqua` va jusqu'à `t_choix`). Essayé dans Chromium headless (QCM, télé + 3 téléphones,
  captures), PAS en vrai ; vues roi / duo / Hold-up en lecture vérifiées par les tests serveur seulement.
- Aucune bonne réponse dans /api/etat avant la révélation (vérifié pour toutes les manches et le Hold-up, `test_salles.py`).
  Seules fuites voulues : le camp hors jeu de Tous contre le roi.
- « Dans la Bible, … » (21 décembre 2026, demande du propriétaire : « Jusqu'à quel âge a vécu Moïse ? » ne se comprend pas
  hors contexte) : `charger_banques` marque `_bible` les questions des fichiers `*_bible.json` ou de thème « Bible » ;
  `dans_la_bible(texte, brut, theme)` ajoute le préfixe à l'affichage (`_question`, duels du Hold-up), sauf si le thème choisi
  (QCM à la carte, roi) est la Bible ou si l'énoncé le dit déjà (`DEJA_BIBLIQUE` : biblique, Testament, évangile, Genèse,
  Apocalypse). Minuscule seulement devant un mot de `MOTS_COURANTS` (pas devant « Moïse »). Banques et statistiques gardent
  l'énoncé d'origine ; Tiroir et Intrus non touchés. Test : `outils/test_bible.py`.
- Thèmes au choix (21 décembre 2026, branche `themes`, demande du propriétaire) : bouton « Thèmes » dans les réglages de
  l'accueil (ecran.html, fenêtre `#themes`, `majThemes`) : une case par FAMILLE (`FAMILLES` dans server.py, 17 + « Culture
  générale » pour les questions sans thème : vf, pesee, menteur), toutes cochées par défaut, nombre de questions affiché,
  « Tout cocher ». Thèmes bruts rangés par `famille(q)` (casse, accents et espaces ignorés ; Bible = `_bible`) ; tout
  nouveau thème brut doit entrer dans `FAMILLES` (sinon Culture générale ; `outils/test_themes.py` échoue). Décochées :
  config.json `themes_off` (validé dans `regler`, au moins une famille gardée ; en ligne par la route `config`, jeton de
  l'animateur). `Jeu.banques` est une PROPRIÉTÉ (banques filtrées, en cache ; `banques_toutes` = tout) : tirages, choix de
  thème (carte, roi), Hold-up, durées n'en voient jamais d'autres. Repli : banque sous son seuil `MANCHES[t]["n"]` =
  manche retirée (plus votable ni imposée) ; sauf QCM Éclair et Pesée (`OBLIGATOIRES`), qui ignorent alors le filtre (et
  carte/roi/lettres/duo disparaissent si le QCM l'ignore). « Qui dans le salon ? » jamais filtrée. La fenêtre le signale
  (`etat.themes` à l'accueil : familles, retirees, ignorees). Testé : `outils/test_themes.py` + capture Chromium, PAS en vrai.
  - 22 décembre 2026 (« quand je décoche, je n'en veux nulle part ») : une question a PLUSIEURS familles (`familles(q)`, la
    principale d'abord ; `famille(q)` = la principale), une seule décochée l'écarte. Les autres familles, et celle des questions
    sans thème, sont dans `questions/themes.json` ({empreinte: [familles]}, 1 906 questions, rangées par des agents puis
    contrôlées par mots-clés). Question ajoutée ou énoncé modifié : mettre ce fichier à jour (`outils/test_themes.py` échoue sur
    une empreinte disparue ou une question sans thème). « Culture générale », vide, n'est plus montrée. En ligne, la télé
    retient les thèmes décochés (localStorage `quiz_themes`, envoyés à `/api/salle`) : avant, toute nouvelle salle recochait tout.
    QCM Éclair et Pesée sous leur seuil : thème principal seul, puis toute la banque.
- « Lecture des résultats » (22 décembre 2026, demande du propriétaire) : réglage `vitesse` (`VITESSES` : rapide 0, normale +3 s, par défaut,
  lente +6 s ; noms décalés d'un cran le 24 décembre 2026, mêmes durées) sur toute révélation et le verdict du Hold-up, avec ou sans son ; chronos et points inchangés. Accueil et menu
  ⚙ (`_regler_vitesse`, change la révélation en cours), retenu par la télé en ligne (localStorage `quiz_rythme`). Test :
  `outils/test_vitesse.py`. Une manche imposée avant le premier vote n'est pas annoncée « pas de vote » (`deja_vote`).
  Menteur : pas de « quoi » / « qui » au milieu de l'énoncé (le joueur tape sa réponse sans voir de propositions).
  Intrus : un seul intrus défendable. Vérifier aussi matière, pays, époque, animal ou non (retour : « Tour Eiffel » seule en métal
  face au Colisée seul hors de Paris) ; 441 relues à l'aveugle sur ce critère, 42 corrigées.
- Rejoindre à tout moment (23 décembre 2026, demande du propriétaire) : `#codeSalle` en haut à droite de la télé, dans toutes les phases
  (en local, sans code : l'adresse) ; un clic dessus, ou sur le QR code de l'accueil, ouvre le QR code en plein écran (`ouvrirQr`),
  fermé par un clic, Échap ou le lancement de la partie. `majCoin` décale puis rapetisse le titre du bandeau s'il touche le code.
- La Pesée, échelle de la télé (23 décembre 2026, demande du propriétaire) : `echellePesee` coupe la barre (trou « // », trois au plus)
  quand un écart écrase tout le reste, et garde un minimum entre deux valeurs voisines : l'ordre est respecté, pas les distances.
  `etagerPesee` monte une étiquette seulement si elle en touche une autre ; même réponse = une étiquette, tous les noms. Noms et
  valeurs de tous jusqu'à 12 joueurs. La vue de la télé sur un téléphone n'est PAS une priorité pour le propriétaire.
- Tiroir (23 décembre 2026, demande du propriétaire) : la révélation remontre les quatre indices, en petit entre la réponse et ce que
  chacun a tapé (télé : `indicesTiroir(true)`, `.indices.relire` ; téléphone : sous le résultat). 10 s au moins, 14 s sans son.
- Retours du 21 décembre 2026 (propriétaire, après une partie) :
  - « Qui dans le salon ? » : 3 HUMAINS au moins (`min_humains`, dans `_jouable`) ; les robots ne comptent pas.
  - Robots jamais pressés : plus de `_robots_presser`. `avancer` abrège (T_COMPLET) quand les humains ont répondu ET
    `actions_robots` est vide (un robot au plan None ne retient rien). Une question avec un robot « nul » peut donc durer plus.
  - Rythme : `t_reveal` raccourcis (QCM 8,5 s…, Pesée 16,5), `T_SCORES` 10, `T_COMPLET` 1,8, vedette voix + 1,5, intermède + 2.
    Garder au moins ~1,5 s après la plus longue voix de révélation de la manche (vérifié à la main dans web/voix/index.json).
  - Pause (menu ⚙ de la télé, `/api/pause {"pause": bool}`) : `Jeu.horloge()` remplace `time.time()` dans toute la classe
    Jeu ; en pause elle s'arrête (`t_pause`), à la reprise `decale` absorbe la durée. `avancer` ne fait rien, `repondre`
    refuse. `etat.en_pause` : la télé et les téléphones figent `maintenant()` et affichent « Pause », la télé coupe le son
    (`Son.sourdine`). Test : `outils/test_pause.py`.
  - Menu ⚙ : croix ✕ en haut à droite (plus de bouton « Fermer ») ; « Fermer la salle » et « Revenir à l'accueil » ouvrent
    une fenêtre de confirmation au centre (`confirmer()` dans ecran.html), le bouton ne se transforme plus.
  - Remise des prix : le serveur tire les variantes des répliques (`voix_tiree`, `prix.voix` dans l'état) et cale le minutage
    sur LEUR durée (avant : la plus longue variante, d'où des blancs) ; la télé les impose (`choisies`) et les précharge.
    Le carton du nom révélé et la liste du pied du podium montrent les points.
  - Tiroir : plus aucun barème de points affiché (télé et téléphone), seulement « Indice suivant dans X s ».
  - Pesée : aiguille sans tremblement, en douceur (`feintePesee`) : balancier (dépasse, revient, se pose), direct, ou
    une fois sur quatre le bluff (file vers la réponse la plus éloignée, s'y arrête, puis revient).
  - Rythmé par Jean-Mi (« dès qu'il a fini sa phrase, on switche ») : la télé envoie `/api/voix_finie {phase, debut}` quand
    LA réplique de l'écran est finie (`voixFinie` dans ecran.html : réaction à la révélation sauf Pesée, vedette, intermède,
    classement, dernière réplique de la présentation de manche) ; `Jeu.voix_finie` abrège à +0,5 s, avec un minimum
    d'affichage (`T_REVEAL_MIN`, `T_REVEAL_MIN_LIRE`, `MINI_VOIX`). Sans son, les durées prévues restent.
    22 décembre 2026, « plus de temps pour lire » les résultats (pas le vote, qui suffit) : Menteur, révélation au moins 4 s + 1,5 s par proposition
    (`T_LIRE_MENSONGE`), 16 s sans son ; Qui dans le salon ?, révélation au moins 8 s, 11 s sans son.
    Générique : `plan_presentations` tire une ou deux blagues et les cale sur la durée de CES voix, pendant le défilé des têtes
    (`etat.ouverture`, lu par `majOuverture`). Le public applaudit quand une réplique le demande (`DEMANDE_APPLAUDIR`).
  - Pause : `Son.figer` coupe la réplique en cours et vide la file ; `dire()` ne fait rien en pause.
  - Vote : `vote.double_pour` (la manche qui a reçu la voix double) ; la télé écrit « (dont une double) » (5 voix à 4 joueurs).
  - Chronologie au téléphone : mise en page fixe (éléments placés gardés invisibles, Recommencer et Valider toujours là).
  - Menteur simplifié : plus de « Réponse attendue » (le champ `forme` des questions ne sert plus à l'écran), pas de temps
    de lecture avant les propositions (retiré de `LECTURE`), mensonges des robots « écrits à la main » (`_a_la_main` :
    parfois sans article, parfois sans majuscule). Règles parlées (`regle.*`, `annonce.ecrire/voter`) raccourcies.
  - `APRES_VOIX` = 0,2 s : le blanc après chaque réplique avant d'enchaîner (révélation, annonce, générique, remise des prix,
    prix spéciaux dont les variantes sont tirées par le serveur : `trophees.voix`).
  - Écran final : tout le monde salue (`P.fete`, le gagnant les deux bras en l'air), boutons Rejouer (`/api/lancer` direct)
    et Quitter (`/api/lobby`) ; chaque médaillé salue en recevant sa médaille.
  - `GET /activite` (en ligne, en-tête X-Quiz-Stats-Cle) : `{"occupees": n, "salles": [...]}`. AVANT tout `git push` sur
    main (qui redéploie et efface les salles en mémoire), vérifier `occupees == 0`, sinon attendre (demande du propriétaire).
  - 85 répliques de plus (réactions aux révélations, « tout le monde a répondu », Menteur, commentaires, annonces),
    voix générées avec `essais_voix.py --jeu` : 501 répliques, toutes avec voix.
  - Le tableau (licorne/chaton) de l'intermède image : `self.cadeau` (posé dans `_apres_scores`, remis à zéro par
    `_remise_a_zero`), envoyé en `etat.cadeau` hors accueil. La dernière place le garde (pupitre, podium, écran final ;
    plateau.js `P.cadeau`, `P.remise`, `P.cadeauHumeur`). Si elle finit 1re, `_lancer_cadeau` tire l'issue (P_LANCER :
    coulisse 50 %, candidat au pied du podium 35 %, Jean-Mi 15 %) -> `prix["lancer"]` ; `P.coupe(id, retard, lancer)`
    joue le vol ; à l'impact (retard + 3,1 s), `P.surTableau` fait le bruit (`Son.bruit` synthétisé) et dit `cadeau.<issue>`
    TOUT DE SUITE : priorité 4 (son.js : coupe toujours la parole, ici la fin de `prix.coupe`), demande du propriétaire
    (« il réagit 5 s après »). Le candidat assommé tombe à la renverse (demandé : en arrière) et reste par terre, étoiles
    comprises, jusqu'à `rangerTableau` (P.podium(null)). Jean-Mi touché reste DEBOUT (le propriétaire a essayé la chute et
    préfère sans) : sa moumoute s'envole et RESTE par terre (il finit la partie chauve, jusqu'à `rangerTableau`). Minutage serveur : T_LANCER (5,5 s après la médaille
    d'or) + la voix + 0,2 s. Sans 3D : bruit + rires + réplique au même moment.
  - Fin de la remise des prix : le classement s'affiche DÈS la fin de l'animation de la coupe ou du lancer (`finCoupe`,
    `FIN_GAG`, `coupeFaite` dans majPrix), même si Jean-Mi parle encore ; plus jamais de gros plan ni de carton du gagnant
    après la coupe. Le classement, une fois affiché, reste (l'heure du jeu oscille à chaque état reçu : on repassait par
    l'étape d'avant, d'où un carton du gagnant qui clignotait).
  - « On applaudit » : le public applaudit à CHAQUE réplique qui le demande (`DEMANDE_APPLAUDIR`), 1,5 s avant la fin de la
    phrase, déclenché au DÉBUT de la voix (`Son.surDebut`) : à la fin, une réplique coupée n'en avait pas.
- Revue finale avant la v1.6 (22 décembre 2026, 5 agents + vérification adversariale, partie complète mesurée) :
  - Nouveaux voix_finie : Pesée (seulement le verdict, minimum T_VERDICT + 1,5), Hold-up (annonce ; verdict à un duel,
    jamais avant t_verdict ; à plusieurs duels durée fixe 3 + 5 s car bilanTiers est dit avant les résultats), remise des
    prix (« Voici le classement final » fini -> encore T_LIRE_CLASSEMENT = 3 s), thème choisi (plafond = la plus longue
    theme.choisi). Vote : T_RESULTAT_VOTE 4,8, T_TIRAGE 1,2. vf et plusmoins : t_reveal 8,1 (plafonds).
  - Rejouer (final -> ouverture) vide demandees/choisies/usage/prochaines : sinon la 2e partie était muette.
  - Pause : `Son.figer` garde la réplique coupée et la file, et les redit à la reprise. majPrix/majTrophees ne font rien
    en pause ; tCoupe/finCoupe/tImpact sont décalés de la durée de la pause.
  - Étapes de la remise des prix et des prix spéciaux monotones (`vuePrix.rang`, `vueTrophees.i`) : l'heure du jeu
    recule parfois d'un état à l'autre (retard de réception), il ne faut jamais rejouer une étape.
  - Menteur : `sans_article` pour comparer (« Numbat » = « Le numbat ») ; guillemet ouvrant resté seul refermé.
    Prix spéciaux : jamais deux fois le même lot de consolation (le second passait en silence).
  - meubler() ne lance plus un commentaire que « question.presse » couperait (reste - 6 s). Après l'intermède du
    tableau, coupe franche de la caméra en pause (Jean-Mi traversait le plateau). Écran géant en plan podium : une seule
    ligne, en bas (la ligne du titre passait sous le bandeau).
- `IDEES.md` : catalogue d'idées (22 manches, 16 rebondissements, 4 finales) ; réalisés : Tous contre le roi, Plus ou moins, Chronologie express, Le Tiroir à indices, Le Hold-up. En duo (hors catalogue).

## Variété des questions (24 décembre 2026)
Demande du propriétaire : « souvent deux questions à la suite dans le même style ou le même thème ». `Jeu._varier` choisit la famille de
thèmes d'abord, la question ensuite : jamais deux fois une même famille dans une manche tant qu'il en reste, ni dans les `RECENTS` (4)
dernières questions de la partie (d'une manche à l'autre, Hold-up compris), et pas deux tournures pareilles de suite (`tournure`).
On compare les FAMILLES (toutes celles de la question), jamais le champ `theme` brut. Avant : 59 % des manches de QCM avaient un doublon.
Toute nouvelle façon de tirer une question doit passer par `_varier`. Test : `outils/test_variete.py`.

## Chacun son thème (clé "solo", 1er janvier 2027)
Demande du propriétaire : « chacun pour soi », pour remplacer au vote le QCM à la carte, que personne ne choisissait. À essayer :
`python server.py --essai solo`.
- Le QCM à la carte n'est plus dans `VOTABLES`, seulement dans `IMPOSABLES` (= VOTABLES + carte) : Jean-Mi peut toujours l'imposer
  (`_dispo(i, impose)`). « Chacun son thème » est dans les deux, 8 joueurs au plus (`max_joueurs`).
- Choix : ordre figé, de la dernière place à la première ; un tour = une phase `theme` neuve (`_solo_tour`, 15 s au premier, 10 s aux
  autres, puis au hasard), un thème pris n'est plus libre ; joueurs + 2 thèmes, 6 au moins. État public : `e["solo"]` = {ordre, tour, choix}.
- Questions : une par joueur, dans `self.q["solo"][id]` ; tout le code qui lit la bonne réponse passe par `_question_de(jid)`. `etat()` donne
  à chaque téléphone SA question et SES propositions (et sa bonne réponse à la révélation) ; la télé ne montre que qui a répondu, puis juste ou faux.
  Temps de lecture commun : celui de la plus longue. Points du QCM. Pas de farce, d'anecdote ni de lecture à voix haute.
- Arrivé en cours de manche : il joue à la question suivante, avec un thème libre tiré au sort. Statistiques : une ligne `questions` par
  joueur (`_question_solo`). Test : `outils/test_solo.py`.

## Ou l'autre ? (clé "autre", 24 décembre 2026)
Idée du propriétaire : « une fourmi ou "l'autre", qui est une valeur cachée, montrée quand tout le monde a voté ». En ligne depuis le
24 décembre 2026. À essayer : `python server.py --essai autre`.
- Banque du QCM (mémoire partagée) : la bonne réponse et UNE fausse, tirées au sort, puis le côté caché tiré au sort (une chance sur
  deux) : une question de QCM a donc six formes. `va_avec_autre` écarte les énoncés du genre « Lequel de ces… » (champ `tri` de MANCHES,
  `emprunter`), 41 sur 5 027.
- Options : id 0 = la proposition visible, id 1 = « L'autre ». Le texte caché (`q["cachee"]`) n'est dans AUCUN état avant la révélation.
- Révélation en deux temps : `t_montre` (la carte se retourne), `t_verdict` (la bonne réponse, les gains). La voix ne raccourcit qu'après.
  Le téléphone cache aussi le nouveau score jusque-là (`suspense()`, vaut aussi pour La Pesée).
- Temps de lecture comme le QCM (LECTURE), points comme le Vrai ou Faux. Test : `outils/test_autre.py`. Voix
  faites (24 décembre) : `autre.montre` doit rester sous 1,8 s, sinon elle déborde sur la carte qui se retourne.
  Elle est en priorité 4 (PRIORITES, ecran.html) : elle coupe « tout le monde a répondu », sinon elle arrivait après la carte.

## Un, deux, trois… Paillettes ! (clé "paillettes", 23 décembre 2026)
Demande du propriétaire, idée 9 d'une liste de 26 donnée en conversation. En ligne depuis le 24 décembre 2026,
après son essai en local.
- **Une SURPRISE, plus une manche** (24 décembre, après son essai : « ça doit presque être un happening ») : une seule traversée, une fois
  par partie au plus et pas à toutes (`P_SURPRISE` = 0,4), entre deux manches, jamais là où tombe le Hold-up (`_tirer_surprise`,
  `surprise_apres`). `_surprise_debut` range la manche finie dans `self.surprise`, emprunte ses phases (intro → annonce → question → reveal), et
  `_surprise_fin` la rend, puis pause : ni vote, ni meilleur score, ni classement. État : `manche.surprise`. Réplique `paillettes.surprise`.
- Pour l'essayer : `python server.py --essai paillettes` : droit à la course (sans générique), puis la partie continue.
- Saisie `{"type": "course"}`, valeurs « appui » / « lache » (`_repondre_course`) : la seule où l'on répond plusieurs fois. Une
  traversée, 48 s. `questions/paillettes.json` ne contient que des noms de traversées.
- Serveur : `self.course` = `compte` (n, genre, mots datés, t_tourne, t_verdict, t_fin) + `joueurs` {p, depuis, pris, rang…}. On
  n'envoie que des évènements : `[p, depuis, pris, rang]`, et télé et téléphone prolongent (`placeCourse`). Les mots partent un par un,
  à leur heure ; **ni le genre du compte ni l'heure du demi-tour ne sont jamais dans l'état** (test 6 de test_paillettes.py).
- Équité : l'heure d'un geste est celle du téléphone (`ecoule`, bornée comme ailleurs), le verdict tombe `T_RESEAU_COURSE` après
  la tolérance `MARGE_COURSE` (0,55 s ; les deux autres valeurs servaient aux 2e et 3e traversées). Pris une seule fois par regard. Pause = tout le monde s'arrête.
- `COMPTES` : les façons de compter ; « paillettes » est ajouté à la fin, toujours. Un nouveau mot = sa réplique `paillettes.mot.X`.
- 3D : `P.course(liste)`, `P.coureur`, `P.reculer`, `P.auDessus` (plateau.js), rangés par `P.course(null)`. Sans 3D : des couloirs.
- Téléphone : `#course` est un bouton tenu ; `afficher()` ignore `moi.reponse` pour ce type, sinon l'écran serait refait sous le doigt.
- Mots du compte : `Son.mot` (coupe tout, sans sous-titre) ; sans voix, une note (`Son.bruit('compte')`). **Voix faites**
  (24 décembre). Un mot dit seul par la synthèse sort trop long ou sur un autre ton : `un` à `cinq` viennent d'UNE prise (« Un ! Deux !
  Trois ! Quatre ! Cinq ! »), `paillettes` / `paillasson` / `patisserie` d'une autre, puis découpés. Pour en refaire un, refaire toute
  sa prise. Dans le compte rapide, 0,42 s entre deux mots. Jamais essayé sur de vrais téléphones.

## L'Image floue (clé "flou", 1er janvier 2027)
Le propriétaire : « je pensais plutôt un happening pour l'image qui devient nette ». Une SURPRISE comme la course : mêmes rails (`SURPRISES`,
`_tirer_surprise`, `_surprise_debut(type)`), jamais votée, une fois par partie au plus (`P_FLOU` = 0,4, tirée à part : `flou_apres`), jamais au même
endroit que la course ou le Hold-up. Annoncée par `paillettes.surprise`. Essai : `python server.py --essai flou`. Test : `outils/test_flou.py`.
- UNE photo, nette en `T_FLOU` (17 s) sur un chrono de 22 s ; quatre propositions, points de rapidité du QCM. Robots : délais « lettres ».
- Télé (`vueFlou`, `dessinerFlou`) : pas de `filter: blur` (trop lourd sans carte graphique). L'image est réduite une fois à des vignettes de 5 à
  320 pixels de large, agrandies deux par deux en fondu, 10 fois par seconde au plus. Le téléphone ne montre pas l'image (`imageQ`).
- Photos : `web/images/flou_<8 caractères>.jpg` (960 pixels au plus, nom qui ne dit rien), domaine public ou CC0 SEULEMENT, source de chacune dans
  `web/images/SOURCES-images-floues.txt`. Fausses réponses qui se ressemblent une fois floues. Hors filtre des thèmes (`SANS_THEMES`).

## Questions lues à voix haute : Clari-Minette, en régie (24 décembre 2026)
Réglage `lecture`, DÉCOCHÉ par défaut (accueil et menu ⚙, retenu en ligne : localStorage `quiz_lecture`). Jean-Mi ne lit toujours pas.
- Questions : voix « Ninon » de Phonon (Gradium, licence CC BY-NC 4.0 : jeu gratuit seulement, à citer), sans émotions possibles.
  Sketchs et au revoir : voix Google `fr-fr-podcaster-7` (`VOIX_CLARI`, essais_voix.py), choisie par le propriétaire parmi les plus
  proches de Ninon ; ne pas en changer. `outils/lire_questions.py` fait
  `web/voix/lues/<empreinte du texte>.mp3` et `index.json` ; une question corrigée est à relire (relancer le script).
  Phonon sert aussi à Jarvis et ne traite qu'une demande à la fois : lancer une copie (`PHONON_URL`).
- Ninon est aussi forte que Jean-Mi en LUFS mais sourde (9 dB de moins entre 1 et 6 kHz) : le propriétaire la trouvait faible. Le jeu
  l'éclaircit à la lecture (`ECLAT`, `eclaircir`, son.js), les fichiers ne changent pas ; pas dans le repli `<audio>`. Pour la monter encore : `ECLAT.gain`.
- Ces 7 464 sons (130 Mo) sont dans le dépôt, donc sur le site, mais PAS dans la version à télécharger (`outils/exe/fabriquer.py`).
- Serveur : `LUES` (vide : la case n'est pas montrée), `LISIBLES`, `_lue` (figé au début de la question), `_t_question` : la question
  reste seule le temps de la voix + `APRES_LUE`, puis le chrono part. Le Menteur : lue pendant que l'on écrit. Le Hold-up : pas lu.
- Générique : `plan_regie()` et `majRegie` (ecran.html) ; décor et personnage : `P.regie` (plateau.js), construit seulement si besoin.
  Six sketchs : la variante n des cinq clés `regie.*` va ensemble (`N_REGIE`, `regies`, localStorage `quiz_regie` : pas deux fois le
  même tant qu'il en reste). `regie.coupe` s'arrête au milieu d'un mot, ou change de voix (`REGIE_DEFORME`), exprès : monté à la main,
  ne pas la régénérer telle quelle. Écran final : `adieu()` : dès la fin des prix spéciaux, `adieu.merci` puis `adieu.clari` (mêmes numéros, seulement si questions lues ou anecdote dite, `clariEntendue`), puis `antenne` : il remercie tout le monde et rend l'antenne (demande du propriétaire, 25 décembre). Pendant une lecture, sa tête (`#teteClari`) remplace celle de Jean-Mi.
- Présentation des candidats (même jour) : une tête par seconde (`T_TETE`) et une ou deux blagues sur tout le monde, jamais sur une
  personne ; plus de 8 joueurs : aucune présentation. Test : `outils/test_questions_lues.py`.

## Les anecdotes de Clari-Minette (25 décembre 2026)
Demande du propriétaire : « quelques questions qui ont une anecdote intéressante et en donner une de temps en temps », sans répétition.
Après certaines réponses, un bandeau (case « Anecdotes », COCHÉE par défaut ; décochée, il n'y en a aucune), dit à voix haute si `lecture` est cochée (demande du 1er janvier 2027). Essai : `--essai anecdote`.
- `questions/anecdotes.json` : reliées par l'ÉNONCÉ EXACT de la question (`q`) ; un énoncé corrigé dans une banque est à corriger là aussi
  (`outils/test_anecdotes.py` échoue sinon). Banques du QCM (donc aussi carte, roi, lettres, duo, autre) et du Menteur ; jamais au
  Hold-up, à Paillettes ni à La Pesée. Voix : `web/voix/anecdotes/`, pas dans la version à télécharger (elles y restent écrites).
- Par manche : rapide 0, normale 1 au plus (2 manches possibles sur 3), lente 1 ou 2 (`ANECDOTES_MAX`, `P_ANECDOTE`). Environ la moitié
  des manches sont possibles : 2 anecdotes par partie de 6 manches en normale, 4,5 en lente. Bloc « Les anecdotes » de `Jeu` :
  `_prevoir_anecdotes` (places tirées au sort), `_viser_anecdote` (dans `_varier`, APRÈS le tri des thèmes et des tournures ; hors de
  leur tour, ces questions sont évitées pour ne pas les gâcher), `_montrer_anecdote`.
- `etat.anecdote` seulement à la révélation. Elle dure `max(fin_base, fin_anecdote)` : l'anecdote ne s'ajoute pas au supplément de
  vitesse. Avec voix, un `voix_finie` arrivé trop tôt pour que l'anecdote soit dite est ignoré. Sans voix au Menteur, on compte d'abord
  le temps de lire les mensonges. Les tests de durée des révélations vident `server.ANECDOTES`.
## Anecdotes de Clari-Minette : « Le saviez-vous ? », côté télé (25 décembre 2026)
- `etat.anecdote` {id, jeanmi, clari, voix, jm, cm}, à la révélation seulement. Tout est dans `majAnecdote` (ecran.html, dix fois par seconde,
  à partir de l'état) : réplique de Jean-Mi, puis `anecdotes/<id>.jm`, puis `<id>.cm`, puis `voix_finie`. Une voix absente (2,5 s), coupée
  par une pause ou qui ne tient plus avant `etat.fin` est sautée : le texte reste, et `voix_finie` n'est pas envoyée (durée prévue,
  pour lire). Sans voix : bandeau seul, 2 à 3 s après la bonne réponse (Ou l'autre ? : après le verdict).
- Le bandeau remplace la bulle, en bas ; la révélation (`.an-cadre`) est réduite pour tenir au-dessus, quelle que soit la manche.
- Une fois sur deux, avec la voix, la 3D et une réponse simple à écrire : 5 s de régie (`regieAnecdote`, humeur « anecdote » de `P.regie`).
- Voix Gemini : pas d'`ECLAT` (réservé à `lues/`). Case « Anecdotes » : `majCaseAnecdotes`, localStorage `quiz_anecdotes_vues` (l'ancienne clé `quiz_anecdotes` voulait dire « à voix haute » ; pareil pour un config.json sans `version: 2`), grisée en vitesse rapide.

## État
Fait et testé en simulation (parties complètes sans erreur, jamais sur de vrais téléphones ni sur l'i5) :
- 14 manches (avec Lettre par lettre, En duo et Ou l'autre ?, décrites à part) : QCM Éclair, Vrai ou Faux Express, L'Intrus, Le Menteur, Qui dans le salon ?, QCM à la carte
  (le dernier choisit le thème), Tous contre le roi, Plus ou moins, Chronologie express, Le Tiroir à indices (voir ci-dessous
  pour ces quatre), La Pesée (finale, points doublés). Vote des joueurs entre les manches ;
  en cas d'égalité, tirage au sort animé sur la télé (`vote.egalite`, `T_TIRAGE` dans server.py, `majTirage` dans ecran.html).
- Plus de 8 600 questions depuis le 22 décembre 2026 (demande du propriétaire : « même si on joue 10 fois, on a rarement les mêmes ») :
  - 6 561 ajoutées le même jour (qcm 5027, vf 571, intrus 441, menteur 278, qui 473, plusmoins 747, chrono 388, tiroir 396, pesee 306 au total ; le 23 décembre, 6 QCM retirés car aussi dans La Pesée : une question ne doit être que dans UNE banque, test_memoire le détecte) :
    77 lots écrits par des Sonnet, chacun rejoué À L'AVEUGLE par un autre (il répond sans voir la réponse ; désaccord, doute ou
    problème = jetée), puis 12 relecteurs plus forts sur tout sauf « qui » (9 retirées ou corrigées). Pas de relecture humaine.
  - La Pesée revue le 2 janvier 2027 (323 questions ; demande du propriétaire : « des questions où la culture générale aide mais ne
    donne pas la réponse », du genre distance entre deux villes, poids d'un animal géant, vitesse d'une planète). Retirées : ce qui se
    sait par cœur ou se compte (vertèbres, cases, minutes d'une journée…) et 46 années connues (19 gardées, les moins connues).
    Ajoutées : `pesee_d.json` (166 : distances calculées par grand cercle, le reste vérifié à l'aveugle avec sources). Règle pour la
    suite : JAMAIS de réponse en millions (ni unité « millions », ni nombre d'au moins 1 000 000), pas de petit nombre.
  - Outil à réutiliser : `outils/lots_questions.py` (existantes, controler, aveugle, fusionner). Il refuse les doublons (mots communs +
    même réponse), les réponses trop longues, et à la Pesée les nombres jusqu'à 15 (trouvés exactement : rien à estimer).
  - 13 nouveaux thèmes bruts (espace, mythologie, monuments, francophonie, autos-trains-avions, années 80 et 90, super-héros, contes,
    histoire du christianisme, fêtes, art, marques, métiers), rangés dans les `FAMILLES` existantes. 128 drapeaux de flag-icons (MIT).
  - Actualité : `qcm_actu.json` et `qcm_actualite.json` (faits de 2026 vérifiés en ligne) vieilliront.
- Mémoire des questions posées (même jour) : `Jeu.deja` = {banque: [empreintes]}, dans l'ordre. En local : deja_posees.json. En ligne,
  la salle ne garde rien : la télé relit la route « memoire » (pilotage, jeton obligatoire) à chaque révélation (`garderMemoire`), la
  garde dans localStorage `quiz_deja` et l'envoie en créant la salle suivante (`deja_valide`). Une autre télé = une mémoire neuve.
  Banque ou thème épuisé : `_fraiches` oublie la moitié la plus ancienne, jamais tout. Test : `outils/test_memoire.py`.
- Anciennes banques, avant cet ajout : près de 1 900 questions (dont plusmoins 305, chrono 139, tiroir 147 : écrites de mémoire par des agents le 20 décembre 2026,
  puis relues le même jour par un second agent chacune : 1 réponse fausse corrigée et 4 suppressions dans plusmoins, 34 entrées
  précisées dans chrono, 37 dans tiroir. Relecture surtout de mémoire : seulement 3, 10 et 30 faits vérifiés en ligne. Pas de
  relecture humaine. Restent fragiles : chiffres nutritionnels de plusmoins, quelques anecdotes du champ `info` du tiroir).
  Les autres banques : écrites par des agents ; relues par un second agent pour qcm, vf, intrus, menteur, pesee.
  Vérification générale par agents le 20 décembre 2026 : tous les fichiers relus (seconde passe pour qcm, vf, pesee, intrus,
  menteur ; première pour les lots Bible, qcm_plus, qcm_images). qcm_actu revérifié par recherche web, sur extraits seulement
  (pages non lues) ; il vieillira. Aucune relecture humaine complète.
  Deux questions sont distinctes si l'énoncé OU l'image diffère (`identite` dans server.py) : les 16 drapeaux ont le même énoncé.
  `identite` tient aussi compte des deux propositions (plusmoins), des éléments à ranger (chrono), et vaut catégorie + réponse pour
  le tiroir (pas de champ `q`) : toute nouvelle banque dont l'énoncé se répète doit y être ajoutée, sinon elle est dédoublonnée à tort.
- Show : générique, entrée du présentateur « Jean-Mi Paillettes », présentation des candidats (gros plan, candidat à droite,
  carton du prénom à gauche), zoom sur l'écran, sous-titres, avatars au choix. Le candidat en gros plan a une aura, les autres sont estompés (`vedette` dans plateau.js).
- Durée : Courte (4 manches), Normale (6 manches, 6 questions en manche 1, 17 à 21 min), Longue (6 manches, 9 questions) ;
  réglage fin sur l'accueil (durées d'avant le ralentissement du 19 décembre : voir simulation.py pour les durées actuelles).
  Le propriétaire a trouvé 12 questions par manche trop long. `minutes_estimees` additionne les
  chronos complets du serveur et donne une fourchette (manches votées courtes ou longues) ; vérifié par une partie
  chronométrée sans réponses (20,3 min mesurées en Normale).
- QCM : de 2 à 5 propositions (`fausses` : 1 à 4), image facultative (`"image": "fichier"`, rangé dans `web/images/`, affiché
  sur la télé et, depuis le 23 décembre 2026, sur les téléphones : `imageQ`). `questions/qcm_images.json` : 16 drapeaux dessinés en SVG et 11 questions à 2, 3 ou 5 propositions.
- Menu ⚙ de la télé : son, « Finir la manche maintenant » (`/api/finir_manche`), retour à l'accueil.
- La partie se lance uniquement depuis l'écran de l'ordinateur (plus de bouton sur les téléphones).
- Rythme guidé (19 décembre 2026, demande du propriétaire : « on ne doit lire que les questions ») :
  - `annonce` avant chaque question (« Question suivante ! », « Écrivez votre mensonge », « Trouvez la vérité ») ; la règle de chaque
    manche est lue à voix haute pendant `intro` (`regle.<type>`), dont la durée vient de la durée des voix (`duree_voix` dans server.py).
  - Fin de manche : `vedette` (gros plan sur le meilleur score de la manche), `scores`, parfois `intermede` (blague, licorne ou chaton
    pour la dernière place, « faire redescendre la première place »), puis en fin de partie `prix` (remise des prix du dernier au premier :
    or, argent, bronze, chocolat, carton, cuillère en bois).
  - Manches du milieu : votées ou imposées par Jean-Mi (`P_IMPOSE`, tiré au lancement). Points : ×1 à la première manche, montée
    régulière jusqu'à ×2 en finale (`mult()`). « Qui dans le salon ? » n'est pas proposé à 2 joueurs (`min_joueurs`).
  - Téléphone : règle affichée sous chaque manche au vote, pavé numérique à l'écran pour La Pesée (plus de champ de saisie),
    Le Menteur limite la longueur du mensonge (« Réponse attendue » retirée le 21 décembre 2026).
  - Retours du propriétaire après sa première vraie partie (19 décembre 2026, sur vrai téléphone : ça marche) :
    - « Tu guides trop » : plus de consigne redite pendant la première question, annonces raccourcies. Ne JAMAIS dire « regardez
      la télé pour lire la question » : la question est aussi sur le téléphone.
    - `pause` entre deux manches : rien n'avance tant que tous les joueurs n'ont pas touché « Continuer » sur leur téléphone
      (bouton de secours « Continuer sans attendre » sur la télé, `/api/passer`).
    - Réglages de l'accueil : manches de 1 à 12 et questions par manche de 1 à 12, au choix, le MÊME nombre pour toutes les manches
      (config.json : `manches`, `questions`, `explications`). Case « Jean-Mi lit les règles » (cochée par défaut).
      Le présentateur ne doit jamais annoncer un nombre qui peut être faux.
    - Voix double de la dernière place au vote : seulement à partir de 3 joueurs (`vote.double`).
    - Rapidité (20 décembre 2026, demande du propriétaire : « plus de différence ») : `POINTS_RAPIDE` dans server.py, courbe AU CARRÉ
      (les premières secondes valent beaucoup plus) : QCM, intrus, carte, lettres de 20 à 250 ; Vrai ou Faux et Plus ou moins de 20 à 180 ;
      Chronologie tout juste de 80 à 250 (`CHRONO_MIN/MAX`). Pesée : 400 pour la valeur exacte au lieu de 200, réplique `pesee.pile`.
    - Remise des prix sur un podium 3D (`P.podium`, `P.medaille`, `P.coupe` dans plateau.js) : médailles au cou, Jean-Mi apporte
      la coupe au premier. Puis `trophees` : un prix spécial par joueur tiré des statistiques de la partie (`TROPHEES`,
      `_prix_speciaux` dans server.py, répliques `trophee.<clé>`), différent à chaque partie.
    - Remise des prix à suspense (20 décembre 2026, demande du propriétaire : « on voit directement ») : tout le monde attend en
      rang devant le podium (`P.podium(ids, true)`, ordre des pupitres), pas de points sur les plaques ni sur les téléphones avant
      d'être révélé. Étapes calculées par `_etapes_prix` (server.py) : places 4+ ensemble à 5-6 joueurs (`prix.annonce.pied`,
      `prix.pied.<n>`), sinon une par une ; chaque étape = annonce `prix.annonce.<place>`, puis le nom TOUT DE SUITE (`T_ROULEMENT` = 0 depuis le 22 décembre, demande du propriétaire : les 3 s de tambour étaient un blanc ; un coup de cymbale à la place),
      nom révélé, le candidat rejoint sa place en sautillant (`P.monter`, `P.arrive`), médaille `prix.<place>` ; puis la coupe, puis
      le classement final avec les points (`prix.classement`). Testé à 3 et 6 joueurs dans Chromium headless (captures), pas en vrai.
    - Classement entre deux manches animé (validé par le propriétaire sur une démonstration, vitesse « rapide ») : on part des points
      d'avant la manche, les compteurs montent en 2,5 s et les lignes se doublent (`vueScores`, `T_COMPTE` dans ecran.html).
    - Équilibre voulu : chaque manche compte, la finale ne doit pas tout renverser. Pesée : 150 au plus proche, 250 pile dessus (300 et 500 à l'écran, demandé par le propriétaire ; 450 avant le 29 décembre 2026),
      et depuis le 22 décembre 2026 (règles du propriétaire) : un tiers des joueurs perd (`pertes_pesee`) : la
      place donne un tarif (25 à 75), on en perd la part manquée (1 − précision), le dernier toujours plus que l'avant-dernier
      (mélange fixe + pourcentage choisi après simulation par un agent) ; précision × 100 pour tous les autres (`precision_pesee`, `PESEE_PRECISION`,
      affichée sur le téléphone ; test : `outils/test_pesee.py`), puis ×2 en finale (tarifs à 9 : 50, 100, 150). Simulé de 3 à 20 joueurs : moyenne d'une finale ≈ une manche de QCM ; elle change le gagnant une fois sur trois. Consignes complètes du Menteur à la première question seulement (`annonce.ecrireCourt`).
    - Préréglages de l'accueil : Courte 4 manches × 4 questions, Normale 6 × 5, Longue 8 × 6 (environ 13, 22 et 33 min si on répond
      vite, d'après simulation.py). Les durées citées plus haut dans « État » datent d'avant ces changements.
    - Il confirme : pas de Blender, le plateau actuel lui plaît (« hyper drôle »).
  - Après avoir refait des voix : RELANCER server.py (les durées des étapes sont lues dans web/voix/index.json au démarrage).
  - `python outils/robots.py 4 --lancer` : joueurs robots par l'API, pour regarder seul l'écran télé. playwright-core n'est pas
    installé dans le projet : `npm i playwright-core` dans un dossier à part, puis NODE_PATH et CHROMIUM (chrome.exe) pour partie_son.js.
  - `python outils/simulation.py` : parties entières sans navigateur (fausse horloge), vérifie l'enchaînement et donne les durées.
- « Tous contre le roi » (20 décembre 2026, règles du propriétaire ; clé "roi", banque qcm) : testé par simulation,
  `outils/test_roi.py` et un Chromium headless, PAS encore sur de vrais téléphones.
  - Le roi = la première place au début de la manche (à égalité : le premier de `classement()`), pour toute la manche.
    Tous les autres forment une équipe. DEPUIS palier-20 : de 6 joueurs, les k = n // 3 premières places forment le camp des
    rois (voir « Jusqu'à 20 joueurs ») ; ce paragraphe décrit le cas à 1 roi (3 à 5 joueurs). Jamais à 2 joueurs (`min_joueurs=3`), jamais avant la manche 4 (`min_manche=4`,
    vérifié dans `_jouable(type, numero)` au vote comme pour une manche imposée), jamais en finale (c'est La Pesée).
  - Le roi choisit le thème parmi 6 (même phase `theme` que le QCM à la carte, `decideur` = le roi).
  - QCM de rapidité, une réponse par camp (`duel` dans server.py, `_repondre_roi`, `_bloque_roi`, `_moi_roi`) : dans
    l'équipe, la première réponse touchée engage tout le monde (les autres sont refusés). Premier camp juste = question
    gagnée, l'autre camp est bloqué et la question s'arrête. Premier camp faux = hors jeu (affiché à tous, puisque
    l'autre camp continue sans se presser jusqu'à la fin du chrono). Les deux faux ou personne : 0.
  - Points : `GAIN_ROI` = 200 × `mult()` pour le roi seul, ou pour CHAQUE membre de l'équipe (pas de partage, même
    sans avoir touché son téléphone). Statistiques : seul celui qui a répondu compte une bonne/fausse réponse ; un
    membre dont un coéquipier a répondu n'est pas compté « sans réponse ».
  - Télé : les deux camps face à face pendant la question (`majDuel`), verdict à la révélation (`vueRevealRoi`).
    Téléphone : bandeau du camp, boutons grisés avec la raison (`vueQuestionRoi`, champs `moi.camp/peut/pourquoi/info`).
  - Voix enregistrées le 20 décembre 2026 (avec les autres nouveautés, voir « Voix du 20 décembre » ci-dessous).
- Trois manches et un rebondissement ajoutés le 20 décembre 2026 par quatre agents en parallèle, puis fusionnés. Chacun a son test
  direct (`python outils/test_plusmoins.py`, `test_chrono.py`, `test_tiroir.py`, `test_holdup.py`, comme `test_roi.py`) et ses contrôles
  dans simulation.py. Testés par simulation et dans un Chromium headless, PAS sur de vrais téléphones. Voix enregistrées le 20 décembre 2026.
  - « Plus ou moins » (clé "plusmoins", `{"q", "a", "b", "bonne": "a"|"b", "info", "theme"}`) : cousine du Vrai ou Faux, votable dès
    2 joueurs, la plus courte des manches (t=8 s). L'ordre d'affichage de a et b est tiré au sort dans `_question` (`q["bonne"]` suit).
    Points et révélation : la branche du Vrai ou Faux de `_reveler` (50 à 150 × `mult()`). Télé : `faceAFace`, `vueRevealPlusMoins` ;
    téléphone : deux très gros boutons (`.choix.duo`). La règle affichée dit « huit secondes » : à corriger si `t` change.
  - « Chronologie express » (clé "chrono", `{q, ordre[4] dans le bon ordre, detail[4], theme}`) : votable dès 2 joueurs, 30 s. Même
    mélange pour tous, jamais déjà dans le bon ordre (saisie `type: "ordre"`). Téléphone (`vueQuestionChrono`) : on touche les éléments
    dans l'ordre, « Recommencer », puis « Valider » qui fige (`_repondre_chrono`). Points : tout juste = 100 à 200 selon la rapidité,
    sinon 25 par élément bien placé (`CHRONO_MIN/MAX/PLACE`), × `mult()`, arrondi à 5 (et non 10) pour garder 25 à ×1.
  - « Le Tiroir à indices » (clé "tiroir", `{categorie, reponse, accepte[], indices[4], theme, info}`, validé par `_valide_tiroir`) :
    votable dès 2 joueurs. La catégorie et le 1er indice dès le début, puis un indice toutes les `T_INDICE` = 9 s, 10 s après le 4e
    (t=37, la plus longue par question après le Menteur). UNE tentative tapée (40 caractères), figée ; ni le téléphone ni la télé ne
    disent si c'est juste avant la révélation. Points `POINTS_TIROIR` = 250/200/150/100 selon le nombre d'indices sortis à la validation.
    Comparaison tolérante (`forme_tiroir`, `tiroir_juste`) : sans casse, accents, ponctuation ni article de tête, Levenshtein ≤ 1 dès
    5 lettres et ≤ 2 dès 9. État : `e["tiroir"]`, `moi.indice` ; révélation : `resultat.lignes` (ce que chacun a tapé). Le téléphone met
    les indices à jour sur place (`majTiroir`) pour ne pas effacer le texte en cours de saisie. À essayer en vrai : clavier ouvert.
  - « Le Hold-up » (clé "holdup", pas une manche) : au plus une fois par partie, à 3 joueurs et 4 manches au moins. La manche après
    laquelle il tombe est tirée au lancement (`_tirer_holdup`, `holdup_apres`) : jamais après la première ni juste avant la finale. Il
    passe en tête de `_apres_scores` et remplace l'intermède. Annulé (pas reporté) si dernière et première place sont à égalité.
    DEPUIS palier-20, de 6 joueurs : k = n // 3 braqueurs et autant de duels parallèles (voir « Jusqu'à 20 joueurs ») ;
    la suite décrit le cas à un braqueur.
    Phases `holdup` → `holdup_cible` (la dernière place choisit, 20 s ; sinon la première place) → `holdup_duel` (une question qcm à
    4 propositions, seuls le braqueur et la cible répondent, 20 s) → `holdup_verdict` → `pause`. Réussi si le braqueur répond juste ET
    que la cible se trompe, se tait ou répond juste plus tard : il lui prend 20 % de ses points, arrondis à 10, au moins 100
    (`PART_HOLDUP`, `MIN_HOLDUP`). Raté : rien. Le butin est reporté dans `points_debut_manche`. Aucune statistique sauf
    `stats["braquage"]` → prix spécial `casse`. Durée estimée : +60 s (`T_HOLDUP_ESTIME`).
  - Fusion : les quatre branches ajoutaient aux mêmes endroits (MANCHES, VOTABLES, identite, CONSIGNES, vueQuestion). Relu à la main.
- Entrée de Jean-Mi variée (22 décembre 2026, demande du propriétaire) : 10 `ouverture.merci` (Achird, 5,6 s au plus) et 5 `ouverture.voixoff`
  (Charon, 7,8 s au plus : le nom tombe à 8,2 s sur la fanfare ; la voix off part donc à 8,2 s moins sa durée).
  Voix off (23 décembre, choix du propriétaire à l'oreille) : `ouverture.nom.1` (Charon, 19 décembre) est LE cri qu'il aime, ne jamais
  le régénérer. Les intros « graves et solennelles » sonnaient comme un autre homme : elles sont maintenant criées comme lui, tirées de
  prises du texte complet (nom compris) coupées avant le nom, choisies pour leur hauteur (180 à 205 Hz) et leur timbre proches du cri.
  `usageOuverture` (ecran.html, localStorage `quiz_ouverture`) : la télé
  retient les variantes déjà dites, d'une partie à l'autre, et prend les moins entendues.
- Voix du 20 décembre 2026 : les 100 répliques des nouveautés (ouverture.bienvenue.2 à .11, roi, plusmoins, chrono, tiroir,
  hold-up, trophee.casse) enregistrées avec `essais_voix.py --jeu` (Achird) : 369 répliques, toutes avec voix.
  - Accroches `ouverture.bienvenue` : fenêtre de 7,4 s dans le générique (T3 → T4). Le propriétaire accepte qu'elles débordent un
    peu, tant qu'elles restent sous 10 s : 8 (7,97 s) et 11 (7,22 s) dépassent, les autres font 6,3 à 7,0 s. Plusieurs tirages
    ont été faits pour raccourcir les plus longues.
  - Les règles parlées sont longues (`regle.roi` 20,5 s, `regle.chrono` 13,6 s) : la durée de `intro` les suit (`duree_voix`).
  - Pas encore écoutées par le propriétaire.
- « En duo » (20 décembre 2026, branche `manche-duo`, règles du propriétaire ; clé "duo", banque qcm) : testé par
  `outils/test_duo.py`, simulation.py et une partie Chromium headless à 4 (2 téléphones + 2 robots), PAS sur de vrais téléphones.
  - Votable seulement avec un nombre PAIR de joueurs, robots compris, 4 au moins (`pair=True` + `min_joueurs=4`, vérifiés dans `_jouable`).
  - Paires figées au début de la manche (`_duo_former`, appelé dans `_intro`) : 1re + dernière, 2e + avant-dernière… Nombre impair
    forcé (tests seulement) : la place du milieu rejoint le dernier duo (trio), pour ne jamais planter.
  - QCM normal (`_question`), chacun répond seul. Points (`_duo_reveler`) : même BONNE réponse = rapidité habituelle
    (POINTS_RAPIDE_DEFAUT) calculée sur le plus LENT des deux, pour chacun, jamais moins de DUO_ACCORD_FAUX + 10 ; même MAUVAISE = `DUO_ACCORD_FAUX` = 30 chacun
    (« au moins vous êtes d'accord ») ; réponses différentes ou une seule réponse = 0. Puis × `mult()` comme partout.
  - État : `e["duo"]` = {duos, repondus (combien par duo, jamais quoi), partenaires (pour un téléphone)} ; révélation : `resultat.duos`
    (verdict juste / faux / desaccord / muet). Télé : paires sur l'écran géant à l'intro (`lignesDuosEcran`), paires à l'annonce,
    indicateur 0/1/2 par duo pendant la question (`majQuestionDuo`), verdict par duo (`vueRevealDuo`). Téléphone : « Ton duo : … »
    (`bandeauDuo`), la réponse du partenaire seulement à la révélation.
  - Robots (décision du propriétaire) : pendant les questions du duo, un robot joue TOUJOURS au niveau « fort », quel que soit son
    réglage (`_duo_niveau_robot`, appelé par `_planifier_robots`), pour ne pas pénaliser son partenaire humain.
  - Répliques ajoutées SANS VOIX (sous-titre seul, durée d'intro par `t_regle`) : intro.duo, regle.duo, question.duo (muette :
    `meubler` ne prend que des répliques enregistrées), reveal.duoAccord, reveal.duoFaux, reveal.duoDesaccord. À générer avec
    `essais_voix.py --jeu intro.duo regle.duo question.duo reveal.duo`.
- Son (19 décembre 2026) : 153 répliques dites, 6 musiques, public, effets. Voir ci-dessous.

- Ajouts du 20 décembre 2026 (soir), faits en grande partie par des sous-agents, testés par simulation et dans Chromium headless :
  - « Lettre par lettre » (clé "lettres", banque qcm, 25 s) : le texte se dévoile une lettre (sans accent ni casse) à la fois, partout
    en même temps ; chaque question tire le mode : question, réponses ou tout (`_devoile`, `DEVOILE_MODES`, `T_DEVOILE` = 14 s ;
    `devoiler`/`marquerDevoile` dans ecran.html et telephone.html, mêmes règles que `base_lettre` côté serveur).
  - « L'Intrus » refait : 4 propositions SANS question (`TEXTE_INTRUS`), champ `raison` écrit à la révélation (télé et téléphone),
    Jean-Mi ne fait que réagir (`intrus.raison`, `intrus.personne`). Banque de 154 questions : 186 écrites par 3 agents (74 reprises de
    l'ancienne banque), relues chacune par 2 agents À L'AVEUGLE (sans la réponse) ; gardées seulement si les deux trouvent le bon intrus,
    sûrs, sans second critère sérieux. Pas de relecture humaine.
  - Règle du propriétaire : Jean-Mi ne lit JAMAIS la question ni la réponse, dans aucune manche.
  - Joueurs robots (`ROBOTS`, `NOMS_ROBOTS`, `_plan_robot`, `_robots_agir`, POST /api/robot ; boutons « + Nul / Moyen / Fort » sur
    l'accueil, 🤖 après le nom) : connaissent la réponse 75 / 50 / 25 % du temps, temps de réponse tirés au sort ; comportement par TYPE
    de saisie (une nouvelle manche à choix marche sans rien écrire), cas à part : roi (robot d'équipe muet), menteur (pioche dans
    `mensonges_robot` de questions/menteur.json), tiroir, lettres, pesée, Hold-up (un robot braque et peut être ciblé : le fort vise
    la première place). Le jeu n'attend jamais un robot. Garde-fou : `outils/test_robots.py` échoue si une manche n'a pas de
    comportement robot. En simulation : fort ≈ 7300 points en fin de partie, moyen ≈ 4300, nul ≈ 3000.
  - Badge « Points ×N » et « PAS DE VOTE » de l'intro : dessinés sur l'écran géant (`opts.badge` de `P.ecran`), plus en HTML flottant.
  - `outils/simulation.py 1` dure maintenant environ 20 min (parties avec robots en plus).

## État poussé (branche etat-pousse, 20 décembre 2026)
Avant : la télé sondait `/api/etat` toutes les 400 ms, les téléphones toutes les 500 ms, et le temps du jeu n'avançait qu'au fil
de ces requêtes (`avancer()`). Maintenant, les deux modes (local, exe, en ligne) :
- `GET /api/flux` (en ligne `/api/s/CODE/flux`, `ROUTES_LECTURE` = etat + flux ; jeton du téléphone en paramètre comme pour
  `etat`) : Server-Sent Events, l'état complet (le MÊME objet que /etat, fabriqué par `Requete._etat`) dès qu'il change, plus un
  battement « : ping » + état toutes les `T_BATTEMENT` = 2 s. En-têtes `Cache-Control: no-cache`, `X-Accel-Buffering: no`.
- `Diffusion` par jeu (dans `DIFFUSIONS`) : tant qu'un flux est ouvert, un fil `_minuteur` appelle `avancer()` toutes les
  `T_TIC_FLUX` = 50 ms et compare l'état public sérialisé sans `maintenant` (`signature`) ; changé → version + 1 et
  `notify_all` sur une `Condition` construite sur `jeu.verrou`. `_action` (chaque POST) réveille aussi tout de suite
  (`reveiller`). Chaque flux recalcule alors SON état et ne l'envoie que s'il diffère. Le minuteur s'arrête avec le dernier
  flux. Jamais d'écriture sur la connexion en tenant le verrou du jeu.
- Plafonds : `MAX_FLUX_JEU` = 30 par jeu, `MAX_FLUX` = 400 en tout ; au-delà 503 et la page sonde. Connexion fermée : vue à
  chaque tour (`_raccroche`, ≤ 0,5 s) ; connexion morte : écriture bloquée 10 s ou, sous Linux, 20 s sans accusé (`TCP_USER_TIMEOUT`).
- En ligne : le flux vérifie toutes les 0,5 s que sa salle existe encore (`SALLES.trouver(code) is salle`), sinon il envoie
  `{"ferme": true}` et se termine ; il ne touche JAMAIS `Salle.vu` (un flux ouvert ne garde pas une salle inactive en vie,
  `T_INACTIF` ne compte que les POST). « supprimer » réveille ses flux tout de suite. Salle inconnue : `{"ferme": true}` aussi.
- Pages (`ecran.html`, `telephone.html`, autour de `sonder`) : `recevoir(e)` commun au flux et au sondage. `sonder()` ne fait
  rien tant que le flux a livré un état depuis moins de `T_FLUX_MUET` = 5 s ; le minuteur de la page (400 / 500 ms) réaffiche
  alors le dernier état (avec `etat.maintenant` remis à l'heure), comme avant. Flux refusé, coupé ou muet → sondage, nouvel essai
  du flux après 2 s puis de plus en plus tard (30 s au plus). Le téléphone rouvre son flux quand son jeton change.
- `duree_voix` est mise en cache (`lru_cache`) : elle parcourait web/voix/index.json à chaque appel et `etat()` prenait 7 ms
  (0,14 ms maintenant). Si les voix sont refaites, il faut de toute façon relancer server.py.
- Tests : `python3 outils/test_flux.py` (flux, < 150 ms après un POST ou une fin de phase, battement, plafonds, minuteur arrêté,
  salle inconnue / expirée / fermée). Côté serveur : 1 à 4 ms après un POST, 30 à 40 ms après une fin de phase.
  Mesuré dans Chromium headless (partie de 2 manches × 2 questions, machine chargée, rendu 3D logiciel) : requêtes /etat
  pendant la partie, avant 474 par minute en local (télé + 3 téléphones) et 651 en ligne (2 salles, télé + 2 téléphones),
  après 0 (une connexion de flux par page) ; délai médian fin de phase → état reçu par la télé, avant 340 à 505 ms, après
  16 à 170 ms. Le 90ᵉ centile reste haut (avant 1,6 à 4 s, après 1 à 2 s) : décomposé à la réception, la part serveur
  (`maintenant - debut`) ne dépasse jamais 6 ms, le reste (300 à 800 ms) tombe aux changements d'écran lourds (ouverture,
  intro, intermède, pause, trophées) : la page est occupée (rendu 3D logiciel, machine chargée à plus de 20 sur 6 cœurs).
  Coupure du flux en pleine partie (proxy) : la télé sonde puis reprend le flux 2 s après ; flux muet : la télé reste figée
  jusqu'à 5 s, sonde, puis le flux revient. Parties allées au bout ; une partie en ligne a eu 2 erreurs console « voix
  illisible … délai dépassé » (son.js, machine surchargée), pas les autres. `salles.js` (scénario « intrus ») échoue au
  chargement de la télé de l'intrus, avec ou sans cette branche : pas lié au flux.
- Fragile : en HTTP/1.1, un navigateur n'ouvre que 6 connexions par adresse et chaque flux en garde une (plusieurs onglets du
  jeu dans un même navigateur, /demo, chargement des voix) ; derrière Railway, la mise en tampon et la durée maximale d'une
  requête n'ont pas été essayées en vrai (le chien de garde de 5 s et la reconnexion couvrent ces cas, au prix du sondage).

## Jusqu'à 20 joueurs (branche palier-20, 20 décembre 2026 ; docs/idees/grand-groupe.md)
Fait par un agent, testé par simulation, tests unitaires et Chromium headless (captures à 8, 12 et 20), PAS en vrai.
- `MAX_JOUEURS` = 20 dont `MAX_ROBOTS` = 4. Deux paliers : 2 à `PALIER_SALON` = 8 (8 pupitres, `SIEGES` dans plateau.js) ;
  au-delà, la « soirée » : `etat.scene` = les `SUR_SCENE` = 6 premiers aux pupitres (figés entre deux manches par
  `_maj_scene`), les autres en tribune (petits avatars simplifiés, `majTribune` dans plateau.js). Tous les seuils sont
  envoyés dans `etat.seuils` (pas de nombre en dur dans les pages).
- Couleur et avatar découplés : 8 `COULEURS`, 35 avatars (depuis podium-avatars, voir plus bas) : un avatar par joueur,
  la couleur en plus (`_avatar_libre`).
- Égalités de points : départagées au temps de réponse cumulé (`stats.t_cumul`, sans réponse = tout le chrono) dans
  `classement()`, donc partout (roi, braqueurs, vote, prix).
- RÈGLE DU TIERS (décision du propriétaire) : `n_defis(n)` = max(1, n // 3). Tous contre le roi : les k premières places
  forment le camp des rois (`self.rois`, une LISTE ; deux camps, une seule question, la première place choisit le thème).
  Le Hold-up : les k dernières places braquent, cibles distinctes, un duel ET une question par braqueur
  (`holdup["duels"]`), en parallèle ; à k > 1 la télé montre les paires, leur question SANS les propositions (demande du 1er janvier 2027), puis les résultats et les bonnes réponses. Les champs
  braqueur/cible/q/succes/butin restent ceux de duels[0]. De 3 à 5 joueurs, tout est comme avant.
- Le Menteur au-delà de `SEUIL_MENTEUR` = 6 : `MENSONGES_MAX` = 5 mensonges tirés (à tour de rôle dans la manche) ; un
  mensonge non tiré ne rapporte rien ; son propre mensonge est caché sur son téléphone (`moi.cacher`).
  Qui dans le salon ? : tous les noms, toujours ; pas jouée au-delà de 8 joueurs, robots compris (`max_joueurs`, `_jouable` ; demande du
  propriétaire, 24 décembre 2026 ; avant : 4 noms tirés au sort dès 6 joueurs).
- Télé en soirée : révélation résumée au-delà de 8 (`res.rapides` = les 3 plus rapides, nombre de joueurs par réponse),
  classement en deux colonnes jusqu'à 12 puis top 5 + plus belle remontée (`etat.remontee`) + dernier ; générique :
  aucune présentation (`presentes(n)`) ; remise des prix :
  places 4+ en liste rapide (`T_LISTE_PRIX`), file d'attente = les candidats des pupitres seulement ; prix spéciaux
  limités à `TROPHEES_MAX_GRAND` = 6. Téléphone : « 12ᵉ/18 » dans l'en-tête.
- Voix À ENREGISTRER (sous-titres seuls pour l'instant, dans repliques.js) : `intro.roiTiers`,
  `regle.roiTiers`, `reveal.roiTiers`, `holdup.annonceTiers`, `holdup.attenteTiers`, `holdup.duelTiers`,
  `holdup.bilanTiers`. Les voix `regle.roi`, `holdup.*` actuelles parlent d'UN roi / UN braqueur.
- Tests : `test_roi.py` (camp des rois), `test_holdup.py` (duels parallèles), `test_robots.py` (chaque manche à 8, 12,
  20 joueurs), `simulation.py` (parties à 8, 12 et 20).

## Statistiques anonymes (branche `statistiques`, 20 décembre 2026)
Demande du propriétaire : enregistrer des statistiques des parties pour améliorer ensuite les questions et les manches.
Fait par un agent ; testé par `outils/test_stats.py` et `simulation.py` avec la base active, PAS en vrai ni sur Railway.
- `stats.py` (racine) : SQLite (stdlib). Base = `QUIZ_STATS` SEULEMENT (le site en ligne : volume Railway
  /data/stats.sqlite) ; sans elle, rien, ni en local ni dans l'exe (choix de Benjamin) ; `--sans-stats` : rien.
  Hors de `main()` (tests, simulation.py), seule `QUIZ_STATS` active les statistiques : les tests n'écrivent rien par défaut.
- Jamais bloquant : les fonctions appelées par le jeu photographient des valeurs simples et les posent dans une file
  (`FILE_MAX` 5000, au-delà : perdu et compté) ; un fil `stats` écrit. Toute erreur est avalée (`_protege`), comptée et
  affichée au plus une fois par minute (`[stats] …` sur la console). Schéma migré tout seul : table `version` + `MIGRATIONS`
  (ajouter une migration à la FIN de la liste, ne jamais modifier une migration publiée).
- Points d'accroche dans server.py (une ligne chacun) : `lancer` → `partie_debut` ; `_intro` → `manche_debut` ;
  `_fin_vote` → `vote` ; `_reveler` (juste avant `_phase("reveal")`, car `_phase` change `self.debut`) → `question` ;
  `_holdup_verdict` → `holdup` ; `_fin_manche` → `manche_fin` ; `_remise_des_prix` → `partie_fin` (terminée = arrivée au
  podium) ; `retour_lobby` → `abandon`. Salle fermée/expirée, redémarrage : la partie reste `en_cours` (= abandonnée).
- Tables : `parties`, `manches`, `votes` + `vote_candidats`, `questions` (identifiant stable = `empreinte(q)`, énoncé, thème,
  niveau), `reponses` (une ligne par joueur et par question, `robot` = 1 pour les robots, exclus des taux).
  Choix stable, indépendant du mélange : `bonne`/`f0…` (index dans `fausses`), `vrai`/`faux`, `a`/`b`, ordre de la Chronologie,
  `vrai`/`leurreN`/`mensonge` au Menteur. Temps = `_temps_reponse` (comme les prix spéciaux). Pesée : estimation, écart, écart
  relatif ; Chronologie : `ecart` = éléments mal placés.
- AUCUNE donnée personnelle (vérifié par le test) : ni prénom, ni IP, ni jeton, ni texte écrit par un joueur (mensonges,
  réponses du Tiroir : seulement juste/faux et l'indice), aucun choix de « Qui dans le salon ? » (des prénoms).
  Tous contre le roi : un coéquipier qui n'a pas eu à répondre = `camp` (ni juste ni raté) ; Qui et Pesée : pas de taux.
- Consultation : `python3 outils/stats.py [--base … --min 3 --limite 20 --csv dossier]` et la page `/stats` (GET et POST,
  avant les routes en ligne) : 404 sans `QUIZ_STATS_CLE` ; clé dans l'en-tête `X-Quiz-Stats-Cle` ou le formulaire (POST),
  jamais dans l'URL ; tableaux triables. Requêtes partagées : `stats.resumes()`.
- `*.sqlite*` dans .gitignore, .railwayignore, .dockerignore. Railway : volume monté sur /data (voir outils/en-ligne.md).

## Le tableau sur le téléphone (29 décembre 2026)
Demande du propriétaire, pour l'effet comique : qui reçoit le chaton ou la licorne l'a aussi sur son téléphone. Essai : `--essai tableau` (dès la fin de la 1re manche).
- telephone.html, bloc « Le tableau reçu » : miniature `#mini` dans le bandeau, en grand (`#tableau`) avec une phrase de `MOTS_TABLEAU` (pas deux fois la même tant
  qu'il en reste ; accordée à l'animal, jamais au joueur). Bloqué et refermé quand il faut répondre ou choisir (`occupe`). Tableau jeté : cadre vide.
- Pause : bouton « Regarder mon chaton » sous « Continuer ». Valeurs `regarde` / `repose` de `repondre` (seulement qui a le tableau et n'a pas continué) →
  `etat.regarde` (n-ième fois) → la télé vend la mèche (`majRegarde`, `REGARDE`, sans prénom) et le personnage serre son tableau. Jean-Mi nargue (`regarde`, 4 répliques valables pour
  le chaton et la licorne : « image » ou « tableau », jamais « il » ou « elle ») : une fois par pause au plus, après 1,2 s, jamais par-dessus lui-même ni une mascotte. Test : `outils/test_tableau.py`.

## Les farces à une première place trop en avance (29 décembre 2026)
Demande du propriétaire : l'embêter sur son téléphone, SANS JAMAIS lui faire toucher une réponse qu'elle ne veut pas. Essai : `--essai farces` (à chaque question).
- Serveur : `FARCES` (manche → farces permises), `_tirer_farce` : une ou deux questions par manche (`farces_ou`), dès la 3e manche, 25 % d'avance sur la deuxième
  (`FARCE_AVANCE`), décidé AU DÉBUT de la manche (`_trop_en_avance`, 1er janvier 2027) : Jean-Mi prévient (`etat.averti`, réplique `farce.prevenir` avant l'annonce
  de la manche, nom sur l'écran géant, carte rose sur son téléphone). Pas prévenue : pas de farce ; rattrapée depuis : plus de farce. Jamais à un robot, en duo, contre le roi ni en finale. `etat.farce` est public pendant la question : la télé vend la mèche (`.consigne`).
- Téléphone, bloc « Les farces » : `question` (à lire sur la télé), `ordre` (question sur la télé aussi, réponses mélangées ; lettre et couleur suivent la réponse), `chat`, `pub`, `buee`, `balade`.
  Chat, pub et buée couvrent TOUTES les réponses et ferment `repondre` (`farceBloque`, encore 0,45 s après) ; ils partent seuls. `balade` : réponses de 18 caractères au
  plus, cases qui rebondissent (`balader`, 95 px/s, 24 px au moins entre deux), figées dès qu'on en touche une.
- `certain` (30 décembre 2026, `demanderSur`) : « Êtes-vous sûr de vous ? » après l'appui ; une fois sur deux (`etat.farce.deux`) un second, oui et non échangés. « Non » ramène
  aux réponses, et la suivante part sans question. À 1,5 s de la fin, la réponse touchée part seule : la farce ne la fait jamais perdre.
- Réglage `farces`, case unique « Jouer avec les farces » (celles de Jean-Mi ET le pouvoir de farceur), COCHÉ par défaut (accueil et menu ⚙, localStorage `quiz_farces`). Test : `outils/test_farces.py`.
- **Le pouvoir de farceur** (30 décembre 2026, logo : le lutin de `web/images/farceur.svg` ; bloc du même nom dans server.py ; essai : `--essai farceur`) : quand la dernière
  place ne reçoit pas d'image, une chance sur trois (`P_FARCEUR`, 2 par partie au plus) que quelqu'un de la MOITIÉ DU BAS, tiré au sort (à 6 : 4e, 5e ou 6e), choisisse une victime
  pendant la pause. Pour brouiller les pistes, tous les autres choisissent aussi un nom, sur le même écran : leur pronostic (« qui marquera le plus ? », soi-même compris depuis le 1er janvier 2027, demande du propriétaire ; `BONUS_PRONO`,
  +100 au classement). Le farceur parie d'office sur lui-même. `repondre` : `choix:<id>`, `choix:` pour changer. Un nom impossible (le farceur lui-même, robot, déjà victime) n'est pas grisé : il est refusé.
  À la manche SUIVANTE, chaque question a 60 % de chance d'avoir une farce au hasard, une au moins, toutes différentes tant qu'il en reste. Une seule attaque à la fois :
  Jean-Mi n'en fait aucune dans cette manche. Donné seulement si la manche suivante peut en porter (le vote ne propose alors que celles-là) et n'est pas la finale ;
  jamais deux fois la même victime, ni un robot. Rien de choisi : au hasard.
  Secret : `etat.moi.pouvoir.farceur` (lui seul), `etat.farce.envoi` (« quelqu'un ») ; le nom sort au classement (`etat.farceur`, réplique `scores.farceur`), avec les bons pronostics.
  Test : `outils/test_farceur.py`.

## Changer de nom avant le lancement (1er janvier 2027)
Bouton « ✎ Changer de nom » sur l'écran « Bienvenue » du téléphone (`vueNom`, `nomEdite`), par `/api/rejoindre` avec le jeton. À l'accueil seulement : refusé
par le serveur ensuite. Formulaire ouvert : l'écran n'est pas refait quand quelqu'un arrive (sinon le clavier se ferme). Test : `outils/test_depart.py`.

## Écran toujours allumé (1er janvier 2027)

`web/eveil.js` (Screen Wake Lock), chargé par la télé (ou l'ordinateur) et les téléphones : `garderEveil(voulu)` prend le verrou tant que `voulu()` est vrai, le reprend
quand la page redevient visible, et le rend 10 min après l'arrivée sur `final` (ou quand le joueur n'est plus inscrit). Le navigateur exige https :
sans effet sur les téléphones de la version téléchargée (http sur le wifi). Test : `outils/test_eveil.js`.

## Question louche ? et prix de consolation (1er janvier 2027)
Demandes du propriétaire : signaler une question douteuse, pour l'analyser ensuite ; et que personne ne reparte sans prix spécial.
- Bouton `#louche` du téléphone, de la réponse au classement, JAMAIS pendant l'annonce de la question suivante (le doigt tomberait sur une réponse). Valeur `signaler`
  de `repondre` ; un par joueur et par question ; `etat.moi.signale` absent = pas de bouton (« Qui dans le salon ? », course, Hold-up, ou statistiques inactives :
  donc seulement sur le site, rien en local). La télé n'en dit rien.
- Table `signalements` (migration 2 de stats.py), sans dire qui ; tableau « Questions signalées par les joueurs » sur `/stats` et dans outils/stats.py.
- `CONSOLATIONS` : 10 prix, toujours au moins `PALIER_SALON`. Test des deux : `outils/test_signaler.py`.

## Boîte à idées de l'accueil (26 décembre 2026)
Demande du propriétaire : laisser un commentaire ou une idée d'ajout sur la page principale, « juste un commentaire », avec un anti-spam.
- `avis.py` : base `avis.sqlite` à côté de `QUIZ_STATS` (volume), À PART des statistiques, qui restent sans texte de joueur. `GET` et `POST /api/avis`,
  en ligne seulement ; sans `QUIZ_STATS`, la carte de l'accueil reste cachée. Messages privés, lus en haut de `/stats` (clé).
- Un message par appareil (localStorage `quiz_appareil`, unique en base), 3 par connexion et par jour (en mémoire, IP jamais écrite), 100 par
  jour pour tout le site, liens et doublons refusés, champ piège `site`. Test : `outils/test_avis.py`.

## Podium et avatars (branche podium-avatars, 20 décembre 2026, retours du propriétaire après une vraie partie sur sa télé)
Fait par un agent, testé par les tests unitaires et Chromium headless (planche des avatars, remise des prix à 6 et 12), PAS en vrai.
- 35 avatars (≥ `MAX_JOUEURS`, voir « Mixité et bébé » ; `N_AVATARS` dans server.py, `AVATARS` + `DECO_AVATARS` dans avatars.js, `ACCESSOIRES` dans plateau.js,
  même ordre partout) : chaque joueur a le sien (un avatar pris est refusé, le suivant libre est donné par défaut), la couleur
  vient en plus (`COULEURS[i % 8]` si libre, sinon la moins utilisée). Téléphone : grille de 5 × 5. Les accessoires 3D partagent
  leurs géométries (`geoAcc`) ; la tribune a aussi l'accessoire (réduit, matériaux partagés). `SOMMET` = hauteur de la couronne
  du vainqueur selon l'accessoire. Règle : rien ne descend devant les yeux (la casquette cachait les yeux, corrigée).
- Remise des prix : `P.enAvant(ids)` (plateau.js) rend invisibles les autres candidats et la tribune (OP_CACHE, 21 décembre 2026 ; plus personne de caché pendant la coupe) (et le présentateur s'il passe
  entre la caméra et lui, sauf quand il apporte la coupe) dès que le nom est révélé, jusqu'à l'annonce suivante. Jamais pendant
  l'annonce (ce serait vendre la mèche). `opacite()` garde le réglage d'origine de chaque matériau ; fondus en temps réel.
  Un candidat seul révélé : `P.plan('marche:<id>')` cadre d'avance sa place (à droite de l'image, le carton à gauche).
- La coupe : `prix.coupe` est demandée quand Jean-Mi a fini de parler, et `P.coupe` part quand la voix démarre (`Son.surDebut`
  → `lancerCoupe`), décalée de `CALAGE_COUPE` (mots situés par les silences des MP3, pas par transcription). Si ces voix sont
  refaites, revoir `CALAGE_COUPE`. Le classement attend la fin de la coupe (au plus jusqu'à 4 s de la fin de la phase) ;
  `_etapes_prix` laisse 2 s de marge de plus. Mesuré dans Chromium sans carte graphique : une voix met 2 à 7 s à démarrer
  après sa demande (l'ancien code lançait la coupe à la demande, donc avant la voix).
  NB : la réplique citée par le propriétaire (« Ah, ça mérite une coupe, la voici ») n'existe pas mot pour mot : c'est `prix.coupe.1`.

## Plateau 3D, version 2 (22 décembre 2026)
Demande du propriétaire : 3D et animations un peu meilleures, bouche de Jean-Mi calée sur sa voix, et très léger. Il a choisi le
« rendu doux » (A) contre un trait de dessin animé (B, abandonné). Même API qu'avant (P.plan, P.podium, P.coupe, P.cadeau…).
- Règles pour rester léger (à garder) :
  - `matiere()` est la seule matière éclairée : un shader court (une lumière, teinte d'ombre, liseré, reflet, paillettes). Pas de
    lumière three.js, pas de MeshStandard/Toon, pas d'ombres calculées : `ombre()` pose des taches douces (un InstancedMesh).
  - `souder(groupe)` fond toutes les pièces unies d'un groupe en UN objet ; ce qui bouge seul est un `os()` (tête, bras, coude).
    Toute nouvelle pièce s'ajoute AVANT `souder`. Une pièce texturée reste à part.
  - Public, confettis, ampoules, clignement et bouche sont animés dans les shaders. Halos peints dans le mur, sol et mur dessinés
    en dernier (`renderOrder`).
  - `regler()` baisse ou remonte la finesse du rendu (`NIVEAUX`) selon le temps mesuré entre deux images ; départ plus bas en
    rendu logiciel et sur une télé (agent du navigateur), où l'on s'arrête aussi à 30 images/s (`Q.cale`) pour laisser le processeur au son. `P.qualite(v)` la fixe (tests), `P.infos()` donne objets et triangles.
  - Mesuré dans Chrome SwiftShader (1280 × 720, 6 candidats) : 336 → 78 objets dessinés en plan large ; à finesse égale 6-7 → 12-14
    images/s (sans lissage des bords) ; avec la finesse automatique, 30 images/s tenues sur le générique (le plafond). JAMAIS mesuré sur l'i5 ni une télé.
- Visage (`visage()`) : uniforme `visage` = x paupières, y bouche, z regard, w lèvres serrées ; une pièce par tête.
- Bouche : `Son.levres()` (son.js, `enveloppe` : volume du son décodé, calculé une fois par réplique) → `P.h.levres` (ecran.html) →
  plateau. null = il se tait, bouche fermée et sourire. Voix off (`req.qui`) : jamais. Réplique sans voix : mouvement tout fait le
  temps de lire le sous-titre (`sansVoix`). La petite tête 2D des écrans de question (`bouche2D`) suit la même mesure. Elle est mise à jour 30 fois/s (à 15, elle ratait des syllabes) ; `P.actif(false)` ferme la bouche 3D. `P.h.parle` ne sert plus que si `P.h.levres` manque. Test : `outils/test_bouche.js`.
- Animations : bras articulés du présentateur (`viser` : la main va où on lui dit), gestes `GESTES`, ressorts (`ressort`),
  candidats dans `animerCandidat` (regards, élan et réception des sauts, 3 styles). Les bras tendus (coupe, tableau) passent par `droit()`.
- Mixité et bébé (22 décembre 2026, demande du propriétaire : des personnes asiatiques, africaines, des jeunes et des vieux, et un
  bébé assis sur le comptoir) : chaque avatar a sa `peau` (`PEAU` dans avatars.js, lue par le 2D ET la 3D ; `teint()` dans plateau.js en
  tire nez, joues, cou, lèvres). Règle : l'origine se lit à la peau et aux cheveux, jamais à un trait forcé ni à un costume.
  5 avatars ajoutés à la fin : Le Bébé (20), Le Papi, La Mamie, Les Tresses, Les Cheveux longs.
  Le Bébé (`AV_BEBE`, `AVATARS_EPARGNES` dans server.py) : même hauteur de tête que les autres, donc mêmes caméras ; assis sur son pupitre à
  côté du buzzer (`installer`), en chaise haute sur le podium (`chaiseHaute`), jambes qui gigotent, tétine = pièce « sourire » du visage
  (elle disparaît quand il rit). Le tableau jeté ne le vise jamais (`_lancer_cadeau`).
  Choix du propriétaire : le bébé est blanc, aux yeux bleus (`yeux`), houppette blonde.
- Le Chat (`AV_CHAT` 25) et le Chien (`AV_CHIEN` 26), 24 décembre 2026, demande du propriétaire : de vrais animaux assis sur leur pupitre
  comme le Bébé (`ASSIS`, `c.assis` = 'bebe' | 'chat' | 'chien', `c.animal`), foulard à la couleur du joueur, `museau()` à la place du nez et
  de la bouche, queue qui bouge, chat blasé (paupières à moitié baissées) qui se lèche la patte. Podium (`siegeHaut`) : arbre à chat,
  toit de la niche. Course « Paillettes » : le Bébé RAMPE, le Chat et le Chien trottent (`quatrePattes`, `coucher`), même en version simple
  depuis la tribune. Jamais assommés par le tableau jeté, et ils ne le reçoivent jamais, même derniers (`_apres_scores`).
- **S'ils gagnent, la coupe finit autrement** (`_gag_coupe` → `etat.prix.gag`, `P.coupe(id, retard, lancer, gag)`, `animerGag` ;
  répliques `coupe.<issue>`, durées `T_GAG_COUPE`). Le Chat s'en moque et la jette : public, candidat au pied du podium (K.-O.) ou
  moumoute, avec les chances du tableau (`P_JETER`). Le Chien, fair-play, la porte dans sa gueule à la dernière place, qui la garde
  jusqu'au bout ; en soirée, la dernière place est ajoutée à la scène pour la recevoir. `P.surGag('geste' | 'fin')` : sons et réplique.
  Pour la voir tout de suite : `python server.py --essai podium-chat` (ou `podium-chien`), n'importe quels joueurs. Test : `outils/test_coupe.py`.
- **Le Clown (`AV_CLOWN` 27) et le Magicien (`AV_MAGICIEN` 28)**, 25 décembre 2026, demande du propriétaire (visuels choisis par lui : ne pas les changer
  sans lui ; le Magicien est un prestidigitateur, pas Merlin). Tête dans `ACCESSOIRES`, corps dans `costume()`, le chapeau s'enlève (`hd.userData.chapeau`).
  S'ils gagnent, un numéro avec la coupe : `gagJongle` (il sort UN objet et le montre AVANT de jongler, puis les autres ; tirage de 3 dans
  `OBJETS_CLOWN` plus la ventouse, qui finit sur la moumoute, et le canard, sur la couronne) et `gagMagie` (une coupe sortie du chapeau pour chacun, une
  gerbe pour la tribune, une pour Jean-Mi, et le lapin apporte celle du gagnant). Tout se déduit de l'heure ; objets construits une fois (`RESERVE`),
  rangés par `rangerNumero`. Jean-Mi suit le numéro des yeux, s'exclame pendant (`numero.*`) et réagit à la fin en gros plan (`coupe.magie`,
  `coupe.jongle` ; plan `gagHote`) ; le classement attend sa phrase. Bruits synthétisés (`Son.bruit` : pouf, attrape, plop, pouet). Durées :
  `t_magie` et `T_GAG_COUPE` (server.py) = `tempsMagie` et `F_JONGLE` (plateau.js). Jamais le tableau (`SANS_TABLEAU`). À voir : `--essai podium-clown`, `podium-magicien`.
- **Vampire 29, Robot 30, Pirate 31, Astronaute 32, Ninja 33, Poule 34**, 26 décembre 2026, demande du propriétaire (visuels et numéros validés sur films : ne pas les
  changer sans lui ; le Ninja est volontairement tout simple : une boule de fumée et il a disparu, coupe comprise, jusqu'à l'écran final ; pas de Diva). Chacun tient dans un bloc
  « ══════ » de plateau.js : `NUMEROS.<genre> = { duree(q), anime(q, G, c, tg, t), ranger(G), hote(r, tg)? }` (tout se déduit de `tg` ; `ranger` doit tout remettre, même
  interrompu), `COSTUMES[av]`, `MEMBRES[av]` (manche, gant, jambe, soulier), sa tête dans `ACCESSOIRES[av]` et `SOMMET[av]`. La Poule est un animal assis (`ASSIS`, `POIL`),
  sans cri ni réplique de mascotte (à voir avec le propriétaire). Fumée partagée : `fumee(p, taille)`.
  Bruits : `BRUITS_NUMERO` (ecran.html, moment de `P.surGag` → bruit) et `NUMEROS_SONS` (son.js, synthétisés). Répliques `numero.<genre>` (sauf ninja) et `coupe.<genre>`.
  Durées : `T_NUMEROS` et `T_PIRATE` (server.py) = celles de plateau.js, comparées par `test_coupe.py` (`outils/durees_numeros.js`). La moumoute de l'Astronaute se redresse
  après la réaction de Jean-Mi (`gag.replique`, `T_APRES_GAG`). À voir : `--essai podium-vampire` (robot, pirate, astronaute, ninja, poule).
- **Les quatre fêtes** (26 décembre 2026, validées par le propriétaire sur films : ne pas les changer sans lui) : tout gagnant SANS numéro à lui en a une, une chance sur quatre
  chacune (`T_FETES`, tirage dans `_gag_coupe`, une fois, envoyé dans `prix.gag`) : `triomphe` (porté et lancé en l'air), `danse`, `paillettes` (Jean-Mi doré), `photo` (une vraie image
  de la scène). Règles du propriétaire : « il y aura toujours quelque chose à la fin » (même seul en scène), mais « quand le gagnant jette déjà son tableau, on garde cette scène-là,
  sans ajouter l'autre » : `_lancer_cadeau` d'abord, `_gag_coupe` ensuite. Les fêtes ne sont PAS dans `SANS_TABLEAU`. Mêmes tables que les numéros (`NUMEROS` de plateau.js,
  `BRUITS_NUMERO`). « Hip hip hip… hourra ! » : `outils/hourra.py` (foule faite de voix isolées ; « hipipip » d'un seul souffle, jamais hip… hip… hip : choix du propriétaire, `A_DIRE` dans essais_voix.py pour Jean-Mi) ; la danse : `Son.danse` (air synthétisé, 133 à la minute, de `musique` à `stop`).
  `numero.triomphe` tient en 1,8 s. À voir : `--essai podium-triomphe` (danse, paillettes, photo) : le premier inscrit gagne ; les `--essai podium-*` acceptent un seul joueur.
  Le Ninja réapparaît si un prix spécial lui revient (`P.revenir`).
  Les plans larges restent devant le public (`Z_PUBLIC`). Sans 3D : pas de fête (`gagMuet`), la coupe toute simple ; la suite n'attend pas le temps de la scène (`voix_finie`).
- **Quelqu'un s'en va** (demande du propriétaire, 24 décembre 2026) : bouton « Quelqu'un s'en va ? » de l'écran de pause entre deux manches
  (`ouvrirDepart`, ecran.html), en deux temps. `Jeu.retirer` n'accepte que l'accueil et la phase `pause`, réservé à la télé (`ROUTES_PILOTAGE`) ;
  il doit rester 2 joueurs, dont un humain. Ses points sont perdus ; son téléphone affiche un au revoir (`vueParti`) et peut revenir à zéro.
  Les boutons de la pause tiennent sur une ligne : dessous, la bulle de Jean-Mi les couvre. Test : `outils/test_depart.py`.
- Cris du Bébé, du Chat et du Chien (`majMascottes`, ecran.html) : UN SEUL TOUR DE PAROLE POUR TOUS (« pas tout le monde en même temps, trop
  relou »). Au plus une intervention par pause, jamais à deux pauses de suite (2 à 3 par partie, qu'ils soient un ou trois), jamais le même
  deux fois de suite ; accueil et écran final : 45 s au moins entre deux. Jean-Mi réagit une fois sur deux (`bebe`, `chat`, `chien`, et
  `chatchien` une fois par partie quand les deux sont là). Jamais pendant une question ni par-dessus Jean-Mi, ni en tribune, ni sans 3D.
  Sons `areuh_N` (Gemini, choisis à l'oreille par le propriétaire), `miaou_N`, `waf_N` dans web/sons, joués sous la voix de Jean-Mi (Bébé −7,5 dB, Chat −10,5, Chien −12 : « pas trop fort »), gardés par
  sons_jeu.py. Les 5 miaous et 2 aboiements sont de vrais animaux, choisis à l'oreille par le propriétaire (24 décembre 2026 ; les autres essais
  ne lui plaisaient pas, ne pas en rajouter sans lui), tous CC0, de freesound.org : miaou_1 461824 (15FPanskaDavid_Matous), miaou_2 668817 (MBPL),
  miaou_3 412017 (skymary), miaou_4 381761 (killumimati), miaou_5 110011 (tuberatanka), waf_1 583142 (AntumDeluge), waf_2 819516 (WhyNickk).
  Onomatopée HTML `#areuh` accrochée à la bouche (`P.boucheDe`, `P.crier`). ATTENTION : `P.bouche` existe déjà (ouverture
  de la bouche de Jean-Mi). Test : `node outils/test_mascottes.js`.
- Pouces (demande du propriétaire) : main baissée, pouce côté corps ; main levée, pouce vers la TÊTE. `pouce(z)` fait pivoter la main
  autour du bras (candidats, `droit`), même règle dans `animerHote` pour Jean-Mi.
- « Jean-Mi lit les règles » se change en cours de partie (menu ⚙, `/api/config {explications}` seul → `_regler_regles`) : décoché
  pendant une règle, `Son.taire('regle.')` puis voix_finie, on passe à la suite. Test : `outils/test_regles.py`.
- Tribune resserrée (même jour, demande du propriétaire : « 20 centimètres, ça suffit ») : `TRIB.pas` = 0,8 d'un joueur au suivant ;
  la longueur des gradins suit le nombre de joueurs (`construireGradins(n)`), un seul rang jusqu'à 3, sinon deux rangs décalés.
- Compatibilité télé : pas de `inset`, `roundRect`, `?.` ni `??` dans les pages (absents des navigateurs de télé de 2020-2021).

## Son : comment ça marche
- Le son est activé par défaut, mais les navigateurs ne le laissent démarrer qu'après un premier clic sur l'écran télé
  (n'importe où). Bouton ⚙ en haut à droite : couper / remettre le son (choix gardé dans le navigateur) et revenir à l'accueil.
- Moteur (branche `son-en-ligne`, 20 décembre 2026, pour le jeu en ligne et les télés) : un seul AudioContext (Web Audio) pour
  voix, effets, musiques et brouhaha. `Son.actif` n'est vrai que si le contexte tourne VRAIMENT (`state === 'running'`) ; il est
  repris (`resume`) à chaque geste (écouteurs dans son.js) et `Son.surEtat` prévient ecran.html quand cela change (bouton
  « Cliquez pour le son » affiché tant qu'il est bloqué, réplique redite avec la voix ensuite). Plus d'essai de blanc dans ecran.html.
  - Préchargement CIBLÉ (validé par le propriétaire) : dès `Son.activer()`, tous les bruitages et musiques (~6 Mo, `Son.listeSons`,
    attente + brouhaha, effets fréquents et générique d'abord), 4 à la fois (`PARALLELE`). Les voix : seulement la PROCHAINE
    variante de chaque réplique utile bientôt, calculée par `prechargerVoix()` dans ecran.html à chaque écran (et quand le nombre
    de joueurs, les réglages ou les candidats du vote changent) : accueil = lobby, ouverture, manche QCM (toujours la première),
    réactions courantes ; vote = intro/regle/répliques des manches candidates ; manche = ses répliques (`voixManche`), les
    réactions, la fin de manche, la remise des prix si c'est la dernière ; prix = places existantes seulement, trophées, final.
    Filtres : regle.* si « Jean-Mi lit les règles », *Tiers à 6 joueurs et plus, duo à nombre pair ≥ 4, Hold-up à 3 joueurs et
    4 manches. La variante est tirée D'AVANCE (`tirage`, `prochaines` ; `variante` et `meubler` prennent celle-là) et la suivante
    part en préchargement dès qu'une variante est choisie (`utiliser`). Aussi : `panne` toujours, la Pesée avant la finale, les
    intro.* en fin de manche (manche imposée). Toute nouvelle famille de répliques doit entrer dans `prechargerVoix` (sinon elle
    est chargée à la demande : ça marche, un peu en retard).
    `Son.preparer([...])` DÉCODE d'avance (2 à la fois) ce qui va presque sûrement suivre : générique et début de l'ouverture à
    l'accueil, présentations/programme/intro QCM pendant l'ouverture, règle après l'intro, étapes de la remise des prix, prix
    spéciaux. Sur une machine chargée, c'est le décodage (pas le réseau) qui retardait le départ d'une voix déjà téléchargée.
    Mesures (Chromium headless, CDP 300 ms + 5 Mbit/s, machine très chargée, voir le rapport de la branche) : partie courte
    2 joueurs 1 manche : 90 voix, 4,2 Mo de voix (10,4 Mo avec les sons) au lieu de ~25 Mo, 30 à 32 répliques sur 32-33 déjà
    téléchargées au moment de les dire, 0 perdue, départ médian 1 ms (avant : 2 à 6 s, 1 à 6 perdues sur ~30). 6 joueurs
    4 manches (vote, Hold-up, intermède, finale) : 8,7 Mo de voix, 81/86 déjà téléchargées.
    Mécanique (son.js) : liste de départ `Son.listePrechargement` (ecran.html la règle sur `Son.listeSons` ; par défaut tout) ;
    `Son.precharger(['v:<voix>', 's:<son>', …], devant)` ajoute des fichiers au fil de la partie (inconnus des index ignorés).
    Un fichier demandé avant d'être arrivé part tout de suite (les téléchargements de fond attendent) et les autres variantes de
    sa famille (`prix.`, `trophee.`…) passent en tête du préchargement (`promouvoir`). Jauge `#jaugeSon`
    « Chargement du son… x % » en bas à gauche, à l'accueil seulement (`Son.jauge`, appelé par `ambiance()`).
  - Les fichiers restent compressés (ArrayBuffer) ; décodage juste avant de jouer, cache LRU de 64 Mo de son décodé
    (`BUDGET_DECODE`), tic/ding/bonne épinglés. Ne PAS tout décoder d'avance (2 300 s de voix en PCM : trop pour une télé).
  - Sans Web Audio (ou décodage impossible) : repli sur `<audio>` nourri par les fichiers déjà téléchargés (URL blob).
  - Testé seulement dans Chromium récent (headless, avec et sans --autoplay-policy, Web Audio retiré pour le repli) : JAMAIS sur
    un vrai navigateur de télé (Samsung/LG), ni sur l'i5. Piège de test : `page.evaluate` de Playwright compte comme un geste et
    débloque le son ; lire l'état par la console. Le clic « Créer une salle » de l'accueil en ligne débloque bien la télé.
  - `Son.trace(evenement, entree)` : crochet de test facultatif (`cree`, `debut`, `decode`, `demande`), utilisé par partie_son.js et enregistrer_ouverture.js.
- `dire('cle', graine)` (ecran.html) choisit la variante la moins entendue et la confie à `Son.dire` (son.js). Priorités
  (table `PRIORITES`) : 3 = annonce, peut couper une réplique moins importante ; 2 = attend son tour ; 1 = commentaire, jamais en attente.
  Le sous-titre s'affiche quand la voix démarre VRAIMENT (après chargement). Les répliques qui attendent forment une file (priorité puis
  arrivée, 4 au plus, une seule par famille `cle`) ; elles ne sont abandonnées que si l'écran a changé (`valide`). Une réplique encore
  en chargement qu'une annonce dépasse repasse dans la file au lieu d'être perdue. Une réplique prio 2 ou 3 coupe un commentaire
  de remplissage (prio 1) au lieu de l'attendre. Voix pas arrivée en 12 s : sous-titre seul. La variante n'est plus départagée par
  la graine mais tirée au hasard d'avance (pour pouvoir la précharger) ; choisies[c|g] garde le même choix pour un même écran.
  Un bruitage qui partirait avec plus de 2,5 s de retard est sauté.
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
- PAS de Blender : tout reste en three.js (plateau v2).
- Écouter les voix du 20 décembre en partie réelle.
- Relecture humaine des banques, surtout plusmoins (relue presque entièrement de mémoire).
- Réaliser d'autres idées de IDEES.md (le propriétaire a écarté « Le Sondage du salon » le 20 décembre 2026) ; reste les équipes.
- Essayer sur de vrais téléphones et sur l'i5 sans carte graphique (charge du plateau 3D + son).
