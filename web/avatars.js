// Les 20 avatars du jeu (un par joueur possible) : même ordre que les accessoires 3D de plateau.js (ACCESSOIRES).
// Les 6 premiers gardent la couleur des 6 premières COULEURS de server.py ; chaque joueur a un avatar à lui (N_AVATARS = 20
// = MAX_JOUEURS) et une couleur en plus (8 couleurs, qui se répètent au-delà de 8 joueurs).
'use strict';
const AVATARS = [
  { nom: 'Les Couettes', couleur: '#ff3d8b' },
  { nom: 'La Casquette', couleur: '#18c8b0' },
  { nom: 'Le Chapeau de fête', couleur: '#ffd23f' },
  { nom: 'Le Chignon', couleur: '#5b8cff' },
  { nom: 'La Crête', couleur: '#ff7a3d' },
  { nom: 'La Couronne', couleur: '#a56bff' },
  { nom: 'Le Haut-de-forme', couleur: '#7bd94e' },
  { nom: 'Le Chapeau de paille', couleur: '#f2efe6' },
  { nom: 'La Barbe', couleur: '#ff3d8b' },
  { nom: 'Les Grosses Lunettes', couleur: '#18c8b0' },
  { nom: 'Le Bonnet à pompon', couleur: '#ffd23f' },
  { nom: 'L\'Afro', couleur: '#5b8cff' },
  { nom: 'La Moustache', couleur: '#ff7a3d' },
  { nom: 'Le Casque audio', couleur: '#a56bff' },
  { nom: 'Les Antennes', couleur: '#7bd94e' },
  { nom: 'La Frange', couleur: '#f2efe6' },
  { nom: 'Les Oreilles de chat', couleur: '#ff3d8b' },
  { nom: 'La Queue de cheval', couleur: '#18c8b0' },
  { nom: 'Le Béret', couleur: '#ffd23f' },
  { nom: 'La Toque', couleur: '#5b8cff' },
];

