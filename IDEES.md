# IDÉES — Le Grand Quiz du Salon

Catalogue pour faire évoluer le jeu. Contraintes rappelées : télé = HTML simple ou vidéos précalculées (pas de 3D temps réel) ; téléphone = boutons, nombre, texte court ; 2 à 8 joueurs ; 15–20 min.

Légende difficulté : 🟢 facile (réutilise ce qui existe) · 🟡 moyen (nouvel écran ou nouvelle logique serveur) · 🔴 difficile (synchronisation fine, modération, beaucoup de contenu).

---

## 1. Nouveaux types de manche (22)

### A. Culture

**1. Le Tiroir à Indices** 🟡 — ✅ réalisé le 20 décembre 2026 (règles réelles : voir CLAUDE.md)
- Principe : une réponse cachée, des indices de plus en plus faciles apparaissent toutes les 4 s. Plus tu réponds tôt, plus tu gagnes, mais une erreur te bloque jusqu'à l'indice suivant.
- Téléphone : bouton « Je sais ! » puis QCM 4 choix.
- Télé : indices qui s'empilent, jauge de points qui fond.
- Barème : 500 / 400 / 300 / 200 / 100 selon l'indice ; erreur = 0 et attente.
- Questions : 5 indices gradués + 4 propositions (« Je suis un pays… »).

**2. Chronologie Express** 🟡 — ✅ réalisé le 20 décembre 2026 (règles réelles : voir CLAUDE.md)
- Principe : 4 événements (inventions, sorties de films, records) à remettre dans l'ordre. Le premier ordre exact rapporte le plus.
- Téléphone : toucher les 4 cartes dans l'ordre (1, 2, 3, 4), bouton valider.
- Télé : 4 cartes, puis révélation animée sur une frise.
- Barème : 100 par carte bien placée + 200 si tout est juste + bonus vitesse jusqu'à 100.
- Questions : séries de 4 éléments datés, écarts d'au moins 5 ans pour les enfants.

**3. Plus ou Moins** 🟢 — ✅ réalisé le 20 décembre 2026 (règles réelles : voir CLAUDE.md)
- Principe : deux éléments, lequel est le plus grand / vieux / lourd / peuplé ? Enchaînement de 8 duels en rafale.
- Téléphone : deux gros boutons gauche/droite.
- Télé : deux images ou noms face à face, chiffres révélés.
- Barème : 100 par bonne réponse, 300 bonus à qui fait le sans-faute.
- Questions : paires chiffrées (« Tour la plus haute de la ville A ou B ? »).

