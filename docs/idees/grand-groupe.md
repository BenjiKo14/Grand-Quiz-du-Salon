# Idées : jouer jusqu'à 20, et jouer en ligne (brouillon de réflexion, rien n'est codé)

Deux chantiers qui se complètent : plus de joueurs, et une version en ligne (on rejoint en 4G sans être sur le wifi,
et sans rien télécharger sur l'ordinateur de la télé).

---

# 1. Jusqu'à 20 joueurs

Aujourd'hui :
- `MAX_JOUEURS = 6`, robots compris ;
- 6 sièges dans la scène 3D (`SIEGES`, web/plateau.js) ;
- 6 couleurs (`COULEURS`).

## Deux paliers
| Palier | Joueurs | Principe |
|---|---|---|
| Salon | 2 à 8 | Le jeu actuel, avec 8 sièges et 8 couleurs. |
| Soirée | 9 à 20 | Chacun pour soi. Les 6 premiers du classement sont sur scène, aux pupitres. Les autres sont en petits avatars sur une tribune derrière. Monter sur scène devient un enjeu. |

- Robots : 4 au plus.
- Équipes : pas nécessaires jusqu'à 20. On les garde en réserve si un jour on vise 30 ou plus.

## Ce qui tient déjà
QCM, Vrai/Faux, Lettre par lettre, Intrus, Carte, Plus ou moins, Chronologie, Tiroir, Pesée.
Tout le monde répond en même temps, donc la durée de la partie ne change pas.

## Ce qui casse, et les pistes

### Télé
- **Classement** : 20 lignes ne tiennent pas.
  - Deux colonnes jusqu'à 12.
  - Au-delà : le top 5, la plus belle remontée et le dernier. Chacun voit son rang sur son téléphone (« 12ᵉ sur 18 »).
- **Remise des prix** : les places 4 et suivantes défilent en liste rapide, puis le suspense sur les 3 premiers.
- **Révélation** : afficher le nombre de joueurs par réponse et les 3 plus rapides, plutôt que qui a répondu quoi.
- **Accueil** : les noms en grille. Les noms sont uniques (on ajoute un chiffre en cas de doublon).
- **Couleurs** : à 20, on distingue les joueurs par la combinaison couleur + avatar, sans doublon exact.

### Manches
- **Menteur** : on n'affiche que 5 mensonges tirés au hasard, plus la vérité.
- **Tous contre le roi** : à 1 contre 19, la manche n'a plus de sens.
  - Soit les 3 premiers jouent ensemble contre tous.
  - Soit on retire la manche au-delà de 10 (`max_joueurs`, sur le modèle de `min_joueurs`).
- **Qui dans le salon ?** : 4 noms tirés au hasard par question.
- **Hold-up** : les 3 derniers braquent chacun.

### Points
- Les égalités deviennent fréquentes : on départage au temps de réponse cumulé.

---

# 2. Jouer en ligne

## Le parcours
1. Sur l'ordinateur branché à la télé, on va sur `quiz.exemple.fr` et on clique sur **Créer une salle**.
   La télé affiche le QR code et un code court à taper (ex. `KZ4P`).
2. Les joueurs scannent le QR code, en wifi ou en 4G, ou tapent le code sur le site depuis leur téléphone.
3. La partie se déroule comme aujourd'hui.
4. La version à télécharger (l'exe) reste là pour jouer sans internet. Le code est le même pour les deux.

## Où l'héberger ?
Point clé : le jeu actuel garde la partie **en mémoire** dans un processus Python qui tourne en continu
(`JEU = Jeu(...)`, `ThreadingHTTPServer`). Le temps n'avance qu'au fil des requêtes (`avancer()`).

| Option | Travail | Coût | Remarques |
|---|---|---|---|
| **A. Petit serveur toujours allumé** (Railway, Fly.io, Render, ou un VPS) | Faible : on garde server.py et on ajoute les salles. | ~5 €/mois et un nom de domaine (~10 €/an). | Le plus simple. Railway est déjà connu (TradLive). |
| **B. Le home-server + Cloudflare Tunnel** | Faible, comme A. | Gratuit. | Dépend de la connexion de la maison. Très bien pour tester. |
| **C. Vercel** | Gros : réécriture. | Gratuit au début, payant si ça marche. | Vercel ne lance que des fonctions courtes, sans mémoire entre deux appels. Il faudrait stocker l'état dans Redis (Upstash) et passer par un service temps réel (Ably, Pusher). |

**Penchant : A ou B pour le serveur.** Vercel ne servirait qu'éventuellement les fichiers lourds (19 Mo de voix, three.js).
Réécrire pour Vercel coûterait cher pour un gain faible.

## Ce qu'il faut changer dans le code
- **Des salles** : un `Jeu` par code de salle au lieu d'un seul `JEU`.
  - Routes `/s/KZ4P` (télé) et `/r/KZ4P` (téléphones), et l'API préfixée par la salle.
  - Une salle inactive depuis 2 h est supprimée.
  - En local, une seule salle implicite : l'exe ne change pas pour l'utilisateur.
- **L'animateur de la salle** : celui qui crée la salle reçoit un jeton secret, gardé dans le navigateur.
  Seule la télé qui a ce jeton peut lancer la partie, passer une étape ou ajouter des robots.
  Aujourd'hui, n'importe qui sur le wifi peut le faire. En ligne, ce serait n'importe qui sur internet.
- **Équité de la rapidité en 4G** :
  - Aujourd'hui le temps de réponse est mesuré à l'arrivée sur le serveur (`t_reponse = time.time()`).
  - En 4G, la latence (0,2 à 0,5 s) et le sondage toutes les 500 ms pénalisent ceux qui ne sont pas en wifi.
  - Piste : le téléphone mesure lui-même le temps écoulé depuis l'affichage de la question. Le serveur le borne
    (jamais plus rapide que le temps réseau, jamais plus long que son propre chrono).
- **Sondage** :
  - Aujourd'hui, 2 requêtes par seconde et par téléphone. 20 joueurs × 50 salles, c'est trop pour un petit serveur Python.
  - Piste : le serveur pousse l'état (Server-Sent Events, toujours sans dépendance) ou répond « rien de neuf » à moindre coût.
  - Inutile pour démarrer entre amis.
- **Garde-fous d'un site public** :
  - limite de création de salles par adresse ;
  - nombre maximum de salles ;
  - noms de joueurs filtrés, puisqu'ils s'affichent sur une télé ;
  - aucune clé (les voix sont déjà générées, la clé Gemini ne part jamais en ligne).
- **Son sur la télé** : le navigateur exige un clic avant de jouer du son. Le bouton « Créer une salle » suffit.

## Profils : maintenant ou plus tard ?
- **Sans compte (proposé pour commencer)** :
  - on crée une salle en un clic ;
  - le nom et l'avatar sont retenus sur le téléphone ;
  - rien de personnel n'est stocké, donc presque rien à gérer côté RGPD.
- **Avec compte (plus tard)** : connexion Google, historique des parties, statistiques, questions déjà vues
  (la « mémoire » actuelle, mais par profil), paquets de questions perso.
  - Cela demande une base de données, l'authentification et une page de confidentialité.

## Bonus possible
Une fois en ligne, on peut **jouer à distance**, par exemple en visio : le téléphone affiche déjà la question et les
réponses. Il suffirait d'un mode « sans télé » où le téléphone montre aussi le classement.

---

## Décisions (20/12/2026)
- **Paliers** : 2 à 8, puis 9 à 20. On commence par là, en local.
- ~~Roi au-delà de 10 : les 3 premiers jouent ensemble contre tous les autres.~~ Remplacé par la règle du tiers ci-dessous.
- **Règle du tiers** (remplace « roi au-delà de 10 » et « 3 braqueurs au-delà de 10 »), à toutes les tailles :
  k = max(1, n // 3) (3-5 joueurs → 1, 6-8 → 2, 9-11 → 3, 20 → 6). `n_defis` dans server.py.
  - **Tous contre le roi** : toujours deux camps et une seule question. Les k premiers du classement forment le camp
    des rois, contre tous les autres (6 joueurs : 2 contre 4 ; 20 : 6 contre 14). Dans chaque camp, la première réponse
    touchée engage le camp ; chaque membre du camp gagnant reçoit les points entiers. Le thème est choisi par la
    première place. La télé reste comme avant (question et choix), avec les noms des rois.
  - **Le Hold-up** : les k derniers du classement braquent chacun quelqu'un, cibles distinctes (jamais un braqueur :
    chaque joueur est dans un seul duel). Chaque duel a SA question, sur les deux téléphones, tous en même temps.
    À k > 1, la télé ne montre ni les questions ni les choix : « k duels en cours » avec les paires (A ⚔ B), puis le
    résultat de chaque duel ; les autres téléphones attendent (« Duels en cours… »). À k = 1, comme avant.
    Sans choix à temps : la meilleure place encore libre.

## Réalisé (branche palier-20, 20/12/2026)
- 20 joueurs dont 4 robots au plus. 8 pupitres, 8 couleurs ; avatar + couleur jamais en double ; noms uniques (« Lulu 2 »).
- Soirée (plus de 8) : les 6 premiers aux pupitres (figés entre deux manches), les autres en petits avatars simplifiés
  sur deux gradins derrière ; le générique présente les 6 puis toute la tribune en un plan.
- Classement télé : une colonne jusqu'à 8, deux jusqu'à 12, puis top 5 + plus belle remontée + dernier. Téléphone :
  « 12ᵉ sur 18 » dans l'en-tête.
- Révélation au-delà de 8 : nombre de joueurs par réponse et les 3 plus rapides (calculés par le serveur).
- Menteur au-delà de 6 : 5 mensonges tirés, d'abord ceux dont l'auteur n'a pas encore été tiré dans la manche ;
  un mensonge non tiré ne rapporte rien (robots compris) ; son auteur peut toujours marquer en trouvant la vérité.
  Sur son téléphone, un joueur ne voit jamais son propre mensonge (caché, les lettres restent celles de la télé).
- Qui dans le salon ? : 4 noms tirés par question dès qu'il y a plus de 4 autres joueurs (donc dès 6 joueurs).
- Égalités : départagées au temps de réponse cumulé (une question sans réponse compte tout son chrono).
- Remise des prix : places 4 et suivantes en liste rapide (0,6 s par nom), suspense sur les 3 premiers ; la file
  d'attente devant le podium ne contient que les candidats des pupitres, rangés sans rien révéler. Médailles :
  chocolat (4e), carton (5e à avant-dernier), cuillère en bois (dernier, dès 6 joueurs).
- Prix spéciaux en soirée : seulement les mérités, 6 au plus (sinon 8 s par joueur).
- Répliques nouvelles en sous-titre seul, voix à enregistrer : `ouverture.tribune`, `intro.roiTiers`, `regle.roiTiers`,
  `reveal.roiTiers`, `holdup.annonceTiers`, `holdup.attenteTiers`, `holdup.duelTiers`, `holdup.bilanTiers`.
- **Hébergement** : Railway, que Benjamin a déjà, comme Vercel ; il laisse le choix.
  - Recommandation : Railway, car le serveur actuel y tourne tel quel ; Vercel demanderait une réécriture complète.
- **Comptes** : aucun au début. N'importe qui crée une salle.
- **Adresse** : l'adresse gratuite de Railway (`*.up.railway.app`), sur un nouveau projet Railway.
- **Limites de salles** :
  - **une salle par personne** : le navigateur qui crée une salle reçoit un jeton. Ce jeton, et lui seul, permet de piloter et de supprimer la salle. Créer une nouvelle salle depuis ce navigateur ferme l'ancienne. L'adresse IP (X-Forwarded-For chez Railway) sert seulement à refuser trop de créations ; elle ne ferme jamais rien, car plusieurs personnes partagent souvent la même IP (même wifi, même 4G) ;
  - **un plafond global** : 20 salles ouvertes en même temps, au maximum ;
  - on peut supprimer sa propre salle, jamais celle d'un autre.

## Mis de côté : la question avant les réponses
- La question s'affiche seule pendant 2 à 3 secondes, le temps de la lire, puis la liste des réponses apparaît.
- Le chrono et les points de rapidité ne partent qu'à l'apparition des réponses.
- Concerne les manches à choix (QCM, Carte, Roi, Intrus…). Le Vrai/Faux et Lettre par lettre ont déjà leur rythme propre.

## Ordre de travail retenu
1. ~~Passer à 8 joueurs~~ et 2. ~~passer à 20~~ : faits sur la branche palier-20, avec la règle du tiers
   (camp des rois et braqueurs = n // 3) à la place du « podium contre tous » et des « 3 braqueurs » prévus ici.
3. Ajouter les salles, le jeton d'animateur et les limites de salles.
4. Mesurer le temps de réponse sur le téléphone.
5. Mettre en ligne sur Railway et simuler 20 téléphones sur une vraie connexion.
6. Plus tard : la question avant les réponses, les profils, le mode à distance.

---

## Manche En duo (codée sur la branche `manche-duo`, 20/12/2026)
- Le classement est figé au début de la manche : 1er + dernier, 2e + avant-dernier, etc.
- Seulement avec un nombre **pair** de joueurs, robots compris, et 4 au moins (`pair=True`, `min_joueurs=4`).
- QCM : chacun répond seul, sans voir la réponse de son partenaire avant la révélation.
- Points, à chacun des deux :
  - même bonne réponse : la rapidité habituelle, calculée sur le plus lent des deux (40 au moins, pour toujours battre l'erreur commune) ;
  - même mauvaise réponse : 30 points (`DUO_ACCORD_FAUX`), « au moins vous êtes d'accord » ;
  - réponses différentes, ou une seule réponse : 0.
- Un robot y joue toujours au niveau « fort », pour ne pas pénaliser son partenaire.
- À 20 joueurs : 10 duos. La télé les écrit deux par ligne sur l'écran géant ; les cartes des duos passent à la ligne.
  À revoir avec le nouveau classement télé de la branche des 20 joueurs.
- Un nombre impair n'arrive jamais en partie ; si la manche est forcée (tests), la place du milieu rejoint le dernier duo.
