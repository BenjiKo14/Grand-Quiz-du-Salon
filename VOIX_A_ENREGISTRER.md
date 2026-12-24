# Voix à enregistrer : « Ou l'autre ? »

Le code est prêt sur `dev`, il ne manque que les sons (en attendant : sous-titres). Supprimer cette note, et sa mention dans
CLAUDE.md, une fois les voix faites. Tout reste sur `dev` : rien sur `main`, le propriétaire essaie d'abord chez lui.

    python outils/essais_voix.py --jeu intro.autre regle.autre autre.montre

9 répliques (textes dans `web/repliques.js`), voix habituelle de Jean-Mi, clé lue dans `GEMINI_API_KEY` ou `.env` (jamais dans le
dépôt, qui est public) :

- `intro.autre` (3), `regle.autre` (2) : comme les autres manches.
- `autre.montre` (4) : « Et l'autre, c'était… », dit juste avant que la carte se retourne, **1,7 s après le début de la
  révélation**. Viser 1,8 s au plus par clip, en suspens sur la fin ; la bonne réponse s'allume à 4,2 s et la réaction habituelle suit.

Vérifier : `python outils/test_autre.py`, puis en jouant `python server.py --essai autre`.
