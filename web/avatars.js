// Les 29 avatars du jeu (au moins un par joueur possible) : même ordre que les accessoires 3D de plateau.js (ACCESSOIRES).
// L'avatar i a la couleur COULEURS[i % 8] de server.py ; chaque joueur a un avatar à lui (N_AVATARS = 35, MAX_JOUEURS = 20)
// et une couleur en plus (8 couleurs, qui se répètent au-delà de 8 joueurs).
// peau : couleur de peau (3D et 2D) : des gens de partout, de tous les âges. Les origines se lisent à la peau et aux cheveux,
// JAMAIS à un trait forcé (mêmes yeux pour tout le monde, pas de costume folklorique).
'use strict';
const PEAU = { clair: '#ffd3b0', rose: '#ffd2b8', ambre: '#f6cb98', hale: '#e3a977', mat: '#c98a5b', brun: '#96603a', fonce: '#6f4229' };
const AVATARS = [
  { nom: 'Les Couettes', couleur: '#ff3d8b', peau: PEAU.brun },
  { nom: 'La Casquette', couleur: '#18c8b0', peau: PEAU.hale },
  { nom: 'Le Chapeau de fête', couleur: '#ffd23f', peau: PEAU.ambre },
  { nom: 'Le Chignon', couleur: '#5b8cff', peau: PEAU.rose },
  { nom: 'La Crête', couleur: '#ff7a3d', peau: PEAU.clair },
  { nom: 'La Couronne', couleur: '#a56bff', peau: PEAU.fonce },
  { nom: 'Le Haut-de-forme', couleur: '#7bd94e', peau: PEAU.mat },
  { nom: 'Le Chapeau de paille', couleur: '#f2efe6', peau: PEAU.clair },
  { nom: 'La Barbe', couleur: '#ff3d8b', peau: PEAU.clair },
  { nom: 'Les Grosses Lunettes', couleur: '#18c8b0', peau: PEAU.brun },
  { nom: 'Le Bonnet à pompon', couleur: '#ffd23f', peau: PEAU.ambre },
  { nom: 'L\'Afro', couleur: '#5b8cff', peau: PEAU.fonce },
  { nom: 'La Moustache', couleur: '#ff7a3d', peau: PEAU.hale },
  { nom: 'Le Casque audio', couleur: '#a56bff', peau: PEAU.ambre },
  { nom: 'Les Antennes', couleur: '#7bd94e', peau: PEAU.mat },
  { nom: 'La Frange', couleur: '#f2efe6', peau: PEAU.clair },
  { nom: 'Les Oreilles de chat', couleur: '#ff3d8b', peau: PEAU.hale },
  { nom: 'La Queue de cheval', couleur: '#18c8b0', peau: PEAU.rose },
  { nom: 'Le Béret', couleur: '#ffd23f', peau: PEAU.fonce },
  { nom: 'La Toque', couleur: '#5b8cff', peau: PEAU.ambre },
  { nom: 'Le Bébé', couleur: '#ff7a3d', peau: PEAU.rose, yeux: '#3d8be8' },
  { nom: 'Le Papi', couleur: '#a56bff', peau: PEAU.fonce },
  { nom: 'La Mamie', couleur: '#7bd94e', peau: PEAU.ambre },
  { nom: 'Les Tresses', couleur: '#f2efe6', peau: PEAU.brun },
  { nom: 'Les Cheveux longs', couleur: '#ff3d8b', peau: PEAU.ambre },
  { nom: 'Le Chat', couleur: '#18c8b0', peau: '#f08a3c', yeux: '#8fd14a' },
  { nom: 'Le Chien', couleur: '#ffd23f', peau: '#f3dcb8', yeux: '#5a3218' },
  { nom: 'Le Clown', couleur: '#5b8cff', peau: PEAU.rose },
  { nom: 'Le Magicien', couleur: '#ff7a3d', peau: PEAU.clair },
  { nom: 'Le Vampire', couleur: '#a56bff', peau: '#e9e4f2', yeux: '#d3142c' },

  { nom: 'Le Robot', couleur: '#7bd94e', peau: '#c3cbd8', yeux: '#39f0ff' },
  { nom: 'Le Pirate', couleur: '#f2efe6', peau: PEAU.hale },
  { nom: 'L\'Astronaute', couleur: '#ff3d8b', peau: PEAU.brun },
  { nom: 'Le Ninja', couleur: '#18c8b0', peau: PEAU.ambre },
  { nom: 'La Poule', couleur: '#ffd23f', peau: '#fff6e6' },
];

