# Voix à enregistrer : « Un, deux, trois… Paillettes ! »

Note pour la session qui a la clé Gemini. Tout le code est prêt : **il ne manque que les fichiers son**. Sans eux la manche marche
déjà (sous-titres, une note par mot du compte). Supprimer cette note une fois les voix faites.

## À faire

1. Se mettre sur la branche **`dev`** à jour : `git checkout dev && git pull --ff-only`. Ne rien pousser sur `main` : le propriétaire
   veut d'abord essayer la manche chez lui.
2. La clé est lue dans la variable d'environnement `GEMINI_API_KEY` (ou dans `.env`, ignoré par git). **Ne jamais l'écrire dans un
   fichier du dépôt, une adresse, un message ou un commit : le dépôt est public.** Il faut aussi `ffmpeg`.
3. Lancer, depuis la racine :

       python outils/essais_voix.py --jeu intro.paillettes regle.paillettes paillettes reveal.paillettes

   Le script fait tout : bonne voix, bon ton (`STYLES_JEU`), MP3 dans `web/voix/`, silences coupés pour les mots du compte, volume
   égalisé, `index.json` et `textes.json` à jour. Il reprend là où il s'est arrêté : le relancer si le quota coupe.
4. **Écouter** (voir plus bas), refaire ce qui ne va pas : supprimer le MP3 raté, relancer la même commande.
5. Essayer : `python server.py --essai paillettes` (la partie commence par cette manche ; cliquer une fois sur la télé pour le son).
6. Vérifier avec `python outils/test_paillettes.py`, puis enregistrer `web/voix/` sur `dev` et pousser `dev`.

## Les 37 répliques

Les textes exacts sont dans `web/repliques.js` ; ne pas les recopier ailleurs. Un fichier par variante : `<clé>.<numéro>.mp3`.

| Clé | Nombre | Quand |
|---|---|---|
| `intro.paillettes` | 3 | annonce de la manche |
| `regle.paillettes` | 2 | explication des règles (moins de 14 s si possible) |
| `paillettes.place` | 3 | avant chaque traversée |
| `paillettes.mot.un`, `.deux`, `.trois`, `.quatre`, `.cinq` | 5 × 1 | le compte |
| `paillettes.mot.deuxQuart`, `.deuxDemi`, `.euh`, `.atchoum`, `.paillasson`, `.patisserie` | 6 × 1 | les pièges |
| `paillettes.mot.paillettes` | 1 | le mot qui arrête tout |
| `paillettes.pris` | 5 | quelqu'un a bougé |
| `paillettes.personne` | 3 | personne n'a bougé |
| `paillettes.arrive` | 3 | le premier touche sa veste |
| `reveal.paillettesPersonne`, `.paillettesTous`, `.paillettesCertains` | 3 × 2 = 6 | fin de la traversée |

En tout : 37 répliques, environ 1780 caractères.

## Ce qu'il faut écouter : les douze mots du compte

C'est le cœur du jeu : les joueurs lâchent leur téléphone **à l'oreille**. Le serveur donne l'heure de chaque mot, la télé le joue à
l'instant même et coupe le mot d'avant.

- **Le son commence tout de suite.** Le script coupe le silence du début ; vérifier qu'il n'en reste pas et que la première
  consonne n'est pas mangée (le « p » de « Paillettes », le « t » de « Trois »).
- **`un`, `deux`, `trois` : courts et nets**, 0,5 s environ. Dans le compte rapide il n'y a que 0,42 s entre deux mots : plus long,
  le mot est coupé avant la fin. Même voix, même hauteur, même élan pour les trois : on les entend à la suite dans tous les ordres
  (« trois, deux, un », « un, deux, un, deux, trois »).
- **`paillettes` : crié, 0,9 s au plus.** Jean-Mi se retourne 0,7 s après le début du mot.
- **`paillasson` et `patisserie` commencent exactement comme `paillettes`** (même cri, même élan) : c'est tout le piège.
- Durées à ne pas dépasser pour ne pas être coupé : `deuxQuart` et `deuxDemi` 1,2 s ; `atchoum` 1,6 s ; `euh` 1,5 s ;
  `paillasson` 1,7 s ; `patisserie` 1,8 s ; `quatre` et `cinq` 0,7 s.

Si un mot seul sort mal (la synthèse n'aime pas les textes d'un mot), le plus sûr : faire dire tout le compte d'une traite,
« Un ! Deux ! Trois ! », puis découper les mots avec ffmpeg et les nommer `paillettes.mot.un.1.mp3`, etc. Relancer ensuite la commande :
elle garde les fichiers présents, égalise le volume et met à jour les index.
