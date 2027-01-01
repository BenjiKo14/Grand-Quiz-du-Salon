# Le Grand Quiz du Salon

**Un jeu de quiz d'ambiance qui transforme votre salon en plateau télé.**
Un ordinateur branché sur la télé affiche le show, et 2 à 20 joueurs répondent avec leur téléphone.
De 2 à 8, tout le monde est sur scène ; au-delà, c'est la soirée : les 6 premiers du classement aux pupitres, les autres
en tribune, et la télé résume (les 3 plus rapides, le top 5…).
Pas d'application à installer, pas de compte, pas d'internet pendant la partie.

![Jean-Mi Paillettes accueille le salon](docs/captures/presentateur.jpg)

Ce n'est pas une suite de QCM façon examen : il y a un générique, un public qui applaudit, des candidats
présentés un par un, des manches que l'on vote, une remise des prix sur un podium, et surtout
**Jean-Mi Paillettes**, présentateur à la banane impeccable et à la mauvaise foi assumée, qui commente tout à voix haute.

## Sommaire

- [Aperçu](#aperçu)
- [Lancer une partie](#lancer-une-partie)
- [Déroulé d'une partie](#déroulé-dune-partie)
- [Les manches](#les-manches)
- [Les questions](#les-questions)
- [Le son et les voix](#le-son-et-les-voix)
- [Organisation du projet](#organisation-du-projet)
- [État du projet](#état-du-projet)
- [Licence](#licence)

## Aperçu

### Sur la télé

| | |
|---|---|
| ![Écran d'accueil](docs/captures/accueil.jpg) **L'accueil** : un QR code à scanner, les candidats qui arrivent sur le plateau, et les réglages de durée. | ![Présentation d'un candidat](docs/captures/candidat.jpg) **Le générique** : chaque candidat a droit à son gros plan et à sa vanne. |
| ![Présentation d'une manche](docs/captures/manche.jpg) **Le lancement d'une manche** : Jean-Mi explique la règle, puis la caméra zoome dans l'écran du plateau. | ![Une question](docs/captures/question.jpg) **Une question** : on répond sur son téléphone, et plus on est rapide, plus ça rapporte. |
| ![Le vote](docs/captures/vote.jpg) **Le vote** : ce sont les joueurs qui choisissent la manche suivante. | ![Le Menteur](docs/captures/menteur.jpg) **Le Menteur** : qui a inventé quoi, et qui est tombé dans le panneau. |
| ![La Pesée](docs/captures/pesee.jpg) **La Pesée** : chacun estime un nombre, la jauge révèle la vérité. | ![Le classement](docs/captures/classement.jpg) **Le classement** entre deux manches, avec les compteurs qui montent. |
| ![La remise des prix](docs/captures/podium.jpg) **La remise des prix** : podium, médailles au cou, et la coupe pour la première place. | ![Un prix spécial](docs/captures/prix-special.jpg) **Les prix spéciaux du jury** : un prix par joueur, tiré des statistiques de la partie. |

Entre deux manches, Jean-Mi s'autorise aussi quelques intermèdes, par exemple une licorne de consolation pour la dernière place :

![Un intermède](docs/captures/intermede.jpg)

### Sur les téléphones

![Les écrans du téléphone](docs/captures/telephones.jpg)

De gauche à droite : choisir son prénom et sa tête, voter pour la manche suivante, répondre à un QCM,
écrire un mensonge, taper une estimation.

## Lancer une partie

### Sans rien installer (le plus simple)

Téléchargez le fichier de votre ordinateur dans les [**Releases**](https://github.com/BenjiKo14/Le-Grand-Quiz-du-Salon/releases/latest)
et double-cliquez dessus : `Grand-Quiz-du-Salon-Windows.exe` (Windows), `-Mac.zip` (Mac à puce Apple) ou
`-Linux.tar.gz`. Un seul fichier, qu'on peut envoyer tel quel à un ami : il contient le jeu, les voix et les questions.
L'écran télé s'ouvre en plein écran avec le son ; la fenêtre noire qui l'accompagne doit rester ouverte pendant la partie.
La première fois, Windows peut afficher « Windows a protégé votre ordinateur » (fichier non signé) :
« Informations complémentaires » → « Exécuter quand même », puis autoriser l'accès au réseau pour les téléphones.

Pour fabriquer l'exécutable soi-même : `pip install pyinstaller pillow` puis `python outils/exe/fabriquer.py`
(résultat dans `dist/`). GitHub le fabrique pour les trois systèmes à chaque étiquette `v*` (`.github/workflows/exe.yml`).

### Depuis le code

Il faut **Python 3**. Rien d'autre : le serveur n'utilise que la bibliothèque standard.

```bash
git clone https://github.com/BenjiKo14/Le-Grand-Quiz-du-Salon.git
cd Le-Grand-Quiz-du-Salon
python server.py          # sous Windows : double-clic sur lancer.bat
```

1. L'écran du jeu s'ouvre dans le navigateur de l'ordinateur : affichez-le sur la télé (`http://localhost:8000/`).
2. Chaque joueur scanne le QR code avec son téléphone, **sur le même wifi** que l'ordinateur.
3. Chacun choisit son prénom et son avatar, puis on clique sur « Lancer la partie » sur l'ordinateur.

À savoir :

- Au premier lancement, Windows peut demander d'autoriser Python sur le réseau : il faut accepter, sinon les téléphones ne se connectent pas.
- Le son ne démarre qu'après un premier clic sur l'écran télé (les navigateurs l'imposent).
- Le bouton ⚙, en haut à droite de la télé, permet de couper le son, de finir une manche ou de revenir à l'accueil.

## Déroulé d'une partie

1. **Le générique.** Applaudissements, entrée de Jean-Mi, présentation des candidats.
2. **La première manche** est toujours le QCM Éclair.
3. **Les manches suivantes** sont votées par les joueurs parmi trois manches tirées au sort, ou parfois imposées par Jean-Mi. À partir de trois joueurs, la voix de la dernière place compte double.
4. **Le Hold-up**, une fois par partie au plus (à partir de trois joueurs et de quatre manches) : après un classement, la dernière place désigne une cible et l'affronte sur une question. Si elle répond juste et plus vite, elle lui prend 20 % de ses points. À partir de 6 joueurs, un tiers des joueurs braquent (les dernières places), chacun sa cible et sa question, tous en même temps.
5. **Une surprise, parfois** : entre deux manches, sans prévenir, Jean-Mi lance « Un, deux, trois… Paillettes ! ». Aucune question : le doigt appuyé sur le téléphone, on avance pendant qu'il compte ; à « Paillettes ! », il se retourne, et qui avance encore recule de trois pas. Et il triche en comptant. Une seule course : 300, 250 puis 220 points aux premiers arrivés, 200 aux suivants, et selon la distance pour les autres. Ou bien c'est « L'Image floue » : une photo méconnaissable devient nette petit à petit sur la télé, et plus on la reconnaît tôt, plus ça rapporte.
6. **La finale** est La Pesée.
7. **La remise des prix** sur le podium, puis les prix spéciaux du jury.

Les points valent de plus en plus cher au fil des manches, jusqu'au double en finale. Entre deux manches,
la partie attend que tout le monde ait touché « Continuer » sur son téléphone.

La durée se règle sur l'écran d'accueil : trois préréglages (Courte, Normale, Longue) ou, à la main,
de 1 à 12 manches et de 1 à 12 questions par manche. La durée estimée s'affiche en direct.
Le réglage « Résultats » (Normal, Lent, Très lent) laisse 3 ou 6 secondes de plus pour lire après chaque question ;
il se change aussi pendant la partie, dans le menu ⚙.

## Les manches

| Manche | Principe |
|---|---|
| **Le QCM Éclair** | Plusieurs réponses, une seule bonne. Plus on répond vite, plus ça rapporte. |
| **Vrai ou Faux Express** | Vrai ou faux ? Dix secondes, pas une de plus. |
| **L'Intrus** | Quatre propositions, aucune question : trois ont un point commun, à vous de trouver l'intrus. L'explication s'affiche à la révélation. |
| **Lettre par lettre** | Un QCM qui se dévoile lettre par lettre : tantôt la question, tantôt les réponses, tantôt les deux. Répondre avant de tout lire rapporte gros. |
| **Le Menteur** | Chacun invente une fausse réponse crédible à une question insolite, puis tout le monde cherche la vraie. On marque en la trouvant, et en piégeant les autres. Au-delà de six joueurs, cinq mensonges tirés au sort (à tour de rôle) sont proposés. |
| **Qui dans le salon ?** | « Qui raconte toujours la même histoire à chaque repas ? » On vote pour un joueur, et ceux qui votent comme la majorité marquent. De trois à huit joueurs, et tous les prénoms sont proposés. |
| **Le QCM à la carte** | Le dernier du classement choisit le thème parmi six. |
| **Tous contre le roi** | La première place (« le roi ») choisit le thème et joue seule contre tous les autres, réunis en équipe : une seule réponse par camp, la première touchée dans l'équipe engage tout le monde, et le premier camp qui trouve rafle la question (200 points pour le roi, ou pour chaque membre de l'équipe). À partir de six joueurs, le camp des rois compte un tiers des joueurs (les premières places). À partir de trois joueurs et de la manche 4. |
| **Plus ou moins** | Deux propositions face à face : « Lequel est le plus haut ? » Huit secondes, deux boutons. |
| **Chronologie express** | Quatre éléments à remettre dans l'ordre sur son téléphone. Tout juste, c'est le gros lot ; sinon, quelques points par élément bien placé. |
| **Le Tiroir à indices** | Une réponse à deviner, quatre indices qui sortent un par un, du plus obscur au plus évident. Une seule tentative chacun, tapée au clavier : plus on répond tôt, plus ça rapporte (de 250 à 100 points). |
| **Ou l'autre ?** | Une seule réponse est visible, l'autre est cachée : « Une fourmi… ou l'autre ? » Quand tout le monde a voté, la carte cachée se retourne, puis la bonne réponse s'allume. Le côté caché change à chaque fois. |
| **En duo** | La première place fait équipe avec la dernière, la deuxième avec l'avant-dernière… Chacun répond seul sur son téléphone : même bonne réponse, les deux marquent (au rythme du plus lent) ; même erreur, un petit lot de consolation ; sinon, rien. Avec un nombre pair de joueurs, quatre au moins. |
| **La Pesée** | Estimer un nombre. Le plus proche gagne gros, les plus loin perdent des points, les autres marquent selon leur précision. |

**Le temps de lire** : dans les manches où il y a une question et des propositions (QCM, à la carte, Tous contre le roi,
En duo, Le Menteur au moment de chercher la vraie, Qui dans le salon ?, Chronologie express, duel du Hold-up), la question
s'affiche d'abord seule, 2 à 3,5 secondes selon sa longueur, sur la télé comme sur les téléphones (« Lisez bien… »).
Les propositions arrivent ensuite, et c'est seulement là que le chrono et les points de rapidité démarrent :
lire la question ne coûte aucun point.

Pas assez de monde ? Sur l'écran d'accueil, **ajoutez des robots** (nul, moyen ou fort, quatre au plus) : ils jouent toutes les manches, mentent au Menteur et peuvent même vous braquer au Hold-up.

## Les questions

Plus de **8 600 questions** en français, réparties dans le dossier `questions/` :

| Manche | Questions |
|---|---|
| QCM (42 thèmes, dont 144 drapeaux) | 5 027 |
| Vrai ou Faux | 571 |
| Qui dans le salon ? | 473 |
| Plus ou moins | 747 |
| Chronologie express | 388 |
| Le Tiroir à indices | 396 |
| La Pesée | 306 |
| L'Intrus (sans question, avec l'explication) | 441 |
| Le Menteur | 278 |

Les thèmes vont de la géographie aux jeux vidéo, en passant par la chanson française, la physique, les proverbes,
la télé, l'espace, les contes, les années 80-90, l'actualité 2025-2026 et un thème Bible d'un niveau relevé : l'idée est qu'il y en ait pour tout le monde.

- **Ajouter des questions** : tous les fichiers `type.json` et `type_quelquechose.json` sont réunis au chargement. Il suffit de créer, par exemple, `qcm_famille.json` au même format.
- **Retirer un lot** : supprimer son fichier (par exemple `qcm_actu.json` quand l'actualité aura vieilli).
- **En ajouter beaucoup** : `outils/lots_questions.py` contrôle un lot (format, doublons), prépare sa relecture à l'aveugle et le fusionne.
- **Pas de redite** : le jeu retient les questions déjà posées d'une partie à l'autre (en ligne, c'est le navigateur de la télé qui les retient).

> Les questions ont été écrites puis vérifiées par des agents IA, sans relecture humaine complète :
> des erreurs restent possibles, et les corrections sont les bienvenues.

## Le son et les voix

- **369 répliques enregistrées** pour Jean-Mi et la voix off, des musiques par moment du jeu (attente, générique, réflexion, tension, entracte, victoire), un public qui applaudit, rit ou se désole.
- Les répliques ne contiennent **jamais de prénom** et ne supposent jamais le genre d'un joueur : elles sont enregistrées une fois pour toutes, et fonctionnent quel que soit le prénom choisi. Les prénoms s'affichent à l'écran.
- Tout ce que dit Jean-Mi est aussi sous-titré.
- Les voix ont été générées avec la synthèse vocale Gemini et les musiques avec Lyria (Google) ; les applaudissements sont synthétisés. Les fichiers audio sont fournis dans le dépôt : **aucune clé n'est nécessaire pour jouer**.

Pour refaire des voix (`outils/essais_voix.py`), il faut une clé Gemini dans la variable d'environnement
`GEMINI_API_KEY` ou dans un fichier `.env`, ignoré par git. Ne la mettez jamais dans un fichier suivi par git.

## Organisation du projet

| Fichier | Rôle |
|---|---|
| `server.py` | Tout le moteur : déroulé de la partie, calcul des points, petite API JSON. |
| `lanceur.py` | Point d'entrée de l'exécutable : port libre, écran télé en plein écran avec le son. |
| `web/ecran.html` | L'écran télé : vues, générique, sous-titres. |
| `web/plateau.js` | Le plateau en 3D (three.js) : décor, présentateur, candidats, public, podium, caméras. |
| `web/telephone.html` | La page des joueurs. |
| `web/accueil.html` | L'accueil du jeu en ligne : créer une salle, ou la rejoindre avec son code. |
| `web/repliques.js` | Toutes les répliques du présentateur. |
| `web/son.js`, `web/voix/`, `web/sons/` | Le moteur sonore, les voix et les musiques. |
| `questions/` | Les banques de questions. |
| `outils/exe/`, `.github/workflows/exe.yml` | Fabrication de l'exécutable (PyInstaller) et sa publication. |
| `railway.json`, `Procfile`, `.railwayignore`, `outils/en-ligne.md` | La version en ligne (salles) et son déploiement sur Railway. |
| `outils/` | Scripts de test et de fabrication : parties simulées, joueurs robots, génération des voix et des sons. |
| `stats.py`, `outils/stats.py` | Les statistiques anonymes des parties (SQLite) et leurs résumés. |
| `IDEES.md` | Un catalogue d'idées pour la suite : nouvelles manches, rebondissements, finales. |
| `CLAUDE.md` | Les notes de conception et l'historique des décisions. |

Quelques commandes utiles pour qui veut bricoler :

```bash
python outils/simulation.py        # joue des parties entières sans navigateur et donne les durées
python outils/test_lecture.py      # un des tests directs (outils/test_*.py) : ici, le temps de lecture des questions
python outils/robots.py 4 --lancer # quatre joueurs robots, pour regarder seul l'écran télé
```

Les variables `QUIZ_PORT`, `QUIZ_ACCELERE` (accélère les minuteries) et `QUIZ_N_MAX` (limite les questions par manche) servent aux tests.

### Statistiques des parties

Sur le **site en ligne** seulement, pour améliorer les questions et les manches, le serveur note des **statistiques
anonymes** dans une base SQLite (variable `QUIZ_STATS`, sur le disque Railway) : questions réussies ou ratées, pièges
choisis, temps de réponse, votes, durée des parties, questions signalées comme louches. **Aucun prénom, aucune adresse, aucun texte écrit par les joueurs.**
En local (`python server.py` ou l'exécutable), **rien n'est enregistré**.

La page d'accueil en ligne a aussi une **boîte à idées** (`avis.py`) : un message par appareil, dans une base à part, lu par le
créateur du jeu seulement.

Avec `QUIZ_STATS_CLE`, la page `/stats` du site montre les résumés et ces messages à qui connaît la clé. Sur une copie de la base :

```bash
python outils/stats.py --base stats.sqlite          # questions les plus ratées, trop faciles, pièges, manches votées…
python outils/stats.py --base stats.sqlite --csv resumes/   # la même chose en fichiers CSV
```

### Version en ligne (en préparation)

Le même serveur sait aussi accueillir plusieurs salons à la fois sur internet : `QUIZ_EN_LIGNE=1 python3 server.py`.
On clique sur « Créer une salle » depuis l'ordinateur de la télé, qui affiche un QR code et un code de 4 lettres ;
les joueurs rejoignent en wifi ou en 4G. Seul le navigateur qui a créé la salle peut la piloter ou la fermer.
Détails et déploiement : [`outils/en-ligne.md`](outils/en-ligne.md). L'exécutable, lui, joue toujours en local.

Le code reste affiché en haut à droite pendant toute la partie. Un clic dessus, ou sur le QR code de l'accueil,
affiche le QR code en plein écran : pratique pour scanner de loin, ou pour revenir en jeu.

## État du projet

C'est une version de travail, jouable de bout en bout.

- Le plateau 3D est calculé en direct dans le navigateur. Il est conçu pour se passer de carte graphique : la finesse de l'image s'ajuste toute seule à la machine.
- Le jeu a été essayé sur de vrais téléphones, mais surtout testé par des parties simulées.
- Le mode d'emploi détaillé, avec le barème des points, est dans `LISEZMOI.txt`.

## Licence

Le projet est distribué sous **licence MIT** : voir le fichier [LICENSE](LICENSE).

Il embarque deux bibliothèques, elles aussi sous licence MIT : [three.js](https://threejs.org/) et
[qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator). La plupart des drapeaux viennent de
[flag-icons](https://github.com/lipis/flag-icons), sous licence MIT aussi (`web/images/LICENCE-drapeaux.txt`).

## Crédits

Les questions lues à voix haute utilisent la voix « Ninon » de [Phonon](https://github.com/gradium-ai/xn-ptts), de Gradium, sous licence
[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/deed.fr) : usage non commercial seulement. Volume et silences retouchés.