const AV_BEBE = 20;   // Le Bébé : assis SUR son pupitre (plateau.js), jamais assommé par le tableau (AVATARS_EPARGNES dans server.py)
const AV_CLOWN = 27, AV_MAGICIEN = 28;   // s'ils gagnent : un numéro avec la coupe (plateau.js : gagJongle, gagMagie)
const AV_VAMPIRE = 29, AV_ROBOT = 30, AV_PIRATE = 31, AV_ASTRONAUTE = 32, AV_NINJA = 33, AV_POULE = 34;   // leurs numéros : NUMEROS dans plateau.js
const AV_CHAT = 25, AV_CHIEN = 26;   // de vrais animaux, assis sur leur pupitre eux aussi (`animal` dans plateau.js)

// Dessin 2D d'un avatar (téléphone, cartons de présentation). couleur : celle du joueur (sinon celle de l'avatar).
// Repères : tête de centre (50, 50) et de rayon 27, yeux en (40, 50) et (60, 50), bouche vers y = 61-66.
// avant : dessiné sous les yeux et la bouche ; apres : par-dessus (lunettes, moustache).
const DECO_AVATARS = [
  ['<path d="M22 47 Q20 20 50 20 Q80 20 78 47 Q70 33 50 34 Q30 33 22 47Z" fill="#2b1608"/><circle cx="20" cy="28" r="14" fill="#2b1608"/><circle cx="80" cy="28" r="14" fill="#2b1608"/><circle cx="28" cy="33" r="4" fill="#ffd23f"/><circle cx="72" cy="33" r="4" fill="#ffd23f"/>'],
  ['<path d="M24 34 Q50 2 76 34Z" fill="#16233f"/><path d="M50 30 L88 26 Q90 32 84 34 L50 36Z" fill="#16233f"/>'],
  ['<path d="M22 47 Q20 20 50 20 Q80 20 78 47 Q70 33 50 34 Q30 33 22 47Z" fill="#17131c"/><path d="M50 -4 L66 30 L34 30Z" fill="#ff7a3d"/><circle cx="50" cy="-4" r="5" fill="#fff"/>'],
  ['<circle cx="50" cy="14" r="13" fill="#e8e8f0"/><path d="M24 44 Q50 10 76 44 Q50 30 24 44Z" fill="#e8e8f0"/><circle cx="39" cy="50" r="8" fill="none" stroke="#b3166b" stroke-width="2.5"/><circle cx="61" cy="50" r="8" fill="none" stroke="#b3166b" stroke-width="2.5"/>'],
  ['<path d="M38 28 L42 6 L48 24 L52 0 L56 24 L61 6 L64 28Z" fill="#e0202a"/>'],
  ['<path d="M22 47 Q20 20 50 20 Q80 20 78 47 Q70 33 50 34 Q30 33 22 47Z" fill="#1d100a"/><path d="M28 30 L28 10 L39 22 L50 6 L61 22 L72 10 L72 30Z" fill="#ffd23f" stroke="#b88a00" stroke-width="2"/>'],
  // Le Haut-de-forme
  ['<path d="M22 47 Q20 20 50 20 Q80 20 78 47 Q70 33 50 34 Q30 33 22 47Z" fill="#17131c"/><rect x="18" y="25" width="64" height="7" rx="3.5" fill="#1c1033"/><rect x="32" y="-8" width="36" height="35" rx="3" fill="#1c1033"/><rect x="32" y="16" width="36" height="7" fill="#e0202a"/>'],
  // Le Chapeau de paille
  ['<path d="M22 47 Q20 20 50 20 Q80 20 78 47 Q70 33 50 34 Q30 33 22 47Z" fill="#c4622d"/><ellipse cx="50" cy="28" rx="44" ry="8" fill="#e8c36a" stroke="#b8923a" stroke-width="1.5"/><path d="M31 28 Q31 6 50 6 Q69 6 69 28Z" fill="#e8c36a" stroke="#b8923a" stroke-width="1.5"/><rect x="31" y="20" width="38" height="6" fill="#ff3d8b"/>'],
  // La Barbe (sous la bouche, qui reste dessinée par-dessus)
  ['<path d="M23 50 Q24 92 50 94 Q76 92 77 50 Q70 66 50 66 Q30 66 23 50Z" fill="#6b3a1e"/><path d="M40 66 Q50 72 60 66 Q50 76 40 66Z" fill="#6b3a1e"/>'],
  // Les Grosses Lunettes (et une raie sur le côté)
  ['<path d="M23 44 Q26 18 52 20 Q74 21 77 40 Q62 28 44 32 Q30 34 23 44Z" fill="#1d100a"/>',
    '<rect x="29" y="42" width="19" height="15" rx="4" fill="rgba(255,255,255,.25)" stroke="#16233f" stroke-width="4"/><rect x="52" y="42" width="19" height="15" rx="4" fill="rgba(255,255,255,.25)" stroke="#16233f" stroke-width="4"/><path d="M48 48 L52 48" stroke="#16233f" stroke-width="3"/>'],
  // Le Bonnet à pompon
  ['<path d="M21 34 Q14 58 24 68 Q30 60 28 36Z M79 34 Q86 58 76 68 Q70 60 72 36Z" fill="#17131c"/><path d="M22 38 Q22 4 50 4 Q78 4 78 38Z" fill="#5b8cff"/><rect x="20" y="30" width="60" height="9" rx="4.5" fill="#fff"/><circle cx="50" cy="1" r="8" fill="#fff"/>'],
  // L'Afro
  ['<path d="M50 -4 C10 -4 6 30 18 46 Q24 34 30 30 Q50 22 70 30 Q76 34 82 46 C94 30 90 -4 50 -4Z" fill="#2b1608"/>'],
  // La Moustache (et un chapeau melon)
  ['<ellipse cx="50" cy="29" rx="32" ry="5" fill="#3a2413"/><path d="M30 30 Q30 8 50 8 Q70 8 70 30Z" fill="#3a2413"/>',
    '<path d="M50 58 Q40 52 31 58 Q27 61 26 55 Q30 64 40 62 Q47 61 50 59 Q53 61 60 62 Q70 64 74 55 Q73 61 69 58 Q60 52 50 58Z" fill="#1c1033"/>'],
  // Le Casque audio
  ['<path d="M22 47 Q20 20 50 20 Q80 20 78 47 Q70 33 50 34 Q30 33 22 47Z" fill="#17131c"/><path d="M20 50 Q18 14 50 14 Q82 14 80 50" fill="none" stroke="#ff3d8b" stroke-width="6"/><rect x="14" y="40" width="12" height="22" rx="5" fill="#16233f"/><rect x="74" y="40" width="12" height="22" rx="5" fill="#16233f"/>'],
  // Les Antennes
  ['<path d="M22 47 Q20 20 50 20 Q80 20 78 47 Q70 33 50 34 Q30 33 22 47Z" fill="#2b1608"/><path d="M40 26 Q36 12 30 2 M60 26 Q64 12 70 2" fill="none" stroke="#16233f" stroke-width="3"/><circle cx="30" cy="0" r="7" fill="#7bd94e"/><circle cx="70" cy="0" r="7" fill="#7bd94e"/><path d="M27 34 Q50 16 73 34" fill="none" stroke="#ffd23f" stroke-width="6"/>'],
  // La Frange (carré blond)
  ['<path d="M18 74 Q14 14 50 14 Q86 14 82 74 L74 74 Q76 50 72 40 Q50 44 28 40 Q24 50 26 74Z" fill="#f2c94c"/>'],
  // Les Oreilles de chat
  ['<path d="M24 34 L22 4 L44 24Z" fill="#ff7a3d"/><path d="M76 34 L78 4 L56 24Z" fill="#ff7a3d"/><path d="M27 28 L26 12 L38 24Z" fill="#ffb3cf"/><path d="M73 28 L74 12 L62 24Z" fill="#ffb3cf"/><path d="M24 38 Q50 10 76 38 Q50 28 24 38Z" fill="#ff7a3d"/>'],
  // La Queue de cheval (sur le côté)
  ['<path d="M70 18 Q96 4 98 34 Q90 22 76 28Z" fill="#c0392b"/><circle cx="72" cy="22" r="5" fill="#ffd23f"/><path d="M23 42 Q22 18 50 18 Q76 18 77 40 Q60 30 23 42Z" fill="#c0392b"/>'],
  // Le Béret
  ['<path d="M22 47 Q20 20 50 20 Q80 20 78 47 Q70 33 50 34 Q30 33 22 47Z" fill="#1d100a"/><ellipse cx="54" cy="24" rx="32" ry="11" fill="#e0202a" transform="rotate(-10 54 24)"/><rect x="52" y="8" width="4" height="7" fill="#e0202a"/>'],
  // La Toque
  ['<path d="M22 47 Q20 20 50 20 Q80 20 78 47 Q70 33 50 34 Q30 33 22 47Z" fill="#17131c"/><rect x="30" y="14" width="40" height="16" rx="2" fill="#f5f5f5" stroke="#c9c9d6" stroke-width="1.5"/><circle cx="36" cy="4" r="12" fill="#f5f5f5"/><circle cx="64" cy="4" r="12" fill="#f5f5f5"/><circle cx="50" cy="-2" r="14" fill="#f5f5f5"/>'],
  // Le Bébé (une houppette, un bavoir, une tétine)
  ['<path d="M40 26 Q36 14 46 14 Q44 4 56 3 Q52 9 57 13 Q64 17 60 26Z" fill="#f7cf4d"/><path d="M32 76 Q50 84 68 76 Q70 101 50 102 Q30 101 32 76Z" fill="#fff"/><path d="M50 97 C42 91 42 86 46 86 Q49 86 50 89 Q51 86 54 86 C58 86 58 91 50 97Z" fill="#ff3d8b"/>',
    '<ellipse cx="50" cy="65" rx="11" ry="7" fill="#7fd6ff"/><circle cx="50" cy="67" r="5" fill="none" stroke="#fff" stroke-width="2.5"/>'],
  // Le Papi (crâne dégarni, cheveux, sourcils et moustache blancs)
  ['<path d="M25 36 Q13 42 20 60 Q28 58 27 44Z M75 36 Q87 42 80 60 Q72 58 73 44Z" fill="#f4f2ee"/>',
    '<path d="M33 41 Q40 36 46 41 M54 41 Q60 36 67 41" fill="none" stroke="#f4f2ee" stroke-width="4" stroke-linecap="round"/><path d="M50 57 Q38 53 32 63 Q41 66 50 61 Q59 66 68 63 Q62 53 50 57Z" fill="#f4f2ee"/>'],
  // La Mamie (permanente grise, boucles d'oreilles en perle)
  ['<path d="M21 52 Q10 44 18 34 Q14 20 30 18 Q36 6 50 10 Q64 6 70 18 Q86 20 82 34 Q90 44 79 52 Q78 40 70 35 Q60 38 50 34 Q40 38 30 35 Q22 40 21 52Z" fill="#c3c5d2"/><circle cx="22" cy="60" r="3.5" fill="#fff"/><circle cx="78" cy="60" r="3.5" fill="#fff"/>'],
  // Les Tresses (et leurs perles)
  ['<g stroke="#1d100a" stroke-width="9" stroke-linecap="round"><path d="M25 38 L15 74"/><path d="M75 38 L85 74"/></g><path d="M22 47 Q20 18 50 18 Q80 18 78 47 Q72 33 50 30 Q28 33 22 47Z" fill="#1d100a"/><path d="M50 18 L50 30 M37 20 L35 33 M63 20 L65 33" stroke="#96603a" stroke-width="1.5"/><circle cx="14" cy="80" r="5" fill="#ffd23f"/><circle cx="86" cy="80" r="5" fill="#ffd23f"/><circle cx="17" cy="67" r="4" fill="#ff3d8b"/><circle cx="83" cy="67" r="4" fill="#ff3d8b"/>'],
  // Les Cheveux longs (noirs, raides, une barrette)
  ['<path d="M18 92 Q12 14 50 14 Q88 14 82 92 L70 92 Q78 60 73 42 Q56 40 44 28 Q36 40 27 42 Q22 60 30 92Z" fill="#17131c"/><path d="M62 24 L74 31" stroke="#ff7a3d" stroke-width="5" stroke-linecap="round"/>'],
  // Le Chat (roux, tigré, l'air blasé : les paupières à moitié baissées)
  ['<path d="M25 38 L20 4 L46 25Z M75 38 L80 4 L54 25Z" fill="#f08a3c"/><path d="M28 30 L26 13 L39 25Z M72 30 L74 13 L61 25Z" fill="#ffb3cf"/><path d="M50 24 L50 35 M41 26 L43 35 M59 26 L57 35 M24 51 L32 53 M24 58 L32 58 M76 51 L68 53 M76 58 L68 58" stroke="#c25a1a" stroke-width="3.4" stroke-linecap="round"/><ellipse cx="44" cy="64" rx="9" ry="7.5" fill="#fff6ea"/><ellipse cx="56" cy="64" rx="9" ry="7.5" fill="#fff6ea"/>',
    '<path d="M33 49 Q33 42.5 40 42.5 Q47 42.5 47 49Z M53 49 Q53 42.5 60 42.5 Q67 42.5 67 49Z" fill="#d9742b"/><path d="M46 58 L54 58 L50 62.5Z" fill="#ff7f9c"/><path d="M50 62 Q49 68 43 67 M50 62 Q51 68 57 67" fill="none" stroke="#7a2b2b" stroke-width="2.4" stroke-linecap="round"/><path d="M36 63 L18 60 M36 67 L19 70 M64 63 L82 60 M64 67 L81 70" stroke="#fff" stroke-width="1.8" stroke-linecap="round"/>'],
  // Le Chien (une tache sur l'œil, les oreilles tombantes, la langue pendue)
  ['<circle cx="61" cy="47" r="14" fill="#a9672f"/><path d="M29 30 Q12 26 11 48 Q11 70 20 70 Q30 68 29 46Z M71 30 Q88 26 89 48 Q89 70 80 70 Q70 68 71 46Z" fill="#8a4f22"/><ellipse cx="50" cy="64" rx="16" ry="11" fill="#fffaf0"/>',
    '<path d="M44.5 69 L44.5 79 Q50 87 55.5 79 L55.5 69Z" fill="#ff7f93"/><path d="M50 70 L50 78" stroke="#e0566f" stroke-width="1.6"/><path d="M50 62 Q49 70 41 68 M50 62 Q51 70 59 68" fill="none" stroke="#5a2a1a" stroke-width="2.6" stroke-linecap="round"/><ellipse cx="50" cy="58" rx="7" ry="5" fill="#2a1a18"/><ellipse cx="48" cy="56.5" rx="2" ry="1.3" fill="#fff"/>'],
  // Le Clown (touffes orange, petit chapeau à fleur, nez rouge, collerette)
  ['<g fill="#ff6a1f"><circle cx="20" cy="38" r="11"/><circle cx="13" cy="49" r="9"/><circle cx="21" cy="57" r="8"/><circle cx="80" cy="38" r="11"/><circle cx="87" cy="49" r="9"/><circle cx="79" cy="57" r="8"/></g><g transform="rotate(12 58 22)"><path d="M42 24 Q42 6 58 6 Q74 6 74 24Z" fill="#18a558"/><rect x="42" y="18" width="32" height="5" fill="#ffd23f"/><rect x="36" y="23" width="44" height="4.5" rx="2.2" fill="#18a558"/><path d="M68 8 L71 -2" stroke="#7bd94e" stroke-width="2.5"/><g fill="#fff"><circle cx="71" cy="-9" r="3.2"/><circle cx="76" cy="-5" r="3.2"/><circle cx="74" cy="1" r="3.2"/><circle cx="68" cy="1" r="3.2"/><circle cx="66" cy="-5" r="3.2"/></g><circle cx="71" cy="-3.5" r="3" fill="#ffd23f"/></g><ellipse cx="50" cy="66" rx="16" ry="9" fill="#fff"/><g stroke="#e8e0f0" stroke-width=".8"><circle cx="30" cy="80" r="6.5" fill="#fff"/><circle cx="70" cy="80" r="6.5" fill="#fff"/><circle cx="40" cy="83" r="6.5" fill="#ffd23f"/><circle cx="60" cy="83" r="6.5" fill="#ffd23f"/><circle cx="50" cy="84.5" r="6.5" fill="#fff"/></g><path d="M34 41 Q39 36 45 41 M55 41 Q61 36 66 41" fill="none" stroke="#2f6fe0" stroke-width="3" stroke-linecap="round"/>',
    '<circle cx="50" cy="57" r="6.5" fill="#e8152a"/><circle cx="48" cy="55" r="1.8" fill="#fff"/><circle cx="50" cy="100" r="4" fill="#e0202a"/>'],
  // Le Magicien (haut-de-forme, moustache relevée, barbichette, col de cape rouge, nœud papillon)
  ['<path d="M22 84 L14 60 Q30 66 40 80 L36 120 L16 120Z M78 84 L86 60 Q70 66 60 80 L64 120 L84 120Z" fill="#17151f"/><path d="M25 82 L19 65 Q31 69 40 81Z M75 82 L81 65 Q69 69 60 81Z" fill="#d3142c"/><path d="M42 80 L58 80 L54 112 L46 112Z" fill="#fff"/><circle cx="50" cy="50" r="27" fill="#ffd3b0"/><path d="M22 47 Q20 20 50 20 Q80 20 78 47 Q70 33 50 34 Q30 33 22 47Z" fill="#1d1410"/><rect x="17" y="25" width="66" height="6.5" rx="3.2" fill="#17151f"/><path d="M29 -10 L71 -10 L67 27 L33 27Z" fill="#17151f"/><path d="M32 17 L68 17 L67 25 L33 25Z" fill="#d3142c"/>',
    '<path d="M50 59 Q41 55 33 60 Q27 62 25 55 Q27 66 38 64.5 Q46 64 50 61 Q54 64 62 64.5 Q73 66 75 55 Q73 62 67 60 Q59 55 50 59Z" fill="#1d1410"/><path d="M46 73 L54 73 L50 83Z" fill="#1d1410"/><path d="M50 86 L38 80 L38 92Z M50 86 L62 80 L62 92Z" fill="#d3142c"/><circle cx="50" cy="86" r="3" fill="#a00f22"/>'],
];
// ── 29 Le Vampire (cape à grand col, cheveux en pointe sur le front, canines)
DECO_AVATARS[29] = ['<path d="M24 86 L6 36 Q24 50 32 70 L42 80 L36 122 L14 122Z M76 86 L94 36 Q76 50 68 70 L58 80 L64 122 L86 122Z" fill="#1b1424"/><path d="M27 82 L13 46 Q26 56 32 70 L42 80Z M73 82 L87 46 Q74 56 68 70 L58 80Z" fill="#c4142f"/><circle cx="50" cy="50" r="27" fill="#e9e4f2"/><path d="M42 79 L58 79 L55 106 L45 106Z" fill="#fff"/><path d="M24 50 L17 36 L29 42Z M76 50 L83 36 L71 42Z" fill="#e9e4f2"/><path d="M22.5 48 Q18 18 50 18 Q82 18 77.5 48 Q74 36 62 33 L50 43 L38 33 Q26 36 22.5 48Z" fill="#1b1424"/>',
  '<path d="M33 40 L46 43 M67 40 L54 43" stroke="#1b1424" stroke-width="3" stroke-linecap="round"/><path d="M42 65 L48 67 L45 74Z M58 65 L52 67 L55 74Z" fill="#fff" stroke="#7a2b2b" stroke-width="1"/><circle cx="50" cy="83" r="4.5" fill="#d3142c"/>'];

