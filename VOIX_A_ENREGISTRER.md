# À enregistrer : le Chat et le Chien (23 répliques, 8 cris)

Note pour la session qui a la clé Gemini. Tout le code est prêt et marche déjà sans son (l'onomatopée et les sous-titres s'affichent).
Supprimer cette note une fois les sons faits. Rester sur la branche **`dev`** ; ne rien pousser sur `main`.

La clé se lit dans la variable d'environnement `GEMINI_API_KEY` (ou `.env`, ignoré par git). **Ne jamais l'écrire dans un fichier du dépôt,
une adresse, un message ou un commit : le dépôt est public.**

## 1. Les 23 répliques de Jean-Mi

    python outils/essais_voix.py --jeu chat chien coupe

`chat` (5), `chien` (5), `chatchien` (2, compris dans le préfixe `chat`). Textes dans `web/repliques.js`, ton dans `STYLES_JEU` : il fond
devant l'animal ; le chat le snobe, le chien l'adore. 7 s au plus par réplique : elles tombent pendant une pause.

`coupe.*` (11) : à la remise des prix, le Chat jette la coupe (`public` 3, `candidat` 3, `jeanmi` 2) ou le Chien l'offre à la dernière place
(`fairplay` 3). À écouter en situation : `python server.py --essai podium-chat` ou `--essai podium-chien`.

## 2. Les 8 cris d'animaux (`web/sons/`)

| Fichiers | Quoi |
|---|---|
| `miaou_1.mp3` à `miaou_4.mp3` | un seul miaou par fichier, mignon, un peu blasé ; de 0,7 à 1,5 s ; un court, un long et traînant, un interrogatif, un doux |
| `waf_1.mp3` à `waf_4.mp3` | un ou deux aboiements de petit chien joyeux ; de 0,5 à 1,2 s ; jamais agressif |

- Un vrai son d'animal vaut mieux qu'une voix qui imite. Si Gemini sonne faux, prendre de vrais enregistrements **libres de droits (CC0 ou
  domaine public)**, et noter leur source et leur licence dans CLAUDE.md : le dépôt est public.
- **Le propriétaire choisit à l'oreille**, comme pour les « areuh » : lui proposer 6 à 8 essais de chaque.
- Même format que `areuh_1.mp3` : MP3, 44,1 kHz, mono, silences coupés au début et à la fin, environ −19 LUFS (le jeu les baisse ensuite).
- Ajouter leur durée en secondes dans `web/sons/index.json` (`"miaou_1": 1.12`) : sans cela le jeu ne les connaît pas.

## 3. Vérifier

    node outils/test_mascottes.js

Puis `python server.py`, rejoindre avec le Chat et le Chien, cliquer sur la télé pour le son : le premier cri part 3 s après, à l'accueil.
