// L'écran reste-t-il allumé ? Navigateur sans interface : on remplace navigator.wakeLock par un faux qui compte les demandes et les abandons.
// Usage : QUIZ_PORT=8150 python server.py --sans-navigateur --sans-memoire --sans-stats, puis node outils/test_eveil.js (CHROMIUM au besoin).
const { chromium } = require('playwright-core');
const FAUX = () => {
  const w = window.W = { pris: 0, tenu: 0, refus: 1 };      // la première demande est refusée (batterie faible)
  Object.defineProperty(navigator, 'wakeLock', { configurable: true, value: { request: async () => {
    if (w.refus) { w.refus--; throw new Error('refus'); }
    w.pris++; w.tenu++; const v = w.v = new EventTarget(); v.release = async () => { w.tenu--; v.dispatchEvent(new Event('release')); }; return v;
  } } });
  window.cacher = c => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => c }); document.dispatchEvent(new Event('visibilitychange')); };
};
(async () => {
  const U = 'http://localhost:' + (process.env.QUIZ_PORT || 8150), erreurs = []; let rate = 0;
  const dire = (nom, ok) => { console.log(ok ? 'ok   ' : 'ÉCHEC', nom); if (!ok) rate++; };
  const b = await chromium.launch({ executablePath: process.env.CHROMIUM || undefined, args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const page = async (chemin, faux) => { const p = await (await b.newContext()).newPage(); p.on('pageerror', e => erreurs.push(e.message)); await p.addInitScript(faux); await p.goto(U + chemin); await p.waitForFunction(() => etat); return p; };
  const tenu = p => p.waitForFunction(() => W.tenu === 1, null, { timeout: 9000 }).then(() => true, () => false);
  const rendu = p => p.waitForFunction(() => W.tenu === 0, null, { timeout: 9000 }).then(() => true, () => false);
  const tv = await page('/', FAUX), t = await page('/jouer', FAUX);
  dire('télé : verrou pris, malgré un premier refus', await tenu(tv));
  await t.waitForTimeout(3500);
  dire('téléphone pas encore inscrit : rien', await t.evaluate(() => W.pris === 0));
  await t.evaluate(async () => { const d = await envoyer('/api/rejoindre', { nom: 'Camille', avatar: 3 }); jeton = d.jeton; sonder(); });
  dire('téléphone inscrit : verrou pris, malgré un premier refus', await tenu(t));
  await t.evaluate(() => W.v.release()); dire('verrou perdu : repris', await tenu(t));
  await t.evaluate(() => cacher(true)); dire('page cachée : rendu', await rendu(t));
  await t.evaluate(() => cacher(false)); dire('page revenue : repris', await tenu(t));
  await t.waitForTimeout(7000); dire('un seul verrou à la fois', await t.evaluate(() => W.tenu === 1 && W.pris === 3));
  dire('final : allumé 10 min, puis rendu', await t.evaluate(() => { const D = Date.now, d = D(); partieVivante('question'); const a = partieVivante('final'); Date.now = () => d + 599000; const b = partieVivante('final'); Date.now = () => d + 601000; const c = partieVivante('final'); Date.now = D; return a && b && !c; }));
  const vieux = await page('/jouer', () => Object.defineProperty(navigator, 'wakeLock', { value: undefined }));
  dire('navigateur sans cette fonction : le jeu s\'affiche', await vieux.evaluate(() => !!vue.innerHTML));
  dire('aucune erreur de page ' + erreurs.slice(0, 3), !erreurs.length);
  await b.close(); process.exit(rate ? 1 : 0);
})();