// ── 30 Le Robot (tête carrée, écran noir aux yeux lumineux, antenne)
DECO_AVATARS[30] = ['<path d="M50 22 L50 4" stroke="#8b95a8" stroke-width="3.5"/><circle cx="50" cy="1" r="6" fill="#ff3d5a"/><rect x="30" y="80" width="40" height="42" rx="6" fill="#c3cbd8"/><rect x="38" y="98" width="24" height="17" rx="3" fill="#5d6780"/><circle cx="40" cy="90" r="2.8" fill="#ff3d5a"/><circle cx="50" cy="90" r="2.8" fill="#ffd23f"/><circle cx="60" cy="90" r="2.8" fill="#3dff8b"/><rect x="10" y="39" width="10" height="22" rx="4" fill="#ffd23f"/><rect x="80" y="39" width="10" height="22" rx="4" fill="#ffd23f"/><rect x="18" y="20" width="64" height="59" rx="11" fill="#c3cbd8"/><rect x="26" y="29" width="48" height="42" rx="8" fill="#141a33"/>',
  '<rect x="26" y="29" width="48" height="42" rx="8" fill="#141a33"/><ellipse cx="38.5" cy="46" rx="6" ry="8" fill="#39f0ff"/><ellipse cx="61.5" cy="46" rx="6" ry="8" fill="#39f0ff"/><circle cx="40.5" cy="43" r="2" fill="#fff"/><circle cx="63.5" cy="43" r="2" fill="#fff"/><path d="M41 59 Q50 67 59 59" fill="none" stroke="#39f0ff" stroke-width="3.4" stroke-linecap="round"/>'];

