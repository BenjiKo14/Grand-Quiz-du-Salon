const { chromium, devices } = require('playwright');
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const errs = [], U = 'http://localhost:8139';
  const ctx = await b.newContext({ viewport: { width: 1280, height: 720 }, recordVideo: { dir: 'video', size: { width: 1280, height: 720 } } });
  const page = await ctx.newPage(); page.on('pageerror', e => errs.push('DEMO ' + e.message));
  const t0 = Date.now();
  await page.goto(U + '/demo'); await page.waitForTimeout(3500);
  const tel = page.frames().find(f => f.url().includes('/jouer'));
  await tel.waitForSelector('#nom'); await tel.type('#nom', 'Camille', { delay: 140 });
  await page.waitForTimeout(500); await tel.click('.avatars button[data-a="3"]'); await page.waitForTimeout(700);
  await tel.click('.avatars button[data-a="5"]'); await page.waitForTimeout(900); await tel.click('#f > button');
  const joueurs = [tel];
  for (const [nom, av] of [['Lulu', 0], ['Tonton Marc', 1], ['Zoé', 4]]) {
    const c = await b.newContext({ ...devices['iPhone 13'] }); const p = await c.newPage();
    await p.goto(U + '/jouer'); await p.waitForSelector('#nom'); await p.fill('#nom', nom);
    await p.click('.avatars button[data-a="' + av + '"]'); await p.waitForTimeout(150); await p.click('#f > button');
    joueurs.push(p); await page.waitForTimeout(1600);
  }
  await page.waitForTimeout(2500); await page.request.post(U + '/api/lancer');
  const etat = async () => (await (await fetch(U + '/api/etat')).json());
  const du = {}, mensonges = ['Un grille-pain', 'Son beau-frère', 'Des moules-frites', 'Un yaourt nature'], estim = [[40, 300, 1800, 9000], [120, 75, 2500, 600]];
  let fin = 0, tours = 0;
  while (tours++ < 3000) {
    const e = await etat(), m = e.manche || {}, now = Date.now();
    if (e.phase === 'final') { if (!fin) fin = now; if (now - fin > 32000) break; }
    for (let i = 0; i < joueurs.length; i++) {
      const k = [i, e.phase, m.numero, m.i_q, e.vote ? e.vote.numero : ''].join('-');
      if (!du[k]) du[k] = now + 2200 + Math.random() * (e.phase === 'ecrire' ? 7000 : 4500) + (i === 0 ? 1200 : 0);
      if (now < du[k] || !['vote', 'theme', 'ecrire', 'question'].includes(e.phase)) continue;
      const p = joueurs[i];
      try {
        const val = await p.$('#val');
        if (val) {
          const mode = await val.getAttribute('inputmode');
          const texte = mode ? String(estim[Math.floor(Math.random() * 2)][i]) : mensonges[i];
          if (i === 0) await val.type(texte, { delay: 110 }); else await val.fill(texte);
          await p.click('#f button');
        } else {
          const bs = await p.$$('.choix button:not([disabled])');
          if (bs.length) {
            let cible = bs[Math.floor(Math.random() * bs.length)];
            if (e.phase === 'vote') for (const voulu of ['Menteur', 'Qui dans']) { let ok = false; for (const x of bs) if ((await x.textContent()).includes(voulu)) { cible = x; ok = true; break; } if (ok) break; }
            await cible.click();
          }
        }
        du[k] = now + 1e9;
      } catch (x) {}
    }
    await page.waitForTimeout(250);
  }
  const duree = (Date.now() - t0) / 1000;
  await ctx.close(); await b.close();
  console.log('durée', duree.toFixed(0), 's'); console.log(errs.join('\n') || 'no errors');
})();
