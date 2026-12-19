// Les 6 avatars du jeu : même ordre que COULEURS dans server.py et que les personnages 3D de plateau.js.
'use strict';
const AVATARS = [
  { nom: 'Les Couettes', couleur: '#ff3d8b' },
  { nom: 'La Casquette', couleur: '#18c8b0' },
  { nom: 'Le Chapeau de fête', couleur: '#ffd23f' },
  { nom: 'Le Chignon', couleur: '#5b8cff' },
  { nom: 'La Crête', couleur: '#ff7a3d' },
  { nom: 'La Couronne', couleur: '#a56bff' },
];

// Dessin 2D d'un avatar (téléphone, cartons de présentation).
function avatarSVG(i) {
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
    '<ellipse cx="50" cy="98" rx="30" ry="24" fill="' + a.couleur + '"/>' +
    '<circle cx="50" cy="50" r="27" fill="#ffd9b8"/>' + deco +
    '<circle cx="40" cy="50" r="3.6" fill="#16233f"/><circle cx="60" cy="50" r="3.6" fill="#16233f"/>' +
    '<path d="M40 61 Q50 70 60 61" fill="none" stroke="#7a2b2b" stroke-width="3" stroke-linecap="round"/></svg>';
}
