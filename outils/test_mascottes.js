// Le Bébé, le Chat et le Chien : un seul tour de parole pour tous (ecran.html, « le Bébé, le Chat, le Chien »).
// Usage : node outils/test_mascottes.js   (sans navigateur : le vrai code d'ecran.html, avec une fausse horloge)
// Demande du propriétaire : jamais plusieurs en même temps ni à la suite, une intervention au plus par pause, et pas plus souvent
// quand ils sont trois que quand il est seul.
const fs = require('fs'), path = require('path'), vm = require('vm'), assert = require('assert');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'ecran.html'), 'utf8');
const code = html.slice(html.indexOf('// ───────── le Bébé, le Chat, le Chien'), html.indexOf('// ───────── préchargement ciblé des voix'));
assert(code.length > 1000, 'section introuvable');

function partie(avatars, nPauses, parleJusqua) {   // joue un accueil de 3 minutes, nPauses pauses de 9 s, un écran final de 3 minutes
  const h = { t: 1000 }, cris = [], dits = [], attente = [], phase = { nom: '', n: 0, t0: 0 };
  const el = { style: {}, set className(v) {}, set innerHTML(v) {} };
  const c = {
    AV_BEBE: 20, AV_CHAT: 25, AV_CHIEN: 26, Math, innerWidth: 1280, innerHeight: 720, avec3D: true, etat: null, cle: '', console,
    performance: { now: () => h.t }, document: { getElementById: () => el, body: { classList: { contains: () => true } } },
    requestAnimationFrame: f => attente.push([h.t + 30, f]), setTimeout: (f, d) => attente.push([h.t + d, f]), setInterval: f => { c.tic = f; },
    P: { boucheDe: () => ({ x: 0.5, y: 0.5, k: 0.1 }), crier: (id, d) => cris.push({ id, t: h.t, d, phase: phase.nom, n: phase.n }) },
    Son: { actif: true, parle: () => h.t < phase.t0 + parleJusqua, silence: () => 9, jouer: () => 1.5 },
    maintenant: () => h.t, finAntenne: 0,
    dire: r => dits.push({ r, t: h.t, phase: phase.nom, n: phase.n }),
  };
  vm.createContext(c); vm.runInContext(code, c);
  const joueurs = avatars.map((a, i) => ({ id: i + 1, avatar: a }));
  const jouer = (nom, duree) => {
    phase.nom = nom; phase.n++; phase.t0 = h.t; c.cle = nom + phase.n; c.etat = { phase: nom, debut: h.t, joueurs };
    for (const fin = h.t + duree * 1000; h.t < fin; h.t += 50) {
      attente.splice(0).forEach(x => { if (x[0] <= h.t) x[1](); else attente.push(x); });
      if (h.t % 250 === 0) c.tic();
    }
  };
  jouer('lobby', 180);
  for (let i = 0; i < nPauses; i++) { jouer('question', 60); jouer('pause', 9); }
  jouer('final', 180);
  return { cris, dits };
}

const taux = {};
[['seul', [20, 1]], ['chat et chien', [25, 26, 3]], ['tous les trois', [20, 25, 26, 5]]].forEach(([nom, av]) => {
  let enPause = 0, reactions = 0, total = 0, pauses = 0;
  for (let k = 0; k < 150; k++) {
    const { cris, dits } = partie(av, 5, 2000);
    cris.forEach((x, i) => {
      const y = cris[i + 1]; if (!y) return;
      assert(y.t - x.t > (x.d + 5) * 1000, nom + ' : deux cris trop proches (' + (y.t - x.t) + ' ms)');
      if (av.length > 2) assert(x.id !== y.id, nom + ' : le même deux fois de suite');
    });
    assert(cris.every(x => x.phase !== 'question'), 'jamais pendant une question');
    const p = cris.filter(x => x.phase === 'pause').map(x => x.n);
    assert(new Set(p).size === p.length, 'une seule intervention par pause');
    p.forEach(n => assert(!p.includes(n + 2), 'jamais à deux pauses de suite'));
    ['lobby', 'final'].forEach(e => assert(cris.filter(x => x.phase === e).length <= 4, e + ' : trop bavards'));
    assert(dits.filter(x => x.r === 'chatchien').length <= (av.includes(25) && av.includes(26) ? 1 : 0), 'la remarque spéciale, une fois au plus');
    enPause += p.length; pauses += 5; reactions += dits.length; total += cris.length;
    if (av.length > 2) av.slice(0, -1).forEach((a, i) => assert(cris.some(x => x.id === i + 1), nom + ' : chacun son tour'));
  }
  taux[nom] = enPause / pauses;
  assert(Math.abs(reactions / total - 0.5) < 0.1, 'Jean-Mi réagit une fois sur deux : ' + reactions / total);
  console.log(nom + ' : ' + (enPause / 150).toFixed(1) + ' intervention(s) en pause par partie de 6 manches, Jean-Mi réagit à ' + Math.round(100 * reactions / total) + ' % : ok');
});
const v = Object.values(taux);
assert(Math.max(...v) - Math.min(...v) < 0.08, 'pas plus souvent quand ils sont trois');
assert(v.every(x => x > 0.35 && x < 0.65), 'environ une pause sur deux');
assert(partie([1, 2, 3], 5, 0).cris.length === 0);
console.log('Un seul à la fois : tout est bon.');