// ── 31 Le Pirate
DECO_AVATARS[31] = [   // tricorne à tête de mort, cache-œil, barbe rousse, anneau d'or, et le perroquet sur l'épaule
  '<path d="M23 54 Q22 82 50 88 Q78 82 77 54 Q70 64 61 60 Q50 55 39 60 Q30 64 23 54Z" fill="#8c3a17"/><circle cx="23" cy="63" r="4.6" fill="none" stroke="#ffd23f" stroke-width="2.6"/>' +
  '<path d="M10 40 Q2 32 8 26 Q26 30 28 12 Q50 -4 72 12 Q74 30 92 26 Q98 32 90 40 Q72 32 50 32 Q28 32 10 40Z" fill="#241a33"/><path d="M9 39 Q28 31 50 31 Q72 31 91 39" fill="none" stroke="#ffd23f" stroke-width="3.4" stroke-linecap="round"/>' +
  '<circle cx="50" cy="16" r="7" fill="#fff"/><rect x="46" y="20" width="8" height="6" rx="2" fill="#fff"/><circle cx="47.2" cy="16.5" r="1.9" fill="#241a33"/><circle cx="52.8" cy="16.5" r="1.9" fill="#241a33"/>',
  '<path d="M26 38 L74 58" stroke="#17131c" stroke-width="2.6"/><ellipse cx="60" cy="51" rx="9" ry="8.4" fill="#17131c"/><path d="M42 75 L58 75 L50 84Z" fill="#8c3a17"/>' +
  '<path d="M84 96 Q90 112 86 118 L79 116 Q80 106 77 98Z" fill="#1f8fe0"/><ellipse cx="84" cy="84" rx="10" ry="14" fill="#e8202c"/><path d="M88 76 Q99 84 91 98 Q85 92 88 76Z" fill="#1f8fe0"/><path d="M89 82 Q96 87 91 94 Q87 90 89 82Z" fill="#ffd23f"/><circle cx="82" cy="68" r="9" fill="#e8202c"/><circle cx="79" cy="67" r="4" fill="#fff"/><circle cx="78.4" cy="67" r="1.9" fill="#17131c"/><path d="M75 68 Q67 69 70 78 Q75 77 77 73Z" fill="#ffc42e"/>'];

