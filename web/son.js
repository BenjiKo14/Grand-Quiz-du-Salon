// Le son du show : la voix du présentateur, la musique de fond et les réactions du public.
// Tout est lu depuis des fichiers du serveur du jeu (web/voix/, web/sons/) : rien ne dépend d'internet.
// Tant que le navigateur n'a pas autorisé le son (premier clic), rien ne joue et les sous-titres
// s'affichent tout de suite, comme avant.
//
// Moteur (décembre 2026, pour le jeu en ligne et les navigateurs de télé) :
// - dès que le son est voulu (activer), TOUS les fichiers sont téléchargés en tâche de fond, 4 à la fois, ceux du début
//   de partie d'abord (jauge « Chargement du son… » sur la télé à l'accueil). Un fichier demandé avant d'être arrivé
//   est téléchargé tout de suite, en priorité : le jeu n'attend jamais le préchargement ;
// - un seul AudioContext (Web Audio) pour tout : voix, effets, musiques. Les fichiers restent compressés en mémoire
//   (ArrayBuffer, ~25 Mo) et ne sont décodés qu'au moment de jouer ; les derniers décodés sont gardés (cache LRU borné) ;
// - le contexte n'est repris (resume) que sur un geste : `actif` est vrai seulement quand il tourne vraiment, et
//   `surEtat` prévient l'écran quand cela change ;
// - sans Web Audio : repli sur des éléments <audio>, nourris par les fichiers déjà téléchargés.
'use strict';
const Son = (() => {
  const VOL = { musique: 0.42, sousLaVoix: 0.12, brouhaha: 0.45 };
  const PARALLELE = 4;                 // téléchargements de fond simultanés
  const BUDGET_DECODE = 64e6;          // octets de son décodé gardés en cache (PCM float32 ; le générique seul en fait ~29)
  const T_CHARGEMENT = 12000;          // une voix pas arrivée au bout de 12 s : sous-titre seul
  const RETARD_EFFET = 2500;           // un bruitage qui arrive avec plus de 2,5 s de retard ne sert plus à rien
  const BLANC = 'data:audio/wav;base64,UklGRnQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YVAAAACAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgA==';
  const api = { surDebut: () => {}, surFin: () => {}, surEtat: () => {}, trace: null };
  const maintenant = () => performance.now();
  const borne = v => Math.max(0, Math.min(1, v));
  let voulu = false, voix = {}, sons = {}, nIndex = 0;
  const charger = (url, fn) => fetch(url).then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
    .then(d => { fn(d); nIndex++; prechargement(); })
    .catch(e => console.error('Son : ' + url + ' illisible, le jeu restera muet (' + e.message + ')'));
  // index.json : { identifiant: durée en secondes } (une simple liste d'identifiants est aussi acceptée)
  charger('/web/voix/index.json', d => { voix = Array.isArray(d) ? Object.fromEntries(d.map(i => [i, 4])) : d || {}; });
  charger('/web/sons/index.json', d => { sons = d || {}; });

  // ───────── le contexte audio ─────────
  const AC = window.AudioContext || window.webkitAudioContext;
  let ctx = null, sortie = null, debloque = false, etaitActif = false;
  function contexte() {
    if (ctx || !AC) return ctx;
    try { ctx = new AC(); sortie = ctx.createGain(); sortie.connect(ctx.destination); ctx.onstatechange = changement; }
    catch (e) { ctx = null; console.warn('Son : Web Audio indisponible, repli sur les éléments audio', e && e.message); }
    return ctx;
  }
  const enMarche = () => ctx ? ctx.state === 'running' : debloque;
  function changement() {
    const a = api.actif;
    majJauge();
    if (a === etaitActif) return;
    etaitActif = a;
    try { api.surEtat(a); } catch (e) { console.error(e); }
  }
  // Les navigateurs ne laissent démarrer le son qu'après un geste : on (re)prend le contexte à chaque geste, tant qu'il ne tourne pas.
  function reveiller() {
    if (!voulu) return;
    const c = contexte();
    if (c) { if (c.state !== 'running' && c.resume) { try { c.resume().then(changement, () => {}); } catch (e) {} } return; }
    if (!debloque) { try { new Audio(BLANC).play().then(() => { debloque = true; changement(); }, () => {}); } catch (e) {} }
  }
  ['pointerdown', 'pointerup', 'touchend', 'keydown', 'click'].forEach(t => document.addEventListener(t, reveiller, true));

  // ───────── le préchargement ─────────
  // Clé d'un fichier : 'v:<voix>' ou 's:<son>'.
  const adresse = k => (k[0] === 'v' ? '/web/voix/' : '/web/sons/') + k.slice(2) + '.mp3';
  const octets = {}, enVol = {}, essais = {};
  let aCharger = [], nFond = 0, nUrgents = 0, lance = false;
  const suivis = {};   // fichiers confiés au préchargement (pour la jauge)
  // LA liste des fichiers à précharger, dans l'ordre : c'est la seule fonction à remplacer pour précharger autrement
  // (par exemple seulement la prochaine variante de chaque réplique). Par défaut : tout, ce qui sert dès l'accueil et le
  // générique d'abord, puis les petits effets, les règles et annonces, puis le reste.
  function listeParDefaut() {
    const rang = k => {
      if (k === 's:musique_attente' || k === 's:brouhaha') return 0;
      if (/^s:(ding|applaudissements_court)/.test(k) || /^v:lobby\./.test(k)) return 1;
      if (k === 's:musique_generique') return 2;
      if (/^v:ouverture\./.test(k)) return 3;
      if (k[0] === 's' && k.indexOf('s:musique_') !== 0) return 4;
      if (/^s:musique_(entracte|reflexion)$/.test(k) || /^v:(intro|regle|vote|annonce|question|reveal|commentaire)\./.test(k)) return 5;
      return 6;
    };
    const cles = Object.keys(sons).map(n => 's:' + n).concat(Object.keys(voix).map(i => 'v:' + i));
    return cles.map((k, i) => [rang(k), i, k]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).map(x => x[2]);
  }
  // Ajoute des fichiers au préchargement (clés 'v:<voix>' ou 's:<son>', dans l'ordre voulu) ; appelable plusieurs fois au fil
  // de la partie. `devant` : ils passent avant ce qui attend déjà. Les fichiers déjà là ou déjà demandés sont ignorés.
  // Ce qui n'est pas préchargé reste chargé à la demande, en priorité, au moment de le jouer.
  api.precharger = function (liste, devant) {
    const vus = {}, nouv = (liste || []).filter(k => {
      if (vus[k] || !/^[vs]:/.test(k) || (nIndex >= 2 && (k[0] === 'v' ? voix : sons)[k.slice(2)] === undefined)) return false;   // inconnu des index
      vus[k] = suivis[k] = 1;
      if (octets[k] || enVol[k]) return false;
      if (aCharger.indexOf(k) >= 0) { if (!devant) return false; aCharger.splice(aCharger.indexOf(k), 1); }
      return true;
    });
    aCharger = devant ? nouv.concat(aCharger) : aCharger.concat(nouv);
    majJauge(); pompe();
  };
  // Dès que le son est voulu et les index lus : la liste de départ. Remplaçable (Son.listePrechargement = () => [...]) avant
  // que le son soit activé ; renvoyer [] puis appeler Son.precharger(...) au fil de la partie marche aussi.
  api.listePrechargement = listeParDefaut;
  // Les bruitages et musiques seulement (~6 Mo), dans le même ordre : pour qui précharge les voix lui-même (ecran.html).
  api.listeSons = () => listeParDefaut().filter(k => k[0] === 's');
  function prechargement() {
    if (lance || !voulu || nIndex < 2) return;
    lance = true;
    api.precharger(api.listePrechargement());
  }
  function pompe() {
    // Un fichier demandé pour jouer tout de suite passe avant : pas de nouveau téléchargement de fond pendant ce temps.
    while (voulu && nUrgents === 0 && nFond < PARALLELE && aCharger.length) telecharger(aCharger.shift(), false).catch(() => {});
  }
  // Une voix d'une famille (« prix », « trophee »…) est demandée avant d'être arrivée : les autres variantes de la même
  // famille passent en tête du préchargement, elles vont sûrement suivre.
  function promouvoir(k) {
    if (k[0] !== 'v') return;
    const fam = k.split('.')[0] + '.', devant = aCharger.filter(c => c.indexOf(fam) === 0);
    if (devant.length) aCharger = devant.concat(aCharger.filter(c => c.indexOf(fam) !== 0));
  }
  // → Promise<ArrayBuffer>. `urgent` : il faut le jouer maintenant.
  function telecharger(k, urgent) {
    if (octets[k]) return Promise.resolve(octets[k]);
    if (urgent) promouvoir(k);
    if (enVol[k]) return enVol[k];
    const i = aCharger.indexOf(k);
    if (i >= 0) aCharger.splice(i, 1);
    if (urgent) nUrgents++; else nFond++;
    const fini = () => { delete enVol[k]; if (urgent) nUrgents--; else nFond--; majJauge(); pompe(); };
    const p = enVol[k] = fetch(adresse(k)).then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.arrayBuffer(); })
      .then(b => { octets[k] = b; fini(); return b; }, e => {
        fini();
        // En fond, un échec n'est pas grave : on réessaie plus tard, sans bruit (le fichier sera redemandé s'il faut le jouer).
        if (!urgent && (essais[k] = (essais[k] || 0) + 1) < 3) setTimeout(() => { if (!octets[k] && aCharger.indexOf(k) < 0) { aCharger.push(k); pompe(); } }, 3000);
        throw e;
      });
    return p;
  }

  // ───────── la jauge (télé, à l'accueil seulement) ─────────
  let jaugeVoulue = false, jaugeEl = null;
  function majJauge() {
    let total = 0, faits = 0;
    for (const k in suivis) { total++; if (octets[k] || essais[k] >= 3) faits++; }   // abandonné en fond : compté, la jauge ne reste pas bloquée
    const voir = jaugeVoulue && voulu && total > 0 && faits < total;
    if (!jaugeEl) {
      if (!voir || !document.body) return;
      jaugeEl = document.createElement('div'); jaugeEl.id = 'jaugeSon';
      jaugeEl.style.cssText = 'position:fixed;left:1.2vh;bottom:1.2vh;z-index:40;pointer-events:none;font-size:1.7vh;color:#fff;opacity:.75;' +
        'padding:.5vh 1.2vh;border-radius:99vh;background:rgba(0,0,0,.35);font-family:inherit';
      document.body.appendChild(jaugeEl);
    }
    jaugeEl.style.display = voir ? '' : 'none';
    if (voir) jaugeEl.textContent = 'Chargement du son… ' + Math.floor(100 * faits / total) + ' %';
  }
  api.jauge = oui => { jaugeVoulue = !!oui; majJauge(); };

  // ───────── décodage (Web Audio), cache LRU des sons décodés ─────────
  const decodes = {}, enDecodage = {}, EPINGLES = { 's:tic': 1, 's:ding': 1, 's:bonne': 1 };
  let tailleDecodes = 0, horloge = 0;
  // La forme à rappels marche aussi sur les vieux navigateurs ; decodeAudioData détache son tampon : on lui donne une copie.
  const decoder = b => new Promise((ok, ko) => {
    try { const p = ctx.decodeAudioData(b.slice(0), ok, ko); if (p && p.catch) p.catch(ko); } catch (e) { ko(e); }
  });
  function tampon(k) {   // → Promise<AudioBuffer>
    const d = decodes[k];
    if (d) { d.vu = ++horloge; return Promise.resolve(d.buf); }
    if (enDecodage[k]) return enDecodage[k];
    let t0 = 0;
    return (enDecodage[k] = telecharger(k, true).then(b => { t0 = maintenant(); return decoder(b); }).then(buf => {
      delete enDecodage[k];
      if (api.trace) api.trace('decode', { src: adresse(k), ms: Math.round(maintenant() - t0) });
      const taille = buf.length * buf.numberOfChannels * 4;
      decodes[k] = { buf, taille, vu: ++horloge }; tailleDecodes += taille;
      while (tailleDecodes > BUDGET_DECODE) {   // on oublie les plus anciens (le son en cours reste joué : la source le garde)
        let vieux = null;
        for (const c in decodes) if (c !== k && !EPINGLES[c] && (!vieux || decodes[c].vu < decodes[vieux].vu)) vieux = c;
        if (!vieux) break;
        tailleDecodes -= decodes[vieux].taille; delete decodes[vieux];
      }
      return buf;
    }, e => { delete enDecodage[k]; throw e; }));
  }

  // Décode d'avance quelques fichiers presque sûrs de servir bientôt (le générique à l'accueil, la suite d'une séquence) :
  // le décodage, et non plus le réseau, est ce qui retarde le départ d'un son déjà téléchargé. Deux à la fois au plus.
  let aPreparer = [], nPrep = 0;
  api.preparer = function (cles) {
    if (!ctx) return;
    (cles || []).forEach(k => { if (/^[vs]:/.test(k) && !decodes[k] && aPreparer.indexOf(k) < 0) aPreparer.push(k); });
    aPreparer = aPreparer.slice(-12);   // seulement les plus récentes demandes
    preparerSuite();
  };
  function preparerSuite() {
    while (nPrep < 2 && aPreparer.length) {
      const k = aPreparer.shift();
      if (decodes[k] || (nIndex >= 2 && (k[0] === 'v' ? voix : sons)[k.slice(2)] === undefined)) continue;
      nPrep++;
      const fin = () => { nPrep--; preparerSuite(); };
      tampon(k).then(fin, fin);
    }
  }

  // ───────── lecture d'un fichier ─────────
  // o : { volume, boucle, depart (s), rattraper (ajoute le temps de chargement au départ), genre, avant () → false pour renoncer }.
  // → Promise d'une lecture { duree, position(), volume(v), arreter(fondu), surFin } une fois le son VRAIMENT parti, ou null.
  function lire(k, o) {
    const e = { src: adresse(k), genre: o.genre, pret: !!octets[k] }, demande = maintenant();   // pret : déjà téléchargé
    if (api.trace) api.trace('cree', e);
    const p = ctx ? tampon(k).then(buf => lireTampon(buf, o, e, demande), x => { console.warn('Son : décodage impossible, repli', k, x && (x.name || x.message)); return lireElement(k, o, e, demande); })
      : lireElement(k, o, e, demande);
    return p.then(h => h, x => { e.erreur = 1; throw x; });
  }
  function depart(o, demande, duree) {
    if (!(o.depart > 0)) return 0;
    return Math.max(0, Math.min(o.depart + (o.rattraper ? (maintenant() - demande) / 1000 : 0), duree - 1));
  }
  function partie(e, h, o) { e.debut = Date.now(); e.duree = h.duree; if (api.trace) api.trace('debut', e); }
  // La bouche de Jean-Mi (plateau.js) : le volume de la voix tous les 1/30 s (0 = silence) et une idée de la forme des lèvres
  // (0 = large, 1 = serrées), tirés du son décodé. Calculé une fois, au départ de la réplique.
  function enveloppe(buf) {
    const d = buf.getChannelData(0), pas = Math.floor(buf.sampleRate / 30), n = Math.ceil(d.length / pas), o = new Float32Array(n), f = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      let s = 0, z = 0, k = 0, pr = 0;
      for (let j = i * pas, fin = Math.min(d.length, j + pas); j < fin; j += 3) { const v = d[j]; s += v * v; if (v * pr < 0) z++; pr = v; k++; }
      o[i] = Math.sqrt(s / Math.max(1, k)); f[i] = Math.min(1, z / Math.max(1, k) * 5);
    }
    const ref = o.slice().sort()[Math.floor(n * 0.92)] || 1;   // le haut de la voix ; sous 9 % de ce niveau, c'est un silence
    for (let i = 0; i < n; i++) { const v = (o[i] / ref - 0.09) / 0.8; o[i] = v <= 0 ? 0 : Math.min(1, Math.pow(v, 0.7)); }
    return t => { const x = t * 30, i = Math.floor(x); if (i < 0 || i >= n) return { o: 0, f: 0 }; const u = x - i; return { o: o[i] * (1 - u) + o[Math.min(n - 1, i + 1)] * u, f: f[i] }; };
  }
  // Les questions lues (Clari-Minette) : même volume que Jean-Mi sur le papier (LUFS), mais une voix sourde, 9 dB de moins que lui
  // au-dessus de 1 kHz : elle paraissait faible, surtout sur une télé. On l'éclaircit à la lecture, sans toucher aux 7 464 fichiers.
  const ECLAT = { grave: -4, aigu: 8, gain: 1.33 };   // dB sous 220 Hz, dB au-dessus de 1500 Hz, puis +2,5 dB
  function eclaircir(c, s, vers) {
    const a = c.createBiquadFilter(), b = c.createBiquadFilter(), g = c.createGain();
    a.type = 'lowshelf'; a.frequency.value = 220; a.gain.value = ECLAT.grave;
    b.type = 'highshelf'; b.frequency.value = 1500; b.gain.value = ECLAT.aigu;
    g.gain.value = ECLAT.gain;
    s.connect(a); a.connect(b); b.connect(g); g.connect(vers);
  }
  function lireTampon(buf, o, e, demande) {
    if (o.avant && !o.avant()) return null;
    // Contexte arrêté (navigateur qui bloque, onglet mis en veille) : rien ne sortirait et la fin n'arriverait jamais.
    if (ctx.state !== 'running') { const x = new Error('contexte audio arrêté'); x.name = 'Suspendu'; throw x; }
    const g = ctx.createGain(), s = ctx.createBufferSource();
    g.gain.value = borne(o.volume); g.connect(sortie);
    s.buffer = buf; s.loop = !!o.boucle; if (o.eclat) eclaircir(ctx, s, g); else s.connect(g);
    const off = depart(o, demande, buf.duration), t0 = ctx.currentTime - off;
    let fini = false;
    const h = {
      duree: buf.duration, surFin: null,
      position: () => { const t = ctx.currentTime - t0; return s.loop ? t % buf.duration : Math.min(t, buf.duration); },
      volume: v => { if (!fini) g.gain.value = borne(v); },
      arreter: fondu => {
        if (fini) return; fini = true;
        const pos = h.position(); if (pos < buf.duration - 0.2 || s.loop) { e.coupe = Date.now(); e.pos = pos; }
        if (s.loop) e.boucles = Math.floor((ctx.currentTime - t0) / buf.duration);
        try { const t = ctx.currentTime; if (fondu > 0) { g.gain.setValueAtTime(g.gain.value, t); g.gain.linearRampToValueAtTime(0, t + fondu); } s.stop(t + (fondu || 0)); } catch (x) {}
        setTimeout(() => { try { g.disconnect(); } catch (x) {} }, (fondu || 0) * 1000 + 200);
      },
    };
    s.onended = () => { if (fini) return; fini = true; e.fin = Date.now(); try { g.disconnect(); } catch (x) {} if (h.surFin) h.surFin(); };
    s.start(0, off);
    if (o.genre === 'voix') { try { const v = enveloppe(buf); h.levres = () => v(h.position() - (ctx.outputLatency || 0)); } catch (x) {} }
    partie(e, h, o);
    return h;
  }
  // Repli sans Web Audio : un élément <audio>, sur le fichier déjà téléchargé s'il est là (aucune attente réseau).
  const blobs = {};
  function lireElement(k, o, e, demande) {
    return new Promise((ok, ko) => {
      let src = adresse(k);
      if (octets[k] && window.URL && URL.createObjectURL) { try { src = blobs[k] = blobs[k] || URL.createObjectURL(new Blob([octets[k]], { type: 'audio/mpeg' })); } catch (x) {} }
      if (o.avant && !o.avant()) { ok(null); return; }
      const a = new Audio(src);
      a.loop = !!o.boucle; a.volume = borne(o.volume);
      if (o.depart > 0) a.addEventListener('loadedmetadata', () => { try { a.currentTime = depart(o, demande, a.duration); } catch (x) {} }, { once: true });
      let parti = false, fini = false;
      const h = {
        duree: 0, surFin: null, position: () => a.currentTime, volume: v => { a.volume = borne(v); },
        arreter: () => { if (fini) return; fini = true; if (!a.ended) { e.coupe = Date.now(); e.pos = a.currentTime; } a.pause(); },
      };
      a.onplaying = () => {
        if (parti) return; parti = true;
        if (o.avant && !o.avant()) { fini = true; a.pause(); ok(null); return; }
        h.duree = a.duration || 0; partie(e, h, o); ok(h);
      };
      a.onended = () => { if (fini) return; fini = true; e.fin = Date.now(); if (h.surFin) h.surFin(); };
      a.onerror = () => { if (!parti) ko(new Error('fichier')); else if (!fini) { fini = true; if (h.surFin) h.surFin(); } };
      try { const p = a.play(); if (p && p.catch) p.catch(x => { if (!parti) ko(x); }); } catch (x) { ko(x); }
    });
  }

  // ───────── la voix ─────────
  // Une seule réplique à la fois. Priorités : 3 = à dire absolument (annonces, résultats),
  // 4 = réaction à ce qu'on voit à l'instant (le tableau qui tombe) : coupe toujours la parole.
  // 2 = utile (relances), 1 = commentaire pour meubler (jamais s'il faut couper ou attendre).
  // Les répliques qui attendent forment une file (priorité, puis ordre d'arrivée) : une réplique en attente n'est
  // abandonnée que si l'écran a changé (`valide`), jamais parce qu'une autre a mis du temps à se charger.
  let enCours = null, attente = [], finVoix = 0, numero = 0;
  const reste = () => enCours.h ? Math.max(0, enCours.h.duree - enCours.h.position()) : (voix[enCours.req.id] || 4);
  const valide = r => !r.valide || r.valide();
  function lancer(req) {
    const moi = { req, h: null, entendue: false };
    enCours = moi;
    // Garde-fou : un fichier qui n'arrive pas ne doit pas bloquer la parole ; on retombe sur le sous-titre seul.
    moi.garde = setTimeout(() => terminer(moi, 'lent'), T_CHARGEMENT);
    lire('v:' + req.id, { volume: 1, genre: 'voix', eclat: req.id.indexOf('lues/') === 0, avant: () => enCours === moi && voulu && valide(req) }).then(h => {
      if (enCours !== moi) { if (h) h.arreter(0.05); return; }   // coupée, ou repassée dans la file, pendant le chargement
      if (!h) { terminer(moi, null, true); return; }             // l'écran a changé pendant le chargement : on passe à la suite
      moi.h = h; moi.entendue = true; clearTimeout(moi.garde);
      // Garde-fou : si la lecture cale sans jamais finir, on libère la parole au lieu de bloquer toute la partie.
      moi.garde = setTimeout(() => { if (enCours === moi) { h.arreter(0.05); terminer(moi); } }, ((h.duree || voix[req.id] || 4) + 4) * 1000);
      h.surFin = () => terminer(moi);
      api.surDebut(req);   // le sous-titre apparaît au vrai début du son
    }, x => terminer(moi, (x && (x.name || x.message)) || 'fichier'));
  }
  function terminer(moi, echec, muet) {
    if (enCours !== moi) return;
    clearTimeout(moi.garde);
    enCours = null; finVoix = maintenant();
    if (moi.entendue) api.surFin(moi.req);
    else if (!muet && valide(moi.req)) {
      // Une voix illisible ou trop lente ne doit pas faire disparaître la réplique : on retombe sur le sous-titre seul.
      if (echec === 'lent' || echec === 'Suspendu') console.warn('Son : voix trop lente à charger', moi.req.id); else console.error('Son : voix illisible', moi.req.id, echec || '');
      api.surDebut(moi.req);
    }
    suivante();
  }
  function suivante() {
    while (!enCours && attente.length) { const r = attente.shift(); if (valide(r)) lancer(r); }
  }
  function couper() {
    const m = enCours;
    if (!m) return;
    clearTimeout(m.garde); enCours = null;
    if (m.h) m.h.arreter(0.12);
  }
  function enfiler(req) {
    const i = attente.findIndex(r => r.cle && r.cle === req.cle);
    if (i >= 0) attente[i] = req;   // même famille de réplique : la plus récente remplace l'ancienne, à sa place
    else {
      attente.push(req); attente.sort((a, b) => b.prio - a.prio || a.n - b.n);
      if (attente.length > 4 && attente.pop() === req) return false;
    }
    if (ctx) tampon('v:' + req.id).catch(() => {});   // téléchargée et décodée pendant qu'elle attend
    return true;
  }
  // Demande de dire une réplique. Renvoie false si elle ne sera pas dite à voix haute.
  api.dire = function (req) {
    if (!api.actif || !voix[req.id]) { api.surDebut(req); return false; }
    if (api.trace && !req.n) api.trace('demande', { src: adresse('v:' + req.id), pret: !!octets['v:' + req.id], decode: !!decodes['v:' + req.id] });
    if (!req.n) req.n = ++numero;
    if (enCours && enCours.req.id === req.id) return true;
    if (attente.some(r => r.id === req.id)) return true;
    if (!enCours) { lancer(req); return true; }
    if (req.prio <= 1) return false;
    // Seule une annonce importante coupe la parole, et pas à moins de deux secondes de la fin. Une réplique encore en
    // chargement (pas entendue) n'est pas perdue : elle repasse dans la file, juste derrière l'annonce.
    if (req.prio >= 3 && req.prio > enCours.req.prio) {
      if (!enCours.entendue) { const r = enCours.req; couper(); if (r.prio >= 2) enfiler(r); lancer(req); return true; }
      if (reste() > 1.8 || req.prio >= 4) { couper(); lancer(req); return true; }   // 4 : réaction à ce qu'on voit, tout de suite
    }
    // Un commentaire pour meubler (prio 1) s'efface devant une réplique utile : sinon celle-ci attendrait et l'écran aurait changé.
    if (req.prio >= 2 && enCours.req.prio <= 1 && (!enCours.entendue || reste() > 1.2)) { couper(); lancer(req); return true; }
    return enfiler(req);
  };
  // Un mot du compte (Un, deux, trois… Paillettes !) : il doit tomber à l'instant. Il coupe tout et n'attend rien, ni file ni priorité.
  api.mot = function (req) {
    if (!api.actif || !voix[req.id]) return false;
    attente = []; couper(); lancer(Object.assign({ prio: 4, muetEcran: true }, req)); return true;
  };
  api.parle = () => !!enCours || attente.length > 0;
  // Pour la bouche : { o : ouverture, f : forme } tant que Jean-Mi se fait VRAIMENT entendre, sinon null (chargement, silence,
  // voix off du générique : req.qui). Repli <audio> : pas de son décodé, un mouvement tout fait pendant la lecture.
  api.levres = qui => {   // qui : celle d'une autre voix que Jean-Mi (Clari-Minette)
    if (!enCours || !enCours.h || !enCours.entendue || (enCours.req.qui || '') !== (qui || '')) return null;
    return enCours.h.levres ? enCours.h.levres() : api.levresTypes(enCours.h.position());
  };
  api.levresTypes = t => ({ o: Math.max(0, Math.min(1, Math.sin(t * 9.1) * 0.55 + Math.sin(t * 14.7 + 1) * 0.45 + 0.12)), f: 0.5 + 0.5 * Math.sin(t * 6.3) });
  api.silence = () => enCours || attente.length ? 0 : (maintenant() - finVoix) / 1000;   // secondes sans voix
  api.duree = id => voix[id] || 0;
  api.ajouter = (id, duree) => { voix[id] = duree; };   // une voix hors de index.json (questions lues)
  api.aVoix = id => api.actif && !!voix[id];

  // ───────── les sons ponctuels (public, petits effets) ─────────
  const dernier = {}, muets = {};
  api.jouer = function (nom, volume) {
    if (!api.actif) return;
    let n = nom;
    if (!sons[n]) {   // famille à variantes : applaudissements_court_1, _2… (jamais deux fois de suite la même)
      const v = Object.keys(sons).filter(k => k.indexOf(nom + '_') === 0 && /^\d+$/.test(k.slice(nom.length + 1)));
      if (!v.length) { if (!muets[nom]) { muets[nom] = 1; console.error('Son : effet inconnu', nom); } return; }
      const choix = v.filter(k => k !== dernier[nom]); n = (choix.length ? choix : v)[Math.floor(Math.random() * (choix.length || v.length))];
      dernier[nom] = n;
    }
    const t = maintenant();
    lire('s:' + n, { volume: Math.min(1, volume == null ? 0.8 : volume), genre: 'effet', avant: () => api.actif && maintenant() - t < RETARD_EFFET })
      .catch(e => { if (e && e.name !== 'Suspendu' && !muets[n]) { muets[n] = 1; console.error('Son : effet illisible', n, (e && e.name) || ''); } });
    return sons[n];   // sa durée (s)
  };

  // Les bruits des numéros (voir P.surGag dans ecran.html) : o(type, de, à, début, durée, force) et b(filtre, de, à, début, durée, force).
  let blanc = null;
  const bruitBlanc = () => { if (!blanc) { blanc = ctx.createBuffer(1, Math.floor(ctx.sampleRate * 2), ctx.sampleRate); const d = blanc.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; } return blanc; };
  const NUMEROS_SONS = {
    cape: (o, b) => { b('bandpass', 400, 1800, 0, 0.35, 0.9); b('bandpass', 1500, 300, 0.3, 0.4, 0.7); },
    fumee: (o, b) => { o('sine', 150, 45, 0, 0.3, 0.9); b('lowpass', 1800, 250, 0, 0.8, 1); },
    battement: (o, b) => { for (let i = 0; i < 6; i++) b('lowpass', 700, 200, i * 0.12, 0.09, 1); o('square', 1900, 2500, 0.1, 0.07, 0.07); o('square', 2100, 2700, 0.24, 0.07, 0.07); },
    frole: (o, b) => { b('bandpass', 500, 2600, 0, 0.22, 1); b('bandpass', 2600, 400, 0.2, 0.3, 1); },
    chute: o => o('sine', 1500, 220, 0, 0.5, 0.5),
    scan: o => { [0, 0.22, 0.44, 0.66].forEach((d, i) => o('sine', 1400 + i * 220, 1400 + i * 220, d, 0.1, 0.5)); o('sawtooth', 220, 880, 0, 0.9, 0.08); },
    avale: (o, b) => { o('sine', 420, 90, 0, 0.28, 1); o('sine', 160, 300, 0.3, 0.12, 0.7); b('bandpass', 900, 500, 0.45, 0.07, 1); },
    alarme: (o, b) => { [0, 0.3, 0.6, 0.9].forEach(d => { o('square', 880, 880, d, 0.12, 0.14); o('square', 660, 660, d + 0.14, 0.12, 0.14); }); b('highpass', 3000, 5000, 0.2, 1.5, 0.35); },
    trappe: (o, b) => { b('bandpass', 1200, 700, 0, 0.06, 1); o('triangle', 988, 988, 0.08, 0.3, 0.5); o('triangle', 1319, 1319, 0.18, 0.5, 0.5); },
    tir: o => o('sine', 380, 1100, 0, 0.08, 0.9),
    chuteCoffre: (o, b) => { o('sine', 130, 45, 0, 0.35, 1); b('lowpass', 900, 200, 0, 0.18, 1); [0.05, 0.1, 0.17].forEach((d, i) => o('triangle', 2100 + i * 400, 2100 + i * 400, d, 0.15, 0.2)); },
    siffle: o => o('sine', 1700, 500, 0, 0.3, 0.35),
    clac: (o, b) => { o('sine', 210, 80, 0, 0.12, 1); b('bandpass', 1500, 800, 0, 0.06, 1); },
    cle: (o, b) => { [0, 0.1, 0.2].forEach(d => b('bandpass', 3200, 2600, d, 0.035, 1)); o('triangle', 1760, 1760, 0.28, 0.3, 0.4); },
    croa: (o, b) => { [0, 0.24].forEach(d => { o('sawtooth', 900, 1250, d, 0.09, 0.3); o('sawtooth', 1250, 560, d + 0.09, 0.12, 0.3); b('bandpass', 1800, 1200, d, 0.2, 0.5); }); },
    saut: o => o('sine', 260, 620, 0, 0.16, 0.7),
    bouton: o => { o('triangle', 523, 523, 0, 0.12, 0.6); o('triangle', 784, 784, 0.12, 0.3, 0.6); },
    clic: (o, b) => { b('bandpass', 2000, 1200, 0, 0.04, 1); o('square', 300, 150, 0.02, 0.1, 0.35); },
    monte: o => { o('sine', 180, 900, 0, 2.2, 0.5); o('sine', 183, 1350, 0.1, 2.2, 0.25); },
    boum: (o, b) => { o('sine', 120, 35, 0, 0.5, 1); b('lowpass', 700, 120, 0, 0.35, 1); [0.07, 0.15].forEach(d => o('sine', 110, 45, d, 0.2, 0.7)); },
    cot: o => { [0, 0.16, 0.32].forEach(d => o('sawtooth', 520, 420, d, 0.07, 0.3)); o('sawtooth', 560, 980, 0.5, 0.12, 0.35); o('sawtooth', 980, 600, 0.62, 0.16, 0.3); },
    froufrou: (o, b) => { [0, 0.09, 0.2].forEach(d => b('bandpass', 1600, 700, d, 0.09, 0.8)); },
    tremble: (o, b) => { for (let i = 0; i < 12; i++) o('triangle', 140 + i * 12, 120 + i * 12, i * 0.12, 0.07, 0.3 + i * 0.05); b('lowpass', 150, 400, 0, 1.5, 0.5); },
    crac: (o, b) => { [0, 0.07, 0.19, 0.24].forEach((d, i) => b('highpass', 1800 + i * 500, 2500, d, 0.035, 1)); },
    envol: (o, b) => { o('sine', 300, 2600, 0, 0.9, 0.35); b('bandpass', 500, 3000, 0, 0.6, 0.6); },
    reception: (o, b) => { b('lowpass', 900, 200, 0, 0.16, 1); o('sine', 150, 70, 0, 0.16, 0.8); },
    rayure: (o, b) => { b('bandpass', 900, 3200, 0, 0.12, 1); b('bandpass', 3000, 500, 0.12, 0.2, 1); o('sawtooth', 700, 120, 0.1, 0.2, 0.15); },
    secoue: (o, b) => { for (let i = 0; i < 12; i++) b('highpass', 4000, 6000, i * 0.16, 0.07, i % 2 ? 0.6 : 1); },
    bouchon: (o, b) => { o('sine', 300, 1300, 0, 0.07, 1); b('highpass', 1500, 3500, 0.05, 1.7, 0.55); [0.3, 0.6, 0.9, 1.2, 1.5].forEach((d, i) => o('sine', 2093 + i * 260, 2100 + i * 260, d, 0.3, 0.12)); },
    jet: (o, b) => { b('highpass', 2500, 4000, 0, 1.2, 0.8); },
    scintille: o => { [1568, 2093, 2637, 3136, 3951].forEach((f, i) => o('sine', f, f, i * 0.08, 0.5, 0.3)); },
    ebroue: (o, b) => { for (let i = 0; i < 6; i++) b('bandpass', 2200, 900, i * 0.11, 0.09, 1); [2637, 3136, 2349].forEach((f, i) => o('sine', f, f, 0.15 + i * 0.15, 0.3, 0.2)); },
    bip: o => o('sine', 1047, 1047, 0, 0.13, 0.7),
    declic: (o, b) => { b('bandpass', 3000, 1500, 0, 0.04, 1); b('bandpass', 2200, 1000, 0.09, 0.05, 1); o('sine', 2500, 7000, 0.12, 0.9, 0.06); },
    piou: o => { [0, 0.2, 0.36].forEach(d => { o('sine', 2600, 3700, d, 0.06, 0.45); o('sine', 3700, 2700, d + 0.06, 0.06, 0.45); }); },
  };

  // Deux petits bruits synthétisés (aucun fichier ne convient dans web/sons/) : « verre » (un cadre qui se brise en
  // coulisse : bruit blanc filtré, puis des éclats aigus) et « bonk » (un tableau sur une tête : un son qui tombe).
  // « compte » : une note de xylophone (hauteur : 0, 1, 2… de plus en plus aiguë) ; « demitour » : un coup de théâtre grave.
  api.bruit = function (sorte, volume, hauteur) {
    if (!api.actif || !ctx) return;
    try {
      const t = ctx.currentTime, v = Math.min(1, volume == null ? 0.7 : volume), g = ctx.createGain();
      g.connect(sortie);
      if (sorte === 'compte' || sorte === 'demitour') {
        const grave = sorte === 'demitour', f0 = grave ? 196 : 392 * Math.pow(2, [0, 2, 4, 5, 7, 9, 11, 12][Math.min(7, hauteur || 0)] / 12);
        (grave ? [1, 1.189, 1.414] : [1, 3.93]).forEach((k, i) => {
          const o = ctx.createOscillator(), a = ctx.createGain(), d = grave ? 0.9 : i ? 0.12 : 0.45;
          o.type = grave ? 'sawtooth' : 'sine'; o.frequency.value = f0 * k;
          a.gain.setValueAtTime(grave ? 0.22 : i ? 0.25 : 1, t); a.gain.exponentialRampToValueAtTime(0.001, t + d);
          o.connect(a); a.connect(g); o.start(t); o.stop(t + d + 0.02);
        });
        g.gain.value = v; return;
      }
      // « pouf » : une coupe sort du chapeau (souffle et grelots) ; « attrape » : reçue ; « plop » : un objet surgit ; « pouet » : le canard.
      if (sorte === 'pouf' || sorte === 'attrape' || sorte === 'plop' || sorte === 'pouet') {
        const note = (type, f0, f1, debut, d, k) => { const o = ctx.createOscillator(), a = ctx.createGain(); o.type = type; o.frequency.setValueAtTime(f0, t + debut); o.frequency.exponentialRampToValueAtTime(f1, t + debut + d); a.gain.setValueAtTime(0.0001, t + debut); a.gain.linearRampToValueAtTime(k, t + debut + 0.012); a.gain.exponentialRampToValueAtTime(0.001, t + debut + d); o.connect(a); a.connect(g); o.start(t + debut); o.stop(t + debut + d + 0.02); };
        g.gain.value = v;
        if (sorte === 'pouf') { note('sine', 180, 60, 0, 0.2, 0.9); [1568, 2093, 2637, 3136].forEach((f, i) => note('sine', f, f * 1.01, 0.05 + i * 0.055, 0.3, 0.3)); }
        else if (sorte === 'attrape') { note('triangle', 1319, 1319, 0, 0.35, 0.5); note('sine', 2637, 2637, 0, 0.25, 0.25); }
        else if (sorte === 'plop') note('sine', 260, 950, 0, 0.11, 1);
        else { note('sawtooth', 620, 980, 0, 0.13, 0.35); note('sawtooth', 980, 560, 0.15, 0.2, 0.35); }
        return;
      }
      if (NUMEROS_SONS[sorte]) {   // les numéros du Vampire, du Robot, du Pirate, de l'Astronaute, du Ninja et de la Poule
        g.gain.value = v;
        // o : un son qui glisse de f0 à f1 ; b : un souffle (bruit blanc filtré, de f0 à f1). debut, d : en secondes ; k : force
        const env = (a, debut, d, k) => { a.gain.setValueAtTime(0.0001, t + debut); a.gain.linearRampToValueAtTime(k, t + debut + Math.min(0.015, d / 4)); a.gain.exponentialRampToValueAtTime(0.001, t + debut + d); a.connect(g); };
        const o = (type, f0, f1, debut, d, k) => { const n = ctx.createOscillator(), a = ctx.createGain(); n.type = type; n.frequency.setValueAtTime(f0, t + debut); n.frequency.exponentialRampToValueAtTime(f1, t + debut + d); env(a, debut, d, k); n.connect(a); n.start(t + debut); n.stop(t + debut + d + 0.02); };
        const b = (filtre, f0, f1, debut, d, k) => { const n = ctx.createBufferSource(), f = ctx.createBiquadFilter(), a = ctx.createGain(); n.buffer = bruitBlanc(); f.type = filtre; f.frequency.setValueAtTime(f0, t + debut); f.frequency.exponentialRampToValueAtTime(f1, t + debut + d); env(a, debut, d, k); n.connect(f); f.connect(a); n.start(t + debut, Math.random() * 0.4, d + 0.05); };
        NUMEROS_SONS[sorte](o, b); return;
      }
      if (sorte === 'bonk') {
        const o = ctx.createOscillator(); o.type = 'sine';
        o.frequency.setValueAtTime(520, t); o.frequency.exponentialRampToValueAtTime(110, t + 0.22);
        g.gain.setValueAtTime(v, t); g.gain.exponentialRampToValueAtTime(0.001, t + 0.3);
        o.connect(g); o.start(t); o.stop(t + 0.32);
        return;
      }
      const n = Math.floor(ctx.sampleRate * 0.9), buf = ctx.createBuffer(1, n, ctx.sampleRate), d = buf.getChannelData(0);
      for (let i = 0; i < n; i++) {   // le choc, puis des éclats qui retombent au hasard
        const x = i / ctx.sampleRate, eclat = Math.random() < 0.0009 * Math.exp(-x * 3) ? 1 : 0;
        d[i] = (Math.random() * 2 - 1) * (Math.exp(-x * 18) + 0.25 * Math.exp(-x * 5)) + eclat * (Math.random() * 2 - 1);
      }
      const s = ctx.createBufferSource(), f = ctx.createBiquadFilter();
      f.type = 'highpass'; f.frequency.value = 1800;
      s.buffer = buf; s.connect(f); f.connect(g); g.gain.value = v; s.start(t);
    } catch (e) {}
  };

  // La danse du gagnant : un petit air de bal (original) à 133 à la minute, 16 temps ; api.danse(false) l'arrête net. La musique de fond se tait pendant.
  let bal = null;
  api.danse = function (oui, volume) {
    if (bal) { try { bal.g.gain.cancelScheduledValues(0); bal.g.gain.setValueAtTime(0, ctx.currentTime); bal.g.disconnect(); } catch (e) {} bal = null; }
    if (!oui || !api.actif || !ctx) return;
    try {
      const T = 0.45, t = ctx.currentTime + 0.02, g = ctx.createGain(), hz = n => 440 * Math.pow(2, (n - 69) / 12); g.gain.value = volume == null ? 0.3 : volume; g.connect(sortie); bal = { g, fin: t + 16 * T };
      const n = (type, note, d, l, k) => { const o = ctx.createOscillator(), a = ctx.createGain(); o.type = type; o.frequency.value = hz(note); a.gain.setValueAtTime(0.0001, t + d); a.gain.linearRampToValueAtTime(k, t + d + 0.012); a.gain.exponentialRampToValueAtTime(0.001, t + d + l); o.connect(a); a.connect(g); o.start(t + d); o.stop(t + d + l + 0.02); };
      const AIR = [72, 72, 76, 72, 79, 76, 72, 0, 77, 77, 81, 77, 84, 81, 77, 0, 79, 79, 83, 79, 86, 83, 79, 0, 84, 79, 76, 79, 84, 88, 91, 0], BASSE = [48, 53, 55, 48];
      AIR.forEach((x, i) => { if (x) { n('square', x, i * T / 2, 0.2, 0.22); n('triangle', x + 12, i * T / 2, 0.16, 0.2); } });
      for (let i = 0; i < 16; i++) {                      // pom (basse), tchac (accord et caisse claire)
        const r = BASSE[i >> 2]; n('triangle', i % 2 ? r - 5 : r, i * T, 0.22, 0.9); [16, 19, 24].forEach(q => n('sawtooth', r + q, i * T + T / 2, 0.1, 0.09));
        const s = ctx.createBufferSource(), f = ctx.createBiquadFilter(), a = ctx.createGain(); s.buffer = bruitBlanc(); f.type = 'highpass'; f.frequency.value = i % 2 ? 1500 : 6000; a.gain.setValueAtTime(i % 2 ? 0.4 : 0.15, t + i * T); a.gain.exponentialRampToValueAtTime(0.001, t + i * T + 0.12); s.connect(f); f.connect(a); a.connect(g); s.start(t + i * T, 0, 0.15);
      }
    } catch (e) {}
  };

  // ───────── la musique de fond ─────────
  // Une piste à la fois, enchaînée en fondu ; elle baisse dès que le présentateur parle.
  let piste = null, nomPiste = '', anciennes = [], fond = null;
  api.musique = function (nom, opts) {
    opts = opts || {};
    if (!api.actif || nom === nomPiste) return;
    if (nom && !sons['musique_' + nom]) return;   // index pas encore chargé (ou piste inconnue) : on réessaiera
    nomPiste = nom;
    if (piste) { anciennes.push(piste); piste = null; }
    if (!nom) return;
    const p = piste = { niveau: opts.volume || 1, v: 0, h: null }, boucle = opts.boucle !== false;
    // `depart` + temps de chargement : la fanfare du générique reste calée sur l'image même si le fichier arrive en retard.
    lire('s:musique_' + nom, { volume: 0, boucle, depart: opts.depart, rattraper: true, genre: 'musique', avant: () => piste === p }).then(h => {
      if (!h) return;
      if (piste !== p) { h.arreter(0); return; }
      p.h = h;
      if (!boucle) h.surFin = () => { if (piste === p) { piste = null; if (opts.surFin) opts.surFin(); } };
    }, e => {
      if (piste !== p) return;
      if (e && e.name === 'Suspendu') { piste = null; nomPiste = ''; return; }   // redemandée quand le son reviendra
      console.error('Son : musique illisible', nom, (e && e.name) || ''); piste = null;
      if (!boucle && opts.surFin) opts.surFin();
    });
  };
  api.brouhaha = function (oui) {
    if (!api.actif || !sons.brouhaha || oui === !!fond) return;
    if (!oui) { anciennes.push(fond); fond = null; return; }
    const f = fond = { v: 0, h: null };
    lire('s:brouhaha', { volume: 0, boucle: true, genre: 'musique', avant: () => fond === f }).then(h => {
      if (!h) return;
      if (fond !== f) { h.arreter(0); return; }
      f.h = h;
    }, e => { if (fond === f) fond = null; if (!e || e.name !== 'Suspendu') console.error('Son : brouhaha illisible', e && e.name); });
  };
  setInterval(() => {
    const pas = 0.06;
    if (piste && piste.h) {
      const cible = (bal && ctx.currentTime < bal.fin ? 0 : enCours && enCours.entendue ? VOL.sousLaVoix : VOL.musique) * piste.niveau;
      piste.v += Math.max(-pas, Math.min(pas * 0.5, cible - piste.v)); piste.h.volume(piste.v);
    }
    if (fond && fond.h) { fond.v += Math.max(-pas, Math.min(pas * 0.3, VOL.brouhaha - fond.v)); fond.h.volume(fond.v); }
    anciennes = anciennes.filter(p => {
      if (!p.h) return false;   // jamais partie : elle ne partira pas (avant() le refusera)
      p.v -= pas * 0.7;
      if (p.v <= 0) { p.h.arreter(0); return false; }
      p.h.volume(p.v); return true;
    });
  }, 50);

  // Le son est voulu : le contexte est créé (ou repris si l'on est dans un geste) et le préchargement commence.
  api.activer = () => { voulu = true; contexte(); reveiller(); prechargement(); pompe(); changement(); };
  // Coupe tout : la voix en cours, la musique et le brouhaha s'éteignent en fondu ; les sous-titres continuent seuls.
  api.desactiver = () => {
    voulu = false; attente = []; couper();
    if (piste) { anciennes.push(piste); piste = null; } nomPiste = '';
    if (fond) { anciennes.push(fond); fond = null; }
    changement();
  };
  // Vrai seulement quand le son est voulu ET que le navigateur le laisse vraiment sortir.
  // Pause du jeu : tout le son se tait (voix et musique continuent en silence, le jeu ne les attend pas).
  api.sourdine = oui => { if (sortie && ctx) sortie.gain.setTargetAtTime(oui ? 0 : 1, ctx.currentTime, 0.08); };
  // Pause du jeu : Jean-Mi se tait TOUT DE SUITE (réplique en cours coupée, file vidée) et tout le son baisse à zéro.
  // Pause du jeu : la réplique en cours et la file sont mises de côté, puis redites à la reprise (depuis le début de la
  // phrase) si leur écran est toujours là ; sinon un blanc jusqu'à la fin prévue de l'écran (voix_finie jamais envoyée).
  let gelees = [];
  // Fait taire les répliques dont la clé commence par « prefixe » : celle en cours, celles qui attendent, celles mises de côté par la pause.
  api.taire = prefixe => {
    const garde = r => r.cle.indexOf(prefixe) !== 0;
    attente = attente.filter(garde); gelees = gelees.filter(garde);
    if (enCours && !garde(enCours.req)) { couper(); finVoix = maintenant(); }
  };
  api.figer = oui => {
    api.sourdine(oui);
    if (oui) { gelees = (enCours ? [enCours.req] : []).concat(attente); attente = []; couper(); }
    else { const g = gelees; gelees = []; g.forEach(r => { if (valide(r)) api.dire(r); }); }
  };
  Object.defineProperty(api, 'actif', { get: () => voulu && enMarche() });
  return api;
})();
