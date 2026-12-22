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
    key.shadow.normalBias = 0.03;   // évite les rayures d'ombre qui scintillent sur les surfaces planes (« shadow acne »)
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
      if (opts.badge) {   // pastille rose en haut à droite de l'écran (ex. « POINTS ×2 ! »), au-dessus du titre
        g.save(); g.translate(w - 150, 46); g.rotate(-0.05);
        fitText(g, opts.badge, 230, 36, TEXT, 'bold');
        const lb = g.measureText(opts.badge).width + 44;
        g.fillStyle = '#ff3d8b'; g.beginPath(); g.roundRect(-lb / 2, -28, lb, 56, 28); g.fill();
        g.fillStyle = '#fff'; g.fillText(opts.badge, 0, 2); g.restore();
      }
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
    // la moumoute (les cheveux et la banane) : un seul groupe, qu'un tableau bien lancé peut faire s'envoler (voir animerTableau)
    const moumoute = new THREE.Group(); head.add(moumoute); hostParts.moumoute = moumoute;
    mesh(new THREE.SphereGeometry(0.47, 20, 14), hair, 0, 0.14, -0.07, moumoute).scale.set(1.02, 0.95, 1.02);
    const banane = new THREE.Group(); moumoute.add(banane); hostParts.banane = banane;      // la coupe de star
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
    const desk = hostParts.desk = mesh(new THREE.CylinderGeometry(0.75, 0.55, 1.25, 6), toon('#ffd23f'), -3.4, 0.62, 2.2);
    mesh(new THREE.CylinderGeometry(0.9, 0.9, 0.1, 6), toon('#ff3d8b'), 0, 0.67, 0, desk);
  }
  function animerHote(t, dt) {
    const h = P.h, pd = PD ? hotePodium(dt) : REM ? hoteRemise() : null;   // podium, remise du tableau : c'est le plateau qui place le présentateur
    if (!pd) { host.position.x += (h.x - host.position.x) * Math.min(1, dt * 12); host.position.z = 1.6; }
    const court = pd ? pd.marche : h.court, cible = pd ? pd.rot : h.court ? Math.PI / 2 : 0.5 + h.tourne;
    const ecart = ((cible - host.rotation.y + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI;
    host.rotation.y += ecart * Math.min(1, dt * 7);
    const pas = court ? Math.sin(t * 16) : 0;
    hostParts.jambes[0].rotation.x = pas * 0.9; hostParts.jambes[1].rotation.x = -pas * 0.9;
    hostParts.body.position.y = court ? Math.abs(Math.sin(t * 16)) * 0.16 : Math.abs(Math.sin(t * 2.4)) * 0.06;
    hostParts.body.rotation.z = Math.sin(t * 1.2) * 0.05;
    hostParts.head.rotation.set(Math.sin(t * 1.7) * 0.06, Math.sin(t * 0.9) * 0.25, Math.sin(t * 1.3) * 0.08);
    hostParts.smile.scale.y = h.parle ? 0.5 + (0.5 + 0.5 * Math.sin(t * 13)) * 0.9 : 0.75;
    const c = pd ? 0 : h.coiffe;                          // 0..1 : il se recoiffe
    hostParts.banane.scale.set(1, 1 + c * 0.35 + Math.sin(t * 5) * 0.02, 1 + c * 0.1);
    hostParts.banane.rotation.x = -c * 0.18;
    hostParts.armMic.rotation.set(-1.6 + Math.sin(t * 2) * 0.05, 0, 0.35);
    const libre = hostParts.armFree.rotation;
    if (pd && pd.porte >= 0) libre.set(-2.3 - 0.45 * pd.porte, 0, 0.12);      // il porte la coupe bien haut, puis la tend
    else if (c > 0.02) libre.set(-0.5 * c, 0, 2.75 * c + Math.sin(t * 9) * 0.12 * c);
    else if (h.brasHaut || (pd && pd.haut)) libre.set(0, 0, 2.5 + Math.sin(t * 7) * 0.35);
    else libre.set(-0.4, 0, 0.5 + Math.sin(t * 2.2) * 0.35);
  }

  // ───────── candidats ─────────
  // 8 pupitres (2 à 8 joueurs) ; au-delà, les 6 premiers du classement y sont, les autres en tribune (voir P.joueurs).
  const SIEGES = [[-0.2, 5.1], [1.4, 4.6], [3.0, 4.0], [4.6, 3.3], [6.2, 2.5], [7.7, 1.6], [9.1, 0.6], [10.4, -0.5]];
  let candidats = {}, signature = '', vedette = '';   // vedette : le candidat en gros plan (aura, voisins estompés)
  // ───────── la tribune (soirée, plus de 8 joueurs) ─────────
  // Derrière les pupitres, sur deux gradins : de petits avatars simplifiés (corps + tête + accessoire, géométries et matériaux
  // partagés, sans ombre ni plaque) pour rester fluide sur un petit portable sans carte graphique.
  const TRIB = { de: [-1.0, 1.3], a: [9.9, -4.4], rangs: [{ y: 0.55, h: 0.55 }, { y: 1.25, h: 0.55 }], recul: [0, 1.15] };
  let tribune = {}, gradins = null, geoTrib = null;
  const matsTrib = {};
  const matTrib = (col, sorte) => matsTrib[col + (sorte || '')] || (matsTrib[col + (sorte || '')] = sorte === 'or' ? matCandidat(col, sorte) : toon(col));
  function construireGradins() {
    gradins = new THREE.Group(); scene.add(gradins);
    const dx = TRIB.a[0] - TRIB.de[0], dz = TRIB.a[1] - TRIB.de[1], L = Math.hypot(dx, dz) + 1.4, ang = Math.atan2(-dz, dx);
    TRIB.rangs.forEach((r, k) => {
      const nx = -dz / (L - 1.4), nz = dx / (L - 1.4);   // vers l'arrière (loin du public)
      const g = mesh(new THREE.BoxGeometry(L, r.y, 1.1), toon(k ? '#3a1d66' : '#50298c'), (TRIB.de[0] + TRIB.a[0]) / 2 - nx * TRIB.recul[k], r.y / 2, (TRIB.de[1] + TRIB.a[1]) / 2 - nz * TRIB.recul[k], gradins);
      g.rotation.y = ang; g.castShadow = false;
      const bord = mesh(new THREE.BoxGeometry(L, 0.06, 1.14), toon(k ? '#ff3d8b' : '#ffd23f'), 0, r.y / 2, 0, g); bord.castShadow = false;
    });
  }
  // Place k (0 = la plus en vue) parmi n : le premier gradin d'abord, de gauche à droite.
  function placeTribune(k, n) {
    const parRang = Math.max(1, Math.ceil(n / TRIB.rangs.length)), r = Math.min(TRIB.rangs.length - 1, Math.floor(k / parRang)), i = k - r * parRang;
    const dans = Math.min(parRang, n - r * parRang), f = dans <= 1 ? 0.5 : (i + 0.5) / dans;
    const dx = TRIB.a[0] - TRIB.de[0], dz = TRIB.a[1] - TRIB.de[1], l = Math.hypot(dx, dz), nx = -dz / l, nz = dx / l;
    return [TRIB.de[0] + dx * f - nx * TRIB.recul[r] + (r ? 0.35 : 0), TRIB.rangs[r].y, TRIB.de[1] + dz * f - nz * TRIB.recul[r]];
  }
  function majTribune(liste) {
    Object.values(tribune).forEach(t => scene.remove(t.g));
    tribune = {};
    if (!liste.length) { if (gradins) gradins.visible = false; return; }
    if (!gradins) construireGradins();
    gradins.visible = true;
    if (!geoTrib) geoTrib = { corps: new THREE.SphereGeometry(0.3, 10, 8), tete: new THREE.SphereGeometry(0.25, 10, 8), yeux: new THREE.SphereGeometry(0.04, 6, 4) };
    const peau = matTrib('#ffd9b8'), oeil = matTrib('#16233f');
    liste.forEach((j, k) => {
      const p = placeTribune(k, liste.length), g = new THREE.Group(); g.position.set(p[0], p[1], p[2]); scene.add(g); g.lookAt(2.5, p[1], 16);
      const corps = new THREE.Mesh(geoTrib.corps, matTrib(j.couleur)); corps.position.y = 0.38; corps.scale.set(1, 1.35, 0.85); g.add(corps);
      const tete = new THREE.Mesh(geoTrib.tete, peau); tete.position.y = 0.98; g.add(tete);
      [-1, 1].forEach(s => { const o = new THREE.Mesh(geoTrib.yeux, oeil); o.position.set(s * 0.09, 1.0, 0.23); g.add(o); });
      // l'accessoire de son avatar, à l'échelle de la petite tête (géométries et matériaux partagés, sans ombre)
      const hd = new THREE.Group(); hd.position.y = 0.98; hd.scale.setScalar(0.25 / 0.36); g.add(hd);
      accessoire(j.avatar, hd, matTrib); sansOmbre(hd);
      tribune[j.id] = { g, y: p[1], ph: k * 0.9, saute: 0 };
    });
  }
  const lueur = canvasTex(256, 256, (g, w) => {
    g.clearRect(0, 0, w, w);
    const d = g.createRadialGradient(w / 2, w / 2, 0, w / 2, w / 2, w / 2);
    d.addColorStop(0, 'rgba(255,255,255,.75)'); d.addColorStop(0.5, 'rgba(255,255,255,.45)'); d.addColorStop(0.6, 'rgba(255,255,255,.5)'); d.addColorStop(0.66, 'rgba(255,255,255,1)'); d.addColorStop(0.72, 'rgba(255,255,255,.4)'); d.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = d; g.fillRect(0, 0, w, w);
  });
  lueur.redraw();
  // ───────── les 20 accessoires (même ordre que AVATARS dans avatars.js) ─────────
  // Repères sur la tête (sphère de rayon 0,36 centrée sur hd) : yeux en (±0,13 ; 0,05 ; 0,33), bouche vers y = -0,08 à -0,18.
  // Rien ne doit descendre devant les yeux (au-dessus de y ≈ 0,11 seulement), ni les cacher d'une caméra un peu haute
  // (visières et bords relevés vers l'avant). Les géométries sont partagées par tous les candidats et la tribune ;
  // les matériaux viennent de mat(couleur) : neufs pour un candidat (il peut s'estomper seul), partagés en tribune.
  const GEO_ACC = {}, DEMI = Math.PI / 2, TOUR = Math.PI * 2;
  const GEOS = {
    pupitre: () => new THREE.BoxGeometry(1.35, 1.15, 0.8), bordPupitre: () => new THREE.BoxGeometry(1.45, 0.1, 0.9),
    plaquePupitre: () => new THREE.PlaneGeometry(1.15, 0.86), buzzer: () => new THREE.SphereGeometry(0.2, 16, 10, 0, 7, 0, Math.PI / 2),
    corps: () => new THREE.SphereGeometry(0.42, 18, 14), tete: () => new THREE.SphereGeometry(0.36, 18, 14),
    oeil: () => new THREE.SphereGeometry(0.055, 8, 8), bras: () => new THREE.SphereGeometry(0.12, 10, 8),
    sourire: () => new THREE.TorusGeometry(0.1, 0.022, 6, 12, Math.PI),
    couette: () => new THREE.SphereGeometry(0.17, 10, 8),
    dome: () => new THREE.SphereGeometry(0.375, 16, 8, 0, TOUR, 0, DEMI),
    domeBas: () => new THREE.SphereGeometry(0.37, 14, 10, 0, TOUR, 0, Math.PI / 2.1),
    visiere: () => new THREE.CylinderGeometry(0.24, 0.24, 0.03, 16, 1, false, -DEMI, Math.PI),
    bouton: () => new THREE.SphereGeometry(0.05, 8, 6),
    cone: () => new THREE.ConeGeometry(0.2, 0.5, 12),
    pompon: () => new THREE.SphereGeometry(0.07, 8, 8),
    chignon: () => new THREE.SphereGeometry(0.2, 12, 10),
    anneau: () => new THREE.TorusGeometry(0.08, 0.016, 6, 14),
    pique: () => new THREE.ConeGeometry(0.08, 1, 8),
    bandeauOr: () => new THREE.CylinderGeometry(0.26, 0.24, 0.16, 16, 1, true),
    pointeOr: () => new THREE.ConeGeometry(0.06, 0.16, 6),
    bord: () => new THREE.CylinderGeometry(0.42, 0.42, 0.035, 20),
    tuyau: () => new THREE.CylinderGeometry(0.25, 0.27, 0.5, 16),
    ruban: () => new THREE.CylinderGeometry(0.278, 0.278, 0.09, 16),
    bordPaille: () => new THREE.CylinderGeometry(0.56, 0.56, 0.03, 24),
    calotte: () => new THREE.CylinderGeometry(0.27, 0.3, 0.24, 18),
    rubanPaille: () => new THREE.CylinderGeometry(0.305, 0.305, 0.07, 18),
    barbe: () => new THREE.SphereGeometry(0.3, 14, 10),
    cadre: () => new THREE.TorusGeometry(0.1, 0.022, 6, 4),
    pont: () => new THREE.BoxGeometry(0.07, 0.022, 0.022),
    bande: () => new THREE.CylinderGeometry(0.39, 0.39, 0.09, 18),
    gros: () => new THREE.SphereGeometry(0.1, 10, 8),
    afro: () => new THREE.SphereGeometry(0.47, 16, 12),
    meche: () => new THREE.SphereGeometry(0.1, 10, 6),
    boucle: () => new THREE.SphereGeometry(0.035, 6, 4),
    melon: () => new THREE.SphereGeometry(0.29, 14, 8, 0, TOUR, 0, DEMI),
    bordMelon: () => new THREE.CylinderGeometry(0.38, 0.38, 0.03, 18),
    arceau: () => new THREE.TorusGeometry(0.4, 0.035, 6, 20, Math.PI),
    ecouteur: () => new THREE.CylinderGeometry(0.12, 0.12, 0.1, 14),
    serreTete: () => new THREE.TorusGeometry(0.37, 0.03, 6, 20, Math.PI),
    tige: () => new THREE.CylinderGeometry(0.018, 0.018, 0.38, 6),
    boule: () => new THREE.SphereGeometry(0.08, 10, 8),
    cote: () => new THREE.SphereGeometry(0.3, 12, 10),
    oreille: () => new THREE.ConeGeometry(0.13, 0.3, 4),
    oreilleIn: () => new THREE.ConeGeometry(0.075, 0.18, 4),
    chouchou: () => new THREE.TorusGeometry(0.07, 0.03, 6, 12),
    queue: () => new THREE.SphereGeometry(0.14, 12, 10),
    beret: () => new THREE.SphereGeometry(0.36, 16, 10),
    queueBeret: () => new THREE.CylinderGeometry(0.02, 0.02, 0.08, 6),
    toque: () => new THREE.CylinderGeometry(0.29, 0.3, 0.2, 18),
    bouffant: () => new THREE.SphereGeometry(0.21, 12, 10),
  };
  const geoAcc = k => GEO_ACC[k] || (GEO_ACC[k] = GEOS[k]());
  // Hauteur de la couronne du vainqueur au-dessus du centre de la tête : au sommet de l'accessoire.
  const SOMMET = [0.29, 0.35, 0.29, 0.35, 0.29, 0.6, 0.79, 0.47, 0.29, 0.36, 0.44, 0.72, 0.42, 0.42, 0.33, 0.42, 0.36, 0.4, 0.42, 0.86];
  // Chaque accessoire reçoit a(géométrie, couleur, x, y, z, parent?, sorte?) qui pose une pièce et la rend.
  const ACCESSOIRES = [
    // 0 Les Couettes
    a => [-1, 1].forEach(s => a('couette', '#6b3a1e', s * 0.36, 0.22, -0.05)),
    // 1 La Casquette : calotte posée haut (son bord au-dessus des sourcils), visière courte relevée vers l'avant
    a => { a('dome', '#16233f', 0, 0.14, 0).scale.y = 0.82; const v = a('visiere', '#16233f', 0, 0.155, 0.2); v.rotation.x = -0.28; v.scale.set(1, 1, 1.25); a('bouton', '#18c8b0', 0, 0.45, 0); },
    // 2 Le Chapeau de fête
    a => { a('cone', '#ff7a3d', 0, 0.52, 0); a('pompon', '#fff', 0, 0.8, 0); },
    // 3 Le Chignon (et ses lunettes rondes)
    a => { a('chignon', '#e8e8f0', 0, 0.36, -0.08); a('domeBas', '#e8e8f0', 0, 0.03, -0.03);
      [-1, 1].forEach(s => { a('anneau', '#b3166b', s * 0.13, 0.05, 0.345).castShadow = false; }); },
    // 4 La Crête
    a => [-0.2, -0.07, 0.07, 0.2].forEach((z, k) => { a('pique', '#e0202a', 0, 0.42 - Math.abs(k - 1.5) * 0.04, z).scale.set(1, 0.34 - Math.abs(k - 1.5) * 0.06, 1); }),
    // 5 La Couronne
    a => { a('bandeauOr', '#ffd23f', 0, 0.36, 0, null, 'or'); for (let k = 0; k < 6; k++) a('pointeOr', '#ffd23f', Math.cos(k * 1.047) * 0.25, 0.5, Math.sin(k * 1.047) * 0.25); },
    // 6 Le Haut-de-forme (un peu penché)
    a => { const g = a.groupe(0, 0, 0, 0.12); a('bord', '#1c1033', 0, 0.27, 0, g); a('tuyau', '#1c1033', 0, 0.53, 0, g); a('ruban', '#e0202a', 0, 0.34, 0, g); },
    // 7 Le Chapeau de paille (bord large, relevé vers l'avant)
    a => { const g = a.groupe(0, 0.24, 0, 0, -0.12); a('bordPaille', '#e8c36a', 0, 0, 0, g).castShadow = false; a('calotte', '#e8c36a', 0, 0.1, 0, g); a('rubanPaille', '#ff3d8b', 0, 0.04, 0, g); },
    // 8 La Barbe
    a => { a('barbe', '#6b3a1e', 0, -0.27, 0.12).scale.set(1.15, 0.85, 0.72); [-1, 1].forEach(s => a('meche', '#6b3a1e', s * 0.3, -0.05, 0.08).scale.set(0.6, 1.4, 1)); },
    // 9 Les Grosses Lunettes (verres vides : les yeux restent visibles) et une raie sur le côté
    a => { a('dome', '#3a2413', 0.02, 0.12, -0.03).rotation.z = -0.12;
      [-1, 1].forEach(s => { const c = a('cadre', '#16233f', s * 0.135, 0.055, 0.355); c.rotation.z = Math.PI / 4; c.scale.set(1.15, 1, 1); c.castShadow = false; }); a('pont', '#16233f', 0, 0.065, 0.37); },
    // 10 Le Bonnet à pompon
    a => { a('dome', '#5b8cff', 0, 0.15, 0).scale.set(1.03, 1.12, 1.03); a('bande', '#fff', 0, 0.17, 0); a('gros', '#fff', 0, 0.6, 0); },
    // 11 L'Afro (assez reculé pour laisser le front et les yeux dégagés)
    a => { a('afro', '#2b1608', 0, 0.27, -0.17); },
    // 12 La Moustache (et un chapeau melon)
    a => { [-1, 1].forEach(s => { const m = a('meche', '#1c1033', s * 0.085, -0.045, 0.335); m.scale.set(1.05, 0.38, 0.45); m.rotation.z = -s * 0.3; a('boucle', '#1c1033', s * 0.19, -0.005, 0.29); });
      a('melon', '#3a2413', 0, 0.24, 0); a('bordMelon', '#3a2413', 0, 0.245, 0); },
    // 13 Le Casque audio
    a => { a('arceau', '#ff3d8b', 0, 0.02, 0); [-1, 1].forEach(s => { a('ecouteur', '#16233f', s * 0.37, 0.02, 0).rotation.z = DEMI; }); },
    // 14 Les Antennes
    a => { a('serreTete', '#ffd23f', 0, 0.06, -0.04);
      [-1, 1].forEach(s => { a('tige', '#16233f', s * 0.16, 0.5, -0.02).rotation.z = -s * 0.3; a('boule', '#7bd94e', s * 0.215, 0.69, -0.02); }); },
    // 15 La Frange (carré blond)
    a => { a('dome', '#f2c94c', 0, 0.12, -0.01); [-1, 1].forEach(s => a('cote', '#f2c94c', s * 0.3, -0.06, -0.06).scale.set(0.45, 1, 0.85)); },
    // 16 Les Oreilles de chat
    a => { a('dome', '#ff7a3d', 0, 0.13, -0.01);
      [-1, 1].forEach(s => { a('oreille', '#ff7a3d', s * 0.21, 0.43, 0).rotation.set(0, Math.PI / 4, -s * 0.35); a('oreilleIn', '#ffb3cf', s * 0.2, 0.41, 0.06).rotation.set(0, Math.PI / 4, -s * 0.35); }); },
    // 17 La Queue de cheval (haute, sur le côté : visible de face)
    a => { a('dome', '#c0392b', 0, 0.12, -0.01); a('chouchou', '#ffd23f', 0.25, 0.36, -0.04).rotation.set(0, 0, -0.75);
      const q = a('queue', '#c0392b', 0.4, 0.5, -0.06); q.scale.set(1, 2.1, 1); q.rotation.z = -0.75; },
    // 18 Le Béret
    a => { const b = a('beret', '#e0202a', 0.06, 0.32, -0.02); b.scale.set(1.12, 0.32, 1.12); b.rotation.z = -0.22; a('queueBeret', '#e0202a', 0.03, 0.46, -0.01); },
    // 19 La Toque
    a => { a('toque', '#f5f5f5', 0, 0.36, 0); [[-0.13, 0.58, 0], [0.13, 0.58, 0], [0, 0.66, 0], [0, 0.6, -0.1]].forEach(p => a('bouffant', '#f5f5f5', p[0], p[1], p[2])); },
  ];
  // Pose l'accessoire i sur la tête hd. mat(couleur, sorte) rend le matériau (sorte « or » : métal doré).
  function accessoire(i, hd, mat) {
    const a = (k, col, x, y, z, parent, sorte) => mesh(geoAcc(k), mat(col, sorte), x, y, z, parent || hd);
    a.groupe = (x, y, z, rz, rx) => { const g = new THREE.Group(); g.position.set(x, y, z); g.rotation.set(rx || 0, 0, rz || 0); hd.add(g); return g; };
    (ACCESSOIRES[i] || ACCESSOIRES[0])(a);
  }
  const matCandidat = (col, sorte) => sorte === 'or' ? new THREE.MeshStandardMaterial({ color: col, metalness: 0.7, roughness: 0.3, side: THREE.DoubleSide }) : toon(col);
  // liste : [{id, nom, avatar, couleur, ligne, tribune}] ; ceux qui ont « tribune » vont sur les gradins (dans l'ordre donné),
  // les autres aux pupitres (dans l'ordre donné). Tout est refait quand la composition ou l'ordre changent.
  P.joueurs = function (liste) {
    if (!P.ok) return;
    const sig = liste.map(j => j.id + ':' + j.avatar + j.couleur + (j.tribune ? 't' : '')).join('|');
    if (sig !== signature) {
      signature = sig;
      majTribune(liste.filter(j => j.tribune));
      liste = liste.filter(j => !j.tribune);
      Object.values(candidats).forEach(c => scene.remove(c.g));
      candidats = {};
      const dec = Math.floor((SIEGES.length - liste.length) / 2);
      liste.forEach((j, k) => {
        const s = SIEGES[Math.min(SIEGES.length - 1, k + dec)], col = j.couleur;
        const g = new THREE.Group(); g.position.set(s[0], 0, s[1]); scene.add(g); g.lookAt(2.5, 0, 16);
        const tex = canvasTex(256, 192, () => {});
        const pod = mesh(geoAcc('pupitre'), toon('#2a1245'), 0, 0.575, 0, g);
        mesh(geoAcc('bordPupitre'), toon(col), 0, 0.6, 0, pod);
        mesh(geoAcc('plaquePupitre'), new THREE.MeshBasicMaterial({ map: tex }), 0, 0.02, 0.405, pod).castShadow = false;
        mesh(geoAcc('buzzer'), toon('#ff2d2d'), 0.42, 0.65, 0.1, pod);
        const guy = new THREE.Group(); guy.position.set(0, 0, -0.75); g.add(guy);
        mesh(geoAcc('corps'), toon(col), 0, 0.95, 0, guy).scale.set(1, 1.5, 0.9);
        const hd = mesh(geoAcc('tete'), toon('#ffd9b8'), 0, 1.85, 0, guy);
        const bras = [-1, 1].map(sg => {
          mesh(geoAcc('oeil'), toon('#16233f'), sg * 0.13, 0.05, 0.33, hd);
          const piv = new THREE.Group(); piv.position.set(sg * 0.42, 1.4, 0.05); guy.add(piv);
          mesh(geoAcc('bras'), toon(col), 0, -0.25, 0, piv).scale.set(1, 2.2, 1);
          return piv;
        });
        const sm = mesh(geoAcc('sourire'), toon('#7a2b2b'), 0, -0.08, 0.335, hd); sm.rotation.z = Math.PI; sm.castShadow = false;
        accessoire(j.avatar, hd, matCandidat);
        // Pour le gros plan : ses ombres d'origine (il s'estompe quand un autre est en vedette, voir opacite) et son aura.
        const aura = new THREE.Sprite(new THREE.SpriteMaterial({ map: lueur, color: new THREE.Color(col).lerp(new THREE.Color('#ffffff'), 0.45), transparent: true, opacity: 0, depthWrite: false }));
        aura.position.set(0, 1.75, -1.5); g.add(aura);
        candidats[j.id] = { g, guy, bras, tex, col, aura, op: 1, saute: 0, salue: 0, ph: k * 1.3, texte: '', pod, hd, av: j.avatar, siege: s };
      });
      if (PD) placerPodium();   // les candidats viennent d'être refaits : on les remet sur le podium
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
  P.saute = (id, duree) => { const c = candidats[id] || tribune[id]; if (c) c.saute = temps + (duree || 2); };
  P.salue = (id, duree) => { if (candidats[id]) candidats[id].salue = temps + (duree || 2); else P.saute(id, duree); };
  P.sauteTous = duree => Object.keys(candidats).concat(Object.keys(tribune)).forEach(id => P.saute(id, duree));
  P.enTribune = id => !!tribune[id];

  // ───────── remise des prix : podium, médailles, coupe ─────────
  // Usage (depuis ecran.html) :
  //   P.podium(ids)       ids = candidats du 1er au dernier. Installe le podium (1 au centre, 2 à gauche, 3 à droite), cache les
  //                       pupitres, met les suivants debout à droite du podium et le présentateur à gauche. À rappeler sans crainte.
  //   P.podium(ids, true) même chose, mais tout le monde attend en rang devant le podium (ordre des pupitres : ne dit rien
  //                       du classement) jusqu'à P.monter(id) ; rappelé sans le second argument, il place tout le monde.
  //   P.monter(id, vite)  le candidat rejoint sa place en sautillant (vite : directement) ; P.arrive(id) : il y est.
  //   P.plan('podium')    plan d'ensemble (calculé selon le nombre de candidats) ; P.plan('joueur:<id>') cadre le candidat là où il est,
  //                       P.plan('marche:<id>') là où il va (on le voit arriver).
  //   P.enAvant(ids)      les autres s'estompent pendant qu'il est mis en avant (voir plus bas) ; P.enAvant(null) : fini.
  //   P.medaille(id, r)   médaille autour du cou : 1 or, 2 argent, 3 bronze, 4 chocolat, 5 carton, 6 cuillère en bois.
  //   P.coupe(id, retard) séquence de 5 s (qui démarre dans « retard » secondes) : le présentateur apporte la coupe, le candidat la brandit, une couronne se pose, confettis.
  //   P.podium(null)      range tout (pupitres, places, médailles, coupe, couronne, présentateur) et arrête P.fete.
  //   P.fete(id)          écran final : tout le monde salue en boucle, d'un bras ; le gagnant « id » lève les deux. P.fete(null) : fini.
  // Tant que le podium est installé, P.h.x, P.h.court, P.h.tourne et P.h.coiffe sont ignorés (P.h.parle et P.h.brasHaut restent lus).
  // Les animations suivent l'horloge réelle : elles durent le même temps sur une machine lente.
  // Marches en ardoise (1re la plus foncée) : aucune des COULEURS des joueurs, pour qu'un candidat ne se fonde pas dans sa marche.
  const POD = { x: 0.4, z: 3, H: [1.95, 1.5, 1.2], DX: [0, -1.5, 1.5], L: 1.5, PROF: 1.3, COUL: ['#3a4670', '#4f5b80', '#646f90'] };
  const POD_HOTE = [POD.x - 3.95, POD.z - 0.1], POD_DON = [POD.x - 1.3, POD.z + 1.75];   // où se tient le présentateur ; où il donne la coupe
  // [disque, ruban, relief] par rang
  const MEDAILLES = [null, ['#ffc400', '#e0202a', '#e89a00'], ['#c3ccdc', '#5b8cff', '#99a5ba'], ['#d2691e', '#18c8b0', '#a84d12'],
    ['#4a2511', '#ff7a3d', '#7a4322'], ['#cfa873', '#8a6a3c', '#e6c79a'], ['#c08a4a', '#8a6a3c', '#c08a4a']];
  let PD = null, podG = null, coupeG = null, couronneG = null, reel = 0, geoMed = null;
  const vTmp = new THREE.Vector3(), vTmp2 = new THREE.Vector3();
  const vif = (col, f) => toon(col, { emissive: col, emissiveIntensity: f === undefined ? 0.3 : f });
  function sansOmbre(o) { o.traverse(m => { m.castShadow = false; m.userData.ombre = false; }); return o; }

  function construirePodium() {
    podG = new THREE.Group(); podG.position.set(POD.x, 0, POD.z); scene.add(podG);
    POD.H.forEach((h, r) => {
      mesh(new THREE.BoxGeometry(POD.L, h, POD.PROF), toon(POD.COUL[r]), POD.DX[r], h / 2, 0, podG);   // un cube uni, rien dessus
      const tex = canvasTex(128, 128, (g, w) => {
        g.clearRect(0, 0, w, w); g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = '112px ' + DISPLAY;
        g.lineJoin = 'round'; g.lineWidth = 14; g.strokeStyle = '#2a1245'; g.strokeText(r + 1, w / 2, w / 2 + 6); g.fillStyle = '#fff'; g.fillText(r + 1, w / 2, w / 2 + 6);
      });
      const cote = Math.min(0.85, h - 0.75);            // le bas de la marche porte la plaque du candidat
      mesh(new THREE.PlaneGeometry(cote, cote), new THREE.MeshBasicMaterial({ map: tex, transparent: true }), POD.DX[r], (0.63 + h - 0.08) / 2, POD.PROF / 2 + 0.012, podG).castShadow = false;
    });
    // la coupe (origine : sous le pied)
    const or = vif('#ffcc1f', 0.35), orM = () => or;
    coupeG = new THREE.Group();
    mesh(new THREE.CylinderGeometry(0.17, 0.21, 0.08, 16), toon('#b3166b'), 0, 0.04, 0, coupeG);
    mesh(new THREE.CylinderGeometry(0.05, 0.08, 0.24, 8), orM(), 0, 0.2, 0, coupeG);
    mesh(new THREE.SphereGeometry(0.075, 10, 8), orM(), 0, 0.3, 0, coupeG);
    mesh(new THREE.CylinderGeometry(0.3, 0.1, 0.42, 18, 1, true), vif('#ffcc1f', 0.35), 0, 0.52, 0, coupeG).material.side = THREE.DoubleSide;
    mesh(new THREE.TorusGeometry(0.3, 0.03, 6, 18), orM(), 0, 0.73, 0, coupeG).rotation.x = Math.PI / 2;
    [-1, 1].forEach(s => { mesh(new THREE.TorusGeometry(0.14, 0.03, 6, 10, Math.PI), orM(), s * 0.27, 0.53, 0, coupeG).rotation.z = -s * Math.PI / 2; });
    sansOmbre(coupeG);
    // la couronne (origine : là où elle touche la tête)
    couronneG = new THREE.Group();
    mesh(new THREE.CylinderGeometry(0.25, 0.21, 0.14, 14, 1, true), vif('#ffcc1f', 0.35), 0, 0.07, 0, couronneG).material.side = THREE.DoubleSide;
    mesh(new THREE.SphereGeometry(0.21, 12, 8, 0, 7, 0, Math.PI / 2), toon('#d81b72'), 0, 0.06, 0, couronneG).scale.y = 0.75;
    const pointe = new THREE.ConeGeometry(0.06, 0.16, 6), perle = new THREE.SphereGeometry(0.045, 8, 6), rouge = vif('#ff2d2d', 0.4);
    for (let k = 0; k < 5; k++) {
      const a = k * Math.PI * 2 / 5 + Math.PI / 2, x = Math.cos(a) * 0.24, z = Math.sin(a) * 0.24;
      mesh(pointe, or, x, 0.21, z, couronneG); mesh(perle, rouge, x, 0.31, z, couronneG);
    }
    sansOmbre(couronneG);
  }

  // Pose le candidat en (x, z) à la hauteur h ; marche : sur une marche du podium (sa plaque passe sur la marche).
  function poser(c, x, z, h, marche) {
    c.hPod = h; c.g.rotation.set(0, 0, 0); c.guy.rotation.y = 0; c.g.position.set(x, h, z + 0.75);   // le personnage est 0,75 derrière l'origine du groupe
    if (!c.plaque) return;
    if (marche) { c.plaque.position.set(0, 0.33 - h, -0.75 + POD.PROF / 2 + 0.012); c.plaque.rotation.x = 0; }
    else { c.plaque.position.set(0, 0.2, 0.05); c.plaque.rotation.x = -0.95; }
  }

  function placerPodium() {
    PD.rangs = {};
    const rang = Object.keys(candidats).filter(id => PD.ids.some(i => String(i) === id)), m = rang.length;   // le rang d'attente
    PD.ids.forEach((id, k) => {
      const c = candidats[id]; if (!c) return;
      PD.rangs[id] = k + 1;
      const marche = k < 3, x = marche ? POD.x + POD.DX[k] : POD.x + 3.15 + (k - 3) * 1.25, z = marche ? POD.z : POD.z + 0.3;
      c.fin = { x, z, h: marche ? POD.H[k] : 0, marche }; delete c.mv;
      c.pod.visible = false;
      c.hPod = 0; c.g.rotation.set(0, 0, 0);
      if (!c.jambes) {                                                   // derrière son pupitre il n'avait pas besoin de jambes
        c.jambes = new THREE.Group(); c.guy.add(c.jambes);
        [-1, 1].forEach(s => {
          mesh(new THREE.CylinderGeometry(0.09, 0.08, 0.4, 8), toon('#1c1033'), s * 0.17, 0.22, 0, c.jambes);
          mesh(new THREE.SphereGeometry(0.13, 10, 8), toon('#fff'), s * 0.17, 0.065, 0.07, c.jambes).scale.set(1, 0.5, 1.6);
        });
        sansOmbre(c.jambes);
        c.plaque = sansOmbre(mesh(new THREE.PlaneGeometry(0.8, 0.6), new THREE.MeshBasicMaterial({ map: c.tex }), 0, 0, 0, c.g));
      }
      c.jambes.visible = c.plaque.visible = true;
      // la file d'attente : seulement les candidats des pupitres (8 au plus), un peu plus serrés au-delà de 6
      if (PD.attente && !PD.montes[id]) poser(c, POD.x + 0.6 + (rang.indexOf(String(id)) - (m - 1) / 2) * (m > 6 ? 1.05 : 1.2), POD.z + 2.0, 0, false);
      else poser(c, x, z, c.fin.h, marche);
    });
    // plan d'ensemble : du présentateur (à gauche) au dernier candidat sur scène (à droite)
    const n = Math.min(8, Math.max(1, ...Object.values(PD.rangs))), g = POD_HOTE[0] - 0.8, d = n > 3 ? POD.x + 3.15 + (n - 4) * 1.25 + 0.7 : POD.x + 2.4, cx = (g + d) / 2;
    const dist = Math.max(9.4, ((d - g) / 2 + 0.5) / 0.68) + (PD.attente ? 2.5 : 0);   // en attente : un peu plus de recul
    PLANS.podium = { pos: [cx, PD.attente ? 4.2 : 3.5, POD.z + dist], look: [cx, 1.95, POD.z] };
    recadrer();
  }
  // Les places ont changé : le plan en cours (podium ou gros plan) est visé de nouveau.
  function recadrer() { const nom = cam.nom; cam.nom = ''; if (nom === 'podium' || nom.indexOf('joueur:') === 0 || nom.indexOf('marche:') === 0) P.plan(nom, false, cam.v); }

  P.podium = function (ids, attente) {
    if (!P.ok) return;
    const sig = ids && ids.length ? ids.join('|') : '';
    if (PD && PD.sig === sig) { if (!attente && PD.attente) ids.forEach(id => P.monter(id, true)); return; }
    if (PD) {                                             // on range tout
      Object.keys(PD.med).forEach(id => { const m = PD.med[id].g; if (m.parent) m.parent.remove(m); });
      [coupeG, couronneG].forEach(o => { if (o.parent) o.parent.remove(o); });
      podG.visible = false; hostParts.desk.visible = true;
      Object.keys(candidats).forEach(id => {
        const c = candidats[id]; if (c.hPod === undefined) return;
        delete c.hPod; delete c.mv; c.guy.rotation.y = 0; c.pod.visible = true; c.jambes.visible = c.plaque.visible = false;
        c.g.position.set(c.siege[0], 0, c.siege[1]); c.g.lookAt(2.5, 0, 16);
      });
      PD = null; avant = null; rangerTableau(); recadrer();
    }
    if (!sig) { fete = null; return; }
    if (!podG) construirePodium();
    PD = { sig, ids: ids.slice(), rangs: {}, med: {}, coupe: null, t0: performance.now() / 1000, attente: !!attente, montes: {} };
    podG.visible = true; hostParts.desk.visible = false;
    placerPodium();
  };

  P.monter = function (id, vite) {
    const c = candidats[id];
    if (!P.ok || !PD || !c || !c.fin || PD.montes[id]) return;
    PD.montes[id] = true;
    const f = c.fin, p = c.g.position;
    if (vite) return poser(c, f.x, f.z, f.h, f.marche);
    const de = [p.x, p.z - 0.75, c.hPod], d = Math.hypot(f.x - de[0], f.z - de[1]);
    c.mv = { t0: performance.now() / 1000, d: 0.9 + d * 0.3, de, f, sauts: Math.max(2, Math.round(d / 0.75)) };
  };
  P.arrive = id => !!(PD && PD.montes[id] && candidats[id] && !candidats[id].mv);

  // Rend true quand la médaille vient d'être remise (pour le faire saluer à ce moment-là, pas quand le podium est refait).
  P.medaille = function (id, rang) {
    if (!P.ok || !PD || !candidats[id] || PD.med[id]) return false;
    rang = Math.max(1, Math.min(6, rang | 0));
    if (!geoMed) geoMed = { ruban: new THREE.TorusGeometry(0.33, 0.032, 6, 20), disque: new THREE.CylinderGeometry(0.17, 0.17, 0.045, 20), relief: new THREE.CylinderGeometry(0.11, 0.11, 0.065, 16),
      carton: new THREE.BoxGeometry(0.3, 0.045, 0.3), manche: new THREE.CylinderGeometry(0.03, 0.04, 0.46, 8), creux: new THREE.SphereGeometry(0.15, 12, 10) };
    const coul = MEDAILLES[rang], g = new THREE.Group();
    // Le ruban fait le tour du cou et descend sur la poitrine ; le disque est posé à plat sur le torse.
    const ruban = mesh(geoMed.ruban, vif(coul[1]), 0, 1.325, 0.125, g); ruban.rotation.x = -1.0; ruban.scale.z = 1.6;
    if (rang === 6) {                                     // la cuillère en bois pend au ruban
      const bois = vif(coul[0], 0.25);
      mesh(geoMed.manche, bois, 0, 0.96, 0.43, g).rotation.x = -0.12;
      mesh(geoMed.creux, bois, 0, 0.66, 0.44, g).scale.set(0.95, 1.25, 0.4);
      mesh(geoMed.creux, vif('#8a5a2b', 0.25), 0, 0.66, 0.475, g).scale.set(0.68, 0.95, 0.25);
    } else {
      const d = new THREE.Group(); d.position.set(0, 1.08, 0.415); d.rotation.x = Math.PI / 2 - 0.22; g.add(d);
      mesh(rang === 5 ? geoMed.carton : geoMed.disque, vif(coul[0]), 0, 0, 0, d).rotation.y = rang === 5 ? 0.2 : 0;
      mesh(geoMed.relief, vif(coul[2]), 0, 0, 0, d);
    }
    sansOmbre(g);
    PD.med[id] = { g, rang, t0: performance.now() / 1000 };
    return true;
  };

  P.coupe = function (id, retard, lancer) {   // retard (s) : la séquence démarre un peu plus tard (calée sur la voix)
    if (!P.ok || !PD || PD.coupe || !candidats[id]) return;
    // lancer : le gagnant tient le tableau et le jette avant de prendre la coupe (voir animerTableau)
    PD.coupe = { id, t0: performance.now() / 1000 + (retard || 0), dep: [host.position.x, host.position.z], lance: false, lancer: lancer || null };
  };

  // Place du présentateur pendant le podium. Rend { marche, rot, porte (-1 ou 0..1 : il tend la coupe), haut }.
  function hotePodium(dt) {
    const q = PD.coupe, tc = q ? reel - q.t0 : -1, p = host.position, r = { marche: false, rot: 0.45, porte: -1, haut: false };
    const entre = (a, b, e) => { p.x = a[0] + (b[0] - a[0]) * e; p.z = a[1] + (b[1] - a[1]) * e; };
    const aTerre = q && CAD.moum && reel - CAD.moum.t0 < 2.8;          // assommé par le tableau : il ne bouge plus
    if (aTerre) q.ko = true;
    if (q && tc < 0) entre(q.dep, POD_DON, 0);              // la séquence n'a pas encore commencé
    else if (aTerre) {   // sonné, il titube deux pas vers le public (sinon il tomberait dans le podium), puis à la renverse
      const tm = reel - CAD.moum.t0;
      if (!q.koDe) { q.koDe = [p.x, p.z]; q.koA = [p.x + 0.3, p.z + 2.0]; }
      entre(q.koDe, q.koA, ease(tm / 0.45)); r.marche = tm < 0.45; r.rot = 0.3;
    }
    else if (q && tc < 1.9) { entre(q.dep, POD_DON, ease(tc / 1.9)); r.marche = true; r.porte = 0; r.rot = Math.atan2(POD_DON[0] - q.dep[0], POD_DON[1] - q.dep[1]); }
    else if (q && tc < 3.1) { entre(q.dep, POD_DON, 1); r.porte = ease((tc - 1.9) / 0.5); r.rot = Math.atan2(POD.x - POD_DON[0], POD.z - POD_DON[1]); }
    else if (q && tc < 4.4 && !q.ko) { entre(POD_DON, POD_HOTE, ease((tc - 3.1) / 1.3)); r.marche = true; r.haut = true; r.rot = 0.25; }
    else {   // (relevé après le tableau : il rejoint sa place à son pas, sans saut)
      const dx = POD_HOTE[0] - p.x, dz = POD_HOTE[1] - p.z, d = Math.hypot(dx, dz);
      if (d > 0.03) { const pas = Math.min(d, 4.5 * dt); p.x += dx / d * pas; p.z += dz / d * pas; r.marche = d > 0.15; if (r.marche) r.rot = Math.atan2(dx, dz); }
      r.haut = !!q;
    }
    return r;
  }

  function animerPodium(t) {
    if (!PD) return;
    const k = ease((reel - PD.t0) / 0.6);                 // le podium sort du sol
    podG.scale.y = Math.max(0.001, k);
    Object.keys(PD.rangs).forEach(id => {
      const c = candidats[id]; if (!c || c.hPod === undefined) return;
      const m = c.mv;
      if (!m) { c.g.position.y = c.hPod * k; return; }
      // en route vers sa place : petits sauts, et un grand bond pour monter sur la marche
      const e = Math.min(1, (reel - m.t0) / m.d), f = ease(e), dx = m.f.x - m.de[0], dz = m.f.z - m.de[1];
      c.g.position.set(m.de[0] + dx * f, m.de[2] + (m.f.h - m.de[2]) * f + Math.abs(Math.sin(e * Math.PI * m.sauts)) * 0.3 + (m.f.h > 0 ? Math.sin(e * Math.PI) * 0.7 : 0), m.de[1] + dz * f + 0.75);
      c.guy.rotation.y = Math.atan2(dx, dz) * (1 - ease((e - 0.7) / 0.3));   // il regarde où il va, puis se retourne vers le public
      if (e >= 1) { delete c.mv; poser(c, m.f.x, m.f.z, m.f.h, m.f.marche); }
    });
    Object.keys(PD.med).forEach(id => {
      const m = PD.med[id], c = candidats[id]; if (!c) return;
      if (m.g.parent !== c.guy) c.guy.add(m.g);
      const e = (reel - m.t0) / 0.7, f = ease(e), s = e < 1 ? 0.5 + 0.5 * f + Math.sin(Math.max(0, e) * Math.PI) * 0.3 : 1;
      m.g.position.y = (1 - f) * 0.95 + 1.3 * (1 - s); m.g.scale.setScalar(s);
    });
    const q = PD.coupe, c = q && candidats[q.id]; if (!c || reel < q.t0) return;
    const tc = reel - q.t0, a = ease((tc - 2.2) / 0.5), b = ease((tc - 3.0) / 0.5);
    // Le candidat tend le bras, reçoit la coupe, puis la brandit (ses bras : priorité sur le salut et les sauts).
    const th = 0.35 + a * 1.1 + b * 1.4 + (b >= 1 ? Math.sin(t * 5) * 0.07 : 0);
    c.bras[1].rotation.z = th;
    if (b > 0) c.bras[0].rotation.z = -0.35 - b * (2.2 + Math.sin(t * 9) * 0.25);
    const main = vTmp.set(0.42 + 0.52 * Math.sin(th), 1.4 - 0.52 * Math.cos(th), 0.05);
    const S = 1.2;
    if (tc < 3.0) {
      if (coupeG.parent !== scene) scene.add(coupeG);
      host.updateMatrixWorld(true);
      const dep = hostParts.armFree.localToWorld(vTmp2.set(0, -0.86, 0)); dep.y += 0.14;
      if (tc > 2.5) {                                     // elle passe d'une main à l'autre, avec un petit saut
        const e = ease((tc - 2.5) / 0.5); c.guy.updateWorldMatrix(true, false);
        dep.lerp(c.guy.localToWorld(main), e); dep.y += Math.sin(e * Math.PI) * 0.45;
      }
      coupeG.position.copy(dep); coupeG.rotation.set(0, host.rotation.y, 0); coupeG.scale.setScalar(S * ease(tc / 0.3));
    } else {
      if (coupeG.parent !== c.guy) c.guy.add(coupeG);
      coupeG.position.copy(main); coupeG.rotation.set(0, 0, -0.28 * b); coupeG.scale.setScalar(S);
      if (!q.lance) { q.lance = true; P.confettis(c.g.position.x, c.g.position.y + 3.6, c.g.position.z - 0.75); c.saute = Math.max(c.saute, temps + 1.5); }
    }
    if (tc >= 3.5) {
      if (couronneG.parent !== c.hd) c.hd.add(couronneG);
      const e = ease((tc - 3.5) / 0.6), haut = SOMMET[c.av] || 0.29;
      couronneG.position.set(0, haut + (1 - e) * 0.7, 0); couronneG.rotation.set(0, (1 - e) * 7, 0.12 * e);
      couronneG.scale.setScalar((c.av === 5 ? 0.85 : 1) * (0.3 + 0.7 * e + Math.sin(e * Math.PI) * 0.25));
    }
  }

  // ───────── mise en avant (remise des prix) ─────────
  // P.enAvant(ids) : tant qu'un candidat (ou un groupe) est mis en avant sur le podium, les autres candidats et la tribune
  // disparaissent (fondu doux jusqu'à OP_CACHE : invisibles, demande du propriétaire, « à moitié » ne suffisait pas), et le
  // présentateur s'estompe à OP_FOND s'il passe entre la caméra et lui (sauf quand il apporte la coupe).
  // P.enAvant(null) : tout le monde redevient opaque. P.podium(null) l'annule aussi.
  const OP_FOND = 0.3, OP_CACHE = 0, fonduTrib = { op: 1, vu: 1 }, fonduHote = { op: 1 }, rayon = new THREE.Raycaster();
  let avant = null, tRayon = 0, hoteDevant = false;
  P.enAvant = ids => {
    const sig = ids && ids.length ? ids.map(String).join('|') : '';
    if (sig !== (avant ? avant.sig : '')) avant = sig ? { sig, ids: new Set(ids.map(String)) } : null;
  };
  // Écran final : tout le monde salue (voir la boucle de image) ; le gagnant lève les deux bras.
  let fete = null;
  P.fete = id => { fete = id == null ? null : { id: String(id) }; };
  const approche = (op, cible, k) => Math.abs(cible - op) <= 0.01 ? cible : op + (cible - op) * k;
  // Opacité d'un groupe (matériaux propres au groupe, ou partagés par des objets qui s'estompent ensemble, comme la
  // tribune). Chaque matériau garde son réglage d'origine pour y revenir ; les pièces ajoutées en route (médaille, coupe,
  // jambes) sont prises au passage. depthWrite reste actif à mi-transparence (pas d'effet « rayons X » à l'intérieur
  // d'un personnage) et se coupe pour le presque invisible du gros plan.
  function opacite(g, op) {
    g.visible = op > 0.01;                                // complètement estompé : plus dessiné du tout (ni ombre ni reflet)
    g.traverse(o => {
      if (!o.isMesh || !o.material) return;
      (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => {
        const u = m.userData.orig || (m.userData.orig = { transparent: m.transparent, opacity: m.opacity, depthWrite: m.depthWrite });
        const tr = op < 1 || u.transparent;
        if (m.transparent !== tr) { m.transparent = tr; m.needsUpdate = true; }
        m.opacity = u.opacity * op; m.depthWrite = op < 1 ? op > 0.2 : u.depthWrite;
      });
      if (o.userData.ombre === undefined) o.userData.ombre = o.castShadow;
      o.castShadow = op > 0.5 && o.userData.ombre !== false;
    });
  }
  // Le présentateur est-il entre la caméra et la tête ou le buste d'un candidat mis en avant ?
  function hoteCache() {
    for (const id of avant.ids) {
      const c = candidats[id]; if (!c) continue;
      for (const h of [1.85, 1.1]) {
        const p = c.guy.localToWorld(vTmp.set(0, h, 0)), d = p.distanceTo(camera.position);
        rayon.set(camera.position, p.sub(camera.position).normalize()); rayon.far = d;
        if (rayon.intersectObject(host, true).length) return true;
      }
    }
    return false;
  }

  // ───────── le tableau (licorne ou chaton) ─────────
  // Offert à la dernière place pendant l'intermède, gardé en main toute la partie (pupitre, podium, écran final).
  // Usage (depuis ecran.html) :
  //   P.cadeau(id, url)          qui tient le tableau (url : son image) ; P.cadeau(null) : plus personne (rien n'est montré).
  //   P.remise(id)               intermède : Jean-Mi apporte le tableau au candidat (au pupitre) ; en tribune, le tableau
  //                              tombe du ciel devant lui. P.remise(null) : fini (le tableau est alors dans ses mains).
  //   P.cadeauHumeur(h, duree)   'fier' : il le brandit ; 'calin' : il le serre contre lui ; sinon il le tient, simplement.
  //   P.coupe(id, retard, lancer) lancer = {issue: 'coulisse'|'candidat'|'jeanmi', cible} : le gagnant jette le tableau
  //                              par-dessus l'épaule juste avant de prendre la coupe (voir animerTableau).
  //   P.tableauPose()            vrai dès que le tableau jeté est retombé ; P.surTableau(issue) est appelé à ce moment-là.
  // Le tableau est rattaché à chaque image au candidat qui le tient : il survit aux plateaux refaits (P.joueurs, P.podium).
  const T_JET = 2.0, T_VOL = 1.1, T_REM = { marche: 1.4, tend: 2.0, donne: 2.6 };
  const POSES = {   // bras gauche [rotation x, rotation z], centre du tableau par rapport à la main, inclinaison [x, z]
    pupitre: [-1.25, 0.35, [0.02, 0.2, 0.04], [-0.15, 0.08]],   // au-dessus du pupitre (la main au repos y serait cachée)
    podium: [-0.35, -0.45, [0, 0.12, 0.08], [0, -0.1]],         // sur le côté : la médaille est sur la poitrine
    fier: [0, -2.75, [0, 0.24, 0], [0, 0.15]],                    // brandi bien haut
    calin: [-1.45, 0.95, [0.05, -0.12, 0.06], [-0.1, 0.4]],       // serré contre lui
    lance: [-3.5, -0.2, [0, 0.15, -0.05], [0.7, 0]],              // l'élan, par-dessus l'épaule
  };
  const CAD = { id: null, url: '', g: null, tex: null, humeur: '', fin: 0, p: null, vol: null, bonk: null, moum: null };
  let REM = null, etoilesG = null;
  const eTmp = new THREE.Euler(), vTmp3 = new THREE.Vector3();
  function construireTableau() {
    const g = new THREE.Group(), W = 0.56, H = 0.42, B = 0.06;
    CAD.tex = canvasTex(256, 192, (x, w, h) => { x.fillStyle = '#fff6e0'; x.fillRect(0, 0, w, h); });
    mesh(new THREE.BoxGeometry(W + 2 * B, H + 2 * B, 0.04), toon('#6b3a1e'), 0, 0, -0.025, g);           // le dos, en bois
    mesh(new THREE.PlaneGeometry(W, H), new THREE.MeshBasicMaterial({ map: CAD.tex }), 0, 0, 0.004, g).castShadow = false;
    const or = vif('#ffcc1f', 0.3);                                                                       // le cadre doré
    [[0, (H + B) / 2, W + 2 * B, B], [0, -(H + B) / 2, W + 2 * B, B], [(W + B) / 2, 0, B, H], [-(W + B) / 2, 0, B, H]]
      .forEach(([x, y, w, h]) => mesh(new THREE.BoxGeometry(w, h, 0.05), or, x, y, 0.005, g));
    CAD.g = g;
  }
  P.cadeau = function (id, url) {
    if (!P.ok) return;
    id = id == null ? null : String(id);
    if (id && !CAD.g) construireTableau();
    if (id !== CAD.id) { CAD.id = id; CAD.vol = null; CAD.humeur = ''; CAD.p = null; }
    if (url && url !== CAD.url && CAD.g) {   // l'image ne se charge que dans un tableau construit
      CAD.url = url;
      const img = new Image();
      img.onload = () => CAD.tex.redraw((x, w, h) => { x.fillStyle = '#fff'; x.fillRect(0, 0, w, h); x.drawImage(img, 0, 0, w, h); });
      img.src = url;
    }
  };
  P.cadeauHumeur = (h, duree) => { CAD.humeur = h || ''; CAD.fin = temps + (duree || 3); };
  P.tableauPose = () => !!(CAD.vol && CAD.vol.pose);
  P.surTableau = null;
  // Où Jean-Mi se tient pour donner le tableau : derrière le candidat, un peu sur sa gauche (côté caméra, il ne le cache pas).
  function placeRemise(c) { c.guy.updateWorldMatrix(true, false); const p = c.guy.getWorldPosition(vTmp3); return [p.x - 1.6, p.z - 0.6, p.x, p.z]; }
  P.remise = function (id) {
    if (!P.ok) return;
    if (id == null) { REM = null; return; }
    id = String(id);
    if (REM && REM.id === id) return;
    const c = candidats[id];
    if (!c || PD) { REM = { id, t0: reel, pop: true }; return; }   // en tribune : il tombe du ciel
    const [x, z, cx, cz] = placeRemise(c);
    REM = { id, t0: reel, de: [x - 3.4, z], a: [x, z], c: [cx, cz] };
  };
  function hoteRemise() {
    const tr = reel - REM.t0, p = host.position, r = { marche: false, rot: 0.45, porte: -1, haut: false };
    if (REM.pop) { p.x += (P.h.x - p.x) * 0.2; p.z = 1.6; r.rot = 0.5; return r; }
    const entre = e => { p.x = REM.de[0] + (REM.a[0] - REM.de[0]) * e; p.z = REM.de[1] + (REM.a[1] - REM.de[1]) * e; };
    const versLui = Math.atan2(REM.c[0] - REM.a[0], REM.c[1] - REM.a[1]);
    if (tr < T_REM.marche) { entre(ease(tr / T_REM.marche)); r.marche = true; r.porte = 0; r.rot = Math.PI / 2; }
    else if (tr < T_REM.donne) { entre(1); r.porte = ease((tr - T_REM.marche) / (T_REM.tend - T_REM.marche)); r.rot = versLui; }
    else { entre(1); r.haut = true; r.rot = 0.3; }
    return r;
  }
  // La pose du candidat qui tient le tableau : son bras gauche, et la place du tableau dans son repère (c.guy).
  // Les poses s'enchaînent en douceur (CAD.p suit la pose voulue), même sur une machine lente.
  function poseTableau(c, nom, t, dtr) {
    const v = POSES[nom], k = nom === 'lance' ? 1 - Math.exp(-dtr * 16) : 1 - Math.exp(-dtr * 7);
    const cible = [v[0], v[1], v[2][0], v[2][1], v[2][2], v[3][0], v[3][1]];
    if (nom === 'fier') { cible[1] += Math.sin(t * (fete ? 7 : 5)) * (fete ? 0.4 : 0.15); cible[6] += Math.sin(t * 5) * 0.12; }   // il l'agite
    if (nom === 'calin') cible[6] += Math.sin(t * 4) * 0.12;                                                         // il le berce
    if (!CAD.p) CAD.p = cible.slice(); else CAD.p = CAD.p.map((x, i) => x + (cible[i] - x) * k);
    const q = CAD.p, bras = c.bras[0];
    bras.rotation.set(q[0], 0, q[1]); bras.updateMatrix();
    const main = vTmp.set(0, -0.55, 0).applyMatrix4(bras.matrix);
    if (nom === 'calin') { c.bras[1].rotation.set(-1.45, 0, -0.95); c.guy.rotation.z = Math.sin(t * 4) * 0.06; }   // les deux bras, et il se balance
    return { pos: main.add(vTmp2.set(q[2], q[3], q[4])), rot: eTmp.set(q[5], 0, q[6]) };
  }
  function rattacher(g, parent, op) { if (g.parent !== parent) { parent.add(g); opacite(g, op); } }
  function animerTableau(t, dtr) {
    const g = CAD.g; if (!g) return;
    const q = PD && PD.coupe, L = q && q.lancer && String(q.id) === CAD.id ? q : null, tc = L ? reel - L.t0 : -1;
    if (L && tc >= T_JET) return volTableau(L);
    const c = CAD.id && candidats[CAD.id], tb = CAD.id && tribune[CAD.id];
    if (!c && !tb) { if (g.parent) g.parent.remove(g); return; }
    const rem = REM && REM.id === CAD.id ? REM : null, tr = rem ? reel - rem.t0 : 99;
    if (tb) {   // en tribune : posé devant lui (ces petits avatars n'ont pas de bras) ; à la remise, il tombe du ciel
      rattacher(g, tb.g, fonduTrib.op);
      const e = rem ? Math.min(1, tr / 0.7) : 1;
      g.position.set(0.05, 0.62 + (1 - ease(e)) * 2.2, 0.33); g.rotation.set(-0.1, (1 - e) * 9, 0.08);
      g.scale.setScalar(0.62 * (e < 1 ? 0.4 + 0.6 * e + Math.sin(e * Math.PI) * 0.3 : 1));
      return;
    }
    g.scale.setScalar(1);
    let nom = PD ? 'podium' : 'pupitre';
    if (CAD.humeur && CAD.fin > t) nom = CAD.humeur;
    if (c.saute > t || (fete && fete.id !== CAD.id)) nom = 'fier';            // il saute de joie, il salue à la fin : avec le tableau
    if (rem && !rem.pop && tr >= T_REM.donne && tr < T_REM.donne + 2.5) nom = 'calin';   // tout juste reçu : un câlin
    if (L && tc >= T_JET - 0.6) nom = 'lance';
    const pose = poseTableau(c, nom, t, dtr);
    if (rem && rem.pop && tr < 0.7) {                                           // sans Jean-Mi : il tombe du ciel dans ses mains
      const e = tr / 0.7; pose.pos.y += (1 - ease(e)) * 2.5; pose.rot.y = (1 - e) * 9;
    }
    if (rem && !rem.pop && tr < T_REM.donne) {                                  // encore dans la main de Jean-Mi, puis d'une main à l'autre
      if (g.parent !== scene) { scene.add(g); opacite(g, 1); }
      host.updateMatrixWorld(true);
      const dep = hostParts.armFree.localToWorld(vTmp3.set(0, -0.86, 0)); dep.y += 0.3;
      if (tr > T_REM.tend) {
        const e = ease((tr - T_REM.tend) / (T_REM.donne - T_REM.tend)); c.guy.updateWorldMatrix(true, false);
        dep.lerp(c.guy.localToWorld(pose.pos), e); dep.y += Math.sin(e * Math.PI) * 0.4;
      }
      g.position.copy(dep); g.rotation.set(0, host.rotation.y * 0.5, 0);
      return;
    }
    rattacher(g, c.guy, c.op);
    g.position.copy(pose.pos); g.rotation.copy(pose.rot);
  }
  // Le tableau jeté : il vole en tournoyant vers sa destination, retombe, et ce qui s'ensuit (bosse, moumoute, fracas).
  function volTableau(L) {
    const g = CAD.g, V = CAD.vol || (CAD.vol = { t0: L.t0 + T_JET, issue: L.lancer.issue, cible: String(L.lancer.cible), pose: false });
    if (!V.de) { if (!g.parent) scene.add(g); g.updateWorldMatrix(true, false); V.de = g.getWorldPosition(new THREE.Vector3()); scene.attach(g); opacite(g, 1); }
    const e = (reel - V.t0) / T_VOL, c = candidats[V.cible], but = vTmp2;
    if (V.issue === 'jeanmi') { host.updateMatrixWorld(true); hostParts.head.getWorldPosition(but); but.y += 0.45; }
    else if (V.issue === 'candidat' && c) { c.hd.updateWorldMatrix(true, false); c.hd.getWorldPosition(but); but.y += 0.35; }
    else but.set(-12, 2.5, -8);                                                  // en coulisse, loin derrière
    if (!V.pose) {
      if (e < 1) {
        g.position.lerpVectors(V.de, but, e); g.position.y += Math.sin(e * Math.PI) * (V.issue === 'coulisse' ? 3.5 : 2.4);
        g.rotation.set(0.3 + e * 2, e * 3, e * 14);                           // il tournoie, l'image presque toujours face au public
        return;
      }
      V.pose = true; V.chute = but.clone(); V.tp = reel;
      if (V.issue === 'coulisse') g.visible = false;
      if (V.issue === 'candidat' && c) CAD.bonk = { id: V.cible, t0: reel };
      if (V.issue === 'jeanmi') CAD.moum = { t0: reel };
      if (P.surTableau) P.surTableau(V.issue);
      return;
    }
    if (V.issue === 'coulisse') return;
    // il rebondit sur la tête et retombe à plat par terre, à côté
    const f = Math.min(1, (reel - V.tp) / 0.7);
    g.position.set(V.chute.x + 0.7 * f, Math.max(0.04, V.chute.y * (1 - f) + Math.sin(f * Math.PI) * 0.6), V.chute.z + 0.5 * f);
    g.rotation.set(-Math.PI / 2 * ease(f), 0, 0.5 + f * 2);
  }
  // Les suites du tableau jeté : le candidat touché voit des étoiles, la moumoute de Jean-Mi s'envole puis revient.
  function animerSuites(t) {
    const b = CAD.bonk;
    if (b) {
      const c = candidats[b.id], tb = reel - b.t0;
      if (!etoilesG) {
        etoilesG = new THREE.Group();
        const forme = new THREE.Shape();
        for (let k = 0; k < 10; k++) { const a = k * Math.PI / 5 + Math.PI / 2, r = k % 2 ? 0.05 : 0.12; forme[k ? 'lineTo' : 'moveTo'](Math.cos(a) * r, Math.sin(a) * r); }
        const geo = new THREE.ShapeGeometry(forme), mat = new THREE.MeshBasicMaterial({ color: '#ffe14d', side: THREE.DoubleSide });
        for (let k = 0; k < 5; k++) { const s = new THREE.Mesh(geo, mat); s.position.set(Math.cos(k * 1.257) * 0.38, 0, Math.sin(k * 1.257) * 0.38); etoilesG.add(s); }
      }
      if (!c) {
        if (etoilesG.parent) etoilesG.parent.remove(etoilesG);
      } else {   // il reste K.-O. jusqu'à la fin (rangerTableau) : les étoiles tournent toujours au-dessus de sa tête
        if (etoilesG.parent !== c.hd) c.hd.add(etoilesG);
        etoilesG.position.set(0, (SOMMET[c.av] || 0.29) + 0.12, 0); etoilesG.rotation.y = t * 6;
        etoilesG.children.forEach(s => s.lookAt(camera.position));
        const tasse = 1 - ease((tb - 0.9) / 0.3), chute = ease((tb - 1.1) / 0.45);
        const rebond = tb > 1.55 && tb < 1.95 ? Math.sin((tb - 1.55) / 0.4 * Math.PI) * 0.18 : 0;
        c.guy.scale.set(1 + 0.1 * tasse, 1 - 0.22 * tasse, 1 + 0.1 * tasse);        // tassé par le choc…
        c.guy.rotation.z = Math.sin(t * 9) * 0.22 * (1 - chute);                    // …il tangue…
        c.guy.rotation.x = -1.5 * chute + rebond;                                     // …tombe à la renverse, et y reste
        c.bras.forEach((br, k) => { br.rotation.z = (k ? 1 : -1) * (0.35 + 1.0 * chute) + Math.sin(t * 2 + k) * 0.05 * chute; });   // bras en croix
      }
    }
    const m = CAD.moum, mo = hostParts.moumoute;
    if (m) {
      const tm = reel - m.t0;
      if (!m.de) { host.updateMatrixWorld(true); m.de = mo.getWorldPosition(new THREE.Vector3()); scene.attach(mo); m.sol = new THREE.Vector3(m.de.x - 1.3, 0.25, m.de.z + 0.6); }
      const tombe = ease((tm - 0.4) / 0.4) * (1 - ease((tm - 2.3) / 0.5)), rebondJ = tm > 0.8 && tm < 1.15 ? Math.sin((tm - 0.8) / 0.35 * Math.PI) * 0.15 : 0;
      host.rotation.x = -1.45 * tombe + rebondJ;                                 // Jean-Mi tombe à la renverse, puis se relève
      if (tm < 0.9) {                                                            // elle s'envole en tournoyant…
        const e = tm / 0.9; mo.position.lerpVectors(m.de, m.sol, e); mo.position.y += Math.sin(e * Math.PI) * 1.4; mo.rotation.set(e * 6, e * 3, e * 9);
      } else if (tm < 2.6) { mo.position.copy(m.sol); mo.rotation.set(Math.PI, 0, 0.3); }   // …atterrit à l'envers…
      else if (tm < 3.2) {                                                       // …et lui revient sur la tête d'un bond
        const e = (tm - 2.6) / 0.6; host.updateMatrixWorld(true); const h = hostParts.head.getWorldPosition(vTmp3);
        mo.position.lerpVectors(m.sol, h, ease(e)); mo.position.y += Math.sin(e * Math.PI) * 1.2; mo.rotation.set(Math.PI * (1 - e), 0, 0.3 * (1 - e));
      } else { CAD.moum = null; host.rotation.x = 0; remettreMoumoute(); }
    }
  }
  function remettreMoumoute() { const mo = hostParts.moumoute; if (mo.parent !== hostParts.head) hostParts.head.add(mo); mo.position.set(0, 0, 0); mo.rotation.set(0, 0, 0); }
  // Tout ce que le tableau jeté a dérangé revient à sa place (P.podium(null) : nouvelle partie, retour aux pupitres).
  function rangerTableau() {
    CAD.vol = null; CAD.moum = null; host.rotation.x = 0; remettreMoumoute();
    if (CAD.bonk) { const c = candidats[CAD.bonk.id]; if (c) { c.guy.rotation.z = c.guy.rotation.x = 0; c.guy.scale.set(1, 1, 1); } CAD.bonk = null; }
    if (etoilesG && etoilesG.parent) etoilesG.parent.remove(etoilesG);
  }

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
    podium: { pos: [1.6, 3.5, 12.4], look: [1.6, 1.95, 3] },   // recalculé par P.podium selon le nombre de candidats
  };
  const cam = { pos: new THREE.Vector3(), look: new THREE.Vector3(), posG: new THREE.Vector3(), lookG: new THREE.Vector3(), v: 2.6, nom: '' };
  P.plan = function (nom, instant, vitesse) {
    if (!P.ok || (nom === cam.nom && !instant)) return;
    let s = PLANS[nom];
    if (!s && nom.indexOf('joueur:') === 0 && tribune[nom.slice(7)]) {
      // un joueur de la tribune : cadré sur son gradin (dans la moitié droite, comme aux pupitres)
      const p = tribune[nom.slice(7)].g.position;
      s = { pos: [p.x - 0.2, p.y + 1.9, p.z + 3.4], look: [p.x - 0.75, p.y + 0.75, p.z] };
    }
    if (!s && nom === 'tribune' && Object.keys(tribune).length) {
      const ps = Object.values(tribune).map(t => t.g.position), cx = ps.reduce((a, p) => a + p.x, 0) / ps.length, cz = ps.reduce((a, p) => a + p.z, 0) / ps.length;
      s = { pos: [cx - 0.3, 7.2, cz + 9.5], look: [cx, 1.0, cz - 0.4] };   // en hauteur : par-dessus les pupitres
    }
    if (!s && nom.indexOf('remise:') === 0) {
      // Intermède : Jean-Mi apporte le tableau (voir P.remise) ; on voit le candidat et la place de Jean-Mi, derrière sur sa gauche.
      const c = candidats[nom.slice(7)];
      if (!c || PD) return P.plan('joueur:' + nom.slice(7), instant, vitesse);
      const [x, z, cx, cz] = placeRemise(c), mx = (x + cx) / 2;
      s = { pos: [mx - 0.5, 3.6, cz + 6.4], look: [mx, 1.9, (z + cz) / 2] };
    }
    if (!s && nom.indexOf('marche:') === 0) {
      // Remise des prix : cadré d'avance sur la place où il va (il entre dans le champ en sautillant), dans la moitié
      // droite de l'image comme le gros plan (le carton de son nom occupe la gauche et ne le cache jamais).
      const c = candidats[nom.slice(7)]; if (!PD || !c || !c.fin) return;
      const f = c.fin, z = f.z + 0.75;
      s = { pos: [f.x - 1.55, f.h + 2.5, z + 3.75], look: [f.x - 1.25, f.h + 1.62, z - 0.75] };
    }
    if (!s && nom.indexOf('joueur:') === 0) {
      const c = candidats[nom.slice(7)]; if (!c) return;
      const p = c.g.position;
      // Sur le podium : cadré sur sa place (marche comprise), un peu plus large pour voir la médaille et la coupe.
      if (PD && c.hPod !== undefined) s = { pos: [p.x - 1.55, c.hPod + 2.5, p.z + 3.75], look: [p.x - 1.25, c.hPod + 1.62, p.z - 0.75] }; else
      // Le candidat est cadré dans la moitié droite : son carton (nom, avatar) occupe la gauche de l'écran.
      // Caméra proche et un peu à gauche : le voisin de gauche (plus près de l'objectif) reste presque hors champ.
      s = { pos: [p.x - 1.3, 2.75, p.z + 3.3], look: [p.x - 1.0, 1.95, p.z - 0.5] };
    }
    if (!s) return;
    vedette = nom.indexOf('joueur:') === 0 || nom.indexOf('marche:') === 0 || nom.indexOf('remise:') === 0 ? nom.slice(7) : '';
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
  P.confettisSur = id => { const c = candidats[id]; if (c) P.confettis(c.g.position.x, c.g.position.y + 3.4, c.g.position.z); };
  P.actif = v => { actif = v; };

  function image(ms) {
    requestAnimationFrame(image);
    const dtr = Math.min((ms - tPrec) / 1000 || 0, 0.5), dt = Math.min(dtr, 0.05); tPrec = ms; reel = ms / 1000;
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
    const kf = 1 - Math.exp(-dtr * 6);                   // fondus : environ un demi-seconde, même sur une machine lente
    Object.keys(candidats).forEach(id => {
      const c = candidats[id];
      // Gros plan : le candidat en vedette garde son aura, les autres deviennent presque transparents.
      // Sur le podium : seul P.enAvant cache ceux qui ne sont pas mis en avant.
      const moi = vedette === id, cible = PD ? (avant && !avant.ids.has(id) ? OP_CACHE : 1) : vedette && candidats[vedette] && !moi ? 0.07 : 1;
      if (c.op !== cible || c.op < 1) { c.op = approche(c.op, cible, kf); opacite(c.g, c.op); }
      const am = c.aura.material; am.opacity += ((moi ? 0.95 : 0) - am.opacity) * 0.12; c.aura.visible = am.opacity > 0.01;
      const ta = 4.3 + Math.sin(t * 3) * 0.3; c.aura.scale.set(ta, ta, 1);
      let y = PD ? 0 : Math.abs(Math.sin(t * 2 + c.ph)) * 0.05;   // sur le podium, les pieds restent posés
      if (c.saute > t) y += Math.abs(Math.sin(t * 8 + c.ph)) * 0.45;
      c.guy.position.y = y; c.guy.rotation.z = 0;
      c.bras.forEach(b => { b.rotation.x = b.rotation.y = 0; });   // le tableau (câlin, lancer) peut les avoir tournés autrement
      const salut = c.salue > t;
      c.bras[0].rotation.z = -0.35; c.bras[1].rotation.z = salut ? 2.6 + Math.sin(t * 12) * 0.4 : c.saute > t ? 2.7 : 0.35;
      if (c.saute > t) c.bras[0].rotation.z = -2.7;
      if (fete && fete.id === id) {                       // le gagnant : les deux bras en l'air (la coupe, si elle est là, passe devant)
        c.bras[0].rotation.z = -2.6 - Math.sin(t * 6) * 0.25; c.bras[1].rotation.z = 2.6 + Math.sin(t * 6 + 1.5) * 0.25;
      } else if (fete && c.saute <= t) {                  // les autres : un bras qui salue, l'autre le long du corps, chacun son rythme
        c.bras[1].rotation.z = 2.5 + Math.sin(t * 7 + c.ph * 2.1) * 0.45;
      }
    });
    fonduTrib.op = approche(fonduTrib.op, PD && avant ? OP_CACHE : 1, kf);
    if (fonduTrib.op < 1 || fonduTrib.vu < 1) Object.values(tribune).forEach(c => opacite(c.g, fonduTrib.op));
    fonduTrib.vu = fonduTrib.op;
    if (PD && avant && reel - tRayon > 0.25) { tRayon = reel; hoteDevant = hoteCache(); }
    const q = PD && PD.coupe, cibleH = PD && avant && hoteDevant && !(q && reel - q.t0 < 5) ? OP_FOND : 1;
    if (fonduHote.op !== cibleH || fonduHote.op < 1) { fonduHote.op = approche(fonduHote.op, cibleH, kf); opacite(host, fonduHote.op); }
    // écran final : la tribune (sans bras) sautille de joie, chacun à son tour
    Object.values(tribune).forEach(c => { if (fete && c.saute <= t && Math.sin(t * 0.9 + c.ph * 2.3) > 0.6) c.saute = t + 0.8; });
    Object.values(tribune).forEach(c => { c.g.position.y = c.y + (c.saute > t ? Math.abs(Math.sin(t * 8 + c.ph)) * 0.4 : Math.abs(Math.sin(t * 2 + c.ph)) * 0.04); });
    animerTableau(t, dtr);   // avant la coupe : elle a la priorité sur les bras du gagnant
    animerPodium(t);
    animerSuites(t);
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