// ── 32 L'Astronaute (combinaison blanche, casque en bulle)
DECO_AVATARS[32] = ['<path d="M28 122 L28 98 Q29 82 50 82 Q71 82 72 98 L72 122Z" fill="#f4f6fb"/><rect x="38" y="97" width="24" height="14" rx="3" fill="#cfd7e6"/><circle cx="44" cy="104" r="2.6" fill="#ff3d5a"/><circle cx="50" cy="104" r="2.6" fill="#ffd23f"/><circle cx="56" cy="104" r="2.6" fill="#39c8ff"/><path d="M23 48 Q20 24 36 22 Q50 14 64 22 Q80 24 77 48 Q70 35 50 35 Q30 35 23 48Z" fill="#1d100a"/><path d="M27 62 Q32 70 40 69" fill="none" stroke="#e9edf5" stroke-width="2.4"/><circle cx="41" cy="69" r="2.8" fill="#17131c"/>',
  '<circle cx="50" cy="48" r="40" fill="#bfe9ff" fill-opacity=".2" stroke="#e6f7ff" stroke-width="4"/><path d="M18 42 Q21 25 35 17" fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round"/><circle cx="43" cy="14.5" r="2.6" fill="#fff"/><rect x="24" y="81" width="52" height="8" rx="4" fill="#cfd7e6"/>'];

