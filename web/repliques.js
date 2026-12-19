// Toutes les répliques du présentateur.
// Règle d'or : aucune réplique ne contient de prénom ni ne suppose le genre d'un joueur,
// pour pouvoir enregistrer les voix une fois pour toutes. Les prénoms s'affichent à l'écran.
// Chaque réplique a un identifiant stable « clé.numéro » (ex. « ouverture.merci.1 ») :
// si le fichier web/voix/<identifiant>.mp3 existe et figure dans web/voix/index.json, il est joué.
'use strict';
const VOIX_OFF = 'La voix off';
const REPLIQUES = {
  // ── salle d'attente ──
  'lobby.vide': ['Bonsoir le salon ! Sortez vos téléphones et scannez le code.'],
  'lobby.arrivee': ['Oh ! Du beau monde sur le plateau. Installez-vous, ça va peser lourd.', 'Bienvenue, bienvenue ! Choisissez bien votre tête, c\'est la seule chose que vous maîtrisez ce soir.', 'Une nouvelle star entre en scène ! On l\'applaudit.', 'Encore du talent brut. Enfin… brut, surtout.'],

  // ── générique ──
  'ouverture.voixoff': ['Mesdames et messieurs… en direct de votre salon… la star du samedi soir…'],
  'ouverture.nom': ['JEAN-MI… PAILLETTES !'],
  'ouverture.merci': ['Merci, merci ! Arrêtez… Non, continuez.'],
  'ouverture.bienvenue': ['Bienvenue au Grand Quiz du Salon, le seul jeu télé qui se joue en chaussettes !'],
  'ouverture.candidats': ['Et voici nos stars du jour. Regardez-moi ces têtes de vainqueurs !'],
  'ouverture.presentation': ['Regardez-moi cette star ! On me dit que ça a révisé toute la semaine. On m\'a menti.', 'Ah ! Le regard qui tue. Ou le regard de la sieste, on verra.', 'Quelle allure ! Applaudissez tant que ça dure.', 'Attention, danger public : rien qu\'à la coiffure, ça sent la victoire.',
    'Voilà quelqu\'un qui est là pour gagner. Ou pour les chips.', 'Mesdames et messieurs, une légende vivante du canapé !'],
  'ouverture.programme': ['Au programme : des manches, des points à gagner et beaucoup, beaucoup de mauvaise foi.'],
  'ouverture.prets': ['Est-ce que vous êtes prêts ?! C\'est parti !'],
  'ouverture.sans3d': ['Bienvenue au Grand Quiz du Salon ! Est-ce que vous êtes prêts ?'],

  // ── vote et choix du thème ──
  'vote.debut': ['C\'est vous qui décidez de la suite ! Et la dernière place a un privilège : sa voix compte double.', 'À vous de choisir la prochaine manche. Un conseil à la dernière place : votre voix compte double, profitez-en.'],
  'vote.clos': ['Les votes sont clos… et le salon a choisi !', 'Le peuple a parlé. Je décline toute responsabilité.'],
  'theme.attente': ['Privilège de la dernière place : choisir le thème. Prenez le terrain qui vous arrange !', 'À la dernière place de choisir le thème. C\'est le moment de se refaire.'],
  'theme.choisi': ['Ah ! Un choix… courageux.', 'Intéressant. Très intéressant. Les autres, bon courage.'],

  // ── présentation des manches ──
  'intro.qcm': ['On commence en douceur avec le QCM Éclair. Enfin, en douceur… vite, surtout !', 'Accrochez-vous au canapé, voici le QCM Éclair !'],
  'intro.vf': ['Vrai ou Faux Express ! Une chance sur deux, même en dormant.', 'Vrai, ou faux ? Dix secondes, pas une de plus.'],
  'intro.intrus': ['L\'Intrus ! Trois vont ensemble, le quatrième fait semblant.', 'Un intrus s\'est glissé sur le plateau. Démasquez-le !'],
  'intro.menteur': ['Le Menteur ! Ma manche préférée : celle où vous montrez votre vrai visage.', 'On enchaîne avec le Menteur. Mentez-moi bien, j\'adore ça.'],
  'intro.qui': ['Qui dans le salon ? On dénonce, on balance, c\'est le moment !', 'Qui dans le salon ? Les amitiés ne survivront pas toutes à cette manche.'],
  'intro.carte': ['Le QCM à la carte ! La dernière place choisit le thème, et tant pis pour les autres.', 'QCM à la carte : ce soir, c\'est la dernière place qui commande.'],
  'intro.pesee': ['La finale ! La Pesée, à points doublés. Rien n\'est joué, tout peut basculer !', 'Mesdames et messieurs, la grande finale : la Pesée ! Les points comptent double.'],

  // ── pendant les questions ──
  'question.qcm': ['Le plus rapide empoche le plus de points. Pas de pression.', 'Une seule bonne réponse. Les trois autres sont là pour vous embêter.', 'On ne copie pas sur le voisin, je vous vois !'],
  'question.carte': ['Thème choisi par la dernière place : méfiance, quelqu\'un a sûrement révisé.', 'Vite et bien, comme d\'habitude !'],
  'question.vf': ['Vrai ou faux ? Faites confiance à votre instinct. Ou pas.', 'Une chance sur deux. Même en répondant au hasard, vous êtes des champions.'],
  'question.intrus': ['Un intrus s\'est glissé dans la liste. Démasquez-le !', 'Trois vont ensemble, le quatrième fait semblant.'],
  'question.menteur': ['La vérité est là, quelque part, au milieu de vos bêtises.', 'Qui ment le mieux dans ce salon ? On va vite le savoir.'],
  'question.qui': ['Soyez honnêtes. Enfin… soyez drôles.', 'On dénonce, on balance, c\'est le moment !'],
  'question.pesee': ['Tapez votre estimation. Le plus loin perd des points !', 'Pas de panique, personne ne connaît la réponse. Enfin… presque personne.'],
  'question.ecrire': ['Mentez-moi bien. Plus c\'est crédible, plus ça rapporte.', 'Inventez, brodez, mentez ! C\'est pour la science.'],
  'question.complet': ['Les jeux sont faits !', 'Tout le monde a répondu. Quelle discipline.'],
  'question.presse': ['On se réveille dans le fond ! Il reste quelques secondes.', 'J\'en vois qui hésitent… Le chrono, lui, n\'hésite pas.'],

  // ── révélations ──
  'reveal.personne': ['Personne ?! Je ne dirai rien. Mais je n\'en pense pas moins.', 'Zéro pointé pour tout le monde. Quelle belle solidarité.'],
  'reveal.tous': ['Tout le monde a bon ! Je vais devoir durcir le ton.', 'Carton plein ! C\'était trop facile, je note.'],
  'reveal.certains': ['Bien joué ! Les autres… on en reparle.', 'Voilà la bonne réponse. Certains la connaissaient, d\'autres ont prié.', 'Des points pour les uns, de la honte pour les autres. C\'est ça, la télé.'],
  'reveal.unSeul': ['Une seule bonne réponse dans tout le salon ! Respect.', 'Il n\'y en a qu\'un qui suit, et ce n\'est pas moi.'],
  'menteur.pieges': ['Quel talent de menteur ! Il y a des victimes dans ce salon.', 'Oh, les beaux mensonges ! Et certains sont tombés en plein dedans.'],
  'menteur.personne': ['Personne n\'a trouvé la vérité. Vous vous êtes tous fait avoir. Magnifique.'],
  'menteur.sage': ['La vérité triomphe. Vos mensonges manquaient un peu d\'ambition.'],
  'qui.unique': ['Le salon a parlé ! Aucune surprise, apparemment.', 'Verdict sans appel. Désolé… ou félicitations, je ne sais pas.'],
  'qui.egalite': ['Égalité ! Vous irez régler ça dehors.'],
  'qui.personne': ['Personne n\'a voté ? Timides, va.'],
  'pesee.reponses': ['Voyons ce que vous avez répondu. Il y a du niveau… et il y a du moins niveau.', 'Voyons vos estimations. J\'ai peur.'],
  'pesee.jauge': ['Attention… la jauge s\'affole…', 'Roulement de tambour…'],
  'pesee.verdict': ['Bravo au plus près ! Et pour le plus loin… ça coûte des points.', 'Il y en a qui ont l\'œil. Et d\'autres qui devraient consulter.'],
  'pesee.sansPerdant': ['Bravo au plus près ! Et personne ne perd de points, pour une fois.'],
  'pesee.personne': ['Personne n\'a répondu ?! Je vais finir par jouer tout seul.'],

  // ── classements et fin ──
  'scores.milieu': ['Voilà le classement ! En tête, ça fanfaronne. En queue, ça prépare sa revanche.', 'Le classement ! Pas d\'inquiétude pour la dernière place : vous aurez votre mot à dire.', 'On fait les comptes. Rien n\'est joué, tout le monde peut encore se ridiculiser.'],
  'scores.avantFinale': ['Dernier classement avant la finale. Les points vont compter double : tout peut basculer !'],
  'scores.fin': ['Et voilà le classement final !'],
  'final': ['Et la victoire est là ! Félicitations ! Pour les autres… il reste la vaisselle. On remet ça ?', 'Quel triomphe ! Les perdants, la cuisine est par là. On rejoue ?'],
  'panne': ['Oups, le serveur ne répond plus. Relancez le jeu sur l\'ordinateur.'],
};