// Dessin 2D d'un avatar (téléphone, cartons de présentation). couleur : celle du joueur (sinon celle de l'avatar).
// Repères : tête de centre (50, 50) et de rayon 27, yeux en (40, 50) et (60, 50), bouche vers y = 61-66.
// avant : dessiné sous les yeux et la bouche ; apres : par-dessus (lunettes, moustache).
const DECO_AVATARS = [
  ['<circle cx="20" cy="30" r="13" fill="#6b3a1e"/><circle cx="80" cy="30" r="13" fill="#6b3a1e"/>'],
  ['<path d="M24 34 Q50 2 76 34Z" fill="#16233f"/><path d="M50 30 L88 26 Q90 32 84 34 L50 36Z" fill="#16233f"/>'],
  ['<path d="M50 -4 L66 30 L34 30Z" fill="#ff7a3d"/><circle cx="50" cy="-4" r="5" fill="#fff"/>'],
  ['<circle cx="50" cy="14" r="13" fill="#e8e8f0"/><path d="M24 44 Q50 10 76 44 Q50 30 24 44Z" fill="#e8e8f0"/><circle cx="39" cy="50" r="8" fill="none" stroke="#b3166b" stroke-width="2.5"/><circle cx="61" cy="50" r="8" fill="none" stroke="#b3166b" stroke-width="2.5"/>'],
  ['<path d="M38 28 L42 6 L48 24 L52 0 L56 24 L61 6 L64 28Z" fill="#e0202a"/>'],
  ['<path d="M28 30 L28 10 L39 22 L50 6 L61 22 L72 10 L72 30Z" fill="#ffd23f" stroke="#b88a00" stroke-width="2"/>'],
  // Le Haut-de-forme
  ['<rect x="18" y="25" width="64" height="7" rx="3.5" fill="#1c1033"/><rect x="32" y="-8" width="36" height="35" rx="3" fill="#1c1033"/><rect x="32" y="16" width="36" height="7" fill="#e0202a"/>'],
  // Le Chapeau de paille
  ['<ellipse cx="50" cy="28" rx="44" ry="8" fill="#e8c36a" stroke="#b8923a" stroke-width="1.5"/><path d="M31 28 Q31 6 50 6 Q69 6 69 28Z" fill="#e8c36a" stroke="#b8923a" stroke-width="1.5"/><rect x="31" y="20" width="38" height="6" fill="#ff3d8b"/>'],
  // La Barbe (sous la bouche, qui reste dessinée par-dessus)
  ['<path d="M23 50 Q24 92 50 94 Q76 92 77 50 Q70 66 50 66 Q30 66 23 50Z" fill="#6b3a1e"/><path d="M40 66 Q50 72 60 66 Q50 76 40 66Z" fill="#6b3a1e"/>'],
  // Les Grosses Lunettes (et une raie sur le côté)
  ['<path d="M23 44 Q26 18 52 20 Q74 21 77 40 Q62 28 44 32 Q30 34 23 44Z" fill="#3a2413"/>',
    '<rect x="29" y="42" width="19" height="15" rx="4" fill="rgba(255,255,255,.25)" stroke="#16233f" stroke-width="4"/><rect x="52" y="42" width="19" height="15" rx="4" fill="rgba(255,255,255,.25)" stroke="#16233f" stroke-width="4"/><path d="M48 48 L52 48" stroke="#16233f" stroke-width="3"/>'],
  // Le Bonnet à pompon
  ['<path d="M22 38 Q22 4 50 4 Q78 4 78 38Z" fill="#5b8cff"/><rect x="20" y="30" width="60" height="9" rx="4.5" fill="#fff"/><circle cx="50" cy="1" r="8" fill="#fff"/>'],
  // L'Afro
  ['<path d="M50 -4 C10 -4 6 30 18 46 Q24 34 30 30 Q50 22 70 30 Q76 34 82 46 C94 30 90 -4 50 -4Z" fill="#2b1608"/>'],
  // La Moustache (et un chapeau melon)
  ['<ellipse cx="50" cy="29" rx="32" ry="5" fill="#3a2413"/><path d="M30 30 Q30 8 50 8 Q70 8 70 30Z" fill="#3a2413"/>',
    '<path d="M50 58 Q40 52 31 58 Q27 61 26 55 Q30 64 40 62 Q47 61 50 59 Q53 61 60 62 Q70 64 74 55 Q73 61 69 58 Q60 52 50 58Z" fill="#1c1033"/>'],
  // Le Casque audio
  ['<path d="M20 50 Q18 14 50 14 Q82 14 80 50" fill="none" stroke="#ff3d8b" stroke-width="6"/><rect x="14" y="40" width="12" height="22" rx="5" fill="#16233f"/><rect x="74" y="40" width="12" height="22" rx="5" fill="#16233f"/>'],
  // Les Antennes
  ['<path d="M40 26 Q36 12 30 2 M60 26 Q64 12 70 2" fill="none" stroke="#16233f" stroke-width="3"/><circle cx="30" cy="0" r="7" fill="#7bd94e"/><circle cx="70" cy="0" r="7" fill="#7bd94e"/><path d="M27 34 Q50 16 73 34" fill="none" stroke="#ffd23f" stroke-width="6"/>'],
  // La Frange (carré blond)
  ['<path d="M18 74 Q14 14 50 14 Q86 14 82 74 L74 74 Q76 50 72 40 Q50 44 28 40 Q24 50 26 74Z" fill="#f2c94c"/>'],
  // Les Oreilles de chat
  ['<path d="M24 34 L22 4 L44 24Z" fill="#ff7a3d"/><path d="M76 34 L78 4 L56 24Z" fill="#ff7a3d"/><path d="M27 28 L26 12 L38 24Z" fill="#ffb3cf"/><path d="M73 28 L74 12 L62 24Z" fill="#ffb3cf"/><path d="M24 38 Q50 10 76 38 Q50 28 24 38Z" fill="#ff7a3d"/>'],
  // La Queue de cheval (sur le côté)
  ['<path d="M70 18 Q96 4 98 34 Q90 22 76 28Z" fill="#c0392b"/><circle cx="72" cy="22" r="5" fill="#ffd23f"/><path d="M23 42 Q22 18 50 18 Q76 18 77 40 Q60 30 23 42Z" fill="#c0392b"/>'],
  // Le Béret
  ['<ellipse cx="54" cy="24" rx="32" ry="11" fill="#e0202a" transform="rotate(-10 54 24)"/><rect x="52" y="8" width="4" height="7" fill="#e0202a"/>'],
  // La Toque
  ['<rect x="30" y="14" width="40" height="16" rx="2" fill="#f5f5f5" stroke="#c9c9d6" stroke-width="1.5"/><circle cx="36" cy="4" r="12" fill="#f5f5f5"/><circle cx="64" cy="4" r="12" fill="#f5f5f5"/><circle cx="50" cy="-2" r="14" fill="#f5f5f5"/>'],
];
function avatarSVG(i, couleur) {
  const a = AVATARS[i] || AVATARS[0], d = DECO_AVATARS[i] || DECO_AVATARS[0];
  return '<svg viewBox="-5 -12 110 132" aria-hidden="true">' +
    '<ellipse cx="50" cy="98" rx="30" ry="24" fill="' + (couleur || a.couleur) + '"/>' +
    '<circle cx="50" cy="50" r="27" fill="#ffd9b8"/>' + d[0] +
    '<circle cx="40" cy="50" r="3.6" fill="#16233f"/><circle cx="60" cy="50" r="3.6" fill="#16233f"/>' +
    '<path d="M40 63 Q50 71 60 63" fill="none" stroke="#7a2b2b" stroke-width="3" stroke-linecap="round"/>' + (d[1] || '') + '</svg>';
}

// Remise des prix (télé, téléphone, plateau 3D) : la récompense d'une place parmi n joueurs, de 1 à 6 :
// 1 or, 2 argent, 3 bronze, 4 chocolat, 5 carton, 6 cuillère en bois. La cuillère va à la dernière place à partir de
// 6 joueurs ; entre la 5e et l'avant-dernière, tout le monde a la médaille en carton.
const RECOMPENSES = [null, ['Médaille d\'or', '🥇'], ['Médaille d\'argent', '🥈'], ['Médaille de bronze', '🥉'],
  ['Médaille en chocolat', '🍫'], ['Médaille en carton', '📦'], ['Cuillère en bois', '🥄']];
function recompense(place, n) { return place <= 4 ? place : place === n && n >= 6 ? 6 : 5; }