// ── 33 Le Ninja (tout en noir, on ne voit que ses yeux ; le bandeau et la ceinture prennent la couleur du joueur : currentColor)
DECO_AVATARS[33] = ['<ellipse cx="50" cy="98" rx="30" ry="24" fill="#22202e"/><path d="M38 78 L50 96 L62 78" fill="none" stroke="#45405c" stroke-width="4"/><path d="M76 34 L96 22 L92 33 L99 40 L80 40Z" fill="currentColor"/><path fill-rule="evenodd" d="M50 21 A29 29 0 1 1 49.9 21Z M28 46 Q50 39 72 46 Q76 52 70 57 Q50 61 30 57 Q24 52 28 46Z" fill="#22202e"/><path d="M22.5 40 Q24 30 30 27 Q50 32 70 27 Q76 30 77.5 40 Q50 45 22.5 40Z" fill="currentColor"/>',
  '<path d="M31 45 L46 48.5 L46 44 L31 41Z M69 45 L54 48.5 L54 44 L69 41Z" fill="#22202e"/><path d="M33 58.5 Q50 62 67 58.5 L68 74 Q50 84 32 74Z" fill="#22202e"/>'];

// ── 34 La Poule
DECO_AVATARS[34] = [   // la crête, les barbillons, le bec, les ailes
  '<path d="M36 30 Q28 14 38 12 Q43 12 44 18 Q44 2 52 3 Q59 4 57 17 Q61 9 67 13 Q72 18 64 31Z" fill="#e8202c"/><circle cx="50" cy="50" r="27" fill="#fff6e6"/><path d="M27 88 Q14 98 21 113 Q31 110 34 96Z M73 88 Q86 98 79 113 Q69 110 66 96Z" fill="#f0c896"/><circle cx="32" cy="59" r="4.6" fill="#ffb3a0"/><circle cx="68" cy="59" r="4.6" fill="#ffb3a0"/>',
  '<ellipse cx="45.5" cy="72" rx="4.6" ry="7" fill="#e8202c"/><ellipse cx="54.5" cy="72" rx="4.6" ry="7" fill="#e8202c"/><path d="M39 60 Q50 51 61 60 Q55 69 50 71 Q45 69 39 60Z" fill="#ff9a1f"/><path d="M39 60 Q50 64 61 60" fill="none" stroke="#c9600a" stroke-width="2.2" stroke-linecap="round"/>'];

