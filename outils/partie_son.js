// Joue une partie courte avec 4 téléphones robots, à vitesse réelle, et contrôle le son sans l'écouter :
// répliques coupées, chevauchements, silences de voix par phase, répétitions, fichiers introuvables.
//
// Usage : node outils/partie_son.js
// Serveur à lancer avant, par exemple : QUIZ_PORT=8143 QUIZ_N_MAX=2 python server.py --sans-navigateur --sans-memoire
// Les robots jouent comme de vrais joueurs : pavé numérique de La Pesée (#okNb), mensonge (#val), boutons de choix.
// Variables : JOUEURS (2 à 6, défaut 4), PRESET (bouton de durée, défaut 4), QUIZ_PORT, CHROMIUM (chemin de chrome.exe), LOGICIEL=1 (rendu 3D logiciel),
//             SANS_3D=1 (WebGL coupé), SANS_SON=1 (ne clique pas sur « Activer le son »), IMAGES=dossier.
const { chromium, devices } = require('playwright-core');
const fs = require('fs'), path = require('path');

(async () => {
  const U = 'http://localhost:' + (process.env.QUIZ_PORT || 8143);
  const gl = process.env.SANS_3D ? ['--disable-gpu', '--disable-3d-apis'] : process.env.LOGICIEL ? ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] : ['--use-angle=d3d11', '--enable-gpu'];
  const b = await chromium.launch({ executablePath: process.env.CHROMIUM || undefined, args: [...gl, '--ignore-gpu-blocklist'] });
  const tv = await b.newPage({ viewport: { width: 1280, height: 720 } });
  const erreurs = [], introuvables = [], phases = [], sousTitres = [];
  tv.on('pageerror', e => erreurs.push(e.message));
  tv.on('console', m => { if (m.type() === 'error') erreurs.push('console : ' + m.text()); });
  tv.on('response', r => { if (r.status() >= 400) introuvables.push(r.status() + ' ' + r.url().replace(U, '')); });
  await tv.addInitScript(() => {
    window.__sons = [];
    const A = window.Audio;
    window.Audio = function (src) {
      const a = new A(src), e = { src: String(src) }; let prec = 0;
      window.__sons.push(e);
      a.addEventListener('playing', () => { if (!e.debut) e.debut = Date.now(); });
      a.addEventListener('ended', () => { e.fin = Date.now(); });
      a.addEventListener('pause', () => { e.duree = a.duration; if (a.currentTime < a.duration - 0.2) { e.coupe = Date.now(); e.pos = a.currentTime; } });
      a.addEventListener('timeupdate', () => { if (a.currentTime < prec - 1) e.boucles = (e.boucles || 0) + 1; prec = a.currentTime; e.duree = a.duration; });
      a.addEventListener('error', () => { e.erreur = 1; });
      return a;
    };
  });
  await tv.goto(U + '/');
  await tv.waitForFunction(() => typeof etat !== 'undefined' && etat && etat.phase === 'lobby');
  console.log('3D :', await tv.evaluate(() => avec3D));
  if (process.env.SANS_SON) await tv.evaluate(() => reglerSon(false)); else await tv.click('#son');
  await tv.click('.presets button[data-m="' + (process.env.PRESET || '4') + '"]');
  const tels = [], NJ = Math.max(2, Math.min(6, +process.env.JOUEURS || 4));
  for (const [nom, av] of [['Camille', 3], ['Lulu', 0], ['Tonton Marc', 1], ['Zoé', 4], ['Nadia', 2], ['Hugo', 5]].slice(0, NJ)) {
    const p = await (await b.newContext({ ...devices['iPhone 13'] })).newPage();
    p.on('pageerror', e => erreurs.push(nom + ' : ' + e.message));
    await p.goto(U + '/jouer'); await p.fill('#nom', nom); await p.click('.avatars button[data-a="' + av + '"]'); await p.waitForTimeout(100); await p.click('#f > button');
    tels.push(p); await tv.waitForTimeout(1500);
  }
  await tv.waitForTimeout(3000); await tv.click('#go');

  const etat = async () => (await (await fetch(U + '/api/etat')).json());
  const mensonges = ['Les fromages', 'Le maire', 'Les chaussettes', 'Un perroquet', 'Les nuages', 'Le vent'], du = {}, vues = {}, actes = {}, recus = {};
  let phase = '', dit = '', tours = 0, fin = 0;
  while (tours++ < 20000) {
    const e = await etat(), m = e.manche || {}, now = Date.now(), type = m.type || '';
    const ecran = [e.phase, type, m.numero, m.i_q].join('-');
    if (ecran !== phase) { phase = ecran; phases.push({ t: now, phase: e.phase, type, ecran }); }
    const s = await tv.evaluate(() => document.getElementById('dit').textContent);
    if (s !== dit) { dit = s; sousTitres.push({ t: now, texte: s }); }
    const depuis = now - phases[phases.length - 1].t, vue = e.phase + '-' + type + (e.phase === 'ouverture' ? '-' + Math.floor(depuis / 6000) : e.phase === 'intro' && depuis < 9000 ? '-' + Math.floor(depuis / 2500) : '');
    if (process.env.IMAGES && !vues[vue] && (depuis > 2500 || e.phase === 'intro' || e.phase === 'ouverture')) {
      vues[vue] = 1; fs.mkdirSync(process.env.IMAGES, { recursive: true });
      await tv.screenshot({ path: path.join(process.env.IMAGES, vue + '.jpg'), type: 'jpeg', quality: 70 });
    }
    if (e.phase === 'final') { fin = fin || now; if (now - fin > 12000) break; }
    for (let i = 0; i < tels.length; i++) {
      if (!['vote', 'theme', 'ecrire', 'question', 'pause'].includes(e.phase) || (e.phase === 'vote' && process.env.SANS_VOTE)) continue;   // SANS_VOTE : égalité garantie
      const k = i + '>' + ecran;
      // chacun répond à son rythme ; le dernier joueur laisse parfois filer une question
      if (!du[k]) du[k] = now + (e.phase === 'pause' ? 2000 + i * 1200 : i === tels.length - 1 && Math.random() < 0.3 ? 1e9 : 2500 + Math.random() * (e.phase === 'ecrire' ? 20000 : 13000) + i * 1500);
      if (now < du[k]) continue;
      try {
        const p = tels[i];
        if (e.phase === 'pause') { const c = await p.$('#continuer'); if (c) await c.click(); }
        else if (await p.$('.pave')) {
          for (const c of String([10, 200, 3000, 50000, 7, 99999][i])) await p.click('.pave button[data-k="' + c + '"]');
          await p.click('#okNb');
        } else if (await p.$('#val')) { await p.fill('#val', mensonges[i].slice(0, 12)); await p.click('#f button'); }
        else if (await p.$('.rangee')) {   // Chronologie express : les 4 éléments un par un, au hasard, puis « Valider »
          for (let n = 0; n < 4; n++) { const bs = await p.$$('.choix button'); if (bs.length) await bs[Math.floor(Math.random() * bs.length)].click(); }
          await p.click('#okChrono');
        }
        else { const bs = await p.$$('.choix button:not([disabled])'); if (bs.length) await bs[Math.floor(Math.random() * bs.length)].click(); }
        du[k] = now + 1e9; actes[ecran] = (actes[ecran] || 0) + 1;
      } catch (x) { erreurs.push('robot ' + i + ' sur ' + ecran + ' : ' + String(x.message).slice(0, 90)); }
    }
    if (['vote', 'ecrire', 'question'].includes(e.phase)) recus[ecran] = Math.max(recus[ecran] || 0, e.joueurs.filter(j => j.a_repondu).length);
    await tv.waitForTimeout(200);
  }
  // Chaque geste d'un robot doit être arrivé au serveur (pavé numérique, mensonge, choix).
  Object.keys(actes).forEach(k => { if (!/^(theme|pause)/.test(k) && (recus[k] || 0) < actes[k]) erreurs.push('réponses perdues sur ' + k + ' : ' + actes[k] + ' envoyées, ' + (recus[k] || 0) + ' reçues'); });
  console.log('Réponses des robots reçues par le serveur : ' + Object.keys(actes).map(k => k + ' ' + (recus[k] || 0) + '/' + actes[k]).join(', '));
  const sons = await tv.evaluate(() => window.__sons), tFin = Date.now();
  await b.close();

  // ───────── bilan ─────────
  const t0 = phases[0].t, s = t => ((t - t0) / 1000).toFixed(1).padStart(6);
  const nom = x => x.src.replace(/^.*\/web\//, '').replace('.mp3', '');
  const voix = sons.filter(x => x.src.includes('/voix/') && x.debut).sort((a, b) => a.debut - b.debut);
  voix.forEach(v => { v.arret = v.fin || v.coupe || tFin; });
  console.log('\nPartie de ' + ((tFin - t0) / 1000).toFixed(0) + ' s, ' + phases.length + ' écrans, ' + sousTitres.length + ' sous-titres, ' + sons.length + ' sons créés.');
  console.log('Voix : ' + voix.length + ' répliques, ' + (voix.reduce((a, v) => a + (v.arret - v.debut), 0) / 1000).toFixed(0) + ' s de parole.');
  const coupees = voix.filter(v => v.coupe);
  console.log('Répliques coupées avant la fin : ' + coupees.length);
  coupees.forEach(v => console.log('   ' + s(v.debut) + ' ' + nom(v) + ' coupée à ' + v.pos.toFixed(1) + ' / ' + (v.duree || 0).toFixed(1) + ' s'));
  let chev = 0;
  for (let i = 1; i < voix.length; i++) if (voix[i].debut < voix[i - 1].arret - 250) { chev++; console.log('   chevauchement ' + s(voix[i].debut) + ' ' + nom(voix[i - 1]) + ' / ' + nom(voix[i])); }
  console.log('Chevauchements de voix : ' + chev);
  const compte = {}; voix.forEach(v => { compte[nom(v)] = (compte[nom(v)] || 0) + 1; });
  const rep = Object.entries(compte).filter(x => x[1] > 1);
  console.log('Répliques entendues plusieurs fois : ' + (rep.map(x => x[0] + ' ×' + x[1]).join(', ') || 'aucune'));
  console.log('\nPlus long silence de voix par type d\'écran (s) :');
  const silences = {};
  phases.forEach((p, i) => {
    const a = p.t, z = i + 1 < phases.length ? phases[i + 1].t : tFin; let curseur = a, maxi = 0;
    voix.filter(v => v.arret > a && v.debut < z).forEach(v => { maxi = Math.max(maxi, v.debut - curseur); curseur = Math.max(curseur, v.arret); });
    maxi = Math.max(maxi, z - curseur) / 1000;
    const k = p.phase + (p.type ? ' ' + p.type : ''); silences[k] = silences[k] || { n: 0, max: 0, duree: 0 };
    silences[k].n++; silences[k].max = Math.max(silences[k].max, maxi); silences[k].duree += (z - a) / 1000;
  });
  console.log('\nDurée totale : ' + ((tFin - t0) / 60000).toFixed(1) + ' min. Phases traversées, dans l\'ordre (durée moyenne en s) :');
  const ordre = [], moy = {};
  phases.forEach((p, i) => { const z = i + 1 < phases.length ? phases[i + 1].t : tFin, k = p.phase; (moy[k] = moy[k] || []).push((z - p.t) / 1000); if (!ordre.includes(k)) ordre.push(k); });
  console.log('   ' + ordre.map(k => k + ' ' + (moy[k].reduce((a, b) => a + b, 0) / moy[k].length).toFixed(1) + ' (×' + moy[k].length + ')').join(' → '));
  Object.entries(silences).forEach(([k, v]) => console.log('   ' + k.padEnd(18) + ' ' + v.n + ' écran(s), durée moyenne ' + (v.duree / v.n).toFixed(0).padStart(3) + ' s, silence maxi ' + v.max.toFixed(1)));
  const musiques = sons.filter(x => x.src.includes('musique_') || x.src.includes('brouhaha'));
  console.log('\nMusiques : ' + musiques.filter(x => x.debut).map(x => nom(x).replace('sons/', '') + '@' + s(x.debut).trim() + (x.boucles ? ' (' + x.boucles + ' boucle(s))' : '')).join(', '));
  const effets = {}; sons.filter(x => x.src.includes('/sons/') && !musiques.includes(x) && x.debut).forEach(x => { const k = nom(x).replace('sons/', '').replace(/_\d+$/, ''); effets[k] = (effets[k] || 0) + 1; });
  console.log('Effets joués : ' + (Object.entries(effets).map(x => x[0] + ' ×' + x[1]).join(', ') || 'aucun'));
  console.log('Sons jamais démarrés : ' + sons.filter(x => !x.debut).length + ' ; en erreur : ' + sons.filter(x => x.erreur).length);
  console.log('Requêtes en échec : ' + (introuvables.join(', ') || 'aucune'));
  console.log('Erreurs de page : ' + (erreurs.join(' | ') || 'aucune'));
  if (process.env.JOURNAL) fs.writeFileSync(process.env.JOURNAL, JSON.stringify({ phases, voix: voix.map(v => ({ id: nom(v), debut: v.debut - t0, arret: v.arret - t0, coupe: !!v.coupe })), sousTitres }, null, 1));
})().catch(e => { console.error(e); process.exit(1); });
