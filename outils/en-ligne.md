# Le jeu en ligne (salles) — déploiement sur Railway

Le même `server.py` sert les deux modes :

- **local** (par défaut, l'exécutable et `python3 server.py`) : une partie, écran sur `/`, téléphones sur `/jouer`, aucun jeton ;
- **en ligne** (`QUIZ_EN_LIGNE=1` ou `--en-ligne`) : accueil sur `/` (« Créer une salle » / « Rejoindre avec un code »),
  télé sur `/s/CODE`, téléphones sur `/r/CODE`, API sous `/api/s/CODE/…`. Rien n'est écrit sur disque.

## Variables
| Variable | Rôle |
|---|---|
| `PORT` | fournie par Railway ; écoute sur 0.0.0.0 |
| `QUIZ_URL_PUBLIQUE` | facultative, ex. `https://quiz.exemple.fr` (adresse du QR code). Sinon `https://$RAILWAY_PUBLIC_DOMAIN`, sinon l'en-tête Host |
| `QUIZ_EN_LIGNE` | inutile sur Railway : la commande de démarrage passe `--en-ligne` |

Aucune clé : les voix sont déjà dans `web/voix/`. `.railwayignore` (et `.dockerignore`) excluent `.env`, `.env.*`,
`config.json`, `deja_posees.json`, `essais-voix/`, `build/`, `dist/` : la clé Gemini ne part jamais.

## Fichiers de déploiement
`railway.json` (Railpack, `python3 server.py --en-ligne --sans-navigateur`, 1 réplique, pas de mise en veille, contrôle de santé
sur `/`), `Procfile` (même commande, pour un autre hébergeur), `.python-version` (3.12), `requirements.txt` vide (pour que le
projet soit reconnu comme Python).

## Déployer (première fois)
```bash
cd Super-Quiz                       # la racine du dépôt, sur la branche à mettre en ligne
railway login
railway init --name grand-quiz      # nouveau projet Railway (ou : railway link, s'il existe déjà)
railway up --detach                 # envoie le dossier (moins .railwayignore), construit et démarre
railway domain                      # crée l'adresse gratuite *.up.railway.app
```
Ensuite, à chaque mise à jour : `railway up --detach`. Journal : `railway logs`.

## À savoir
- **Une seule réplique, jamais en veille** : les salles vivent en mémoire. Un redémarrage (déploiement compris) ferme toutes
  les salles en cours ; les télés et téléphones reviennent alors à l'accueil.
- Limites (`server.py`, section « Le jeu en ligne ») : 20 salles en tout (`MAX_SALLES`), 6 créations par adresse IP en 10 min
  (`CREATIONS_IP`, ne ferme jamais rien), salle supprimée après 2 h sans action (`T_INACTIF` ; ni le sondage ni le flux des
  écrans ne comptent), noms de 14 lettres et petit filtre de grossièretés (`GROS_MOTS`, `RACINES_GROSSES`).
- Pilotage réservé au navigateur qui a créé la salle (jeton dans `localStorage`, envoyé dans l'en-tête `X-Quiz-Proprio`) :
  routes `ROUTES_PILOTAGE` (lancer, config, passer, finir_manche, lobby, retirer, robot, supprimer). Les téléphones n'ont
  que `rejoindre` et `repondre`. Créer une salle depuis le même navigateur ferme la précédente.
- Charge : télés et téléphones reçoivent l'état par un flux poussé (Server-Sent Events, `/api/s/CODE/flux`), une connexion
  ouverte chacun, au plus 30 par salle et 400 en tout (`MAX_FLUX_JEU`, `MAX_FLUX`). Si le flux est refusé, coupé ou retenu par
  un proxy, la page revient au sondage (télé 2,5 fois par seconde, téléphone 2 fois) et retente le flux plus tard.
  Prévu pour quelques salles entre amis, pas plus.
- Essai local du mode en ligne : `QUIZ_EN_LIGNE=1 PORT=8781 python3 server.py --sans-navigateur`, puis http://localhost:8781/.
  Tests : `python3 outils/test_salles.py` et `python3 outils/test_flux.py`.
