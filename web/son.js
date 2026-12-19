// Le son du show : la voix du présentateur, la musique de fond et les réactions du public.
// Tout est lu depuis des fichiers locaux (web/voix/, web/sons/) : rien ne dépend d'internet.
// Tant que personne n'a cliqué sur « Activer le son », rien ne joue et les sous-titres
// s'affichent tout de suite, comme avant.
'use strict';
const Son = (() => {
  const VOL = { musique: 0.42, sousLaVoix: 0.12, brouhaha: 0.45 };
  let actif = false, voix = {}, sons = {};
  const charger = (url, fn) => fetch(url).then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }).then(fn)
    .catch(e => console.error('Son : ' + url + ' illisible, le jeu restera muet (' + e.message + ')'));
  // index.json : { identifiant: durée en secondes } (une simple liste d'identifiants est aussi acceptée)
  charger('/web/voix/index.json', d => { voix = Array.isArray(d) ? Object.fromEntries(d.map(i => [i, 4])) : d || {}; });
  charger('/web/sons/index.json', d => { sons = d || {}; });

  // ───────── la voix ─────────
  // Une seule réplique à la fois. Priorités : 3 = à dire absolument (annonces, résultats),
  // 2 = utile (relances), 1 = commentaire pour meubler (jamais s'il faut couper ou attendre).
  let enCours = null, attente = null, finVoix = 0;
  const api = { surDebut: () => {}, surFin: () => {} };
  function lancer(req) {
    const a = new Audio('/web/voix/' + req.id + '.mp3');
    let entendue = false;
    const fin = echec => {
      if (!enCours || enCours.a !== a) return;
      clearTimeout(enCours.garde);
      enCours = null; finVoix = performance.now();
      // Une voix illisible ne doit pas faire disparaître la réplique : on retombe sur le sous-titre seul.
      if (entendue) api.surFin(req); else { console.error('Son : voix illisible', req.id, echec || ''); api.surDebut(req); }
      if (attente) { const r = attente; attente = null; if (!r.valide || r.valide()) lancer(r); }
    };
    // Garde-fou : si la lecture cale sans jamais finir, on libère la parole au lieu de bloquer toute la partie.
    const garde = setTimeout(() => { if (enCours && enCours.a === a) { a.onended = a.onerror = a.onplaying = null; a.pause(); fin('délai dépassé'); } }, ((voix[req.id] || 4) + 4) * 1000);
    enCours = { req, a, garde };
    a.onended = () => fin(); a.onerror = () => fin('fichier');
    a.onplaying = () => { if (!entendue) { entendue = true; api.surDebut(req); } };
    a.play().catch(e => fin(e && e.name));
  }
  function couper() {
    if (!enCours) return;
    const a = enCours.a; clearTimeout(enCours.garde); enCours = null; a.onended = a.onerror = a.onplaying = null;
    let v = 1; const t = setInterval(() => { v -= 0.25; if (v <= 0) { clearInterval(t); a.pause(); } else a.volume = v; }, 30);
  }
  // Demande de dire une réplique. Renvoie false si elle ne sera pas dite à voix haute.
  api.dire = function (req) {
    if (!actif || !voix[req.id]) { api.surDebut(req); return false; }
    if (enCours && enCours.req.id === req.id) return true;
    if (!enCours) { lancer(req); return true; }
    if (req.prio <= 1) return false;
    const reste = (enCours.a.duration || voix[enCours.req.id] || 4) - enCours.a.currentTime;
    // Seule une annonce importante coupe la parole, et pas à moins de deux secondes de la fin ;
    // sinon la réplique attend son tour (et saute si l'écran a changé entre-temps).
    if (req.prio >= 3 && req.prio > enCours.req.prio && reste > 1.8) { attente = null; couper(); lancer(req); }
    else if (!attente || req.prio >= attente.prio) attente = req;   // une annonce en attente n'est pas chassée par une relance
    else return false;
    return true;
  };
  api.parle = () => !!enCours || !!attente;
  api.silence = () => enCours || attente ? 0 : (performance.now() - finVoix) / 1000;   // secondes sans voix
  api.duree = id => voix[id] || 0;
  api.aVoix = id => actif && !!voix[id];

  // ───────── les sons ponctuels (public, petits effets) ─────────
  const dernier = {}, muets = {};
  api.jouer = function (nom, volume) {
    if (!actif) return;
    let n = nom;
    if (!sons[n]) {   // famille à variantes : applaudissements_court_1, _2… (jamais deux fois de suite la même)
      const v = Object.keys(sons).filter(k => k.indexOf(nom + '_') === 0 && /^\d+$/.test(k.slice(nom.length + 1)));
      if (!v.length) { if (!muets[nom]) { muets[nom] = 1; console.error('Son : effet inconnu', nom); } return; }
      const choix = v.filter(k => k !== dernier[nom]); n = (choix.length ? choix : v)[Math.floor(Math.random() * (choix.length || v.length))];
      dernier[nom] = n;
    }
    const a = new Audio('/web/sons/' + n + '.mp3'); a.volume = Math.min(1, volume == null ? 0.8 : volume);
    a.play().catch(e => { if (!muets[n]) { muets[n] = 1; console.error('Son : effet illisible', n, e && e.name); } });
  };

  // ───────── la musique de fond ─────────
  // Une piste à la fois, enchaînée en fondu ; elle baisse dès que le présentateur parle.
  let piste = null, nomPiste = '', anciennes = [], fond = null;
  api.musique = function (nom, opts) {
    opts = opts || {};
    if (!actif || nom === nomPiste) return;
    if (nom && !sons['musique_' + nom]) return;   // index pas encore chargé (ou piste inconnue) : on réessaiera
    nomPiste = nom;
    if (piste) { anciennes.push(piste); piste = null; }
    if (!nom) return;
    const a = new Audio('/web/sons/musique_' + nom + '.mp3');
    a.loop = opts.boucle !== false; a.volume = 0;
    if (opts.depart > 0) a.addEventListener('loadedmetadata', () => { try { a.currentTime = Math.min(opts.depart, Math.max(0, a.duration - 1)); } catch (e) {} }, { once: true });
    if (!a.loop) a.onended = () => { if (piste && piste.a === a) { piste = null; if (opts.surFin) opts.surFin(); } };
    piste = { a, niveau: opts.volume || 1, v: 0 };
    const rate = e => { if (!piste || piste.a !== a) return; console.error('Son : musique illisible', nom, (e && e.name) || ''); piste = null; if (!a.loop && opts.surFin) opts.surFin(); };
    a.onerror = rate; a.play().catch(rate);
  };
  api.brouhaha = function (oui) {
    if (!actif || !sons.brouhaha || oui === !!fond) return;
    if (oui) { const a = new Audio('/web/sons/brouhaha.mp3'); a.loop = true; a.volume = 0; fond = { a, v: 0 }; a.play().catch(e => console.error('Son : brouhaha illisible', e && e.name)); }
    else { anciennes.push(fond); fond = null; }
  };
  setInterval(() => {
    const pas = 0.06;
    if (piste) {
      const cible = (enCours ? VOL.sousLaVoix : VOL.musique) * piste.niveau;
      piste.v += Math.max(-pas, Math.min(pas * 0.5, cible - piste.v)); piste.a.volume = Math.max(0, Math.min(1, piste.v));
    }
    if (fond) { fond.v += Math.max(-pas, Math.min(pas * 0.3, VOL.brouhaha - fond.v)); fond.a.volume = Math.max(0, Math.min(1, fond.v)); }
    anciennes = anciennes.filter(p => { p.v -= pas * 0.7; if (p.v <= 0) { p.a.pause(); return false; } p.a.volume = p.v; return true; });
  }, 50);

  api.activer = () => { actif = true; };
  // Coupe tout : la voix en cours, la musique et le brouhaha s'éteignent en fondu ; les sous-titres continuent seuls.
  api.desactiver = () => {
    actif = false; attente = null; couper();
    if (piste) { anciennes.push(piste); piste = null; } nomPiste = '';
    if (fond) { anciennes.push(fond); fond = null; }
  };
  Object.defineProperty(api, 'actif', { get: () => actif });
  return api;
})();
