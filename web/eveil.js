'use strict';
// L'écran ne se met pas en veille pendant la partie (Screen Wake Lock). Commun à la télé, à l'ordinateur et aux téléphones.
// Le navigateur ne le permet que sur un site en https (ou localhost) : sans cela, ou s'il est trop ancien, rien ne se passe.
// voulu() : vrai tant que la page doit rester allumée. Le verrou est perdu dès que la page est cachée : il est repris au retour.
const T_EVEIL = 3000, T_EVEIL_FINAL = 600000;   // relecture de voulu() ; après la fin de partie, on laisse l'écran s'éteindre au bout de 10 min
function garderEveil(voulu) {
  if (!navigator.wakeLock) return;
  let verrou = null, demande = false;
  async function tour() {
    const oui = voulu() && !document.hidden;
    if (!oui) { if (verrou) { const v = verrou; verrou = null; v.release().catch(() => {}); } return; }
    if (verrou || demande) return;
    demande = true;
    try {
      const v = verrou = await navigator.wakeLock.request('screen');
      v.addEventListener('release', () => { if (verrou === v) verrou = null; });
    } catch (e) {}                                 // refusé (batterie faible…) : nouvel essai au tour suivant
    demande = false;
  }
  setInterval(tour, T_EVEIL);
  document.addEventListener('visibilitychange', tour);
  tour();
}
// Vrai pendant toute la partie, puis T_EVEIL_FINAL après l'arrivée sur l'écran final.
let finalDepuis = 0;
function partieVivante(phase) {
  if (phase !== 'final') { finalDepuis = 0; return true; }
  if (!finalDepuis) finalDepuis = Date.now();
  return Date.now() - finalDepuis < T_EVEIL_FINAL;
}