**4. La Liste Infinie** 🔴
- Principe : un thème (« pays d'Afrique », « fruits rouges »), 45 s pour taper le plus d'éléments valides. Un élément que personne d'autre n'a trouvé vaut double.
- Téléphone : saisie texte, envoi à chaque mot.
- Télé : compteur par joueur, puis révélation des réponses uniques.
- Barème : 50 par élément, 100 s'il est unique.
- Questions : thèmes + liste de réponses acceptées avec variantes orthographiques (c'est le gros du travail : tolérance aux fautes).

**5. Le Puzzle à Mots** 🟢
- Principe : une réponse est affichée en lettres mélangées ou avec des trous (« P _ R _ S »). Premier à la taper juste gagne.
- Téléphone : saisie texte courte.
- Télé : lettres qui tournent, une lettre révélée toutes les 5 s.
- Barème : 300 au premier, 200 au deuxième, 100 aux suivants.
- Questions : mot réponse + définition courte en indice.

**6. Carte ou Pas Carte** 🟡
- Principe : une carte simplifiée avec 4 zones numérotées ; où se trouve X ?
- Téléphone : 4 boutons numérotés.
- Télé : carte SVG simple, zone gagnante qui clignote.
- Barème : identique au QCM Éclair.
- Questions : nécessite un fond de carte SVG par continent (dessin une fois, réutilisé).

### B. Rapidité

**7. Le Buzzer Fou** 🟡
- Principe : un seul joueur peut répondre par question : celui qui buzze en premier. Bonne réponse = points, mauvaise = les autres peuvent rebuzzer.
- Téléphone : énorme bouton buzzer, puis QCM pour le gagnant seul.
- Télé : nom du joueur qui a buzzé en grand, chrono 5 s.
- Barème : +200 bonne, −100 mauvaise.
- Questions : QCM existants (réutilisation directe). Attention à la latence : départager côté serveur à l'horodatage de réception.

**8. Ne Touche Pas !** 🟢
- Principe : des propositions défilent une à une ; il faut taper UNIQUEMENT quand une proposition correspond à la consigne (« appuie quand c'est un mammifère »).
- Téléphone : un bouton.
- Télé : mots qui défilent toutes les 1,5 s.
- Barème : +100 par bon appui, −150 par faux appui.
- Questions : consigne + liste de 12 éléments dont 3–4 pièges crédibles (dauphin, chauve-souris…).

**9. La Patate Chaude** 🟡
- Principe : une bombe de dessin animé passe de joueur en joueur ; celui qui la tient doit répondre juste pour la passer. Quand elle explose (minuterie cachée de 20 à 40 s), le porteur perd des points.
- Téléphone : QCM pour le porteur, « attends… » pour les autres (ils peuvent parier sur qui va exploser).
- Télé : bombe avec mèche, nom du porteur, fumée.
- Barème : −300 au porteur final ; +50 par passe réussie ; +100 aux parieurs justes.
- Questions : QCM très faciles (2 choix) pour garder le rythme.

**10. Le Réflexe Calcul** 🟢
- Principe : petits calculs ou comptages visuels (« combien de canards ? »), premier qui tape le bon nombre.
- Téléphone : saisie de nombre.
- Télé : opération ou image de petits objets.
- Barème : 300 / 200 / 100.
- Questions : faciles à générer automatiquement (bon pour la variété infinie). Prévoir un niveau enfant.

### C. Bluff et comique

**11. La Fausse Définition** 🟡 (variante du Menteur, contenu différent)
- Principe : un mot rare réel ; chacun invente une définition. On vote pour celle qu'on croit vraie.
- Téléphone : saisie texte puis vote.
- Télé : liste anonymisée des définitions, puis révélation des auteurs.
- Barème : +200 si on trouve la vraie, +100 par joueur piégé par sa définition.
- Questions : mots rares et vrais (vieux métiers, termes régionaux) + définition officielle.
- Réutilise 80 % du code du Menteur.

**12. La Suite Logique** 🟡
- Principe : début de phrase absurde (« Le pire nom pour un hamster, c'est… »), chacun complète, tout le monde vote pour la plus drôle.
- Téléphone : texte court (40 caractères), puis vote (pas pour soi).
- Télé : réponses affichées deux par deux en duel.
- Barème : 100 par vote reçu ; 200 bonus si unanimité.
- Questions : 200+ amorces tout public. Prévoir un filtre de mots grossiers et un bouton « réponse de secours » qui propose une blague pré-écrite si le joueur sèche.

**13. Le Détecteur de Mensonge** 🟢
- Principe : le présentateur affirme 3 anecdotes sur un sujet, une seule est fausse. Trouve-la.
- Téléphone : 3 boutons.
- Télé : Jean-Mi en mode « sérieux » avec trois bulles.
- Barème : +200 ; bonus +100 si tu as aussi misé « je suis sûr » et que tu as raison, −100 si tu as tort.
- Questions : triplets vrai/vrai/faux, la vraie étonnante, la fausse banale.

**14. Le Sondage du Salon** 🟢 — ❌ écarté par le propriétaire (20 décembre 2026)
- Principe : question d'opinion (« Combien d'entre vous ont déjà parlé à leur plante ? »). Chacun répond oui/non ET devine combien de joueurs ont dit oui.
- Téléphone : oui/non puis nombre.
- Télé : jauge qui se remplit, révélation.
- Barème : +200 pronostic exact, +100 à un près.
- Questions : 150 questions d'opinion inoffensives. Rien à vérifier : contenu facile à écrire.

**15. L'Aveu Anonyme** 🟡
- Principe : chacun répond à « Quel est ton plus grand talent inutile ? ». Les réponses sont affichées sans nom ; il faut deviner qui a écrit quoi.
- Téléphone : saisie texte, puis pour chaque réponse, choisir un prénom.
- Télé : une réponse à la fois, votes, révélation de l'auteur.
- Barème : +100 par bonne attribution ; +50 à l'auteur pour chaque joueur trompé.
- Questions : amorces personnelles mais pas intimes.

**16. Mime de Pixels** 🔴
- Principe : un joueur reçoit un mot et doit le faire deviner en choisissant 3 émojis parmi une grille de 40. Les autres tapent la réponse.
- Téléphone : grille d'émojis (dessinateur) / saisie texte (devineurs).
- Télé : les 3 émojis en grand.
- Barème : +200 au premier devineur, +150 au dessinateur si quelqu'un trouve.
- Questions : mots + liste de synonymes acceptés. Difficile à cause de la validation texte.

### D. Coopération et équipes

**17. Le Coffre Commun** 🟢
- Principe : tous les joueurs répondent à 6 questions ; si au moins 70 % de la tablée a juste, le coffre gagne une serrure. Toutes les serrures = tout le monde marque.
- Téléphone : QCM.
- Télé : coffre avec 6 serrures qui s'ouvrent.
- Barème : chaque serrure vaut 100 pour TOUS ; le meilleur individuel de la manche gagne +100.
- Usage : manche « respiration » qui recolle le peloton (le dernier marque autant que le premier).

**18. Le Relais** 🟡
- Principe : deux équipes, les membres répondent à tour de rôle ; une erreur renvoie la question au coéquipier suivant.
- Téléphone : actif seulement quand c'est son tour (« À TOI ! » en plein écran), sinon il voit la question pour souffler à voix haute.
- Télé : deux pistes de course, un pion avance à chaque bonne réponse.
- Barème : équipe arrivée première = 300 par membre ; seconde = 100 par membre.
- Questions : QCM existants.

**19. La Chaîne de Mots** 🟡
- Principe : en équipe, chaque joueur doit taper un mot qui commence par la dernière lettre du mot précédent, dans un thème. 60 s, l'équipe la plus longue gagne.
- Téléphone : saisie texte, uniquement à son tour.
- Télé : chaîne de mots qui s'allonge, en serpentin.
- Barème : 30 par maillon pour chaque membre.
- Questions : thèmes larges (animaux, prénoms, villes) + validation souple (dictionnaire léger ou vote contre).

**20. Le Traître** 🟡
- Principe : manche en coopération, mais un joueur tiré au sort reçoit secrètement la mission de faire perdre le groupe (il voit les bonnes réponses et doit pousser les autres vers une mauvaise via la discussion orale). À la fin, on vote pour démasquer le traître.
- Téléphone : QCM ; le traître voit la réponse cochée en rouge.
- Télé : jauge de confiance du groupe, puis vote final.
- Barème : groupe = 100 par bonne réponse collective (majorité) ; traître démasqué = −200 pour lui, +150 aux accusateurs ; traître non démasqué = +400.
- À réserver aux parties ≥ 4 joueurs.

### E. Créatif

**21. Le Titre de Film Inventé** 🟡
- Principe : la télé montre une image absurde (vidéo précalculée ou dessin) ; chacun invente le titre du film. Vote du plus drôle.
- Téléphone : texte puis vote.
- Télé : affiche de film avec le titre qui s'écrit dessus.
- Barème : 100 par vote ; prix spécial « choix de Jean-Mi » (tirage) +100.
- Contenu : 60 images à produire une fois (c'est là qu'un rendu 3D chez soi devient utile).

**22. L'Estimation Visuelle** 🟢 (cousine de la Pesée)
- Principe : une image avec plein d'objets (bonbons, moutons) affichée 5 s ; combien y en avait-il ?
- Téléphone : saisie nombre.
- Télé : image puis décompte animé.
- Barème : identique à la Pesée.
- Contenu : images générables par script (points/objets placés aléatoirement), donc infinies.

---

## 2. Rebondissements et mécaniques transversales (16)

| # | Nom | Quand | Ce que ça change | Risque | Garde-fou |
|---|---|---|---|---|---|
| 1 | **Les Jokers de poche** (3 types : « Coup d'œil » retire 2 mauvaises réponses, « Doublette » double la question, « Bouclier » annule une perte) | Distribués au début, 1 par joueur tiré au sort | Choix tactique sur le téléphone | Le joker est oublié | Rappel du présentateur avant la finale : « Il reste des jokers dans les poches ! » |
| 2 | **Le Coup de Pouce du Dernier** | Début de chaque manche après la 1 | Le dernier reçoit un joker ou +10 % sur la manche | Être dernier devient intéressant | Plafonné à un bonus par partie et par joueur |
| 3 | **Le Hold-up** ✅ réalisé le 20 décembre 2026 (règles réelles dans CLAUDE.md : cible au choix, duel, 20 % des points) | Fin de manche 2 ou 3, si l'écart 1er–dernier > 1 000 | Le dernier répond à une question seul : juste = il vole 300 au premier | Humiliation du premier | Montant fixe, le premier peut se défendre avec son Bouclier |
| 4 | **La Mise** | Avant une manche | Chacun mise 0, 100, 200 ou 300 sur « je finis dans la moitié haute de la manche » | Le premier mise tout et creuse l'écart | Mise max proportionnelle au rang : le dernier peut miser plus |
| 5 | **Tous Contre Le Premier** | Une manche entière, annoncée en fanfare | Chaque point gagné par les autres est pris dans la cagnotte du premier (max 500) | Frustration du premier | Le premier marque double sur ses propres bonnes réponses pendant la manche |
| 6 | **Les Équipes Surprise** | Juste avant la manche 3 | Équipes formées par classement en serpentin (1+4, 2+3) ; les points d'équipe sont partagés | Un joueur porte l'autre | Courte durée (1 manche) et chacun garde ses points personnels |
| 7 | **La Roue du Destin** | Entre deux manches, aléatoire (1 sur 3) | Événement tiré : « points doublés », « questions à 2 choix », « inverse le classement des 2 derniers »… | Trop de hasard | Liste d'événements où 80 % sont neutres ou amusants, jamais avant la finale |
| 8 | **Le Pacte** | Début de manche | Deux joueurs peuvent conclure un pacte : s'ils ont tous deux juste, +100 chacun ; si un des deux se trompe, les deux perdent 50 | Collusion | Un pacte par joueur par partie ; accepté par les deux sur téléphone |
| 9 | **La Question Piège en Or** | Une question au hasard d'une manche | Vaut 3× les points mais une mauvaise réponse coûte 200 | Coup de massue | Annoncée à l'écran (« ⚠ Question en or ») : on peut s'abstenir |
| 10 | **La Taxe de Jean-Mi** | Après une manche où le premier a creusé > 800 d'écart | Le présentateur « prélève » 10 % au premier et les redistribue au dernier | Sentiment d'injustice | Justifiée comiquement, une seule fois par partie |
| 11 | **Le Vol à l'Étalage** | Bouton actif pendant une manche bluff | En plus de voter, chacun peut désigner un joueur à qui il vole 50 s'il a plus de votes que lui | Acharnement sur une personne | Un joueur ne peut être volé qu'une fois par manche |
| 12 | **Le Gage du Plateau** | Fin de manche | Le dernier de la manche tire un gage physique tout public (imiter Jean-Mi, faire applaudir) ; s'il le fait, +100 (validé par vote du salon) | Gêne | Toujours facultatif (« Je passe » sans pénalité) |
| 13 | **L'Héritage** | Si un joueur quitte la partie | Ses points sont répartis entre les 2 derniers | Déséquilibre involontaire | Seulement 50 % des points |
| 14 | **Le Sablier Tournant** | Une question sur 5 dans les manches rapidité | Le temps est réduit pour le premier, allongé pour le dernier | Paraît truqué | Affiché clairement sur la télé (« Handicap ! ») |
| 15 | **Le Choix du Perdant** | Avant chaque manche choisie par vote | Le dernier choisit aussi le thème ou le présentateur « bonus » | Peu d'effet | Combiner avec le vote double existant |
| 16 | **Le Retour du Fantôme** | En finale | Le joueur le plus loin peut troquer tous ses points contre un « tout ou rien » : 1 question, juste = il passe 2ᵉ | Partie décidée sur une question | Ne peut jamais le faire passer 1er |

---

## 3. Finales (4 propositions)

Principe commun : le premier arrive avec un avantage visible (points ou privilège), mais un seul faux pas ou une bonne remontée peut renverser.

### F1. Le Duel du Trône (tous contre le meilleur)
- Le 1er est « le Roi », tous les autres forment « la Révolte ».
- 7 questions QCM. Le Roi répond seul ; la Révolte répond en vote majoritaire (une réponse collective).
- Points : chaque question gagnée par le Roi = +300 pour lui. Chaque question gagnée par la Révolte = +300 partagés entre les révoltés qui avaient juste, et −150 au Roi.
- Avantage mérité : le Roi a 2 jokers « Coup d'œil » ; il ne peut pas perdre plus de 600 au total.
- Fin : si la Révolte gagne au moins 5 questions sur 7, Jean-Mi déclare « Le trône vacille ! » et le meilleur révolté reçoit +500.
- Ce qui reste incertain : un Roi en avance de 1 500 a de bonnes chances, mais un Roi à +400 peut tomber.

**Règles fixées par le propriétaire (19 décembre 2026), à respecter pour toute manche « tous contre le meilleur » :**
- Jamais à 2 joueurs : il faut au moins 3 joueurs, sinon la manche n'est pas proposée.
- C'est le joueur seul (le meilleur) qui choisit le thème : il est désavantagé, c'est sa compensation.
- ~~Les autres répondent ensemble, par un vote entre eux sur chaque question (une réponse collective).~~
  Remplacé le 20 décembre 2026 : **la première réponse d'un membre engage toute l'équipe** (l'équipe se concerte à voix haute).
- Réalisé le 20 décembre 2026 : manche « Tous contre le roi » (voir CLAUDE.md, section État).
- Le barème reste à décider (voir la proposition ci-dessus) ; à valider avec le propriétaire avant de coder.

### F2. L'Échelle
- Une échelle de 10 barreaux. Chaque joueur démarre à un barreau selon son classement (1er au barreau 4, dernier au barreau 1).
- Questions rapides pour tous : bonne réponse = monte d'un barreau, erreur = reste ; le plus rapide monte de deux.
- Le premier qui atteint le barreau 10 gagne la partie (indépendamment des points accumulés).
- L'avance du 1er = 3 barreaux, soit environ 3 questions d'écart : rattrapable mais exigeant.

### F3. La Pesée Plus (version améliorée de l'actuelle)
- 5 estimations, points doublés.
- Nouveauté : avant chaque estimation, chacun mise 0 à 500 de ses points sur sa propre précision. Le plus proche gagne sa mise ×3, le 2ᵉ récupère sa mise, les autres la perdent.
- Le 1er peut gérer son avance en misant peu ; le dernier doit tout risquer.
- Plafond : on ne peut pas miser plus que la moitié de son score.

### F4. Le Coffre-Fort Final
- 1 réponse secrète (un nombre à 4 chiffres, ex. année d'un événement). 6 questions-indices révèlent chacune un chiffre ou une contrainte.
- Le 1er reçoit le premier indice gratuitement, avant les autres.
- Chaque joueur dispose de 3 essais pour proposer le code complet. Le premier code juste = +1 500, et le coffre s'ouvre (vidéo précalculée).
- Erreur = −200. Une question-indice bien répondue = +100.

---

## 4. Trois déroulés de partie

### Courte (≈ 10 min) — « L'Apéro »
1. QCM Éclair — 6 questions (2 min)
2. Vote parmi 3 : Plus ou Moins / Sondage du Salon / Vrai ou Faux Express (2 min)
3. Roue du Destin (30 s)
4. Finale : L'Échelle (3 min)
5. Podium (1 min)

### Standard (≈ 20 min) — « Le Prime »
1. QCM Éclair — 8 questions (3 min)
2. Coup de Pouce du Dernier, puis manche votée (catégorie culture ou rapidité) (4 min)
3. Manche votée (catégorie bluff/comique obligatoire) (5 min)
4. Hold-up si l'écart > 1 000, sinon Roue du Destin (1 min)
5. Finale : Le Duel du Trône (4 min)
6. Podium + « trophées » humoristiques (Le plus rapide, Le plus menteur, Le plus malchanceux) (1 min)

### Longue (≈ 30 min) — « La Grande Soirée »
1. QCM Éclair (3 min)
2. Manche votée culture : Chronologie Express / Tiroir à Indices / Carte ou Pas Carte (4 min)
3. Les Équipes Surprise + Le Relais (5 min)
4. Manche votée bluff : Fausse Définition / Suite Logique / Aveu Anonyme (6 min)
5. Tous Contre le Premier sur un QCM à la carte, thème choisi par le dernier (4 min)
6. Le Coffre Commun (manche de respiration) (3 min)
7. Finale : La Pesée Plus (4 min)
8. Podium et trophées (1 min)

---

## 5. Rendre Jean-Mi Paillettes drôle

### Ce qui fonctionne
- **La spécificité** : citer le prénom ET un fait de la partie (« Karim, troisième erreur sur les animaux »). Le générique fait sourire, le précis fait rire.
- **La mauvaise foi assumée** : il a des chouchous, change d'avis, se plaint du règlement qu'il a lui-même écrit.
- **Le décalage d'énergie** : il hurle pour un détail et chuchote pour un retournement.
- **Les running gags** : une seule obsession tenue toute la partie (sa moquette, sa tante, son trophée de 1987).
- **La rareté** : ne pas parler à chaque question ; une réplique toutes les 20–30 s, sinon il fatigue.
- **Les variantes** : au moins 5 répliques par situation, tirées sans répétition dans une même partie.

### Situations à couvrir (déclencheurs techniques)
Tout le monde a juste · personne n'a juste · un seul a juste · réponse en moins d'une seconde · joueur qui ne répond pas · même joueur dernier deux manches de suite · changement de premier · égalité · énorme écart · vote unanime · joueur qui vote pour lui-même (si possible) · joker utilisé · finale qui commence · victoire serrée · victoire écrasante.

### Exemples de répliques
- Personne n'a juste : « Silence total. Je n'avais pas vu un salon aussi calme depuis l'inventaire de ma cave. »
- Un seul a juste : « Une seule lumière dans la nuit, et c'est {prénom}. Les autres, allez vous inscrire à une soirée diapos. »
- Réponse ultra-rapide : « {prénom} a répondu avant que j'aie fini de lire. Je porte plainte. »
- Pas de réponse : « {prénom} réfléchit. On l'attend. On a la soirée. Enfin, j'ai la soirée, moi, je suis payé à l'heure. »
- Dernier deux fois de suite : « {prénom}, tu n'es pas dernier, tu es en avance pour la prochaine partie. »
- Changement de premier : « Coup d'État au sommet ! {ancien} pleure en silence, {nouveau} enfile la couronne en plastique ! »
- Égalité : « Égalité parfaite. Je vais devoir les départager au pierre-feuille-paillettes. »
- Vote unanime (Qui dans le salon ?) : « Unanimité. {prénom}, c'est plus un vote, c'est un diagnostic. »
- Joker utilisé : « Oh, {prénom} sort son joker ! On dirait ma tante Ginette quand elle sort le bon de réduction : avec un regard de défi. »
- Début de finale : « Mesdames, messieurs, enlevez vos chaussons. Ça devient sérieux. Enfin, gardez-les, il fait froid. »
- Hold-up réussi : « Braquage en direct ! {voleur} repart avec le butin, {volé} cherche son portefeuille sous le canapé. »
- Victoire écrasante : « {prénom} gagne avec tellement d'avance qu'on a dû agrandir l'écran. »
- Running gag (trophée) : « Ce trophée, je l'ai gagné en 1987 au concours de claquettes de Romorantin. Aujourd'hui, je le prête. Je le prête, hein. »

Conseil de production : textes affichés en bulle + effets sonores précalculés (fanfare, klaxon, rires enregistrés), plutôt qu'une voix synthétique continue. Une voix enregistrée pour les 20 répliques les plus fréquentes suffit.

---

## 6. Les 8 idées à réaliser en premier

1. **Plus ou Moins** — duel à 2 boutons, réutilise tout, rythme immédiat et compréhensible par un enfant de 7 ans.
2. **Le Sondage du Salon** — aucune réponse à vérifier, contenu facile à écrire, et il fait parler la tablée de ses propres membres.
3. **Le Détecteur de Mensonge** — 3 boutons, met Jean-Mi au centre, ajoute du bluff sans demander aux joueurs de taper du texte.
4. **Le Hold-up** — un seul événement, très peu de code, et donne au dernier un vrai moment de gloire.
5. **Finale « Le Duel du Trône »** — répond directement au souhait « tous contre le meilleur » avec un vote majoritaire déjà proche de « Qui dans le salon ? ».
6. **La Fausse Définition** — recycle 80 % du Menteur pour un nouveau contenu, très drôle en famille.
7. **La Roue du Destin** — tirage de modificateurs simples qui suffit à rendre chaque partie différente.
8. **Répliques de situation pour Jean-Mi** (15 déclencheurs × 5 variantes) — c'est du texte, pas du code, et c'est ce qui fera vraiment rire.
