// Les 6 avatars du jeu : même ordre que les 6 premières COULEURS de server.py et que les personnages 3D de plateau.js.
// Au-delà de 6 joueurs, les avatars se répètent avec une autre couleur (la paire avatar + couleur reste unique).
'use strict';
const AVATARS = [
  { nom: 'Les Couettes', couleur: '#ff3d8b' },
  { nom: 'La Casquette', couleur: '#18c8b0' },
  { nom: 'Le Chapeau de fête', couleur: '#ffd23f' },
  { nom: 'Le Chignon', couleur: '#5b8cff' },
  { nom: 'La Crête', couleur: '#ff7a3d' },
  { nom: 'La Couronne', couleur: '#a56bff' },
];

// Dessin 2D d'un avatar (téléphone, cartons de présentation). couleur : celle du joueur (sinon celle de l'avatar).
function avatarSVG(i, couleur) {
  const a = AVATARS[i] || AVATARS[0];
  const deco = [
    '<circle cx="20" cy="30" r="13" fill="#6b3a1e"/><circle cx="80" cy="30" r="13" fill="#6b3a1e"/>',
    '<path d="M24 40 Q50 4 76 40Z" fill="#16233f"/><rect x="50" y="34" width="40" height="7" rx="3.5" fill="#16233f"/><rect x="36" y="62" width="28" height="6" rx="3" fill="#3a2413"/>',
    '<path d="M50 -4 L66 30 L34 30Z" fill="#ff7a3d"/><circle cx="50" cy="-4" r="5" fill="#fff"/>',
    '<circle cx="50" cy="14" r="13" fill="#e8e8f0"/><path d="M24 44 Q50 10 76 44 Q50 30 24 44Z" fill="#e8e8f0"/><circle cx="39" cy="50" r="8" fill="none" stroke="#b3166b" stroke-width="2.5"/><circle cx="61" cy="50" r="8" fill="none" stroke="#b3166b" stroke-width="2.5"/>',
    '<path d="M38 28 L42 6 L48 24 L52 0 L56 24 L61 6 L64 28Z" fill="#e0202a"/>',
    '<path d="M28 30 L28 10 L39 22 L50 6 L61 22 L72 10 L72 30Z" fill="#ffd23f" stroke="#b88a00" stroke-width="2"/>',
  ][i] || '';
  return '<svg viewBox="-5 -12 110 132" aria-hidden="true">' +
    '<ellipse cx="50" cy="98" rx="30" ry="24" fill="' + (couleur || a.couleur) + '"/>' +
    '<circle cx="50" cy="50" r="27" fill="#ffd9b8"/>' + deco +
    '<circle cx="40" cy="50" r="3.6" fill="#16233f"/><circle cx="60" cy="50" r="3.6" fill="#16233f"/>' +
    '<path d="M40 61 Q50 70 60 61" fill="none" stroke="#7a2b2b" stroke-width="3" stroke-linecap="round"/></svg>';
}

// Remise des prix (télé, téléphone, plateau 3D) : la récompense d'une place parmi n joueurs, de 1 à 6 :
// 1 or, 2 argent, 3 bronze, 4 chocolat, 5 carton, 6 cuillère en bois. La cuillère va à la dernière place à partir de
// 6 joueurs ; entre la 5e et l'avant-dernière, tout le monde a la médaille en carton.
const RECOMPENSES = [null, ['Médaille d\'or', '🥇'], ['Médaille d\'argent', '🥈'], ['Médaille de bronze', '🥉'],
  ['Médaille en chocolat', '🍫'], ['Médaille en carton', '📦'], ['Cuillère en bois', '🥄']];
function recompense(place, n) { return place <= 4 ? place : place === n && n >= 6 ? 6 : 5; }
