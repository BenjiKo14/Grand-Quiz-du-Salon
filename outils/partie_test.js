const { chromium, devices } = require('playwright');
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const errs = [], U = 'http://localhost:8138';
  const tv = await b.newPage({ viewport: { width: 1280, height: 720 } });
  tv.on('pageerror', e => errs.push('TV ' + e.message));
  await tv.goto(U + '/');
  const phones = [];
  for (const nom of ['Lulu', 'Tonton Marc', 'Zoé', 'Mamie Jo']) {
    const ctx = await b.newContext({ ...devices['iPhone 13'] });
    const p = await ctx.newPage(); p.on('pageerror', e => errs.push(nom + ' ' + e.message));
    await p.goto(U + '/jouer'); await p.fill('#nom', nom); await p.click('#f > button'); phones.push(p);
  }
  await tv.waitForTimeout(1500); await tv.screenshot({ path: 'cfg-lobby.png' }); await tv.click('.presets button[data-m="4"]'); await tv.waitForTimeout(800); await tv.screenshot({ path: 'cfg-lobby2.png' });
  const etat = async () => (await (await fetch(U + '/api/etat')).json());
  const seen = {}, vus = new Set(), log = [];
  const mensonges = ['Un fromage', 'Le maire', 'Des chaussettes', 'Un perroquet'];
  let parties = 0, tours = 0;
  await phones[0].click('#go');
  while (tours++ < 4000 && parties < 1) {
    const e = await etat();
    const type = e.manche ? e.manche.type : '';
    const k = e.phase + '-' + type;
    if (e.phase === 'intro') vus.add(type);
    for (let i = 0; i < phones.length; i++) {
      const p = phones[i];
      try {
        if (i === 3 && e.phase === 'question' && type === 'pesee' && e.manche.i_q === 2) continue;
        const val = await p.$('#val');
        if (val) {
          const mode = await val.getAttribute('inputmode');
          await val.fill(mode ? String([10, 200, 3000, 50000][i]) : mensonges[i]);
          await p.click('#f button');
        } else {
          const bs = await p.$$('.choix button:not([disabled])');
          if (bs.length) await bs[Math.floor(Math.random() * bs.length)].click();
        }
      } catch (x) {}
    }
    const late = e.phase === 'reveal' && type === 'pesee' ? e.maintenant > e.resultat.t_verdict + 0.2 : e.maintenant > e.debut + (e.fin - e.debut) * 0.5;
    if (!seen[k] && late) {
      seen[k] = 1; await tv.waitForTimeout(250);
      await tv.screenshot({ path: 'tv-' + k + '.png' });
      await phones[1].screenshot({ path: 'ph-' + k + '.png' });
      if (e.phase === 'reveal') log.push(k + ' gains ' + JSON.stringify(e.resultat.gains));
    }
    if (e.phase === 'final') {
      parties++; log.push('FINAL ' + e.classement.map(i => { const j = e.joueurs.find(x => x.id === i); return j.nom + ':' + j.points; }).join(' ') + ' | manches vues: ' + [...vus].join(','));
      await tv.waitForTimeout(500); if (!seen.fin) { seen.fin = 1; await tv.screenshot({ path: 'tv-final.png' }); }
      await phones[0].click('#re'); await tv.waitForTimeout(700); await phones[0].click('#go');
    }
    await tv.waitForTimeout(120);
  }
  console.log(log.join('\n')); console.log(errs.join('\n') || 'no page errors');
  await b.close();
})();