function avatarSVG(i, couleur) {
  const a = AVATARS[i] || AVATARS[0], d = DECO_AVATARS[i] || DECO_AVATARS[0];
  const fonce = a.peau === PEAU.fonce || a.peau === PEAU.brun, bebe = i === AV_BEBE, animal = i === AV_CHAT || i === AV_CHIEN || i === AV_POULE, col = couleur || a.couleur;
  return '<svg viewBox="-5 -12 110 132" aria-hidden="true" style="color:' + col + '">' +
    '<ellipse cx="50" cy="98" rx="' + (bebe || animal ? 25 : 30) + '" ry="24" fill="' + (animal ? a.peau : col) + '"/>' +
    (animal ? '<path d="M27 80 Q50 90 73 80 L69 90 Q60 92 50 108 Q40 92 31 90Z" fill="' + col + '"/>' : '') +   // un animal n'a pas d'habit : un foulard à la couleur du joueur
    '<circle cx="50" cy="50" r="27" fill="' + a.peau + '"/>' + d[0] +
    (fonce || a.yeux ? '<circle cx="40" cy="50" r="5.6" fill="#fff"/><circle cx="60" cy="50" r="5.6" fill="#fff"/>' : '') +
    '<circle cx="40" cy="50" r="3.6" fill="' + (a.yeux || '#16233f') + '"/><circle cx="60" cy="50" r="3.6" fill="' + (a.yeux || '#16233f') + '"/>' +
    (a.yeux ? '<circle cx="40" cy="50" r="1.7" fill="#16233f"/><circle cx="60" cy="50" r="1.7" fill="#16233f"/>' : '') +
    (animal ? '' : '<path d="M40 63 Q50 71 60 63" fill="none" stroke="' + (fonce ? '#2e0a10' : '#7a2b2b') + '" stroke-width="3" stroke-linecap="round"/>') + (d[1] || '') + '</svg>';
}

// Remise des prix (télé, téléphone, plateau 3D) : la récompense d'une place parmi n joueurs, de 1 à 6 :
// 1 or, 2 argent, 3 bronze, 4 chocolat, 5 carton, 6 cuillère en bois. La cuillère va à la dernière place à partir de
// 6 joueurs ; entre la 5e et l'avant-dernière, tout le monde a la médaille en carton.
const RECOMPENSES = [null, ['Médaille d\'or', '🥇'], ['Médaille d\'argent', '🥈'], ['Médaille de bronze', '🥉'],
  ['Médaille en chocolat', '🍫'], ['Médaille en carton', '📦'], ['Cuillère en bois', '🥄']];
function recompense(place, n) { return place <= 4 ? place : place === n && n >= 6 ? 6 : 5; }
