// Le plateau télé en 3D (three.js) : décor, présentateur, candidats, public, caméras.
// Version provisoire, destinée à être remplacée par des séquences rendues dans Blender.
// L'écran télé (ecran.html) pilote le plateau : Plateau.plan(...), Plateau.h (présentateur), etc.
'use strict';
window.Plateau = (function () {
  const P = { ok: false, h: { x: -5, tourne: 0, coiffe: 0, brasHaut: false, parle: false, court: false }, surImage: null };
  if (!window.THREE) return P;
  const THREE = window.THREE;
  let renderer, scene, camera, holder, actif = true, tPrec = 0, temps = 0;
  const DISPLAY = '"Arial Black", "Trebuchet MS", sans-serif', TEXT = '"Trebuchet MS", "Segoe UI", sans-serif';

  const toon = (color, extra) => new THREE.MeshToonMaterial(Object.assign({ color }, extra || {}));
  function mesh(geo, mat, x, y, z, parent) {
    const m = new THREE.Mesh(geo, mat);
    m.position.set(x || 0, y || 0, z || 0);
    m.castShadow = true; m.receiveShadow = true;
    (parent || scene).add(m);
    return m;
  }
  function canvasTex(w, h, draw) {
    const c = document.createElement('canvas'); c.width = w; c.height = h;
    const t = new THREE.CanvasTexture(c);
    t.encoding = THREE.sRGBEncoding; t.anisotropy = 4;
    t.redraw = fn => { (fn || draw)(c.getContext('2d'), w, h); t.needsUpdate = true; };
    t.redraw();
    return t;
  }
  function fitText(g, text, maxW, size, font, weight) {
    do { g.font = (weight ? weight + ' ' : '') + size + 'px ' + font; size -= 2; } while (g.measureText(text).width > maxW && size > 10);
  }
  const ease = t => t < 0 ? 0 : t > 1 ? 1 : t * t * (3 - 2 * t);

  // ───────── décor ─────────
  let screenTex, bulbMats, beams = [], hostParts = {}, host, conf, confP = [], dummy, public_ = [], applaudit = 0;
  function decor() {
    scene.add(new THREE.HemisphereLight('#ffe9ff', '#3a1d66', 0.5));
    const key = new THREE.DirectionalLight('#fff4dd', 0.5);
    key.position.set(6, 16, 12); key.castShadow = true; key.shadow.mapSize.set(1024, 1024);
    Object.assign(key.shadow.camera, { left: -14, right: 14, top: 14, bottom: -14, near: 1, far: 45 });
    scene.add(key);
    const a = new THREE.PointLight('#ff3d8b', 0.45, 30); a.position.set(-9, 6, 3); scene.add(a);
    const b = new THREE.PointLight('#18c8b0', 0.45, 30); b.position.set(9, 6, 3); scene.add(b);

    const floorTex = canvasTex(1024, 1024, (g, w, h) => {
      g.fillStyle = '#2a1245'; g.fillRect(0, 0, w, h); g.translate(w / 2, h / 2);
      for (let i = 0; i < 24; i++) { g.fillStyle = i % 2 ? '#ff7a3d' : '#ffd23f'; g.beginPath(); g.moveTo(0, 0); g.arc(0, 0, 500, i * Math.PI / 12, (i + 1) * Math.PI / 12); g.fill(); }
      [[500, 40, '#b3166b'], [300, 14, '#fff'], [140, 0, '#ff3d8b']].forEach(([r, lw, col]) => {
        g.beginPath(); g.arc(0, 0, r - lw / 2, 0, 7);
        if (lw) { g.lineWidth = lw; g.strokeStyle = col; g.stroke(); } else { g.fillStyle = col; g.fill(); }
      });
      g.setTransform(1, 0, 0, 1, 0, 0);
    });
    mesh(new THREE.CylinderGeometry(11, 11.4, 0.5, 64), [toon('#b3166b'), new THREE.MeshStandardMaterial({ map: floorTex, roughness: 0.35, metalness: 0.1 }), toon('#b3166b')], 0, -0.25, 0).castShadow = false;
    mesh(new THREE.CylinderGeometry(40, 40, 0.1, 48), new THREE.MeshStandardMaterial({ color: '#150826', roughness: 1 }), 0, -0.6, 0).castShadow = false;

    const wallTex = canvasTex(2048, 512, (g, w, h) => {
      for (let i = 0; i < 32; i++) { g.fillStyle = ['#3a1d66', '#50298c'][i % 2]; g.fillRect(i * w / 32, 0, w / 32 + 1, h); }
      g.fillStyle = '#ffd23f';
      for (let i = 0; i < 70; i++) {
        const x = (i * 197) % w, y = 30 + (i * 89) % (h - 140), r = 5 + (i * 7) % 12;
        g.beginPath(); for (let k = 0; k < 8; k++) { const an = k * Math.PI / 4, rr = k % 2 ? r * 0.35 : r; g.lineTo(x + Math.cos(an) * rr, y + Math.sin(an) * rr); } g.fill();
      }
      g.fillStyle = '#ff3d8b'; g.fillRect(0, h - 70, w, 26); g.fillStyle = '#18c8b0'; g.fillRect(0, h - 36, w, 14);
    });
    mesh(new THREE.CylinderGeometry(13, 13, 13, 48, 1, true, Math.PI * 0.5, Math.PI), new THREE.MeshStandardMaterial({ map: wallTex, side: THREE.BackSide, roughness: 0.9 }), 0, 6, 0).castShadow = false;

    [[-9.2, '#ff3d8b'], [9.2, '#18c8b0']].forEach(([x, col]) => {
      for (let k = 0; k < 3; k++) {
        const ar = mesh(new THREE.TorusGeometry(2.2 + k * 0.55, 0.09, 8, 40, Math.PI), new THREE.MeshBasicMaterial({ color: col }), x * 0.86, 0, -8.2 + Math.abs(x) * 0.25);
        ar.castShadow = false; ar.lookAt(0, 0, 4); ar.rotation.z = 0;
      }
    });

    // l'écran géant derrière le présentateur
    screenTex = canvasTex(1024, 576, g => { g.fillStyle = '#000'; g.fillRect(0, 0, 1024, 576); });
    const sg = new THREE.Group(); sg.position.set(0, 6.4, -11.2); scene.add(sg);
    mesh(new THREE.BoxGeometry(12.6, 7.3, 0.5), toon('#ffd23f'), 0, 0, -0.3, sg);
    mesh(new THREE.PlaneGeometry(11.6, 6.52), new THREE.MeshBasicMaterial({ map: screenTex }), 0, 0, 0, sg).castShadow = false;
    bulbMats = [new THREE.MeshBasicMaterial({ color: '#fff' }), new THREE.MeshBasicMaterial({ color: '#fff' })];
    const pts = [];
    for (let i = 0; i <= 24; i++) { const x = -6.05 + i * 0.504; pts.push([x, 3.45], [x, -3.45]); }
    for (let j = 1; j <= 12; j++) { const y = -3.45 + j * 0.53; pts.push([-6.05, y], [6.05, y]); }
    const bg = new THREE.SphereGeometry(0.12, 10, 8);
    pts.forEach((p, i) => { mesh(bg, bulbMats[i % 2 ^ (Math.floor(i / 2) % 2)], p[0], p[1], 0.05, sg).castShadow = false; });

    [['#ff3d8b', -7], ['#ffd23f', -2.5], ['#18c8b0', 2.5], ['#5b8cff', 7]].forEach(([col, x], i) => {
      const pivot = new THREE.Group(); pivot.position.set(x, 13, -4); scene.add(pivot);
      const geo = new THREE.ConeGeometry(2.6, 15, 24, 1, true); geo.translate(0, -7.5, 0);
      pivot.add(new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.13, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide })));
      mesh(new THREE.CylinderGeometry(0.35, 0.5, 0.8, 12), toon('#222'), 0, 0, 0, pivot).castShadow = false;
      beams.push({ pivot, phase: i * 1.7 });
    });

    // le public : des silhouettes au premier plan
    const sil = new THREE.MeshBasicMaterial({ color: '#0d0518' });
    for (let r = 0; r < 2; r++) for (let i = 0; i < 11; i++) {
      const g = new THREE.Group(); g.position.set((i - 5) * 1.15 + (r ? 0.55 : 0), 3.25 + r * 0.75, 18.6 + r * 1.5); scene.add(g);
      const tete = new THREE.Mesh(new THREE.SphereGeometry(0.42, 12, 10), sil); tete.position.y = 1.75; g.add(tete);
      const corps = new THREE.Mesh(new THREE.SphereGeometry(0.62, 12, 10), sil); corps.position.y = 0.8; corps.scale.set(1, 1.3, 0.8); g.add(corps);
      const mains = [-1, 1].map(s => { const m = new THREE.Mesh(new THREE.SphereGeometry(0.17, 8, 6), sil); m.position.set(s * 0.3, 1.2, -0.3); g.add(m); return m; });
      public_.push({ g, mains, y: g.position.y, ph: i * 1.9 + r * 0.7 });
    }

    // confettis
    conf = new THREE.InstancedMesh(new THREE.PlaneGeometry(0.16, 0.1), new THREE.MeshBasicMaterial({ side: THREE.DoubleSide }), 260);
    conf.frustumCulled = false; scene.add(conf); dummy = new THREE.Object3D();
    const cols = ['#ff3d8b', '#ffd23f', '#18c8b0', '#5b8cff', '#ffffff', '#ff7a3d'];
    for (let i = 0; i < 260; i++) { confP.push({ x: 0, y: -50, z: 0, vx: 0, vy: 0, vz: 0, r: Math.random() * 6, s: 2 + Math.random() * 5 }); conf.setColorAt(i, new THREE.Color(cols[i % 6])); }
  }

  P.ecran = function (title, lines, opts) {
    if (!P.ok) return;
    opts = opts || {}; lines = lines || [];
    screenTex.redraw((g, w, h) => {
      const grd = g.createLinearGradient(0, 0, 0, h);
      grd.addColorStop(0, opts.top || '#b3166b'); grd.addColorStop(1, opts.bottom || '#3a1d66');
      g.fillStyle = grd; g.fillRect(0, 0, w, h);
      g.save(); g.translate(w / 2, h * 1.1); g.globalAlpha = 0.12; g.fillStyle = '#fff';
      for (let i = 0; i < 14; i++) { g.beginPath(); g.moveTo(0, 0); g.arc(0, 0, 1000, Math.PI + i * Math.PI / 14, Math.PI + (i + 0.5) * Math.PI / 14); g.fill(); }
      g.restore();
      g.textAlign = 'center'; g.textBaseline = 'middle';
      g.fillStyle = '#ffd23f'; g.strokeStyle = '#2a1245'; g.lineWidth = 12; g.lineJoin = 'round';
      fitText(g, title, w - 90, lines.length ? 92 : 140, DISPLAY);
      const ty = lines.length ? 130 : h / 2;
      g.strokeText(title, w / 2, ty); g.fillText(title, w / 2, ty);
      lines.forEach((l, i) => { g.fillStyle = '#fff'; fitText(g, l, w - 110, opts.size || 56, TEXT, 'bold'); g.fillText(l, w / 2, 270 + i * (opts.step || 78)); });
    });
  };

  // ───────── présentateur ─────────
  function construireHote() {
    host = new THREE.Group(); scene.add(host);
    const skin = toon('#ffc9a3'), hair = new THREE.MeshStandardMaterial({ color: '#2b1608', roughness: 0.25, metalness: 0.2 });
    const jacketTex = canvasTex(256, 256, (g, w, h) => {
      g.fillStyle = '#d81b72'; g.fillRect(0, 0, w, h);
      for (let i = 0; i < 260; i++) { g.fillStyle = ['#ffd23f', '#fff', '#ff9bd0'][i % 3]; const s = 2 + (i * 13) % 5; g.fillRect((i * 97) % w, (i * 53) % h, s, s); }
    });
    const jacket = new THREE.MeshStandardMaterial({ map: jacketTex, roughness: 0.4, metalness: 0.35 });
    hostParts.jambes = [-0.24, 0.24].map(x => {
      const j = new THREE.Group(); j.position.set(x, 1.05, 0); host.add(j);
      mesh(new THREE.CylinderGeometry(0.17, 0.14, 1.0, 12), toon('#1c1033'), 0, -0.5, 0, j);
      mesh(new THREE.SphereGeometry(0.2, 12, 10), toon('#fff'), 0, -0.95, 0.1, j).scale.set(1, 0.55, 1.7);
      return j;
    });
    const body = new THREE.Group(); host.add(body); hostParts.body = body;
    mesh(new THREE.CylinderGeometry(0.62, 0.42, 1.15, 20), jacket, 0, 1.6, 0, body);
    mesh(new THREE.SphereGeometry(0.62, 20, 12), jacket, 0, 2.17, 0, body).scale.set(1, 0.35, 0.95);
    const shirt = mesh(new THREE.CircleGeometry(0.34, 3), toon('#fff'), 0, 1.92, 0.5, body); shirt.rotation.set(-0.12, 0, -Math.PI / 2); shirt.scale.set(1.3, 0.8, 1); shirt.castShadow = false;
    [-1, 1].forEach(s => { mesh(new THREE.ConeGeometry(0.11, 0.24, 10), toon('#ffd23f'), s * 0.12, 2.16, 0.56, body).rotation.z = s * Math.PI / 2; });
    const head = new THREE.Group(); head.position.set(0, 2.72, 0); body.add(head); hostParts.head = head;
    mesh(new THREE.SphereGeometry(0.44, 24, 18), skin, 0, 0, 0, head).scale.set(1, 1.08, 1);
    mesh(new THREE.CylinderGeometry(0.16, 0.18, 0.2, 10), skin, 0, -0.5, 0, head);
    [-1, 1].forEach(s => {
      mesh(new THREE.SphereGeometry(0.1, 12, 10), toon('#fff'), s * 0.16, 0.08, 0.38, head);
      mesh(new THREE.SphereGeometry(0.045, 10, 8), toon('#16233f'), s * 0.16, 0.08, 0.465, head);
      mesh(new THREE.BoxGeometry(0.2, 0.05, 0.05), hair, s * 0.17, 0.25, 0.4, head).rotation.z = s * 0.28;
      mesh(new THREE.SphereGeometry(0.09, 10, 8), skin, s * 0.44, 0, 0, head);
      mesh(new THREE.BoxGeometry(0.07, 0.3, 0.16), hair, s * 0.41, 0.14, 0.08, head);
    });
    mesh(new THREE.SphereGeometry(0.07, 10, 8), skin, 0, -0.03, 0.45, head);
    const smile = mesh(new THREE.CircleGeometry(0.2, 20, Math.PI, Math.PI), new THREE.MeshBasicMaterial({ color: '#fff' }), 0, -0.14, 0.415, head);
    smile.rotation.x = 0.25; smile.castShadow = false; hostParts.smile = smile;
    mesh(new THREE.SphereGeometry(0.47, 20, 14), hair, 0, 0.14, -0.07, head).scale.set(1.02, 0.95, 1.02);
    const banane = new THREE.Group(); head.add(banane); hostParts.banane = banane;      // la coupe de star
    mesh(new THREE.SphereGeometry(0.36, 18, 14), hair, 0, 0.5, 0.2, banane).scale.set(1.1, 0.8, 1.15);
    mesh(new THREE.SphereGeometry(0.27, 16, 12), hair, 0.04, 0.66, 0.44, banane).scale.set(1.1, 0.85, 1.1);
    mesh(new THREE.SphereGeometry(0.15, 12, 10), hair, 0.1, 0.62, 0.68, banane);
    [-1, 1].forEach(s => {
      const arm = new THREE.Group(); arm.position.set(s * 0.66, 2.1, 0); body.add(arm);
      mesh(new THREE.CylinderGeometry(0.15, 0.12, 0.8, 10), jacket, 0, -0.4, 0, arm);
      mesh(new THREE.SphereGeometry(0.15, 12, 10), skin, 0, -0.86, 0, arm);
      if (s < 0) {
        mesh(new THREE.CylinderGeometry(0.045, 0.045, 0.36, 8), toon('#222'), 0, -0.95, 0.12, arm).rotation.x = Math.PI / 2;
        mesh(new THREE.SphereGeometry(0.1, 12, 10), new THREE.MeshStandardMaterial({ color: '#ccc', metalness: 0.8, roughness: 0.3 }), 0, -0.95, 0.34, arm);
      }
      hostParts[s < 0 ? 'armMic' : 'armFree'] = arm;
    });
    // son pupitre reste en place
    const desk = mesh(new THREE.CylinderGeometry(0.75, 0.55, 1.25, 6), toon('#ffd23f'), -3.4, 0.62, 2.2);
    mesh(new THREE.CylinderGeometry(0.9, 0.9, 0.1, 6), toon('#ff3d8b'), 0, 0.67, 0, desk);
  }
  function animerHote(t, dt) {
    const h = P.h;
    host.position.x += (h.x - host.position.x) * Math.min(1, dt * 12);
    host.position.z = 1.6;
    const cible = h.court ? Math.PI / 2 : 0.5 + h.tourne;
    host.rotation.y += (cible - host.rotation.y) * Math.min(1, dt * 7);
    const pas = h.court ? Math.sin(t * 16) : 0;
    hostParts.jambes[0].rotation.x = pas * 0.9; hostParts.jambes[1].rotation.x = -pas * 0.9;
    hostParts.body.position.y = h.court ? Math.abs(Math.sin(t * 16)) * 0.16 : Math.abs(Math.sin(t * 2.4)) * 0.06;
    hostParts.body.rotation.z = Math.sin(t * 1.2) * 0.05;
    hostParts.head.rotation.set(Math.sin(t * 1.7) * 0.06, Math.sin(t * 0.9) * 0.25, Math.sin(t * 1.3) * 0.08);
    hostParts.smile.scale.y = h.parle ? 0.5 + (0.5 + 0.5 * Math.sin(t * 13)) * 0.9 : 0.75;
    const c = h.coiffe;                                   // 0..1 : il se recoiffe
    hostParts.banane.scale.set(1, 1 + c * 0.35 + Math.sin(t * 5) * 0.02, 1 + c * 0.1);
    hostParts.banane.rotation.x = -c * 0.18;
    hostParts.armMic.rotation.set(-1.6 + Math.sin(t * 2) * 0.05, 0, 0.35);
    const libre = hostParts.armFree.rotation;
    if (c > 0.02) libre.set(-0.5 * c, 0, 2.75 * c + Math.sin(t * 9) * 0.12 * c);
    else if (h.brasHaut) libre.set(0, 0, 2.5 + Math.sin(t * 7) * 0.35);
    else libre.set(-0.4, 0, 0.5 + Math.sin(t * 2.2) * 0.35);
  }

  // ───────── candidats ─────────
  const SIEGES = [[1.4, 4.6], [3.0, 4.0], [4.6, 3.3], [6.2, 2.5], [7.7, 1.6], [9.1, 0.6]];
  let candidats = {}, signature = '', vedette = '';   // vedette : le candidat en gros plan (aura, voisins estompés)
  const lueur = canvasTex(256, 256, (g, w) => {
    g.clearRect(0, 0, w, w);
    const d = g.createRadialGradient(w / 2, w / 2, 0, w / 2, w / 2, w / 2);
    d.addColorStop(0, 'rgba(255,255,255,.75)'); d.addColorStop(0.5, 'rgba(255,255,255,.45)'); d.addColorStop(0.6, 'rgba(255,255,255,.5)'); d.addColorStop(0.66, 'rgba(255,255,255,1)'); d.addColorStop(0.72, 'rgba(255,255,255,.4)'); d.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = d; g.fillRect(0, 0, w, w);
  });
  lueur.redraw();
  function accessoire(i, hd) {
    if (i === 0) [-1, 1].forEach(s => mesh(new THREE.SphereGeometry(0.17, 10, 8), toon('#6b3a1e'), s * 0.36, 0.22, -0.05, hd));
    if (i === 1) { const cap = mesh(new THREE.SphereGeometry(0.37, 14, 8, 0, 7, 0, Math.PI / 2), toon('#16233f'), 0, 0.08, 0, hd); mesh(new THREE.BoxGeometry(0.4, 0.04, 0.3), toon('#16233f'), 0, 0.02, 0.42, cap); mesh(new THREE.BoxGeometry(0.34, 0.07, 0.06), toon('#3a2413'), 0, -0.01, 0.345, hd); }
    if (i === 2) { mesh(new THREE.ConeGeometry(0.2, 0.5, 12), toon('#ff7a3d'), 0, 0.52, 0, hd); mesh(new THREE.SphereGeometry(0.07, 8, 8), toon('#fff'), 0, 0.8, 0, hd); }
    if (i === 3) { mesh(new THREE.SphereGeometry(0.2, 12, 10), toon('#e8e8f0'), 0, 0.36, -0.08, hd); mesh(new THREE.SphereGeometry(0.37, 14, 10, 0, 7, 0, Math.PI / 2.1), toon('#e8e8f0'), 0, 0.03, -0.03, hd);
      [-1, 1].forEach(s => { mesh(new THREE.TorusGeometry(0.08, 0.016, 6, 14), toon('#b3166b'), s * 0.13, 0.05, 0.345, hd).castShadow = false; }); }
    if (i === 4) [-0.2, -0.07, 0.07, 0.2].forEach((z, k) => mesh(new THREE.ConeGeometry(0.08, 0.34 - Math.abs(k - 1.5) * 0.06, 8), toon('#e0202a'), 0, 0.42 - Math.abs(k - 1.5) * 0.04, z, hd));
    if (i === 5) { mesh(new THREE.CylinderGeometry(0.26, 0.24, 0.16, 16, 1, true), new THREE.MeshStandardMaterial({ color: '#ffd23f', metalness: 0.7, roughness: 0.3, side: THREE.DoubleSide }), 0, 0.36, 0, hd);
      for (let k = 0; k < 6; k++) mesh(new THREE.ConeGeometry(0.06, 0.16, 6), toon('#ffd23f'), Math.cos(k * 1.047) * 0.25, 0.5, Math.sin(k * 1.047) * 0.25, hd); }
  }
  P.joueurs = function (liste) {
    if (!P.ok) return;
    const sig = liste.map(j => j.id + ':' + j.avatar).join('|');
    if (sig !== signature) {
      signature = sig;
      Object.values(candidats).forEach(c => scene.remove(c.g));
      candidats = {};
      const dec = Math.floor((SIEGES.length - liste.length) / 2);
      liste.forEach((j, k) => {
        const s = SIEGES[Math.min(SIEGES.length - 1, k + dec)], col = j.couleur;
        const g = new THREE.Group(); g.position.set(s[0], 0, s[1]); scene.add(g); g.lookAt(2.5, 0, 16);
        const tex = canvasTex(256, 192, () => {});
        const pod = mesh(new THREE.BoxGeometry(1.35, 1.15, 0.8), toon('#2a1245'), 0, 0.575, 0, g);
        mesh(new THREE.BoxGeometry(1.45, 0.1, 0.9), toon(col), 0, 0.6, 0, pod);
        mesh(new THREE.PlaneGeometry(1.15, 0.86), new THREE.MeshBasicMaterial({ map: tex }), 0, 0.02, 0.405, pod).castShadow = false;
        mesh(new THREE.SphereGeometry(0.2, 16, 10, 0, 7, 0, Math.PI / 2), toon('#ff2d2d'), 0.42, 0.65, 0.1, pod);
        const guy = new THREE.Group(); guy.position.set(0, 0, -0.75); g.add(guy);
        mesh(new THREE.SphereGeometry(0.42, 18, 14), toon(col), 0, 0.95, 0, guy).scale.set(1, 1.5, 0.9);
        const hd = mesh(new THREE.SphereGeometry(0.36, 18, 14), toon('#ffd9b8'), 0, 1.85, 0, guy);
        const bras = [-1, 1].map(sg => {
          mesh(new THREE.SphereGeometry(0.055, 8, 8), toon('#16233f'), sg * 0.13, 0.05, 0.33, hd);
          const piv = new THREE.Group(); piv.position.set(sg * 0.42, 1.4, 0.05); guy.add(piv);
          mesh(new THREE.SphereGeometry(0.12, 10, 8), toon(col), 0, -0.25, 0, piv).scale.set(1, 2.2, 1);
          return piv;
        });
        const sm = mesh(new THREE.TorusGeometry(0.1, 0.022, 6, 12, Math.PI), toon('#7a2b2b'), 0, -0.08, 0.335, hd); sm.rotation.z = Math.PI; sm.castShadow = false;
        accessoire(j.avatar, hd);
        // Pour le gros plan : les matériaux du candidat (qu'on estompe quand un autre est en vedette) et son aura.
        const mats = []; g.traverse(o => { if (o.material) { mats.push(o.material); o.userData.ombre = o.castShadow; } });
        const aura = new THREE.Sprite(new THREE.SpriteMaterial({ map: lueur, color: new THREE.Color(col).lerp(new THREE.Color('#ffffff'), 0.45), transparent: true, opacity: 0, depthWrite: false }));
        aura.position.set(0, 1.75, -1.5); g.add(aura);
        candidats[j.id] = { g, guy, bras, tex, col, mats, aura, op: 1, saute: 0, salue: 0, ph: k * 1.3, texte: '' };
      });
    }
    liste.forEach(j => {
      const c = candidats[j.id], texte = j.nom + '|' + (j.ligne || '');
      if (!c || c.texte === texte) return;
      c.texte = texte;
      c.tex.redraw((g, w, h) => {
        g.fillStyle = '#120622'; g.fillRect(0, 0, w, h); g.textAlign = 'center'; g.textBaseline = 'middle';
        g.fillStyle = c.col; fitText(g, j.nom, w - 20, 44, DISPLAY); g.fillText(j.nom, w / 2, j.ligne ? 56 : 96);
        if (j.ligne) { g.fillStyle = '#fff'; fitText(g, j.ligne, w - 20, 60, TEXT, 'bold'); g.fillText(j.ligne, w / 2, 130); }
      });
    });
  };
  P.saute = (id, duree) => { if (candidats[id]) candidats[id].saute = temps + (duree || 2); };
  P.salue = (id, duree) => { if (candidats[id]) candidats[id].salue = temps + (duree || 2); };
  P.sauteTous = duree => Object.keys(candidats).forEach(id => P.saute(id, duree));

  // ───────── caméra ─────────
  const PLANS = {
    large: { pos: [0, 7.5, 23], look: [0, 4.4, -2] },
    lobby: { pos: [-2, 5.5, 17], look: [3, 2.6, 0] },
    entree: { pos: [-2.5, 3.2, 12], look: [-6, 2.2, 1.6] },
    hote: { pos: [-2.2, 3.4, 9.5], look: [-3.6, 3.3, -2] },
    hoteGros: { pos: [-3.8, 3.1, 6.6], look: [-5, 2.75, 1.6] },
    ecran: { pos: [-1, 4.6, 6], look: [0, 6.2, -11] },
    zoomEcran: { pos: [0, 6.4, -4.4], look: [0, 6.4, -11] },
    joueurs: { pos: [5.5, 3.6, 14.5], look: [5.2, 1.5, 2.4] },
    scores: { pos: [1.5, 4.2, 15.5], look: [3.2, 1.6, 2.4] },
  };
  const cam = { pos: new THREE.Vector3(), look: new THREE.Vector3(), posG: new THREE.Vector3(), lookG: new THREE.Vector3(), v: 2.6, nom: '' };
  P.plan = function (nom, instant, vitesse) {
    if (!P.ok || (nom === cam.nom && !instant)) return;
    let s = PLANS[nom];
    if (!s && nom.indexOf('joueur:') === 0) {
      const c = candidats[nom.slice(7)]; if (!c) return;
      const p = c.g.position;
      // Le candidat est cadré dans la moitié droite : son carton (nom, avatar) occupe la gauche de l'écran.
      // Caméra proche et un peu à gauche : le voisin de gauche (plus près de l'objectif) reste presque hors champ.
      s = { pos: [p.x - 1.3, 2.75, p.z + 3.3], look: [p.x - 1.0, 1.95, p.z - 0.5] };
    }
    if (!s) return;
    vedette = nom.indexOf('joueur:') === 0 ? nom.slice(7) : '';
    cam.nom = nom; cam.v = vitesse || 2.6;
    cam.posG.fromArray(s.pos); cam.lookG.fromArray(s.look);
    if (instant) { cam.pos.copy(cam.posG); cam.look.copy(cam.lookG); }
  };

  // ───────── effets ─────────
  P.applaudir = duree => { applaudit = temps + (duree || 3); };
  P.confettis = function (x, y, z) {
    if (!P.ok) return;
    confP.forEach(c => { c.x = x; c.y = y; c.z = z; const a = Math.random() * 6.28, sp = 1.5 + Math.random() * 4; c.vx = Math.cos(a) * sp; c.vz = Math.sin(a) * sp; c.vy = 5 + Math.random() * 7; });
  };
  P.confettisSur = id => { const c = candidats[id]; if (c) P.confettis(c.g.position.x, 3.4, c.g.position.z); };
  P.actif = v => { actif = v; };

  function image(ms) {
    requestAnimationFrame(image);
    const dt = Math.min((ms - tPrec) / 1000 || 0, 0.05); tPrec = ms;
    if (!actif) return;
    temps += dt; const t = temps;
    if (P.surImage) P.surImage(t, dt);
    const blink = Math.floor(t * 3) % 2;
    bulbMats[0].color.set(blink ? '#fff7c2' : '#b3166b'); bulbMats[1].color.set(blink ? '#b3166b' : '#fff7c2');
    beams.forEach(b => { b.pivot.rotation.z = Math.sin(t * 0.7 + b.phase) * 0.45; b.pivot.rotation.x = 0.35 + Math.cos(t * 0.5 + b.phase) * 0.3; });
    animerHote(t, dt);
    const clap = applaudit > t;
    public_.forEach(p => {
      p.g.position.y = p.y + (clap ? Math.abs(Math.sin(t * 6 + p.ph)) * 0.35 : Math.sin(t * 1.5 + p.ph) * 0.04);
      const m = clap ? 1.9 + Math.sin(t * 5 + p.ph) * 0.2 : 1.2, e = clap ? 0.12 + Math.abs(Math.sin(t * 22 + p.ph)) * 0.25 : 0.3;
      p.mains[0].position.set(-e, m, -0.3); p.mains[1].position.set(e, m, -0.3);
    });
    Object.keys(candidats).forEach(id => {
      const c = candidats[id];
      // Gros plan : le candidat en vedette garde son aura, les autres deviennent presque transparents.
      const moi = vedette === id, cible = vedette && candidats[vedette] && !moi ? 0.07 : 1;
      if (Math.abs(c.op - cible) > 0.004) {
        c.op += (cible - c.op) * 0.14; if (Math.abs(c.op - cible) <= 0.004) c.op = cible;
        const plein = c.op >= 1;
        c.mats.forEach(m => { if (m.transparent === plein) { m.transparent = !plein; m.depthWrite = plein; m.needsUpdate = true; } m.opacity = c.op; });
        c.g.traverse(o => { if (o.isMesh) o.castShadow = c.op > 0.5 && o.userData.ombre !== false; });
      }
      const am = c.aura.material; am.opacity += ((moi ? 0.95 : 0) - am.opacity) * 0.12; c.aura.visible = am.opacity > 0.01;
      const ta = 4.3 + Math.sin(t * 3) * 0.3; c.aura.scale.set(ta, ta, 1);
      let y = Math.abs(Math.sin(t * 2 + c.ph)) * 0.05;
      if (c.saute > t) y += Math.abs(Math.sin(t * 8 + c.ph)) * 0.45;
      c.guy.position.y = y;
      const salut = c.salue > t;
      c.bras[0].rotation.z = -0.35; c.bras[1].rotation.z = salut ? 2.6 + Math.sin(t * 12) * 0.4 : c.saute > t ? 2.7 : 0.35;
      if (c.saute > t) c.bras[0].rotation.z = -2.7;
    });
    confP.forEach((c, i) => {
      if (c.y > -5) { c.vy -= 6 * dt; c.vx *= 0.99; c.vz *= 0.99; c.x += c.vx * dt; c.y += Math.max(c.vy, -2.2) * dt; c.z += c.vz * dt; }
      dummy.position.set(c.x, c.y, c.z); dummy.rotation.set(t * c.s, c.r + t * c.s * 0.7, c.r); dummy.updateMatrix(); conf.setMatrixAt(i, dummy.matrix);
    });
    conf.instanceMatrix.needsUpdate = true;
    const k = 1 - Math.exp(-dt * cam.v);
    cam.pos.lerp(cam.posG, k); cam.look.lerp(cam.lookG, k);
    camera.position.copy(cam.pos); camera.lookAt(cam.look);
    renderer.render(scene, camera);
  }
  function taille() {
    const w = holder.clientWidth, h = holder.clientHeight;
    renderer.setSize(w, h); camera.aspect = w / h; camera.updateProjectionMatrix();
  }

  P.init = function (conteneur) {
    holder = conteneur;
    try { renderer = new THREE.WebGLRenderer({ antialias: true }); } catch (e) { return false; }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
    renderer.outputEncoding = THREE.sRGBEncoding;
    renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    holder.appendChild(renderer.domElement);
    scene = new THREE.Scene(); scene.background = new THREE.Color('#1a0b2e'); scene.fog = new THREE.Fog('#1a0b2e', 30, 60);
    camera = new THREE.PerspectiveCamera(42, 1, 0.1, 120);
    decor(); construireHote();
    P.ok = true;
    P.ecran('LE GRAND QUIZ', ['DU SALON']);
    P.plan('lobby', true);
    window.addEventListener('resize', taille); taille();
    requestAnimationFrame(image);
    return true;
  };
  return P;
})();
