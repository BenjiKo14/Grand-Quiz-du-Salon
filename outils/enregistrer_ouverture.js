// Filme l'écran télé de la salle d'attente jusqu'à la fin du générique, avec 4 téléphones robots.
// La capture est muette (images JPEG horodatées) ; un journal note quand chaque voix et chaque
// salve d'applaudissements démarre, pour monter la bande-son ensuite (outils/monter_ouverture.py).
//
// Usage : node outils/enregistrer_ouverture.js <dossier de sortie>
// Variables : QUIZ_PORT (port du serveur déjà lancé), CHROMIUM (chemin de chrome.exe),
//             LOGICIEL=1 pour forcer le rendu 3D logiciel, LARGEUR / HAUTEUR.
const { chromium, devices } = require('playwright-core');
const fs = require('fs'), path = require('path');

(async () => {
  const sortie = path.resolve(process.argv[2] || 'essais-voix/capture');
  const U = 'http://localhost:' + (process.env.QUIZ_PORT || 8142);
  const L = +(process.env.LARGEUR || 1920), H = +(process.env.HAUTEUR || 1080);
  // On ne vide que le sous-dossier d'images que ce script écrit lui-même, jamais le dossier donné en argument.
  fs.rmSync(path.join(sortie, 'images'), { recursive: true, force: true }); fs.mkdirSync(path.join(sortie, 'images'), { recursive: true });
  const gl = process.env.LOGICIEL ? ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] : ['--use-angle=d3d11', '--enable-gpu'];
  const b = await chromium.launch({ executablePath: process.env.CHROMIUM || undefined, args: [...gl, '--ignore-gpu-blocklist'] });
  const ctx = await b.newContext({ viewport: { width: L, height: H } });
  const page = await ctx.newPage();
  const journal = [], images = [], erreurs = [];
  const note = (k, d) => journal.push(Object.assign({ k, t: Date.now() / 1000 }, d || {}));
  page.on('pageerror', e => erreurs.push(e.message));
  await page.exposeFunction('__note', (k, d) => note(k, d));
  await page.addInitScript(() => {
    // chaque son au moment où il part vraiment (trace du moteur web/son.js)
    document.addEventListener('DOMContentLoaded', () => { if (typeof Son !== 'undefined') Son.trace = (ev, e) => { if (ev === 'debut') window.__note('voix', { src: e.src }); }; });
  });

  const cdp = await ctx.newCDPSession(page);
  cdp.on('Page.screencastFrame', f => {
    const nom = 'i' + String(images.length).padStart(6, '0') + '.jpg';
    fs.writeFile(path.join(sortie, 'images', nom), Buffer.from(f.data, 'base64'), () => {});
    images.push({ f: nom, t: f.metadata.timestamp });
    cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
  });

  await page.goto(U + '/');
  await page.waitForFunction(() => typeof etat !== 'undefined' && etat && etat.phase === 'lobby');
  await page.evaluate(() => {
    const P = window.Plateau, f = P.applaudir;
    P.applaudir = d => { window.__note('applaudir', { duree: d }); return f(d); };
    window.__gl = (() => { try { const c = document.querySelector('canvas'), g = c.getContext('webgl2') || c.getContext('webgl'); const x = g.getExtension('WEBGL_debug_renderer_info'); return x ? g.getParameter(x.UNMASKED_RENDERER_WEBGL) : 'inconnu'; } catch (e) { return 'erreur'; } })();
  });
  console.log('rendu 3D :', await page.evaluate(() => window.__gl));
  await page.waitForTimeout(600);
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 92, everyNthFrame: 1 });
  note('debut');
  await page.waitForTimeout(1200);
  await page.click('#son'); note('son');
  await page.waitForTimeout(4600);

  // Les joueurs arrivent un par un ; l'attente laisse au présentateur le temps de finir sa réplique.
  const telephones = [];
  for (const [nom, avatar, attente] of [['Camille', 3, 6700], ['Lulu', 0, 4200], ['Tonton Marc', 1, 4000], ['Zoé', 4, 5800]]) {
    const c = await b.newContext({ ...devices['iPhone 13'] }), p = await c.newPage();
    await p.goto(U + '/jouer'); await p.waitForSelector('#nom'); await p.fill('#nom', nom);
    await p.click('.avatars button[data-a="' + avatar + '"]'); await p.waitForTimeout(150); await p.click('#f > button');
    note('arrivee', { nom }); telephones.push(p);
    await page.waitForTimeout(attente);
  }
  await page.click('#go'); note('lancement');

  // Suit les phases et les cartons de candidats jusqu'à la fin du générique.
  let phase = '', carton = '', fin = 0;
  while (!fin || Date.now() < fin) {
    const e = await page.evaluate(() => ({ p: etat.phase, c: document.getElementById('carton').dataset.id || '', debut: etat.debut, f: etat.fin }));
    if (e.p !== phase) { phase = e.p; note('phase', { phase }); if (phase !== 'ouverture' && journal.some(x => x.phase === 'ouverture')) fin = fin || Date.now() + 300; }
    if (e.c !== carton) { carton = e.c; note('carton', { id: carton }); }
    await page.waitForTimeout(80);
  }
  note('fin');
  await cdp.send('Page.stopScreencast');
  await page.waitForTimeout(500);
  fs.writeFileSync(path.join(sortie, 'journal.json'), JSON.stringify({ largeur: L, hauteur: H, images, journal, erreurs }, null, 1));
  await b.close();
  const d = images.length ? images[images.length - 1].t - images[0].t : 0;
  console.log(images.length + ' images en ' + d.toFixed(1) + ' s (' + (images.length / (d || 1)).toFixed(1) + ' i/s)');
  console.log(erreurs.length ? 'erreurs page : ' + erreurs.join(' | ') : 'aucune erreur de page');
})().catch(e => { console.error(e); process.exit(1); });
