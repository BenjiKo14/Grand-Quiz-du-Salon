// La bouche de Jean-Mi suit-elle sa voix ? Lance une partie, puis compare pendant une minute et demie (générique et premières questions) ce qui
// s'entend (Son.levres) et ce qui se voit (Plateau.bouche). Échoue si elle bouge dans un silence ou pendant la voix off,
// ou si elle reste fermée quand il parle. Sur les écrans de question, la 3D est masquée : c'est la petite tête dessinée (bouche2D) qui compte.
// Usage : QUIZ_PORT=8150 python server.py --sans-navigateur --sans-memoire, puis node outils/test_bouche.js (CHROMIUM au besoin).
const { chromium } = require('playwright-core');
(async () => {
  const U = 'http://localhost:' + (process.env.QUIZ_PORT || 8150);
  const b = await chromium.launch({ executablePath: process.env.CHROMIUM || undefined, args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--autoplay-policy=no-user-gesture-required'] });
  const tv = await b.newPage({ viewport: { width: 960, height: 540 } }), erreurs = [];
  tv.on('pageerror', e => erreurs.push(e.message)); tv.on('console', m => { if (m.type() === 'error') erreurs.push(m.text()); });
  await tv.goto(U + '/'); await tv.waitForFunction(() => typeof etat !== 'undefined' && etat && etat.phase === 'lobby');
  for (const [nom, avatar] of [['Camille', 3], ['Lulu', 0]]) await fetch(U + '/api/rejoindre', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ nom, avatar }) });
  await tv.waitForTimeout(3000); await tv.mouse.click(5, 5); await tv.click('#go');
  const r = await tv.evaluate(async () => {
    const L = [], t0 = performance.now(), n0 = P.infos().images; let silence = 0, avant = t0;
    while (performance.now() - t0 < 90000) {
      await new Promise(x => requestAnimationFrame(x)); const n = performance.now();
      const l = P.h.levres(), o = l ? l.o : 0; silence = o > 0.02 ? 0 : silence + n - avant; avant = n;
      L.push([o, P.bouche, silence, +!!Son.levres(), +(document.getElementById('bulle').textContent.indexOf('voix off') >= 0), +Son.parle(), +document.body.classList.contains('plateau'), +(bouche2D !== '' && bouche2D.indexOf('M37 ') !== 0)]);
    }
    return { L, dessinees: P.infos().images - n0, son: Son.actif, infos: P.infos() };
  });
  await b.close();
  const moy = a => a.length ? a.reduce((x, y) => x + y[1], 0) / a.length : -1, L = r.L.filter(x => x[6]), D = r.L.filter(x => !x[6]);
  const muet = L.filter(x => x[2] > 250), fort = L.filter(x => x[0] > 0.5), off = L.filter(x => x[4] && !x[3] && x[5] && x[2] > 250);
  console.log('son actif :', r.son, '|', (r.dessinees / 90).toFixed(1), 'images 3D/s |', JSON.stringify(r.infos));
  console.log('silence :', muet.length, 'images, bouche au plus', Math.max(0, ...muet.map(x => x[1])).toFixed(3));
  console.log('voix off :', off.length, 'images, bouche au plus', Math.max(0, ...off.map(x => x[1])).toFixed(3));
  console.log('il parle fort :', fort.length, 'images, bouche en moyenne', moy(fort).toFixed(2));
  // La tête dessinée n'est mise à jour que toutes les 33 ms : on juge les silences installés, et la part du temps où elle s'ouvre.
  const muet2 = D.filter(x => x[2] > 250), fort2 = D.filter(x => x[0] > 0.5), ouv = a => a.filter(x => x[7]).length;
  console.log('tête dessinée :', muet2.length, 'images de silence dont', ouv(muet2), 'bouche ouverte |', fort2.length, 'images fortes dont', ouv(fort2), 'bouche ouverte');
  console.log('erreurs :', erreurs.length ? erreurs.slice(0, 5) : 0);
  const ok = r.son && muet.length > 50 && fort.length > 50 && off.length > 5 && muet.every(x => x[1] < 0.1) && moy(fort) > 0.4 && !ouv(muet2) && fort2.length > 50 && ouv(fort2) > fort2.length * 0.8 && !erreurs.length;
  console.log(ok ? 'OK' : 'ÉCHEC'); process.exit(ok ? 0 : 1);
})();
