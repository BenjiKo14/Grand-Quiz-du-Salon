// Le plateau télé en 3D (three.js) : décor, présentateur, candidats, public, caméras.
// Version 2, faite pour les petites machines (i5 sans carte graphique, navigateur de télé) : une seule recette de lumière
// (matiere), aucune ombre calculée, pièces soudées (souder), public et confettis animés dans le shader, qualité réglée seule.
'use strict';
window.Plateau = (function () {
  const P = { ok: false, h: { x: -5, tourne: 0, coiffe: 0, brasHaut: false, parle: false, court: false }, surImage: null };
  if (!window.THREE) return P;
  const THREE = window.THREE;
  let renderer, scene, camera, holder, actif = true, tPrec = 0, temps = 0;
  const DISPLAY = '"Arial Black", "Trebuchet MS", sans-serif', TEXT = '"Trebuchet MS", "Segoe UI", sans-serif';
  const V3 = (x, y, z) => new THREE.Vector3(x, y, z);

  // ───────── la matière unique ─────────
  // Une lumière principale, une teinte d'ombre violette, un liseré rose à gauche et turquoise à droite, un reflet : le tout
  // en quelques opérations par pixel. Attribut « mat » : x = lumineux (0..1), y = brillant (0..1 ; 2 = paillettes),
  // z = pièce animée du visage (1 œil, 2 bouche ouverte, 3 sourire). Uniforme « visage » : x paupières, y bouche, z regard, w lèvres serrées.
  const uT = { value: 0 }, uClap = { value: 0 };
  const VS = [
    '#ifdef SOUDE', 'attribute vec3 couleur; attribute vec3 mat; attribute vec3 centre;', '#else', 'uniform vec3 uCouleur; uniform vec2 uMat;', '#endif',
    'uniform vec4 visage; varying vec3 vN; varying vec3 vC; varying vec3 vP; varying vec3 vL; varying vec2 vM;',
    'void main() {', ' vec3 p = position;',
    '#ifdef SOUDE', ' vC = couleur; vM = mat.xy; if (mat.z > 0.5) vM.x -= 4.0;',   // les yeux et la bouche : jamais dorés (voir « dore »)
    ' if (mat.z > 2.5) p = centre + (p - centre) * (1.0 - visage.y);',
    ' else if (mat.z > 1.5) p = centre + (p - centre) * vec3((0.75 + 0.25 * visage.y) * (1.0 - 0.42 * visage.w), visage.y, min(1.0, visage.y * 4.0));',
    ' else if (mat.z > 0.5) { p.y = centre.y + (p.y - centre.y) * (1.0 - visage.x * 0.92); p.x += visage.z; }',
    '#else', ' vC = uCouleur; vM = uMat;', '#endif',
    ' vL = p; vec4 w = modelMatrix * vec4(p, 1.0); vP = w.xyz; vN = mat3(modelMatrix) * normal;',
    ' gl_Position = projectionMatrix * viewMatrix * w;', '}'].join('\n');
  const FS = [
    'uniform float opacite; uniform float uT; uniform float dore; varying vec3 vN; varying vec3 vC; varying vec3 vP; varying vec3 vL; varying vec2 vM;',
    'void main() {',
    ' vec3 N = normalize(vN), V = normalize(cameraPosition - vP);', ' if (dot(N, V) < 0.0) N = -N;',
    ' float d = dot(N, vec3(0.36, 0.72, 0.59)), nv = max(dot(N, V), 0.0);',
    ' float l = smoothstep(-0.35, 0.75, d);',
    ' vec3 c = vC * mix(vec3(0.50, 0.38, 0.66), vec3(1.06, 1.02, 0.97), l);',
    ' float r = 1.0 - nv; r = r * r * r;',
    ' vec3 bord = mix(vec3(1.0, 0.30, 0.62), vec3(0.20, 0.90, 0.85), smoothstep(-0.5, 0.5, N.x));',
    ' c += bord * r * (0.55 + 0.35 * N.y);',
    ' float s = pow(max(dot(N, normalize(V + vec3(0.36, 0.72, 0.59))), 0.0), 36.0);',
    ' c += vec3(1.0, 0.95, 0.85) * s * min(vM.y, 1.0) * 0.75;',
    ' if (vM.y > 1.5) { vec3 g = floor(vL * 26.0); float h = fract(sin(dot(g, vec3(12.9, 78.2, 37.7))) * 4375.5);',   // paillettes
    '  c += mix(vec3(1.0, 0.82, 0.3), vec3(1.0, 0.75, 0.95), h) * pow(max(0.0, sin(h * 40.0 + uT * (1.0 + h * 2.0) + dot(V, vec3(9.0, 14.0, 5.0)))), 14.0) * 0.95; }',
    ' float lum = vM.x < -1.5 ? vM.x + 4.0 : vM.x;',
    ' if (dore > 0.0 && vM.x > -1.5) { vec3 q = floor(vL * 54.0); float k = fract(sin(dot(q, vec3(12.9, 78.2, 37.7))) * 4375.5);',   // couvert de paillettes d'or (dore : la part de la surface)
    '  if (k < dore) { float e = pow(max(0.0, sin(k * 60.0 + uT * 2.0 + dot(V, vec3(9.0, 14.0, 5.0)))), 10.0); lum = 0.0;',
    '   c = mix(vec3(0.62, 0.30, 0.03), vec3(1.0, 0.80, 0.20), l) + vec3(1.0, 0.85, 0.45) * (s * 1.1 + r * 0.45 + e * 0.55); } }',
    ' c = mix(c, vC * 1.05, clamp(lum, 0.0, 1.0));',
    ' gl_FragColor = vec4(c, opacite);', '}'].join('\n');
  const CACHE_COUL = {};
  const coul = c => CACHE_COUL[c] || (CACHE_COUL[c] = new THREE.Color(c));
  function matiere(couleur, lum, brille, soude) {
    const m = new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: FS, defines: soude ? { SOUDE: 1 } : {},
      uniforms: { uCouleur: { value: coul(couleur).clone() }, uMat: { value: new THREE.Vector2(lum || 0, brille || 0) }, opacite: { value: 1 }, uT, dore: { value: 0 }, visage: { value: new THREE.Vector4() } } });
    m.color = m.uniforms.uCouleur.value; m.lum = lum || 0; m.brille = brille || 0; m.legere = true;
    return m;
  }
  const toon = (color, extra) => matiere(color, extra && extra.emissiveIntensity, extra && extra.brille);
  function mesh(geo, mat, x, y, z, parent) {
    const m = new THREE.Mesh(geo, mat);
    m.position.set(x || 0, y || 0, z || 0);
    (parent || scene).add(m);
    return m;
  }
  // Soude toutes les pièces unies d'un groupe en UN objet (un seul ordre de dessin). Les sous-groupes marqués « os » (bras,
  // tête : ils bougent seuls) restent à part et sont soudés eux-mêmes ; les pièces texturées restent telles quelles.
  function souder(g) {
    const pieces = [], os = [], inv = new THREE.Matrix4(); g.updateMatrixWorld(true); inv.copy(g.matrixWorld).invert();
    (function voir(o) {
      o.children.slice().forEach(e => {
        if (e.userData.os) return os.push(e);
        voir(e);
        if (e.isMesh && e.material.legere) pieces.push(e);
      });
    })(g);
    if (pieces.length) {
      let n = 0, ni = 0;
      pieces.forEach(p => { n += p.geometry.attributes.position.count; ni += p.geometry.index ? p.geometry.index.count : p.geometry.attributes.position.count; });
      const pos = new Float32Array(n * 3), nor = new Float32Array(n * 3), cou = new Float32Array(n * 3), mat = new Float32Array(n * 3), cen = new Float32Array(n * 3);
      const ind = n > 65535 ? new Uint32Array(ni) : new Uint16Array(ni);
      let v = 0, k = 0; const M = new THREE.Matrix4(), PM = new THREE.Matrix4(), NM = new THREE.Matrix3(), a = V3(), b = V3(), c0 = V3();
      pieces.forEach(p => {
        const ge = p.geometry, ap = ge.attributes.position, an = ge.attributes.normal, m = p.material, dep = v, z = p.userData.visage || 0;
        M.multiplyMatrices(inv, p.matrixWorld); NM.getNormalMatrix(M); const miroir = M.determinant() < 0;
        if (z) c0.set(0, 0, 0).applyMatrix4(M); if (p.userData.centre) c0.copy(p.userData.centre).applyMatrix4(PM.multiplyMatrices(inv, p.parent.matrixWorld));
        for (let i = 0; i < ap.count; i++, v++) {
          a.fromBufferAttribute(ap, i).applyMatrix4(M).toArray(pos, v * 3);
          b.fromBufferAttribute(an, i).applyMatrix3(NM).normalize().toArray(nor, v * 3);
          m.color.toArray(cou, v * 3); mat[v * 3] = m.lum; mat[v * 3 + 1] = m.brille; mat[v * 3 + 2] = z;
          if (z) c0.toArray(cen, v * 3);
        }
        const it = ge.index, nt = it ? it.count : ap.count;
        for (let i = 0; i < nt; i++) { const j = miroir ? i - i % 3 + 2 - i % 3 : i; ind[k++] = dep + (it ? it.getX(j) : j); }
      });
      const G = new THREE.BufferGeometry();
      [['position', pos], ['normal', nor], ['couleur', cou], ['mat', mat], ['centre', cen]].forEach(x => G.setAttribute(x[0], new THREE.BufferAttribute(x[1], 3)));
      G.setIndex(new THREE.BufferAttribute(ind, 1));
      const mm = matiere('#fff', 0, 0, true); mm.side = pieces.some(p => p.material.side === THREE.DoubleSide) ? THREE.DoubleSide : THREE.FrontSide;
      pieces.forEach(p => { if (p.parent) p.parent.remove(p); });
      const S = new THREE.Mesh(G, mm); S.userData.soude = true; g.add(S); g.userData.peau = S;
    }
    os.forEach(o => souder(o));
    return g;
  }
  const os = (x, y, z, parent) => { const g = new THREE.Group(); g.position.set(x, y, z); g.userData.os = true; parent.add(g); return g; };
  // formes de base
  const tour = (pts, seg) => new THREE.LatheGeometry(pts.map(p => new THREE.Vector2(p[0], p[1])), seg || 18);
  function gelule(r1, r2, h, seg) {   // membre arrondi : du haut (y = 0, rayon r1) vers le bas (y = -h, rayon r2)
    const p = []; for (let i = 0; i <= 4; i++) { const a = -Math.PI / 2 + i * Math.PI / 8; p.push([Math.max(0.0001, Math.cos(a) * r2), -h + Math.sin(a) * r2]); }
    for (let i = 0; i <= 4; i++) { const a = i * Math.PI / 8; p.push([Math.max(0.0001, Math.cos(a) * r1), Math.sin(a) * r1]); }
    return tour(p, seg || 10);
  }
  function boite(w, h, d, r) {       // boîte aux arêtes arrondies
    const s = new THREE.Shape(), x = w / 2 - r, y = h / 2 - r, q = r * 0.999;
    s.moveTo(-x - q, -y); s.lineTo(-x - q, y); s.quadraticCurveTo(-x - q, y + q, -x, y + q); s.lineTo(x, y + q); s.quadraticCurveTo(x + q, y + q, x + q, y);
    s.lineTo(x + q, -y); s.quadraticCurveTo(x + q, -y - q, x, -y - q); s.lineTo(-x, -y - q); s.quadraticCurveTo(-x - q, -y - q, -x - q, -y);
    const b = Math.min(r, 0.06), g = new THREE.ExtrudeGeometry(s, { depth: d - 2 * b, bevelEnabled: true, bevelThickness: b, bevelSize: b, bevelOffset: -b, bevelSegments: 2, curveSegments: 3 });
    g.translate(0, 0, -d / 2 + b); return g;
  }
  function etoile(R, r, n, ep) {
    const f = new THREE.Shape(); for (let k = 0; k < n * 2; k++) { const a = k * Math.PI / n + Math.PI / 2, q = k % 2 ? r : R; f[k ? 'lineTo' : 'moveTo'](Math.cos(a) * q, Math.sin(a) * q); }
    return ep ? new THREE.ExtrudeGeometry(f, { depth: ep, bevelEnabled: true, bevelThickness: ep / 2, bevelSize: ep / 2, bevelSegments: 1 }) : new THREE.ShapeGeometry(f);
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
  const hasard = n => { const x = Math.sin(n * 127.1 + 11.7) * 43758.5453; return x - Math.floor(x); };   // tirage fixe (même show pour tous)

  // ───────── décor ─────────
  let screenTex, faisceaux = [], hostParts = {}, host, ombres, uSol, confMat = null, applaudit = 0;
  const lumiere = (map, col, o) => new THREE.MeshBasicMaterial({ map, color: col || '#fff', transparent: true, opacity: o === undefined ? 1 : o, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide });
  function decor() {
    // le sol : le soleil orange et jaune, verni. Le reflet de l'écran géant est calculé par le shader (rayon réfléchi), avec les
    // ronds de lumière des projecteurs qui se promènent.
    const floorTex = canvasTex(1024, 1024, (g, w, h) => {
      g.fillStyle = '#7d1257'; g.fillRect(0, 0, w, h); g.translate(w / 2, h / 2);
      for (let i = 0; i < 24; i++) { g.fillStyle = i % 2 ? '#f4622c' : '#ffb52b'; g.beginPath(); g.moveTo(0, 0); g.arc(0, 0, 462, i * Math.PI / 12, (i + 1) * Math.PI / 12); g.fill(); }
      const d = g.createRadialGradient(0, 0, 60, 0, 0, 512); d.addColorStop(0, 'rgba(255,236,170,.35)'); d.addColorStop(0.45, 'rgba(255,190,90,0)'); d.addColorStop(1, 'rgba(70,8,80,.62)');
      g.fillStyle = d; g.beginPath(); g.arc(0, 0, 512, 0, 7); g.fill();
      [[462, 10, '#ffd97a'], [306, 7, '#fff3cf'], [294, 3, '#fff3cf']].forEach(([r, lw, col]) => { g.beginPath(); g.arc(0, 0, r, 0, 7); g.lineWidth = lw; g.strokeStyle = col; g.stroke(); });
      g.fillStyle = '#c9176e'; g.beginPath(); g.arc(0, 0, 140, 0, 7); g.fill(); g.lineWidth = 9; g.strokeStyle = '#ffd97a'; g.stroke();
      g.fillStyle = '#ffd97a'; g.beginPath(); for (let k = 0; k < 10; k++) { const a = k * Math.PI / 5 - Math.PI / 2, r = k % 2 ? 46 : 112; g.lineTo(Math.cos(a) * r, Math.sin(a) * r); } g.fill();
      for (let k = 0; k < 48; k++) { const a = k * Math.PI / 24; g.fillStyle = k % 2 ? '#ff8ac2' : '#fff'; g.beginPath(); g.arc(Math.cos(a) * 487, Math.sin(a) * 487, 6, 0, 7); g.fill(); }
      g.setTransform(1, 0, 0, 1, 0, 0);
    });
    // l'écran géant
    screenTex = canvasTex(1024, 576, g => { g.fillStyle = '#000'; g.fillRect(0, 0, 1024, 576); });
    // son reflet au sol : une copie minuscule, donc naturellement floue
    const refletTex = canvasTex(32, 18, () => {}), redessine = screenTex.redraw;
    screenTex.redraw = fn => { redessine(fn); refletTex.redraw((g, w, h) => g.drawImage(screenTex.image, 0, 0, w, h)); };
    uSol = { sol: { value: floorTex }, ecran: { value: refletTex }, uT, ronds: { value: [0, 1, 2, 3].map(() => new THREE.Vector4()) } };
    const sol = new THREE.CircleGeometry(11, 64); sol.rotateX(-Math.PI / 2);
    const parterre = new THREE.Mesh(sol, new THREE.ShaderMaterial({ uniforms: uSol,
      vertexShader: 'varying vec3 p; void main() { p = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: ['uniform sampler2D sol; uniform sampler2D ecran; uniform vec4 ronds[4]; varying vec3 p;',
        'float rond(vec4 r) { vec2 d = p.xz - r.xy; return smoothstep(1.0, 0.55, dot(d, d) * r.z); }',
        'void main() { vec3 c = texture2D(sol, vec2(p.x, -p.z) / 22.0 + 0.5).rgb;',
        ' c *= 0.90; c += c * vec3(1.0, 0.35, 0.75) * rond(ronds[0]) * 0.55 + c * vec3(1.0, 0.9, 0.5) * rond(ronds[1]) * 0.5 + c * vec3(0.3, 1.0, 0.95) * rond(ronds[2]) * 0.55 + c * vec3(0.5, 0.65, 1.0) * rond(ronds[3]) * 0.6;',
        ' vec3 v = p - cameraPosition; float t = (-11.2 - p.z) / min(v.z, -0.001); vec2 u = vec2(p.x + v.x * t, -v.y * t - 6.4) / vec2(11.6, 6.52) + 0.5;',
        ' vec2 b = smoothstep(vec2(0.0), vec2(0.05), u) * smoothstep(vec2(0.0), vec2(0.05), 1.0 - u);',
        ' float f = 1.0 - clamp(-v.y / length(v), 0.0, 1.0); c += texture2D(ecran, clamp(u, 0.0, 1.0)).rgb * b.x * b.y * (0.14 + 0.5 * f * f);',
        ' gl_FragColor = vec4(c, 1.0); }'].join('\n') })); parterre.renderOrder = 2; scene.add(parterre);

    // tout ce qui ne bouge pas, soudé en un seul objet
    const D = new THREE.Group(); scene.add(D);
    mesh(tour([[11, 0], [11.12, -0.02], [11.2, -0.12], [11.2, -0.3], [11.5, -0.32], [11.9, -0.34], [11.95, -0.55], [12.5, -0.57], [12.55, -0.8]], 64), toon('#a01463', { brille: 0.6 }), 0, 0, 0, D);
    mesh(new THREE.CircleGeometry(40, 32).rotateX(-Math.PI / 2), toon('#170a2c', { emissiveIntensity: 1 }), 0, -0.8, 0, D);
    // rideaux de velours, à gauche et à droite, et la frise du haut
    const plis = (a0, a1, n, r, y0, y1, c1, c2, base) => {
      const S = n * 8, geo = new THREE.PlaneGeometry(1, 1, S, 6), p = geo.attributes.position;
      for (let j = 0; j <= 6; j++) for (let i = 0; i <= S; i++) {
        const k = j * (S + 1) + i, u = i / S, v = 1 - j / 6, a = a0 + (a1 - a0) * u, rr = r + Math.sin(u * n * 6.283) * 0.24 * (1.2 - v * 0.5);
        p.setXYZ(k, Math.sin(a) * rr, (base ? base(u) : y0) * (1 - v) + y1 * v, Math.cos(a) * rr);
      }
      geo.computeVertexNormals(); const m = toon(c1, { brille: 0.18 }); m.side = THREE.DoubleSide; return mesh(geo, m, 0, 0, 0, D);
    };
    const R = Math.PI / 180;
    plis(266 * R, 236 * R, 9, 12.3, -0.6, 12.2, '#c2185b'); plis(124 * R, 94 * R, 9, 12.3, -0.6, 12.2, '#c2185b');
    plis(268 * R, 92 * R, 36, 12.0, 10.6, 12.9, '#e0286f', '', u => 11.35 - 0.75 * Math.abs(Math.sin(u * Math.PI * 9)));
    // le grill et ses projecteurs
    [12.95, 13.55].forEach(y => mesh(new THREE.TorusGeometry(11.6, 0.09, 6, 40, Math.PI), toon('#6a5a8c', { brille: 0.7 }), 0, y, 0, D).rotation.set(-Math.PI / 2, 0, 0));
    for (let k = 1; k < 20; k++) { const a = k * Math.PI / 20; mesh(new THREE.BoxGeometry(0.07, 0.6, 0.07), toon('#6a5a8c'), Math.cos(a) * 11.6, 13.25, -Math.sin(a) * 11.6, D).rotation.x = k % 2 ? 0.5 : -0.5; }
    // arches lumineuses, de chaque côté
    [[-1, ['#ff3d8b', '#ff7fb5', '#ffb8d6']], [1, ['#18c8b0', '#5fe3d0', '#aef5ea']]].forEach(([s, cs]) => cs.forEach((c, k) => {
      const ar = mesh(new THREE.TorusGeometry(2.2 + k * 0.55, 0.1, 8, 36, Math.PI), toon(c, { emissiveIntensity: 1 }), s * 7.9, 0, -6.1, D); ar.lookAt(0, 0, 4);
    }));
    // l'encadrement doré de l'écran
    const sg = new THREE.Group(); sg.position.set(0, 6.4, -11.2); D.add(sg);
    [[0, 3.46, 12.9, 0.62], [0, -3.46, 12.9, 0.62], [-6.12, 0, 0.62, 7.4], [6.12, 0, 0.62, 7.4]].forEach(p => mesh(boite(p[2], p[3], 0.5, 0.2), toon('#ffc42e', { brille: 0.8 }), p[0], p[1], 0, sg));
    mesh(etoile(0.95, 0.42, 5, 0.16), toon('#ffd23f', { brille: 1, emissiveIntensity: 0.25 }), 0, 3.95, 0.35, sg);
    [-1, 1].forEach(s => mesh(etoile(0.5, 0.22, 5, 0.12), toon('#ff5c9f', { brille: 1, emissiveIntensity: 0.25 }), s * 1.35, 3.85, 0.35, sg));
    souder(D); D.userData.peau.renderOrder = 1;
    mesh(new THREE.PlaneGeometry(11.6, 6.52), new THREE.MeshBasicMaterial({ map: screenTex }), 0, 6.4, -11.18);

    // le mur du fond, peint avec ses lumières
    const wallTex = canvasTex(1024, 512, (g, w, h) => {
      const d = g.createLinearGradient(0, 0, 0, h); d.addColorStop(0, '#1b0b3a'); d.addColorStop(0.45, '#3b1c7a'); d.addColorStop(0.8, '#7a2a9c'); d.addColorStop(1, '#d2408f');
      g.fillStyle = d; g.fillRect(0, 0, w, h);
      for (let i = 0; i < 40; i++) { g.fillStyle = 'rgba(' + (i % 2 ? '255,140,220,.07' : '20,0,60,.16') + ')'; g.fillRect(i * w / 40, 0, w / 40, h); }
      // les halos de l'écran et des arches (faux « bloom ») sont peints ici : aucun calque transparent en plus à l'écran
      [[0.5, 0.47, 0.30, 0.62, '255,80,165'], [0.30, 0.86, 0.13, 0.36, '255,70,150'], [0.70, 0.86, 0.13, 0.36, '40,220,200']].forEach(a => {
        g.save(); g.translate(a[0] * w, a[1] * h); g.scale(a[2] * w, a[3] * h); const l = g.createRadialGradient(0, 0, 0, 0, 0, 1);
        l.addColorStop(0, 'rgba(' + a[4] + ',.75)'); l.addColorStop(0.5, 'rgba(' + a[4] + ',.32)'); l.addColorStop(1, 'rgba(' + a[4] + ',0)'); g.fillStyle = l; g.fillRect(-1, -1, 2, 2); g.restore();
      });
      for (let i = 0; i < 46; i++) {
        const x = (i * 197) % w, y = 60 + (i * 89) % (h - 190), r = 3 + (i * 7) % 7, l = g.createRadialGradient(x, y, 0, x, y, r * 3.4);
        l.addColorStop(0, 'rgba(255,225,130,.55)'); l.addColorStop(1, 'rgba(255,225,130,0)'); g.fillStyle = l; g.fillRect(x - 40, y - 40, 80, 80);
        g.fillStyle = '#ffe9a8'; g.beginPath(); for (let k = 0; k < 8; k++) { const an = k * Math.PI / 4, rr = k % 2 ? r * 0.3 : r; g.lineTo(x + Math.cos(an) * rr, y + Math.sin(an) * rr); } g.fill();
      }
    });
    wallTex.anisotropy = 1;
    const mur = mesh(new THREE.CylinderGeometry(13, 13, 13.8, 48, 1, true, Math.PI * 0.5, Math.PI), new THREE.MeshBasicMaterial({ map: wallTex, side: THREE.BackSide }), 0, 6.1, 0); mur.renderOrder = 3;   // dessiné en dernier : rien n'est peint deux fois

    // les ampoules du cadre et le liseré de la scène : un seul objet, la chenille tourne dans le shader
    const amp = new THREE.Group(), pts = [], bg = new THREE.SphereGeometry(0.13, 6, 4);
    for (let i = 0; i < 24; i++) pts.push([-6.05 + i * 0.504, 3.46]); for (let i = 0; i < 13; i++) pts.push([6.12, 3.4 - i * 0.524]);
    for (let i = 0; i < 24; i++) pts.push([6.05 - i * 0.504, -3.46]); for (let i = 0; i < 13; i++) pts.push([-6.12, -3.4 + i * 0.524]);
    const N = pts.length, tot = N + 96, ge = new THREE.BufferGeometry(), np = bg.attributes.position.count, pp = new Float32Array(np * tot * 3), ph = new Float32Array(np * tot), ii = [];
    for (let k = 0; k < tot; k++) {
      const a = (k - N) * Math.PI / 48, q = k < N ? [pts[k][0], pts[k][1] + 6.4, -10.92] : [Math.sin(a) * 11.7, -0.3, Math.cos(a) * 11.7];
      for (let i = 0; i < np; i++) { const o = (k * np + i) * 3; pp[o] = bg.attributes.position.getX(i) + q[0]; pp[o + 1] = bg.attributes.position.getY(i) + q[1]; pp[o + 2] = bg.attributes.position.getZ(i) + q[2]; ph[k * np + i] = k % 4; }
      for (let i = 0; i < bg.index.count; i++) ii.push(k * np + bg.index.getX(i));
    }
    ge.setAttribute('position', new THREE.BufferAttribute(pp, 3)); ge.setAttribute('ph', new THREE.BufferAttribute(ph, 1)); ge.setIndex(ii);
    scene.add(new THREE.Mesh(ge, new THREE.ShaderMaterial({ uniforms: { uT, uClap },
      vertexShader: 'attribute float ph; uniform float uT; uniform float uClap; varying vec3 c; void main() { float a = 0.5 + 0.5 * cos(1.5708 * (ph - floor(uT * (4.0 + 4.0 * uClap)))); c = mix(vec3(0.85, 0.12, 0.48), vec3(1.0, 0.97, 0.80), a); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: 'varying vec3 c; void main() { gl_FragColor = vec4(c, 1.0); }' })));

    // les projecteurs : faisceaux dégradés (pas de cône uni) et leur rond au sol
    const coneTex = canvasTex(4, 128, (g, w, h) => { const d = g.createLinearGradient(0, 0, 0, h); d.addColorStop(0, 'rgba(255,255,255,1)'); d.addColorStop(0.25, 'rgba(255,255,255,.45)'); d.addColorStop(1, 'rgba(255,255,255,0)'); g.clearRect(0, 0, w, h); g.fillStyle = d; g.fillRect(0, 0, w, h); });
    [['#ff5aa5', -7], ['#ffdf7a', -2.5], ['#3fe6d0', 2.5], ['#7da2ff', 7]].forEach(([col, x], i) => {
      const pivot = new THREE.Group(); pivot.position.set(x, 12.6, -4); scene.add(pivot);
      const L = new THREE.Group(); mesh(new THREE.CylinderGeometry(0.34, 0.5, 0.85, 12), toon('#35264f', { brille: 0.8 }), 0, 0, 0, L); mesh(new THREE.CircleGeometry(0.44, 14).rotateX(Math.PI / 2), toon(col, { emissiveIntensity: 1 }), 0, -0.44, 0, L); souder(L); pivot.add(L);
      const geo = new THREE.CylinderGeometry(0.42, 1.9, 13, 20, 1, true); geo.translate(0, -6.9, 0);
      mesh(geo, lumiere(coneTex, col, 0.3), 0, 0, 0, pivot);
      faisceaux.push({ pivot, phase: i * 1.7 });
    });

    // le public : deux rangs, un seul objet. Tête, épaules, mains et bâtons lumineux bougent dans le shader.
    const G = new THREE.Group(), tete = new THREE.SphereGeometry(0.42, 14, 10), corps = new THREE.SphereGeometry(0.62, 12, 6), main = new THREE.SphereGeometry(0.16, 5, 4), baton = new THREE.CylinderGeometry(0.045, 0.045, 0.75, 5), couette = new THREE.SphereGeometry(0.2, 6, 5);
    const pieces = [];   // [géométrie, position, échelle, couleur, sorte, pers.]  sorte : 0 corps, 1 main gauche, 2 main droite, 3 bâton
    let id = 0;
    for (let r = 0; r < 2; r++) for (let i = 0; i < 13; i++, id++) {
      const x = (i - 6) * 1.12 + (r % 2 ? 0.55 : 0) + (hasard(id) - 0.5) * 0.25, y = 2.75 + r * 0.1 + (hasard(id + 50) - 0.5) * 0.25, z = 17.2 + r * 1.3, c = ['#3b1a5e', '#4a1d55', '#2b2466'][id % 3];
      const pose = (geo, dx, dy, dz, s, col, sorte) => pieces.push([geo, x + dx, y + dy, z + dz, s, col, sorte, id]);
      pose(corps, 0, 0.8, 0, [1, 1.3, 0.8], c, 0); pose(tete, 0, 1.75, 0, [1, 1, 1], '#2a1440', 0);
      if (id % 4 === 0) [-1, 1].forEach(s => pose(couette, s * 0.42, 1.95, 0.05, [1, 1, 1], '#1d0d30', 0)); else if (id % 4 === 1) pose(couette, 0, 2.2, 0, [1.3, 1.2, 1.3], '#1d0d30', 0);
      pose(main, -0.3, 1.2, -0.3, [1, 1, 1], '#5a2f6b', 1); pose(main, 0.3, 1.2, -0.3, [1, 1, 1], '#5a2f6b', 2);
      if (id % 3 === 0) pose(baton, 0.3, 1.55, -0.3, [1, 1, 1], ['#ff5aa5', '#3fe6d0', '#ffd23f', '#7da2ff'][id % 4], 3);
    }
    let nv = 0; pieces.forEach(p => { nv += p[0].attributes.position.count; });
    const A = { position: new Float32Array(nv * 3), normal: new Float32Array(nv * 3), coul: new Float32Array(nv * 3), info: new Float32Array(nv * 2) }, idx = []; let o = 0;
    pieces.forEach(p => {
      const a = p[0].attributes, n = a.position.count, c = coul(p[5]);
      for (let i = 0; i < n; i++) { const k = o + i; A.position.set([a.position.getX(i) * p[4][0] + p[1], a.position.getY(i) * p[4][1] + p[2], a.position.getZ(i) * p[4][2] + p[3]], k * 3); A.normal.set([a.normal.getX(i), a.normal.getY(i), a.normal.getZ(i)], k * 3); A.coul.set([c.r, c.g, c.b], k * 3); A.info.set([p[6], p[7]], k * 2); }
      for (let i = 0; i < p[0].index.count; i++) idx.push(o + p[0].index.getX(i)); o += n;
    });
    const gp = new THREE.BufferGeometry(); [['position', 3], ['normal', 3], ['coul', 3], ['info', 2]].forEach(a => gp.setAttribute(a[0], new THREE.BufferAttribute(A[a[0]], a[1]))); gp.setIndex(idx);
    const pub = new THREE.Mesh(gp, new THREE.ShaderMaterial({ uniforms: { uT, uClap },
      vertexShader: ['attribute vec3 coul; attribute vec2 info; uniform float uT; uniform float uClap; varying vec3 c;',
        'void main() { vec3 p = position; float s = info.x, ph = info.y * 1.9;',
        ' p.y += mix(sin(uT * 1.5 + ph) * 0.04, abs(sin(uT * 6.0 + ph)) * 0.32, uClap); p.x += sin(uT * 1.1 + ph) * 0.05;',
        ' float cl = abs(sin(uT * 11.0 + ph)) * 0.24;',
        ' if (s > 0.5) p.y += uClap * (0.75 + 0.15 * sin(uT * 5.0 + ph));',
        ' if (s > 0.5 && s < 1.5) p.x += uClap * (0.18 - cl); else if (s > 1.5) p.x += uClap * (cl - 0.18);',
        ' if (s > 2.5) { p.x += sin(uT * 2.2 + ph) * 0.12; }',
        ' vec3 n = normal; float dos = smoothstep(0.1, 0.9, n.y * 0.75 - n.z * 0.55);',   // la lumière du plateau vient de devant eux : un liseré sur le haut
        ' c = s > 2.5 ? coul : coul * 0.45 + mix(vec3(1.0, 0.35, 0.7), vec3(0.25, 0.75, 0.95), smoothstep(-5.0, 5.0, position.x)) * dos * 0.6;',
        ' gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0); }'].join('\n'),
      fragmentShader: 'varying vec3 c; void main() { gl_FragColor = vec4(c, 1.0); }' }));
    pub.frustumCulled = false; scene.add(pub);

    // confettis : la trajectoire est une formule du temps écoulé, rien n'est recalculé par le processeur
    const NC = 420, cp = new Float32Array(NC * 12), cs = new Float32Array(NC * 16), cc = new Float32Array(NC * 12), ci = [], cols = ['#ff3d8b', '#ffd23f', '#18c8b0', '#5b8cff', '#ffffff', '#ff7a3d'];
    for (let i = 0; i < NC; i++) {
      const a = hasard(i) * 6.283, v = 1.2 + hasard(i + 900) * 4.2, up = 6 + hasard(i + 1800) * 7, r = hasard(i + 2700), c = coul(cols[i % 6]), L = i % 7 ? 0.09 : 0.2;
      [[-L, -0.05], [L, -0.05], [L, 0.05], [-L, 0.05]].forEach((q, k) => { cp.set([q[0], q[1], 0], (i * 4 + k) * 3); cs.set([Math.cos(a) * v, up, Math.sin(a) * v, r], (i * 4 + k) * 4); cc.set([c.r, c.g, c.b], (i * 4 + k) * 3); });
      ci.push(i * 4, i * 4 + 1, i * 4 + 2, i * 4, i * 4 + 2, i * 4 + 3);
    }
    const gc = new THREE.BufferGeometry(); gc.setAttribute('position', new THREE.BufferAttribute(cp, 3)); gc.setAttribute('v0', new THREE.BufferAttribute(cs, 4)); gc.setAttribute('coul', new THREE.BufferAttribute(cc, 3)); gc.setIndex(ci);
    confMat = new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { t: { value: 99 }, o: { value: V3() } },
      vertexShader: ['attribute vec4 v0; attribute vec3 coul; uniform float t; uniform vec3 o; varying vec3 c;',
        'void main() { float a = t * (3.0 + v0.w * 6.0) + v0.w * 6.0, b = t * (2.0 + v0.w * 4.0); vec3 q = position;',
        ' q = vec3(q.x * cos(b) - q.y * sin(b), q.x * sin(b) + q.y * cos(b), 0.0); q = vec3(q.x, q.y * cos(a), q.y * sin(a));',
        ' float fr = (1.0 - exp(-1.1 * t)) / 1.1, ch = 1.9 + v0.w;',   // frottement de l'air, puis chute lente en papillonnant
        ' vec3 p = o + vec3(v0.x * fr * 1.6, v0.y * fr - ch * (t - fr), v0.z * fr * 1.6); p.x += sin(t * 3.0 + v0.w * 20.0) * 0.18 * min(t, 1.0);',
        ' c = coul * (0.72 + 0.28 * abs(cos(a))); gl_Position = projectionMatrix * modelViewMatrix * vec4(p + q, 1.0); }'].join('\n'),
      fragmentShader: 'varying vec3 c; void main() { gl_FragColor = vec4(c, 1.0); }' });
    const conf = P.conf = new THREE.Mesh(gc, confMat); conf.frustumCulled = false; conf.visible = false; scene.add(conf);

    // les ombres : une tache douce sous chaque personnage (un seul objet), au lieu d'ombres calculées
    const og = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
    ombres = new THREE.InstancedMesh(og, new THREE.MeshBasicMaterial({ map: canvasTex(64, 64, (g, w) => { const d = g.createRadialGradient(32, 32, 0, 32, 32, 32); d.addColorStop(0, 'rgba(30,4,40,.85)'); d.addColorStop(0.45, 'rgba(30,4,40,.5)'); d.addColorStop(1, 'rgba(30,4,40,0)'); g.clearRect(0, 0, w, w); g.fillStyle = d; g.fillRect(0, 0, w, w); }), transparent: true, depthWrite: false }), 32);
    ombres.frustumCulled = false; ombres.count = 0; scene.add(ombres);
  }
  const mOmbre = new THREE.Matrix4();
  function ombre(x, y, z, lx, lz) { if (ombres.count < 32) { mOmbre.makeScale(lx, 1, lz).setPosition(x, y + 0.015, z); ombres.setMatrixAt(ombres.count++, mOmbre); } }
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
      fitText(g, title, w - 90, opts.geant ? 270 : lines.length ? 92 : 140, DISPLAY); if (opts.geant) g.lineWidth = 26;
      const ty = lines.length ? 130 : h / 2;
      g.strokeText(title, w / 2, ty); g.fillText(title, w / 2, ty);
      lines.forEach((l, i) => { g.fillStyle = '#fff'; fitText(g, l, w - 110, opts.size || 56, TEXT, 'bold'); g.fillText(l, w / 2, 270 + i * (opts.step || 78)); });
      if (opts.badge) {   // pastille rose en haut à droite de l'écran (ex. « POINTS ×2 ! »), au-dessus du titre
        g.save(); g.translate(w - 150, 46); g.rotate(-0.05);
        fitText(g, opts.badge, 230, 36, TEXT, 'bold');
        const lb = g.measureText(opts.badge).width + 44;
        g.fillStyle = '#ff3d8b'; g.beginPath(); g.arc(-lb / 2 + 28, 0, 28, Math.PI / 2, Math.PI * 1.5); g.arc(lb / 2 - 28, 0, 28, -Math.PI / 2, Math.PI / 2); g.fill();   // (roundRect n'existe pas sur les vieilles télés)
        g.fillStyle = '#fff'; g.fillText(opts.badge, 0, 2); g.restore();
      }
    });
  };

  // ───────── un visage (présentateur et candidats) ─────────
  // Les yeux clignent, la bouche s'ouvre et le regard glisse dans le shader (uniforme visage) : une seule pièce à dessiner.
  // Les teintes d'un visage à partir de la couleur de peau (nez, joues, cou, oreilles, lèvres).
  const PEAU_HOTE = '#ffd3b0', TEINTS = {};
  function teint(peau) {
    if (TEINTS[peau]) return TEINTS[peau];
    const b = new THREE.Color(peau), fonce = b.r * 0.3 + b.g * 0.59 + b.b * 0.11 < 0.5, m = (c, f) => '#' + b.clone().lerp(new THREE.Color(c), f).getHexString();
    return TEINTS[peau] = { peau, nez: m('#e0703f', fonce ? 0.2 : 0.28), joue: m('#ff6078', fonce ? 0.24 : 0.5), cou: m('#c0683a', 0.18), oreille: m('#ff9a6a', 0.18), levres: fonce ? '#2e0a10' : '#7a2433' };
  }
  const peauDe = i => { const a = typeof AVATARS !== 'undefined' && AVATARS[i] || {}; return Object.assign({ yeux: a.yeux, animal: i === AV_CHAT ? 'chat' : i === AV_CHIEN ? 'chien' : i === AV_POULE ? 'poule' : '' }, teint(a.peau || PEAU_HOTE)); };
  // Ceux qui sont assis SUR leur pupitre, et qui traversent la course à quatre pattes : le Bébé, le Chat, le Chien.
  const ASSIS = {}; if (typeof AV_BEBE !== 'undefined') { ASSIS[AV_BEBE] = 'bebe'; ASSIS[AV_CHAT] = 'chat'; ASSIS[AV_CHIEN] = 'chien'; ASSIS[AV_POULE] = 'poule'; }
  const POIL = { chat: { poil: '#f08a3c', fonce: '#c25a1a', clair: '#fff3e2' }, chien: { poil: '#f3dcb8', fonce: '#9a5a2c', clair: '#fffaf0' }, poule: { poil: '#fff6e6', fonce: '#f0c896', clair: '#ffffff' } };
  function visage(hd, k, kb, tn) {   // k : échelle (rayon de la tête / 0,36) ; kb : bouche ouverte agrandie (présentateur)
    const o = null; kb = kb || 1; tn = tn || teint(PEAU_HOTE); const gy = tn.animal ? 1.22 : 1;
    const v = (geo, col, x, y, z, sorte, cx, cy, extra) => { const m = mesh(geo, toon(col, extra), x * k, y * k, z * k, hd); if (sorte) { m.userData.visage = sorte; m.userData.centre = V3(cx * k, cy * k, z * k).add(o || V3()); } return m; };
    [-1, 1].forEach(s => {
      v(GEO.oeil, '#fff', s * 0.13, 0.05, 0.305, 1, s * 0.13, 0.05).scale.set(k * 1.05 * gy, k * 1.3 * gy, k * 0.5);
      v(GEO.oeil, tn.yeux || '#1b1530', s * 0.127, 0.045, 0.334, 1, s * 0.13, 0.05).scale.set(k * 0.72 * gy, k * 0.95 * gy, k * 0.3);
      if (tn.yeux) v(GEO.oeil, '#1b1530', s * 0.127, 0.045, 0.342, 1, s * 0.13, 0.05).scale.set(k * (tn.animal === 'chat' ? 0.26 : 0.4) * gy, k * (tn.animal === 'chat' ? 0.8 : 0.55) * gy, k * 0.26);   // iris de couleur : la pupille par-dessus
      v(GEO.oeil, '#fff', s * 0.127 + 0.022, 0.078, 0.351, 1, s * 0.13, 0.05, { emissiveIntensity: 1 }).scale.setScalar(k * 0.24);
      if (!tn.animal) v(GEO.joue, tn.joue, s * 0.215, -0.065, 0.262, 0).scale.set(k * 1.1, k * 0.75, k * 0.35);
    });
    if (tn.animal) return museau(v, k, tn.animal);          // (ses yeux sont un peu plus grands : voir gy)
    v(GEO.joue, tn.nez, 0, -0.012, 0.352, 0).scale.setScalar(k * 0.9);
    const sm = v(GEO.sourire, tn.levres, 0, -0.085, 0.322, 3, 0, -0.13); sm.rotation.z = Math.PI; sm.scale.setScalar(k);
    // bouche ouverte : fond, dents, langue
    v(GEO.gueule, '#6b1230', 0, -0.135, 0.292, 2, 0, -0.115).scale.set(k * kb, k * 0.95 * kb, k * 0.5);
    v(GEO.dents, '#fff', 0, -0.088, 0.338, 2, 0, -0.115, { emissiveIntensity: 0.4 }).scale.setScalar(k);
    v(GEO.joue, '#ff6f7d', 0, -0.185, 0.318, 2, 0, -0.115).scale.set(k * 1.15 * kb, k * 0.6 * kb, k * 0.4);
  }
  // Le museau d'un animal, à la place du nez et de la bouche. Il avance : la bouche s'ouvre en dessous.
  function bec(v, k) {                                   // la Poule : un bec qui s'ouvre, des barbillons, des joues roses
    const t = (m, a, b, c) => { m.scale.set(k * a, k * b, k * c); return m; }, J = '#ff9a1f';
    t(v(GEO.bec, J, 0, -0.05, 0.42, 0), 1.15, 1, 0.72).rotation.x = DEMI + 0.22;
    t(v(GEO.bec, '#e8780f', 0, -0.09, 0.385, 3, 0, -0.09), 0.85, 0.72, 0.5).rotation.x = DEMI + 0.3;
    t(v(GEO.gueule, '#6b1230', 0, -0.1, 0.3, 2, 0, -0.09), 0.72, 0.6, 0.6); t(v(GEO.bec, '#e8780f', 0, -0.165, 0.37, 2, 0, -0.09), 0.85, 0.72, 0.5).rotation.x = DEMI + 0.75;
    [-1, 1].forEach(s => { t(v(GEO.joue, '#e8202c', s * 0.055, -0.22, 0.325, 0), 0.95, 1.65, 0.7); t(v(GEO.joue, '#ffb3a0', s * 0.235, -0.07, 0.25, 0), 1, 0.75, 0.35); });
  }
  function museau(v, k, qui) {
    if (qui === 'poule') return bec(v, k);
    const chat = qui === 'chat', p = POIL[qui], t = (m, a, b, c) => { m.scale.set(k * a, k * b, k * c); return m; };
    [-1, 1].forEach(s => t(v(GEO.gueule, p.clair, s * (chat ? 0.055 : 0.06), -0.105, chat ? 0.3 : 0.32, 0), chat ? 0.78 : 0.92, chat ? 0.62 : 0.78, chat ? 0.72 : 1.05));
    if (chat) {
      const n = t(v(GEO.truffe, '#ff7f9c', 0, -0.055, 0.385, 0), 1, 0.8, 0.7); n.rotation.set(Math.PI, 0, 0);
      [-1, 1].forEach(s => [-0.07, -0.115].forEach((y, i) => { const m = t(v(GEO.poil, '#fff', s * 0.24, y - i * 0.01, 0.33, 0, 0, 0, { emissiveIntensity: 0.5 }), 1, 1, 1); m.rotation.set(0, s * 0.45, Math.PI / 2 + s * (i ? 0.16 : -0.1)); }));
      [[0, 0.255, 0.255, 0], [-0.085, 0.24, 0.25, 0.12], [0.085, 0.24, 0.25, -0.12]].forEach(q => { const m = t(v(GEO.joue, p.fonce, q[0], q[1], q[2], 0), 0.42, 1.35, 0.5); m.rotation.set(-0.75, 0, q[3]); });
      [-1, 1].forEach(s => [0.02, -0.06].forEach(y => t(v(GEO.joue, p.fonce, s * 0.325, y, 0.16, 0), 0.35, 0.36, 1.5)));
    } else t(v(GEO.joue, '#2a1a18', 0, -0.035, 0.43, 0, 0, 0, { brille: 1.2 }), 1.35, 1, 0.85);
    // fermée : le petit « w » ; ouverte : fond et langue (le chien laisse toujours pendre la sienne)
    const z = chat ? 0.378 : 0.425;
    [-1, 1].forEach(s => { const m = v(GEO.babine, '#7a2433', s * 0.042, -0.115, z, 3, 0, -0.13); m.scale.setScalar(k); m.rotation.set(0.25, 0, Math.PI); });
    t(v(GEO.gueule, '#6b1230', 0, -0.185, chat ? 0.3 : 0.32, 2, 0, -0.15), 0.72, 0.72, 0.72);
    if (chat) t(v(GEO.joue, '#ff6f7d', 0, -0.225, 0.345, 2, 0, -0.15), 0.9, 0.5, 0.6);
    else { const l = t(v(GEO.joue, '#ff6f86', 0, -0.225, 0.4, 0), 0.95, 1.7, 0.32); l.rotation.x = -0.12; }
  }
  const GEO = {
    bec: new THREE.ConeGeometry(0.1, 0.2, 12),
    truffe: new THREE.ConeGeometry(0.036, 0.05, 8), poil: new THREE.CylinderGeometry(0.006, 0.003, 0.26, 4), babine: new THREE.TorusGeometry(0.042, 0.011, 5, 8, Math.PI),
    oeil: new THREE.SphereGeometry(0.062, 10, 8), joue: new THREE.SphereGeometry(0.05, 8, 6), sourire: new THREE.TorusGeometry(0.095, 0.018, 5, 12, Math.PI),
    gueule: new THREE.SphereGeometry(0.115, 12, 8), dents: boite(0.15, 0.036, 0.02, 0.01),
  };
  // Un membre à deux os dont la main va où on lui dit (dans le repère du parent de l'épaule) ; « plie » : côté du coude.
  const BAS = V3(0, -1, 0), iA = V3(), iB = V3(), iC = V3(), iQ = new THREE.Quaternion();
  function viser(bras, L1, L2, cible, plie) {
    iA.copy(cible).sub(bras.haut.position); const d = Math.max(0.12, Math.min(L1 + L2 - 0.002, iA.length())); iA.normalize();
    iB.copy(plie).addScaledVector(iA, -plie.dot(iA)).normalize();
    const c = (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d), s = Math.sqrt(Math.max(0, 1 - c * c));
    iC.copy(iA).multiplyScalar(c).addScaledVector(iB, s);                                   // direction du bras
    bras.haut.quaternion.setFromUnitVectors(BAS, iC);
    iA.multiplyScalar(d).addScaledVector(iC, -L1).normalize().applyQuaternion(iQ.copy(bras.haut.quaternion).conjugate());
    bras.bas.quaternion.setFromUnitVectors(BAS, iA);
  }
  // Ressort : la valeur suit sa cible en la dépassant un peu (c'est ce qui rend un geste vivant). Stable même à 3 images/s.
  function ressort(s, cible, dt, raideur, amorti) {
    for (let r = Math.min(dt, 0.2); r > 0; r -= 0.016) { const h = Math.min(r, 0.016); ['x', 'y', 'z'].forEach(a => { s.v[a] += ((cible[a] - s.p[a]) * raideur - s.v[a] * amorti) * h; s.p[a] += s.v[a] * h; }); }
    return s.p;
  }
  const nouveauRessort = p => ({ p: p.clone(), v: V3() });

  // ───────── présentateur ─────────
  function construireHote() {
    host = new THREE.Group(); scene.add(host);
    const peau = '#ffc9a3', poil = '#3a1d0c', veste = { brille: 2 }, VESTE = '#cf1766', satin = '#7a0c45';
    hostParts.jambes = [-0.22, 0.22].map(x => {
      const j = os(x, 1.08, 0, host);
      mesh(gelule(0.2, 0.15, 0.82, 12), toon('#2a1650'), 0, 0, 0, j); mesh(new THREE.BoxGeometry(0.03, 0.8, 0.02), toon('#ff5aa5', { emissiveIntensity: 0.3 }), Math.sign(x) * 0.175, -0.42, 0, j);
      const s = mesh(GEO_SOULIER(), toon('#fff', { brille: 0.8 }), 0, -0.98, 0.08, j); s.scale.set(1, 0.62, 1.75);
      mesh(boite(0.36, 0.06, 0.62, 0.03), toon('#ff3d8b'), 0, -1.05, 0.08, j);
      return j;
    });
    const body = os(0, 0, 0, host); hostParts.body = body;
    mesh(tour([[0.001, 1.0], [0.40, 1.02], [0.47, 1.1], [0.45, 1.3], [0.44, 1.45], [0.50, 1.7], [0.585, 1.95], [0.585, 2.1], [0.50, 2.24], [0.32, 2.33], [0.18, 2.36]], 24), toon(VESTE, veste), 0, 0, 0, body).scale.z = 0.84;
    // plastron, revers, boutons, pochette
    const face = (pts, col, dz, ex) => { const f = new THREE.Shape(); pts.forEach((p, i) => f[i ? 'lineTo' : 'moveTo'](p[0], p[1])); const g = new THREE.ShapeGeometry(f, 1), q = g.attributes.position;
      const G2 = new THREE.BufferGeometry(), a = []; for (let i = 0; i < g.index.count; i += 3) sub([0, 1, 2].map(k => V3(q.getX(g.index.getX(i + k)), q.getY(g.index.getX(i + k)), 0)), 3, a);
      function sub(t, n, out) { if (!n) { t.forEach(v => out.push(v.x, v.y, v.z)); return; } const m = [0, 1, 2].map(k => t[k].clone().add(t[(k + 1) % 3]).multiplyScalar(0.5)); [[t[0], m[0], m[2]], [m[0], t[1], m[1]], [m[2], m[1], t[2]], m].forEach(x => sub(x, n - 1, out)); }
      for (let i = 0; i < a.length; i += 3) a[i + 2] = devant(a[i], a[i + 1]) + dz;                 // plaqué sur le buste
      G2.setAttribute('position', new THREE.BufferAttribute(new Float32Array(a), 3)); G2.computeVertexNormals(); const m = toon(col, ex); m.side = THREE.DoubleSide; return mesh(G2, m, 0, 0, 0, body); };
    const PROFIL = [[1.0, 0.40], [1.1, 0.47], [1.3, 0.45], [1.45, 0.44], [1.7, 0.50], [1.95, 0.585], [2.1, 0.585], [2.24, 0.50], [2.33, 0.32], [2.4, 0.15]];
    function devant(x, y) { let r = 0.15; for (let i = 0; i < PROFIL.length - 1; i++) if (y >= PROFIL[i][0] && y <= PROFIL[i + 1][0]) r = PROFIL[i][1] + (PROFIL[i + 1][1] - PROFIL[i][1]) * (y - PROFIL[i][0]) / (PROFIL[i + 1][0] - PROFIL[i][0]); return Math.sqrt(Math.max(0.004, r * r - x * x)) * 0.84; }
    face([[-0.2, 2.3], [0.2, 2.3], [0, 1.52]], '#fff', 0.008);
    [-1, 1].forEach(s => face([[s * 0.17, 2.32], [s * 0.40, 2.14], [s * 0.30, 2.02], [s * 0.36, 1.96], [s * 0.01, 1.46], [s * 0.05, 1.62]], satin, 0.02, { brille: 0.9 }));
    [1.36, 1.2].forEach(y => mesh(GEO.joue, toon('#ffd23f', { brille: 1 }), 0, y, devant(0, y), body).scale.set(0.8, 0.8, 0.5));
    mesh(new THREE.ConeGeometry(0.07, 0.13, 4), toon('#ffd23f'), 0.36, 1.86, 0.37, body).rotation.set(0.1, 0.6, 0);
    // nœud papillon
    [-1, 1].forEach(s => { const n = mesh(new THREE.ConeGeometry(0.13, 0.25, 12), toon('#ffd23f', { brille: 0.8 }), s * 0.13, 2.27, 0.38, body); n.rotation.z = s * Math.PI / 2; n.scale.z = 0.55; });
    mesh(GEO.joue, toon('#ffb52b', { brille: 0.8 }), 0, 2.27, 0.41, body).scale.setScalar(1.15);
    // tête
    const head = os(0, 2.76, 0, body); hostParts.head = head;
    mesh(new THREE.SphereGeometry(0.44, 22, 16), toon(peau), 0, 0, 0, head).scale.set(0.98, 1.06, 0.97);
    mesh(new THREE.CylinderGeometry(0.16, 0.19, 0.24, 12), toon('#f2b28a'), 0, -0.46, -0.03, head);
    visage(head, 1.22, 1.22);
    [-1, 1].forEach(s => {
      mesh(new THREE.SphereGeometry(0.1, 10, 8), toon(peau), s * 0.44, 0, 0, head).scale.set(0.6, 1, 0.8);
      mesh(boite(0.09, 0.3, 0.2, 0.035), toon(poil), s * 0.415, 0.12, 0.09, head);
    });
    hostParts.sourcils = os(0, 0.235, 0, head);
    [-1, 1].forEach(s => { const b = mesh(gelule(0.034, 0.026, 0.13, 6), toon(poil), s * 0.095, -0.01, 0.41, hostParts.sourcils); b.rotation.z = s * 1.32; b.rotation.y = s * 0.1; });
    mesh(new THREE.SphereGeometry(0.075, 10, 8), toon('#f5ab82'), 0, -0.02, 0.45, head);
    // la moumoute (les cheveux et la banane) : un seul groupe, qu'un tableau bien lancé peut faire s'envoler (voir animerTableau)
    const moumoute = os(0, 0, 0, head); hostParts.moumoute = moumoute; const laque = { brille: 1 };
    mesh(new THREE.SphereGeometry(0.475, 20, 14, 0, 7, 0, 1.9), toon(poil, laque), 0, 0.13, -0.09, moumoute).scale.set(1.0, 0.92, 1.0);
    const banane = os(0, 0.42, 0.08, moumoute); hostParts.banane = banane;      // la coupe de star : trois rouleaux laqués
    [[0, 0.06, 0.04, 0.37, 1.12, 0.78, 1.1], [0.03, 0.22, 0.2, 0.31, 1.18, 0.82, 1.1], [0.07, 0.30, 0.42, 0.22, 1.2, 0.85, 1.05], [0.10, 0.20, 0.57, 0.12, 1.2, 1, 1]].forEach(p => mesh(new THREE.SphereGeometry(p[3], 18, 12), toon(poil, laque), p[0], p[1], p[2], banane).scale.set(p[4], p[5], p[6]));
    [-0.13, 0.03, 0.19].forEach((x, k) => { const m = mesh(new THREE.TorusGeometry(0.33, 0.014, 4, 16, 2.0), toon('#7a4520', laque), x, 0.16, 0.12, banane); m.rotation.set(0, Math.PI / 2, 0); m.rotation.z = 0.2 + k * 0.04; });
    // bras articulés
    [-1, 1].forEach(s => {
      const haut = os(s * 0.6, 2.1, 0, body), bas = os(0, -0.42, 0, haut);
      mesh(gelule(0.185, 0.14, 0.42, 12), toon(VESTE, veste), 0, 0, 0, haut);
      mesh(gelule(0.142, 0.125, 0.27, 12), toon(VESTE, veste), 0, 0, 0, bas);
      mesh(new THREE.CylinderGeometry(0.125, 0.13, 0.07, 12), toon('#fff'), 0, -0.325, 0, bas); mesh(GEO.joue, toon('#ffd23f', { brille: 1 }), s * 0.12, -0.325, 0.03, bas).scale.setScalar(0.6);
      const m = os(0, -0.44, 0, bas);
      mesh(new THREE.SphereGeometry(0.13, 12, 9), toon(peau), 0, 0, 0, m).scale.set(1, 1.05, 0.72);
      if (s < 0) { [0, 1, 2].forEach(k => mesh(gelule(0.042, 0.038, 0.1, 6), toon(peau), 0.09, -0.05 + k * 0.07, 0.07, m).rotation.set(0, 0, -1.9)); }
      else { [-1, 0, 1].forEach(k => { mesh(gelule(0.045, 0.036, 0.13, 6), toon(peau), k * 0.072, -0.1, 0.0, m).rotation.z = k * 0.2; }); mesh(gelule(0.045, 0.038, 0.1, 6), toon(peau), -0.1, -0.01, 0.03, m).rotation.z = -1.0; }
      if (s < 0) hostParts.micro = m;
      hostParts[s < 0 ? 'armMic' : 'armFree'] = { haut, bas, main: m, r: nouveauRessort(V3(s * 0.8, 1.4, 0.2)) };
    });
    hostParts.mic = os(0, 0, 0, body);
    mesh(new THREE.CylinderGeometry(0.05, 0.035, 0.36, 10), toon('#2b2140', { brille: 0.8 }), 0, -0.1, 0, hostParts.mic); mesh(new THREE.TorusGeometry(0.085, 0.02, 5, 12), toon('#ffd23f', { brille: 1 }), 0, 0.09, 0, hostParts.mic).rotation.x = Math.PI / 2;
    mesh(new THREE.SphereGeometry(0.105, 12, 9), toon('#b9bccb', { brille: 1 }), 0, 0.16, 0, hostParts.mic);
    souder(host);
    hostParts.jambes.forEach(j => { j.rotation.order = 'YXZ'; });
    // son pupitre reste en place
    const desk = hostParts.desk = new THREE.Group(); desk.position.set(-3.4, 0, 2.2); scene.add(desk);
    mesh(tour([[0.6, 0], [0.62, 0.06], [0.44, 0.16], [0.36, 0.5], [0.42, 0.9], [0.66, 1.14], [0.68, 1.2]], 20), toon('#ffc42e', { brille: 0.7 }), 0, 0, 0, desk);
    mesh(tour([[0.5, 1.17], [0.78, 1.18], [0.84, 1.22], [0.84, 1.28], [0.78, 1.32], [0.001, 1.32]], 24), toon('#ff3d8b', { brille: 0.8 }), 0, 0, 0, desk);
    mesh(etoile(0.24, 0.11, 5, 0.05), toon('#fff', { emissiveIntensity: 0.5 }), 0.1, 0.62, 0.4, desk).rotation.y = 0.25;
    [-0.18, 0, 0.18].forEach((x, k) => { const c = mesh(boite(0.34, 0.012, 0.46, 0.005), toon(['#fff', '#e8f6ff', '#fff3cf'][k]), x, 1.335 + k * 0.012, k * 0.04, desk); c.rotation.y = x * 1.6; });
    souder(desk);
  }
  function GEO_SOULIER() { return GEO.soulier || (GEO.soulier = new THREE.SphereGeometry(0.19, 12, 9)); }
  // Les gestes du présentateur quand il parle : places de sa main libre (épaule droite en 0,6 ; 2,1 ; 0). Il en change toutes
  // les secondes et demie environ, jamais deux fois le même de suite ; [main x, y, z, tête haut/bas, côté, sourcils].
  const GESTES = [[1.15, 1.85, 0.55, 0, 0.18, 0.3], [0.75, 2.55, 0.62, -0.05, -0.05, 1], [0.2, 1.78, 0.62, 0.08, 0.12, 0], [1.25, 2.3, 0.35, -0.08, 0.3, 0.8], [0.62, 1.72, 0.72, 0.1, -0.1, 0.1], [0.95, 2.05, 0.7, -0.03, -0.22, 0.6]];
  const HM = { geste: 0, change: 0, parle: 0, clin: 0, vx: 0, ban: nouveauRessort(V3()), tete: nouveauRessort(V3()), rebond: 0, xPrec: null }, hC = V3(), hT = V3(), PLI_L = V3(0.6, -0.8, -0.55), PLI_M = V3(-1, -0.6, -0.2);
  const clignement = (t, ph) => { const p = (t * 0.31 + ph) % 1, q = (t * 0.31 + ph + 0.045) % 1, f = x => x < 0.03 ? Math.sin(x / 0.03 * Math.PI) : 0; return Math.max(f(p), Math.floor(t * 0.31 + ph) % 3 ? 0 : f(q)); };
  function bouge(b, cible, dt, r, a, pli, L1, L2) { viser(b, L1, L2, ressort(b.r, cible, dt, r, a), pli); }
  function animerHote(t, dt) {
    const h = P.h, pd = PD ? hotePodium(dt) : REM ? hoteRemise() : null;   // podium, remise du tableau : c'est le plateau qui place le présentateur
    if (!pd) { host.position.x += (h.x - host.position.x) * Math.min(1, dt * 12); const hz = h.z === undefined ? 1.6 : h.z; host.position.z += (hz - host.position.z) * (Math.abs(hz - host.position.z) < 0.01 ? 1 : Math.min(1, dt * 12)); }
    if (HM.xPrec === null) HM.xPrec = host.position.x;
    const vx = dt > 0 ? (host.position.x - HM.xPrec) / dt : 0; HM.xPrec = host.position.x; HM.vx += (vx - HM.vx) * Math.min(1, dt * 6);
    const court = pd ? pd.marche : h.court, cible = pd ? pd.rot : h.court ? Math.PI / 2 : 0.5 + h.tourne;
    const ecart = ((cible - host.rotation.y + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI;
    host.rotation.y += ecart * Math.min(1, dt * 7);
    // La bouche suit la VRAIE voix : P.h.levres() rend { o, f } tant qu'une réplique de Jean-Mi se fait entendre, sinon null.
    // « dit » reste vrai entre deux mots (0,45 s), pour que les gestes ne s'arrêtent pas à chaque respiration.
    const lev = h.levres ? h.levres() : h.parle ? { o: Math.max(0, Math.sin(t * 9.1) * 0.6 + Math.sin(t * 14.7 + 1) * 0.5), f: 0.3 } : null;
    if (lev && lev.o > 0.05) HM.dit = t; const dit = lev && t - (HM.dit === undefined ? -9 : HM.dit) < 0.45;
    HM.parle += ((dit ? 1 : 0) - HM.parle) * Math.min(1, dt * 8);
    if (t > HM.change) { HM.change = t + 1.0 + hasard(Math.floor(t * 10)) * 1.1; HM.geste = (HM.geste + 1 + Math.floor(hasard(Math.floor(t * 7) + 3) * (GESTES.length - 1))) % GESTES.length; HM.rebond = t; }
    const G = GESTES[HM.geste], parle = HM.parle > 0.4 && !court, elan = Math.max(0, 1 - (t - HM.rebond) / 0.35);
    // jambes : il court, ou il passe d'un pied sur l'autre
    const f = t * 13, J = hostParts.jambes, poids = Math.sin(t * 0.9);
    J.forEach((j, k) => { const s = Math.sin(f + k * Math.PI); j.rotation.x = court ? -s * 0.85 : 0; j.position.y = 1.08 + (court ? Math.max(0, Math.cos(f + k * Math.PI)) * 0.13 : 0); j.rotation.z = court ? 0 : -poids * 0.035; j.rotation.y = court ? 0 : (k ? 0.22 : -0.22); });
    const b = hostParts.body, souffle = Math.sin(t * 2.4);
    b.position.set(court ? 0 : poids * 0.05, court ? Math.abs(Math.sin(f)) * 0.12 - 0.02 : -0.02 - elan * (parle ? 0.045 : 0), 0);
    b.scale.set(1 - souffle * 0.006, 1 + souffle * 0.009, 1 - souffle * 0.006);
    b.rotation.set(court ? 0.16 : parle ? 0.03 + elan * 0.05 : 0, court ? Math.sin(f) * 0.14 : (parle ? G[4] * 0.35 : 0), court ? 0 : -poids * 0.03);
    // tête : elle accompagne le geste avec un temps de retard, et hoche sur les mots
    hT.set(parle ? G[3] + Math.sin(t * 5.3) * 0.035 : Math.sin(t * 1.1) * 0.03, parle ? G[4] : Math.sin(t * 0.6) * 0.3, parle ? G[4] * 0.35 : poids * 0.05);
    const tt = ressort(HM.tete, hT, dt, 60, 11); hostParts.head.rotation.set(tt.x, tt.y, tt.z);
    hostParts.sourcils.position.y = 0.235 + (parle ? G[5] * 0.045 : 0) + (pd && pd.haut || h.brasHaut ? 0.05 : 0);
    const vis = hostParts.head.userData.peau.material.uniforms.visage.value;
    vis.x = clignement(t, 0.2);
    const bo = lev ? lev.o : 0;                         // il se tait : bouche fermée, il sourit
    vis.y += (bo - vis.y) * (1 - Math.exp(-dt * (bo > vis.y ? 45 : 32))); if (vis.y < 0.02) vis.y = 0;
    vis.w += ((lev ? lev.f : 0) - vis.w) * (1 - Math.exp(-dt * 25)); P.bouche = vis.y;
    // la banane : trois rouleaux de laque montés sur ressort
    const c = pd ? 0 : h.coiffe;                          // 0..1 : il se recoiffe
    const z = ressort(HM.ban, hT.set(-tt.x * 0.6 - elan * 0.1 - c * 0.2, 0, HM.vx * 0.05 + Math.sin(f) * (court ? 0.09 : 0)), dt, 120, 6);
    hostParts.banane.rotation.set(z.x, 0, z.z); hostParts.banane.scale.set(1, 1 + c * 0.35 + (court ? Math.abs(Math.sin(f)) * 0.08 : 0), 1 + c * 0.1);
    // bras : le micro devant la bouche, l'autre main vit sa vie
    hC.set(-0.17, dit ? 2.16 : 1.95, 0.72);   // sous le menton : le micro ne cache jamais la bouche
    bouge(hostParts.armMic, hC, dt, 110, 17, PLI_M, 0.42, 0.44);
    const L = hostParts.armFree; let dur = 70, am = 10.5;
    if (pd && pd.porte >= 0) { const a = -2.3 - 0.45 * pd.porte; hC.set(0.72, 2.1 - Math.cos(a) * 0.85, -Math.sin(a) * 0.85); dur = 160; am = 22; }      // il porte la coupe bien haut, puis la tend
    else if (h.cache) { hC.set(0.14, 2.86, 0.66); dur = 130; am = 20; }   // il se cache les yeux (Paillettes)
    else if (c > 0.02) { hC.set(0.5 - 0.15 * c + Math.sin(t * 9) * 0.09, 1.7 + 1.55 * c, 0.42); dur = 130; }
    else if (h.brasHaut || (pd && pd.haut)) hC.set(1.0 + Math.sin(t * 7) * 0.2, 2.85, 0.15);
    else if (court) hC.set(0.72, 1.55 - Math.cos(f) * 0.12, 0.1 + Math.sin(f) * 0.42);
    else if (parle) hC.set(G[0] + Math.sin(t * 3.1) * 0.04, G[1] + Math.sin(t * 4.3) * 0.05, G[2]);
    else hC.set(0.86, 1.38 + souffle * 0.015, 0.16);
    bouge(L, hC, dt, dur, am, PLI_L, 0.42, 0.44);
    hC.set(-1, 0, 0).applyQuaternion(L.bas.quaternion).applyQuaternion(L.haut.quaternion); L.main.rotation.y = Math.PI * ease(hC.x / 0.45);   // le pouce vers la tête, même la main levée
    // le micro reste dans la main, tourné vers la bouche
    hostParts.mic.position.copy(hostParts.armMic.r.p).add(iC.set(0.04, 0.06, 0.03)); hostParts.mic.rotation.set(-0.35, 0, -0.18);
    if (fonduHote.op > 0.5) ombre(host.position.x, 0, host.position.z + 0.05, 1.7, 1.25);
    if (hostParts.desk.visible) ombre(-3.4, 0, 2.2, 2.1, 2.1);
  }
  const mainHote = v => { host.updateMatrixWorld(true); return hostParts.armFree.main.getWorldPosition(v); };

  // ───────── candidats ─────────
  // 8 pupitres (2 à 8 joueurs) ; au-delà, les 6 premiers du classement y sont, les autres en tribune (voir P.joueurs).
  const SIEGES = [[-0.2, 5.1], [1.4, 4.6], [3.0, 4.0], [4.6, 3.3], [6.2, 2.5], [7.7, 1.6], [9.1, 0.6], [10.4, -0.5]];
  let candidats = {}, signature = '', vedette = '';   // vedette : le candidat en gros plan (aura, voisins estompés)
  // ───────── la tribune (soirée, plus de 8 joueurs) ─────────
  // Derrière les pupitres, sur deux gradins : de petits avatars simplifiés (corps + tête + accessoire, géométries et matériaux
  // partagés, sans ombre ni plaque) pour rester fluide sur un petit portable sans carte graphique.
  // Serrés (demande du propriétaire) : PAS d'un joueur au suivant, soit une vingtaine de centimètres entre deux corps. Les gradins
  // ont juste la longueur qu'il faut ; le second rang est décalé d'un demi-pas, pour voir les têtes entre celles du premier.
  const TRIB = { centre: [4.6, -0.7], dir: [0.886, -0.463], pas: 0.8, prof: 0.8, rangs: [0.6, 1.2] };
  let tribune = {}, gradins = null, geoTrib = null;
  const matsTrib = {};
  const matTrib = (col, sorte) => matsTrib[col + (sorte || '')] || (matsTrib[col + (sorte || '')] = sorte === 'or' ? matCandidat(col, sorte) : toon(col));
  // Le point à « a » le long du gradin r (0 = devant), depuis son milieu.
  const surGradin = (a, r) => [TRIB.centre[0] + TRIB.dir[0] * a + TRIB.dir[1] * TRIB.prof * r, TRIB.centre[1] + TRIB.dir[1] * a - TRIB.dir[0] * TRIB.prof * r];
  const rangsTribune = n => n > 3 ? [Math.ceil(n / 2), Math.floor(n / 2)] : [n];
  function construireGradins(n) {
    if (gradins) { if (gradins.userData.n === n) return; scene.remove(gradins); gradins.traverse(o => { if (o.geometry) o.geometry.dispose(); }); }
    gradins = new THREE.Group(); gradins.userData.n = n; scene.add(gradins);
    const rangs = rangsTribune(n), L = (rangs[0] + (rangs.length > 1 ? 0.5 : 0)) * TRIB.pas + 0.35;
    rangs.forEach((_, r) => {
      const h = TRIB.rangs[r], p = surGradin(rangs.length > 1 ? TRIB.pas / 4 : 0, r), g = new THREE.Group(); g.position.set(p[0], 0, p[1]); g.rotation.y = Math.atan2(-TRIB.dir[1], TRIB.dir[0]); gradins.add(g);
      mesh(boite(L, h, TRIB.prof, 0.05), toon(r ? '#3a1d66' : '#50298c'), 0, h / 2, 0, g); mesh(boite(L + 0.06, 0.08, TRIB.prof + 0.05, 0.03), toon(r ? '#ff3d8b' : '#ffd23f', { brille: 0.6 }), 0, h - 0.02, 0, g);
    });
    souder(gradins);
  }
  // Place k (0 = la plus en vue) parmi n : le premier gradin d'abord, de gauche à droite.
  function placeTribune(k, n) {
    const rangs = rangsTribune(n), r = k < rangs[0] ? 0 : 1, i = k - r * rangs[0], p = surGradin((i - (rangs[0] - 1) / 2 + r * 0.5) * TRIB.pas, r);
    return [p[0], TRIB.rangs[r] + 0.02, p[1]];
  }
  // Le foulard d'un animal (couleur du joueur) et sa queue ; mat : une matière prête, ou celle qui en fabrique (toon, matTrib).
  function foulard(parent, mat, y, dz) {
    mesh(geoAcc('collier'), mat, 0, y, 0.01 + dz, parent).rotation.x = DEMI - 0.12;
    const f = mesh(geoAcc('foulard'), mat, 0, y - 0.105, 0.225 + dz, parent); f.rotation.set(Math.PI + 0.12, Math.PI, 0); f.scale.set(1.3, 1.05, 0.5);
  }
  function faireQueue(qui, mat, parent, x, y, z) {
    const q = os(x, y, z, parent), p = POIL[qui];
    if (qui === 'poule') { [-1, 0, 1].forEach(k => { const m = mesh(geoAcc('queue'), mat(k ? p.fonce : p.poil), k * 0.1, 0.14 - Math.abs(k) * 0.03, k ? -0.12 : -0.15, q); m.scale.set(0.55, 1.75, 0.8); m.rotation.set(-0.55, 0, -k * 0.5); }); return q; }
    if (qui === 'chat') { mesh(geoAcc('queueChat'), mat(p.poil), 0, 0, 0, q); mesh(geoAcc('boutQueue'), mat(p.clair), 0, 0.62, 0.03, q); }
    else { const m = mesh(geoAcc('queueChien'), mat(p.poil), 0, 0, 0, q); m.rotation.x = Math.PI + 0.5; mesh(geoAcc('boutQueue'), mat(p.clair), 0, 0.27, -0.15, q).scale.setScalar(0.9); }
    return q;
  }
  // À quatre pattes, pour la course : le Bébé rampe, le Chat et le Chien trottent. Le sol est à y = 0, la tête regarde vers +z.
  // Rend { g, pattes: [avant gauche, avant droite, arrière gauche, arrière droite], queue, tete: [y, z] }.
  function quatrePattes(qui, col, mat, parent) {
    const g = new THREE.Group(), bebe = qui === 'bebe', p = POIL[qui] || { poil: col, clair: '#fff' }; parent.add(g);
    const T = bebe ? { y: 0.4, dos: [0.8, 0.72, 1.25], tete: [0.8, 0.2] } : qui === 'poule' ? { y: 0.62, dos: [0.98, 0.98, 1.2], tete: [1.17, 0.12] } : qui === 'chat' ? { y: 0.55, dos: [0.68, 0.66, 1.4], tete: [0.98, 0.22] } : { y: 0.58, dos: [0.8, 0.78, 1.4], tete: [1.02, 0.24] };
    mesh(geoAcc('tronc4'), mat(p.poil), 0, T.y, -0.32, g).scale.set(...T.dos);
    if (bebe) mesh(geoAcc('tronc4'), mat('#fff'), 0, T.y + 0.04, -0.62, g).scale.set(0.92, 0.85, 0.8);                     // la couche
    else { mesh(geoAcc('tronc4'), mat(p.clair), 0, T.y - 0.06, -0.12, g).scale.set(T.dos[0] * 0.8, T.dos[1] * 0.85, 0.9); foulard(g, mat(col), T.y + 0.2, 0.1); }
    if (qui === 'chien') mesh(geoAcc('tronc4'), mat(p.fonce), 0.07, T.y + 0.06, -0.42, g).scale.set(0.68, 0.66, 0.7);
    if (qui === 'chat') [-0.2, -0.38, -0.56].forEach(z => { mesh(geoAcc('gros'), mat(p.fonce), 0, T.y + 0.13, z, g).scale.set(1.35, 0.72, 0.35); });
    if (qui === 'poule') {                                // deux pattes seulement, et les ailes repliées
      const deux = [-1, 1].map(s => { const l = os(s * 0.14, 0.44, -0.28, g); mesh(geoAcc('tige'), mat('#ff9a1f'), 0, -0.2, 0, l).scale.set(1.7, 0.95, 1.7); [-0.5, 0, 0.5].forEach(a => { const d = mesh(geoAcc('boucle'), mat('#ff9a1f'), a * 0.13, -0.405, 0.08, l); d.scale.set(0.8, 0.7, 2.4); d.rotation.y = a; }); mesh(geoAcc('cote'), mat(p.fonce), s * 0.27, T.y + 0.02, -0.36, g).scale.set(0.28, 0.55, 0.85); return l; });
      const queue = faireQueue(qui, mat, g, 0, T.y + 0.14, -0.6); souder(g); return { g, pattes: deux, queue, tete: T.tete };
    }
    const pattes = [[-1, -0.02], [1, -0.02], [-1, -0.62], [1, -0.62]].map((q, i) => {
      const l = os(q[0] * (bebe ? 0.2 : 0.14), T.y - 0.06, q[1], g), arr = i > 1;
      if (bebe) {                                         // il s'appuie sur les mains et sur les genoux
        mesh(geoAcc('patte'), mat(col), 0, 0, 0, l).scale.set(1.15, arr ? 0.72 : 0.78, 1.15);
        if (arr) { const j = mesh(geoAcc('patte'), mat(col), 0, -0.24, 0, l); j.rotation.x = DEMI; j.scale.set(1.1, 0.8, 1.1); mesh(geoAcc('chausson'), mat('#fff'), 0, -0.23, -0.3, l).scale.set(0.85, 0.85, 1); }
        else mesh(geoAcc('main'), mat(peauDe(AV_BEBE).peau), 0, -0.27, 0.05, l).scale.set(1, 0.65, 1.25);
      } else {
        mesh(geoAcc('patte'), mat(p.poil), 0, 0, 0, l).scale.set(1.05, (T.y - 0.18) / 0.3, 1.05); mesh(geoAcc('chausson'), mat(p.clair), 0, -T.y + 0.12, 0.035, l).scale.set(0.95, 0.65, 1.2);
      }
      return l;
    });
    const queue = bebe ? null : faireQueue(qui, mat, g, 0, T.y + 0.1, -0.7);
    souder(g); return { g, pattes, queue, tete: T.tete };
  }
  function animerPattes(c, s, m) {   // s : l'élan du pas (−1 à 1) ; m : 1 il avance, 0 il est figé, une patte en l'air
    const a = c.assis === 'bebe' ? 0.45 : 0.75;
    c.quatre.pattes.forEach((l, i) => { l.rotation.x = m * s * (i === 0 || i === 3 ? a : -a) - (1 - m) * (i === (c.assis === 'bebe' ? 1 : 0) ? 1.05 : 0); });
  }
  function majTribune(liste) {
    Object.values(tribune).forEach(t => scene.remove(t.g));
    tribune = {};
    if (!liste.length) { if (gradins) gradins.visible = false; return; }
    construireGradins(liste.length);
    gradins.visible = true;
    if (!geoTrib) geoTrib = { corps: new THREE.SphereGeometry(0.3, 10, 8), tete: new THREE.SphereGeometry(0.25, 12, 9) };
    liste.forEach((j, k) => {
      const p = placeTribune(k, liste.length), g = new THREE.Group(); g.position.set(p[0], p[1], p[2]); scene.add(g); g.lookAt(2.5, p[1], 16);
      // celui qui courra à quatre pattes : son corps et sa tête sont deux pièces à part (la course couche l'un et baisse l'autre)
      const assis = ASSIS[j.avatar] || '', animal = !!assis && assis !== 'bebe', gc = assis ? os(0, 0, 0, g) : g, gt = assis ? os(0, 0.98, 0, g) : g, yt = assis ? 0 : 0.98;
      const corps = new THREE.Mesh(geoTrib.corps, matTrib(animal ? POIL[assis].poil : tenue(j.avatar, j.couleur))); corps.position.y = 0.38; corps.scale.set(1, 1.35, 0.85); gc.add(corps);
      if (animal) { const f = new THREE.Group(); f.scale.setScalar(0.694); gc.add(f); foulard(f, matTrib(j.couleur), 1.0, 0.06); }
      const tete = new THREE.Mesh(geoTrib.tete, matTrib(peauDe(j.avatar).peau)); tete.position.y = yt; gt.add(tete);
      // l'accessoire de son avatar, à l'échelle de la petite tête (géométries et matériaux partagés, sans ombre)
      const hd = new THREE.Group(); hd.position.y = yt; hd.scale.setScalar(0.25 / 0.36); gt.add(hd); visage(hd, 1, 1, peauDe(j.avatar)); if (assis) g.scale.setScalar(0.8);
      accessoire(j.avatar, hd, matTrib, j.couleur); souder(g);
      if (assis) g.userData.peau = gt.userData.peau;       // le visage à animer
      tribune[j.id] = { col: j.couleur, g, y: p[1], ph: k * 0.9, saute: 0, assis, corps4: assis && gc, tete4: assis && gt };
    });
  }
  const lueur = canvasTex(256, 256, (g, w) => {   // de grands rayons doux et un cœur lumineux
    g.clearRect(0, 0, w, w); g.save(); g.translate(w / 2, w / 2);
    const d = g.createRadialGradient(0, 0, 0, 0, 0, w / 2); d.addColorStop(0, 'rgba(255,255,255,.9)'); d.addColorStop(0.45, 'rgba(255,255,255,.4)'); d.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = d; for (let i = 0; i < 12; i++) { g.beginPath(); g.moveTo(0, 0); g.arc(0, 0, w / 2, i * Math.PI / 6, i * Math.PI / 6 + 0.27); g.fill(); }
    g.globalAlpha = 0.6; g.beginPath(); g.arc(0, 0, w / 2, 0, 7); g.fill(); g.restore();
  });
  // ───────── les 29 accessoires (même ordre que AVATARS dans avatars.js) ─────────
  // Repères sur la tête (sphère de rayon 0,36 centrée sur hd) : yeux en (±0,13 ; 0,05 ; 0,33), bouche vers y = -0,08 à -0,18.
  // Rien ne doit descendre devant les yeux (au-dessus de y ≈ 0,11 seulement), ni les cacher d'une caméra un peu haute
  // (visières et bords relevés vers l'avant). Les géométries sont partagées par tous les candidats et la tribune ;
  // les matériaux viennent de mat(couleur) : neufs pour un candidat (il peut s'estomper seul), partagés en tribune.
  const GEO_ACC = {}, DEMI = Math.PI / 2, TOUR = Math.PI * 2;
  const GEOS = {
    pupitre: () => boite(1.35, 1.15, 0.8, 0.1), bordPupitre: () => boite(1.5, 0.13, 0.94, 0.06), filet: () => boite(1.24, 0.95, 0.05, 0.06),
    socle: () => boite(1.45, 0.09, 0.9, 0.04), socleBuzzer: () => new THREE.CylinderGeometry(0.23, 0.26, 0.07, 18),
    plaquePupitre: () => new THREE.PlaneGeometry(1.15, 0.86), buzzer: () => new THREE.SphereGeometry(0.2, 16, 10, 0, 7, 0, Math.PI / 2),
    corps: () => tour([[0.001, 0.33], [0.2, 0.34], [0.33, 0.42], [0.41, 0.6], [0.425, 0.82], [0.4, 1.05], [0.35, 1.25], [0.25, 1.41], [0.13, 1.5]], 20), tete: () => new THREE.SphereGeometry(0.36, 22, 16),
    col: () => new THREE.TorusGeometry(0.19, 0.055, 7, 18), bande2: () => new THREE.CylinderGeometry(0.418, 0.432, 0.075, 20, 1, true), cou: () => new THREE.CylinderGeometry(0.11, 0.13, 0.16, 10),
    oreillette: () => new THREE.SphereGeometry(0.085, 8, 7), bras: () => gelule(0.125, 0.1, 0.27, 10), avantBras: () => gelule(0.1, 0.088, 0.16, 10),
    poignet: () => new THREE.CylinderGeometry(0.097, 0.1, 0.05, 10), main: () => new THREE.SphereGeometry(0.1, 10, 8), pouce: () => gelule(0.036, 0.034, 0.05, 6),
    corpsBebe: () => tour([[0.001, 1.24], [0.2, 1.245], [0.3, 1.32], [0.31, 1.42], [0.25, 1.55], [0.1, 1.64]], 18), cuisse: () => gelule(0.1, 0.085, 0.16, 10),
    chausson: () => new THREE.SphereGeometry(0.1, 10, 8), siege: () => boite(0.78, 0.09, 0.7, 0.04), dossier: () => boite(0.7, 0.62, 0.08, 0.04), piedChaise: () => new THREE.CylinderGeometry(0.04, 0.05, 1.24, 8), barreau: () => boite(0.8, 0.07, 0.07, 0.02),
    corpsAnimal: () => tour([[0.001, 1.24], [0.23, 1.245], [0.29, 1.31], [0.27, 1.42], [0.215, 1.54], [0.14, 1.64]], 18), collier: () => new THREE.TorusGeometry(0.205, 0.045, 6, 16),
    foulard: () => new THREE.ConeGeometry(0.19, 0.26, 3), patte: () => gelule(0.082, 0.07, 0.3, 8), tronc4: () => new THREE.SphereGeometry(0.3, 14, 10),
    queueChat: () => new THREE.TubeGeometry(new THREE.CatmullRomCurve3([[0, 0, 0], [-0.02, 0.05, -0.12], [0, 0.24, -0.2], [0.02, 0.44, -0.17], [0, 0.58, -0.07], [0, 0.62, 0.03]].map(p => V3(p[0], p[1], p[2]))), 14, 0.052, 7),
    boutQueue: () => new THREE.SphereGeometry(0.056, 8, 6), queueChien: () => gelule(0.06, 0.035, 0.3, 8),
    poteau: () => new THREE.CylinderGeometry(0.12, 0.12, 1.06, 12), corde: () => new THREE.TorusGeometry(0.125, 0.02, 5, 14), plateauRond: () => new THREE.CylinderGeometry(0.44, 0.44, 0.08, 20), pelote: () => new THREE.SphereGeometry(0.09, 10, 8),
    niche: () => boite(0.86, 1.06, 0.74, 0.05), toit: () => boite(1.0, 0.16, 0.88, 0.06), porte: () => new THREE.CircleGeometry(0.25, 20),
    tresse: () => new THREE.SphereGeometry(0.062, 8, 6), bigoudi: () => new THREE.SphereGeometry(0.13, 10, 8),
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
    basket: () => new THREE.SphereGeometry(0.13, 10, 8), hautMagie: () => new THREE.CylinderGeometry(0.3, 0.25, 0.56, 20), bordMagie: () => new THREE.CylinderGeometry(0.38, 0.38, 0.03, 24), rouleau: () => new THREE.TorusGeometry(0.375, 0.032, 7, 24), fondMagie: () => new THREE.CylinderGeometry(0.235, 0.235, 0.02, 20), rubanMagie: () => new THREE.CylinderGeometry(0.272, 0.268, 0.1, 20),
    capeDehors: () => cape([[0.17, 1.52], [0.36, 1.45], [0.53, 1.3], [0.58, 1.0], [0.66, 0.55], [0.8, 0.1]], 1.62, 0.022), capeDedans: () => cape([[0.17, 1.52], [0.36, 1.45], [0.53, 1.3], [0.58, 1.0], [0.66, 0.55], [0.8, 0.1]], 1.6, 0),
    colDehors: () => cape([[0.19, 1.44], [0.3, 1.58], [0.43, 1.78]], 1.85, 0.02), colDedans: () => cape([[0.19, 1.44], [0.3, 1.58], [0.43, 1.78]], 1.82, 0), noeud: () => new THREE.ConeGeometry(0.085, 0.17, 12),
    tourBouche: () => new THREE.SphereGeometry(0.366, 20, 6, 0, TOUR, 0, 0.36), etincelle: () => etoile(0.09, 0.04, 5, 0.02),
    manche: () => new THREE.CylinderGeometry(0.03, 0.03, 0.62, 8), fut: () => gelule(0.075, 0.08, 0.42, 10), feuille: () => boite(0.09, 0.42, 0.03, 0.012), banane: () => new THREE.TorusGeometry(0.3, 0.062, 8, 14, 1.7), barre: () => boite(0.024, 0.13, 0.02, 0.008),
    bec: () => new THREE.ConeGeometry(0.1, 0.2, 12), tonneau: () => tour([[0.001, 0], [0.34, 0.01], [0.4, 0.3], [0.42, 0.57], [0.4, 0.85], [0.35, 1.14], [0.001, 1.15]], 20), cercle: () => new THREE.TorusGeometry(0.385, 0.032, 6, 22), nid: () => new THREE.TorusGeometry(0.33, 0.085, 7, 20),
    manteau: () => cape([[0.2, 1.5], [0.37, 1.38], [0.43, 1.1], [0.45, 0.82], [0.49, 0.6], [0.56, 0.36]], 2.3, 0.012), dessous: () => boite(0.9, 0.03, 0.48, 0.01),
    sangle: () => new THREE.TorusGeometry(0.368, 0.015, 5, 24), tricorne: () => tricorne(false), galon: () => tricorne(true), coque: () => coque(), coffre: () => boite(0.98, 0.44, 0.56, 0.03), couvercle: () => new THREE.CylinderGeometry(0.28, 0.28, 0.98, 20, 1, false, 0, Math.PI), ferrure: () => boite(0.09, 0.46, 0.585, 0.015), arcFer: () => new THREE.CylinderGeometry(0.293, 0.293, 0.09, 20, 1, false, 0, Math.PI), anneauCle: () => new THREE.TorusGeometry(0.095, 0.027, 7, 16),
    bouffant: () => new THREE.SphereGeometry(0.21, 12, 10),
    // le Vampire, le Ninja, la fumée
    colVDehors: () => cape([[0.19, 1.44], [0.36, 1.62], [0.55, 2.04]], 1.72, 0.02), colVDedans: () => cape([[0.19, 1.44], [0.36, 1.62], [0.55, 2.04]], 1.7, 0),
    pan: () => new THREE.LatheGeometry([[0.2, 1.9], [0.42, 1.78], [0.6, 1.4], [0.66, 1.0], [0.72, 0.55], [0.86, 0.08]].map(p => new THREE.Vector2(p[0], p[1])), 14, -0.85, 1.7),
    cagouleHaut: () => new THREE.SphereGeometry(0.412, 22, 8, 0, TOUR, 0, 1.2), cagouleBas: () => new THREE.SphereGeometry(0.412, 22, 9, 0, TOUR, 1.66, Math.PI - 1.66), cagouleTour: () => new THREE.SphereGeometry(0.412, 18, 4, DEMI + 0.82, TOUR - 1.64, 1.15, 0.56),
    aile: () => { const f = new THREE.Shape(); f.moveTo(0, 0.12); f.quadraticCurveTo(0.35, 0.5, 0.62, 0.52); f.quadraticCurveTo(0.95, 0.3, 1.12, -0.12); f.quadraticCurveTo(0.93, -0.02, 0.78, -0.3); f.quadraticCurveTo(0.6, -0.1, 0.42, -0.36); f.quadraticCurveTo(0.25, -0.12, 0, -0.2); return new THREE.ShapeGeometry(f, 5); },
    fumee: () => new THREE.SphereGeometry(0.5, 14, 11),
  };
  const cape = (pts, demi, plus) => new THREE.LatheGeometry(pts.map(p => new THREE.Vector2(p[0] + plus, p[1])), 24, Math.PI - demi, demi * 2);   // ouverte devant
  // Le tricorne du Pirate : un bord relevé sur trois côtés (dont devant), trois pointes ; galon : le liseré doré du bord.
  function tricorne(galon) {
    const n = 48, bordT = i => { const a = i / n * TOUR, u = Math.pow((1 - Math.cos(3 * a)) / 2, 1.3), r = 0.4 + 0.24 * u; return V3(Math.sin(a) * r, 0.27 - 0.23 * u, Math.cos(a) * r); };   // a = 0 : devant
    if (galon) return new THREE.TubeGeometry(new THREE.CatmullRomCurve3(Array.from({ length: n }, (x, i) => bordT(i)), true), 72, 0.022, 5, true);
    const pos = [], idx = []; for (let i = 0; i <= n; i++) { const a = i / n * TOUR, e = bordT(i); pos.push(Math.sin(a) * 0.3, 0, Math.cos(a) * 0.3, e.x * 0.94, e.y * 0.25, e.z * 0.94, e.x, e.y, e.z); }
    for (let i = 0; i < n; i++) for (let k = 0; k < 2; k++) { const a = i * 3 + k, b = a + 3; idx.push(a, b, a + 1, b, b + 1, a + 1, a, a + 1, b, b, a + 1, b + 1); }
    let g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pos), 3)); g.setIndex(idx); g = g.toNonIndexed(); g.computeVertexNormals(); return g;
  }
  function coque() {                                      // une demi-coquille au bord en dents de scie
    const g = new THREE.SphereGeometry(0.2, 20, 7, 0, TOUR, 0, 1.75), p = g.attributes.position; for (let i = 0; i < p.count; i++) if (i >= p.count - 21) p.setY(i, p.getY(i) + ((i - p.count + 21) % 2 ? 0.075 : -0.02)); g.computeVertexNormals(); return g;
  }
  // Le perroquet : m(géométrie, couleur, x, y, z, échelles) ; ses pattes sont à y = 0, il regarde vers +z.
  function plumage(m) {
    const R = '#e8202c'; m('gros', R, 0, 0.21, 0, 1.45, 1.95, 1.4); m('gros', '#ffd23f', 0, 0.2, 0.055, 1.05, 1.4, 1.0); m('gros', R, 0, 0.45, 0.02, 1.35, 1.3, 1.3);
    [-1, 1].forEach(s => { m('bouton', '#fff', s * 0.085, 0.475, 0.1, 1.15, 1.25, 0.7); m('boucle', '#17131c', s * 0.093, 0.475, 0.13, 0.85, 0.95, 0.6); m('boucle', '#7a5a2a', s * 0.05, 0.02, 0.04, 1, 0.8, 1.6); });
    m('gros', '#ffc42e', 0, 0.435, 0.15, 0.62, 0.7, 0.8); m('bouton', '#e8920f', 0, 0.37, 0.18, 0.8, 1, 0.75);
    m('meche', '#1f8fe0', 0, -0.02, -0.17, 0.6, 2.1, 0.4).rotation.x = 0.55; m('meche', '#ffd23f', 0, 0.02, -0.16, 0.8, 1.4, 0.4).rotation.x = 0.55; [-1, 0, 1].forEach(k => { m('meche', k ? R : '#ffd23f', k * 0.04, 0.6, -0.03, 0.28, 0.8, 0.35).rotation.set(-0.4, 0, -k * 0.5); });
  }
  function aileronPerroquet(m, s) { m('meche', '#e8202c', s * 0.02, -0.03, 0, 0.45, 0.95, 1.05); m('meche', '#ffd23f', s * 0.03, -0.1, -0.02, 0.42, 1.0, 0.95); m('meche', '#1f8fe0', s * 0.035, -0.18, -0.04, 0.4, 1.15, 0.8); }
  const geoAcc = k => GEO_ACC[k] || (GEO_ACC[k] = GEOS[k]());
  // Hauteur de la couronne du vainqueur au-dessus du centre de la tête : au sommet de l'accessoire.
  const SOMMET = [0.29, 0.35, 0.29, 0.35, 0.29, 0.6, 0.79, 0.47, 0.29, 0.36, 0.44, 0.72, 0.42, 0.42, 0.33, 0.42, 0.36, 0.4, 0.42, 0.86, 0.42, 0.34, 0.48, 0.44, 0.44, 0.36, 0.33, 0.52, 0.85];
  // Chaque accessoire reçoit a(géométrie, couleur, x, y, z, parent?, sorte?) qui pose une pièce et la rend.
  const ACCESSOIRES = [
    // 0 Les Couettes
    a => { a('dome', '#2b1608', 0, 0.1, -0.045); [-1, 1].forEach(s => { a('couette', '#2b1608', s * 0.4, 0.27, -0.05).scale.setScalar(1.12); a('chouchou', '#ffd23f', s * 0.3, 0.2, -0.04).rotation.y = DEMI; }); },
    // 1 La Casquette : calotte posée haut (son bord au-dessus des sourcils), visière courte relevée vers l'avant
    a => { a('dome', '#16233f', 0, 0.14, 0).scale.y = 0.82; const v = a('visiere', '#16233f', 0, 0.155, 0.2); v.rotation.x = -0.28; v.scale.set(1, 1, 1.25); a('bouton', '#18c8b0', 0, 0.45, 0); },
    // 2 Le Chapeau de fête
    a => { a('dome', '#17131c', 0, 0.1, -0.045); a('cone', '#ff7a3d', 0, 0.52, 0); a('pompon', '#fff', 0, 0.8, 0); },
    // 3 Le Chignon (et ses lunettes rondes)
    a => { a('chignon', '#e8e8f0', 0, 0.36, -0.08); a('domeBas', '#e8e8f0', 0, 0.03, -0.03);
      [-1, 1].forEach(s => { a('anneau', '#b3166b', s * 0.13, 0.05, 0.345).castShadow = false; }); },
    // 4 La Crête
    a => [-0.2, -0.07, 0.07, 0.2].forEach((z, k) => { a('pique', '#e0202a', 0, 0.42 - Math.abs(k - 1.5) * 0.04, z).scale.set(1, 0.34 - Math.abs(k - 1.5) * 0.06, 1); }),
    // 5 La Couronne
    a => { a('dome', '#1d100a', 0, 0.1, -0.045); a('bandeauOr', '#ffd23f', 0, 0.36, 0, null, 'or'); for (let k = 0; k < 6; k++) a('pointeOr', '#ffd23f', Math.cos(k * 1.047) * 0.25, 0.5, Math.sin(k * 1.047) * 0.25); },
    // 6 Le Haut-de-forme (un peu penché)
    a => { a('dome', '#17131c', 0, 0.1, -0.045); const g = a.groupe(0, 0, 0, 0.12); a('bord', '#1c1033', 0, 0.27, 0, g); a('tuyau', '#1c1033', 0, 0.53, 0, g); a('ruban', '#e0202a', 0, 0.34, 0, g); },
    // 7 Le Chapeau de paille (bord large, relevé vers l'avant)
    a => { a('dome', '#c4622d', 0, 0.1, -0.045); const g = a.groupe(0, 0.24, 0, 0, -0.12); a('bordPaille', '#e8c36a', 0, 0, 0, g).castShadow = false; a('calotte', '#e8c36a', 0, 0.1, 0, g); a('rubanPaille', '#ff3d8b', 0, 0.04, 0, g); },
    // 8 La Barbe
    a => { a('barbe', '#6b3a1e', 0, -0.27, 0.12).scale.set(1.15, 0.85, 0.72); [-1, 1].forEach(s => a('meche', '#6b3a1e', s * 0.3, -0.05, 0.08).scale.set(0.6, 1.4, 1)); },
    // 9 Les Grosses Lunettes (verres vides : les yeux restent visibles) et une raie sur le côté
    a => { a('dome', '#1d100a', 0.02, 0.12, -0.03).rotation.z = -0.12;
      [-1, 1].forEach(s => { const c = a('cadre', '#16233f', s * 0.135, 0.055, 0.355); c.rotation.z = Math.PI / 4; c.scale.set(1.15, 1, 1); c.castShadow = false; }); a('pont', '#16233f', 0, 0.065, 0.37); },
    // 10 Le Bonnet à pompon
    a => { a('dome', '#5b8cff', 0, 0.15, 0).scale.set(1.03, 1.12, 1.03); a('bande', '#fff', 0, 0.17, 0); a('gros', '#fff', 0, 0.6, 0);
      [-1, 1].forEach(s => a('cote', '#17131c', s * 0.27, -0.02, -0.08).scale.set(0.42, 0.85, 0.8)); },
    // 11 L'Afro (assez reculé pour laisser le front et les yeux dégagés)
    a => { a('afro', '#2b1608', 0, 0.27, -0.17); },
    // 12 La Moustache (et un chapeau melon)
    a => { [-1, 1].forEach(s => { const m = a('meche', '#1c1033', s * 0.085, -0.045, 0.335); m.scale.set(1.05, 0.38, 0.45); m.rotation.z = -s * 0.3; a('boucle', '#1c1033', s * 0.19, -0.005, 0.29); });
      a('melon', '#3a2413', 0, 0.24, 0); a('bordMelon', '#3a2413', 0, 0.245, 0); },
    // 13 Le Casque audio
    a => { a('dome', '#17131c', 0, 0.1, -0.045); a('arceau', '#ff3d8b', 0, 0.02, 0); [-1, 1].forEach(s => { a('ecouteur', '#16233f', s * 0.37, 0.02, 0).rotation.z = DEMI; }); },
    // 14 Les Antennes
    a => { a('dome', '#2b1608', 0, 0.1, -0.045); a('serreTete', '#ffd23f', 0, 0.06, -0.04);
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
    a => { a('dome', '#1d100a', 0, 0.1, -0.045); const b = a('beret', '#e0202a', 0.06, 0.32, -0.02); b.scale.set(1.12, 0.32, 1.12); b.rotation.z = -0.22; a('queueBeret', '#e0202a', 0.03, 0.46, -0.01); },
    // 19 La Toque
    a => { a('dome', '#17131c', 0, 0.1, -0.045); a('toque', '#f5f5f5', 0, 0.36, 0); [[-0.13, 0.58, 0], [0.13, 0.58, 0], [0, 0.66, 0], [0, 0.6, -0.1]].forEach(p => a('bouffant', '#f5f5f5', p[0], p[1], p[2])); },
    // 20 Le Bébé : une houppette blonde, et une tétine qui disparaît quand il rit (pièce « sourire » du visage)
    a => { [[0, 0.36, 0.1, 1.35], [-0.045, 0.39, 0.1, 0.95], [0.05, 0.4, 0.1, 1.05], [0.035, 0.46, 0.11, 0.85], [0.0, 0.5, 0.125, 0.6]].forEach(q => a('tresse', '#f7cf4d', q[0], q[1], q[2]).scale.setScalar(q[3]));
      const t = m => { m.userData.visage = 3; m.userData.centre = V3(0, -0.13, 0.32); return m; };
      t(a('gros', '#7fd6ff', 0, -0.13, 0.335)).scale.set(1.05, 0.72, 0.3); t(a('anneau', '#fff', 0, -0.15, 0.375)).scale.setScalar(0.62); },
    // 21 Le Papi : crâne dégarni, cheveux, sourcils et moustache blancs
    a => [-1, 1].forEach(s => { a('cote', '#f4f2ee', s * 0.29, 0.04, -0.1).scale.set(0.36, 0.62, 0.8);
      const b = a('meche', '#f4f2ee', s * 0.135, 0.165, 0.315); b.scale.set(0.8, 0.26, 0.4); b.rotation.z = -s * 0.18;
      const m = a('meche', '#f4f2ee', s * 0.08, -0.05, 0.335); m.scale.set(1, 0.42, 0.45); m.rotation.z = -s * 0.35; }),
    // 22 La Mamie : permanente grise et perles aux oreilles
    a => { a('dome', '#b9bccb', 0, 0.1, -0.045);
      [[-0.2, 0.27, 0.2], [0, 0.31, 0.23], [0.2, 0.27, 0.2], [-0.33, 0.13, 0.04], [0.33, 0.13, 0.04], [-0.27, 0.34, 0], [0.27, 0.34, 0], [0, 0.42, 0.02], [-0.3, 0, -0.15], [0.3, 0, -0.15]].forEach((p, k) => a('bigoudi', k % 2 ? '#c9ccd9' : '#b9bccb', p[0], p[1], p[2]));
      [-1, 1].forEach(s => a('boucle', '#fff', s * 0.38, -0.1, 0.04)); },
    // 23 Les Tresses : deux de chaque côté, avec des perles
    a => { a('dome', '#1d100a', 0, 0.11, -0.03);
      [[0.37, 0.06], [0.34, -0.14]].forEach(q => [-1, 1].forEach(s => { for (let k = 0; k < 6; k++) a('tresse', k === 5 ? '#ffd23f' : k === 4 ? '#ff3d8b' : '#1d100a', s * (q[0] + k * 0.014), 0.12 - k * 0.092, q[1]); })); },
    // 24 Les Cheveux longs : noirs et raides, une barrette
    a => { a('dome', '#17131c', 0, 0.12, -0.02); [-1, 1].forEach(s => a('cote', '#17131c', s * 0.3, -0.16, -0.08).scale.set(0.42, 1.3, 0.72)); a('cote', '#17131c', 0, -0.14, -0.22).scale.set(1.05, 1.35, 0.5);
      const b = a('meche', '#ff7a3d', 0.27, 0.27, 0.17); b.scale.set(0.75, 0.24, 0.35); b.rotation.set(0, 0.7, -0.6); },
    // 25 Le Chat : les oreilles (son museau et ses rayures sont dans museau())
    a => [-1, 1].forEach(s => { const o = a('oreille', POIL.chat.poil, s * 0.215, 0.37, -0.02); o.rotation.set(0, Math.PI / 4, -s * 0.36); o.scale.set(1.4, 0.95, 1.4);
      const i = a('oreilleIn', '#ffb3cf', s * 0.208, 0.352, 0.065); i.rotation.set(0, Math.PI / 4, -s * 0.36); i.scale.set(1.35, 1, 1.35); }),
    // 26 Le Chien : les oreilles tombantes, et une tache autour d'un œil
    a => { [-1, 1].forEach(s => { const o = a('cote', '#8a4f22', s * 0.375, 0.0, -0.01); o.scale.set(0.3, 0.92, 0.6); o.rotation.z = s * 0.2; a('gros', '#8a4f22', s * 0.27, 0.23, -0.01).scale.set(1.35, 0.75, 1.5); });
      a('gros', POIL.chien.fonce, 0.15, 0.085, 0.235).scale.set(1.2, 1.45, 0.98); },
  ];
  ACCESSOIRES.push(
    // 27 Le Clown : des touffes orange, un petit chapeau à fleur, le nez rouge, le tour de la bouche blanc
    a => { [-1, 1].forEach(s => [[0.36, 0.1, 0, 1.35], [0.45, 0.2, -0.02, 1.15], [0.46, 0.02, -0.03, 1.15], [0.38, 0.24, -0.06, 1.1], [0.4, -0.08, -0.06, 0.95], [0.52, 0.11, -0.04, 1]].forEach(p => a('bigoudi', '#ff6a1f', s * p[0], p[1], p[2]).scale.setScalar(p[3])));
      const b = a('tourBouche', '#fff', 0, 0, 0); b.rotation.x = DEMI + 0.37; b.scale.x = 1.4; a('gros', '#e8152a', 0, -0.012, 0.4).scale.setScalar(0.92);
      [-1, 1].forEach(s => { const m = a('meche', '#2f6fe0', s * 0.14, 0.2, 0.295); m.scale.set(0.55, 0.2, 0.3); m.rotation.z = -s * 0.45; });
      const g = a.groupe(0.1, 0.33, 0.04, -0.3, -0.08); a('melon', '#18a558', 0, 0, 0, g).scale.set(0.75, 0.85, 0.75); a('bordMelon', '#18a558', 0, 0, 0, g).scale.set(0.8, 1, 0.8); a('rubanPaille', '#ffd23f', 0, 0.04, 0, g).scale.set(0.74, 0.8, 0.74); a('tige', '#7bd94e', 0.1, 0.33, 0.05, g).scale.y = 0.6;
      for (let k = 0; k < 5; k++) a('bouton', '#fff', 0.1 + Math.cos(k * TOUR / 5) * 0.075, 0.46 + Math.sin(k * TOUR / 5) * 0.075, 0.06, g); a('bouton', '#ffd23f', 0.1, 0.46, 0.09, g).scale.setScalar(0.9); },
    // 28 Le Magicien (un prestidigitateur, pas un enchanteur) : fine moustache relevée, barbichette, haut-de-forme évasé qui s'enlève (a.chapeau)
    a => { const P0 = '#1d1410'; a('dome', P0, 0, 0.1, -0.045);
      [-1, 1].forEach(s => { const m = a('meche', P0, s * 0.075, -0.05, 0.34); m.scale.set(0.85, 0.24, 0.35); m.rotation.z = s * 0.25; const q = a('meche', P0, s * 0.165, -0.012, 0.315); q.scale.set(0.42, 0.2, 0.3); q.rotation.z = s * 0.95; });
      const b = a('pique', P0, 0, -0.36, 0.27); b.scale.set(0.75, 0.16, 0.6); b.rotation.x = Math.PI - 0.25;
      const g = a.chapeau = a.groupe(0.03, 0.27, 0, -0.1, -0.1), N = '#17151f'; a('bordMagie', N, 0, 0, 0, g); a('rouleau', N, 0, 0, 0, g).rotation.x = DEMI; a('hautMagie', N, 0, 0.28, 0, g); a('fondMagie', '#8a0f30', 0, -0.012, 0, g); a('rubanMagie', '#d3142c', 0, 0.075, 0, g); },
  );
  // La tête des personnages 29 à 34, et la hauteur de leur sommet (la couronne se pose dessus).
  // ── 29 Le Vampire : cheveux noirs plaqués, en pointe sur le front, oreilles pointues, sourcils levés, deux petites canines
  ACCESSOIRES[29] = a => { const N = '#1b1424', P1 = '#e9e4f2'; const e = a('dome', N, 0, 0.06, -0.03); e.scale.set(1.03, 1.02, 1.03); e.rotation.x = -0.42;
    const w = a('pique', N, 0, 0.205, 0.302); w.scale.set(1.7, 0.2, 0.5); w.rotation.x = Math.PI + 0.55;
    [-1, 1].forEach(s => { a('cote', N, s * 0.3, 0.06, -0.09).scale.set(0.36, 0.6, 0.75); const o = a('pique', P1, s * 0.4, 0.09, 0.0); o.scale.set(0.75, 0.24, 0.45); o.rotation.z = -s * 0.5;
      const q = a('meche', N, s * 0.14, 0.158, 0.325); q.scale.set(0.68, 0.17, 0.3); q.rotation.z = s * 0.38;
      const d = a('pique', '#fff', s * 0.062, -0.185, 0.335); d.scale.set(0.27, 0.085, 0.27); d.rotation.x = Math.PI; }); }; SOMMET[29] = 0.36;

  // ── 30 Le Robot : une tête carrée, un écran noir où brillent ses yeux et sa bouche, une antenne
  ACCESSOIRES[30] = a => { const L = (o, c) => { o.material = toon(c, { emissiveIntensity: 1 }); return o; }, V = (o, sorte, y) => { o.userData.visage = sorte; o.userData.centre = V3(o.position.x, y === undefined ? o.position.y : y, o.position.z); return o; }, GR = '#c3cbd8';
    a('teteRobot', GR, 0, 0.0, 0); a('ecranRobot', '#141a33', 0, 0.0, 0.375); a('plaqueRobot', '#8b95a8', 0, 0.355, 0);
    [-1, 1].forEach(s => { const e = a('ecouteur', '#8b95a8', s * 0.42, 0, 0); e.rotation.z = DEMI; e.scale.set(1.15, 0.9, 1.15); a('boule', '#ffd23f', s * 0.47, 0, 0).scale.set(0.5, 0.9, 0.9);
      V(L(a('oeilRobot', '#39f0ff', s * 0.145, 0.06, 0.415), '#39f0ff'), 1); V(L(a('boucle', '#fff', s * 0.145 + 0.03, 0.1, 0.44), '#fff'), 1).scale.set(0.8, 0.8, 0.4);
      [-1, 1].forEach(h => a('boucle', '#8b95a8', s * 0.335, h * 0.29, 0.36).scale.setScalar(0.7)); });
    const so = V(L(a('sourire', '#39f0ff', 0, -0.075, 0.42), '#39f0ff'), 3, -0.13); so.rotation.z = Math.PI;
    const go = V(L(a('boucheRobot', '#39f0ff', 0, -0.135, 0.42), '#39f0ff'), 2); go.scale.set(1, 1, 1);
    [-0.07, 0, 0.07].forEach(x => { V(a('barre', '#141a33', x, -0.135, 0.432), 2).scale.set(0.8, 1.2, 1); });
    a('tige', '#8b95a8', 0, 0.55, 0).scale.set(1.3, 1, 1.3); L(a('boule', '#ff3d5a', 0, 0.77, 0), '#ff3d5a');
    const r = a.groupe(0, 0, 0); r.userData.os = true; r.visible = false; r.parent.userData.alerte = r;       // ses yeux quand il surchauffe : deux croix rouges
    [-1, 1].forEach(s => { L(a('oeilRobot', '#141a33', s * 0.145, 0.06, 0.425, r), '#141a33').scale.set(1.3, 1.25, 1); [-1, 1].forEach(h => { const b = L(a('barre', '#ff2d3d', s * 0.145, 0.06, 0.445, r), '#ff2d3d'); b.scale.set(1.7, 1.7, 1); b.rotation.z = h * 0.8; }); }); };
  SOMMET[30] = 0.36;

  // ── 31 Le Pirate
  ACCESSOIRES[31] = a => { const N = '#241a33', R = '#8c3a17', O = '#ffd23f';
    a('dome', R, 0, 0.06, -0.05); [-1, 1].forEach(s => a('cote', R, s * 0.27, -0.12, -0.1).scale.set(0.46, 0.9, 0.75));
    a('barbe', R, 0, -0.27, 0.12).scale.set(1.12, 0.78, 0.74); [-1, 1].forEach(s => { const m = a('meche', R, s * 0.085, -0.055, 0.34); m.scale.set(1.05, 0.4, 0.45); m.rotation.z = -s * 0.4; });
    [-0.09, 0.09].forEach(x => { [0, 1].forEach(k => a('tresse', R, x, -0.5 - k * 0.07, 0.26).scale.setScalar(0.85 - k * 0.15)); a('bouton', O, x, -0.62, 0.26, null, 'or').scale.setScalar(0.8); });
    a('cote', '#17131c', 0.133, 0.05, 0.325).scale.set(0.33, 0.31, 0.21); const l = a('sangle', '#17131c', 0, 0.09, 0); l.rotation.set(DEMI, 0.33, 0);
    a('chouchou', O, -0.385, -0.12, 0.02, null, 'or').scale.setScalar(0.72);
    const g = a.groupe(0, 0.24, -0.02, 0, -0.1); a('melon', N, 0, 0, 0, g).scale.set(1.12, 0.92, 1.12); a('tricorne', N, 0, 0, 0, g); a('galon', O, 0, 0, 0, g, 'or');
    a('gros', '#fff', 0, 0.19, 0.4, g).scale.set(0.95, 0.85, 0.35); a('bouton', '#fff', 0, 0.1, 0.4, g).scale.set(1.1, 0.8, 0.6); [-1, 1].forEach(s => { a('boucle', N, s * 0.037, 0.185, 0.43, g).scale.setScalar(0.72); const os1 = a('tige', '#fff', 0, 0.105, 0.385, g); os1.scale.set(1.3, 0.75, 1.3); os1.rotation.z = s * 1.15; });
    if (a.petit) { const p = a.groupe(-0.52, -0.42, 0, 0.1); plumage((k, col, x, y, z, b, h, d) => { const o = a(k, col, x, y, z, p); o.scale.set(b, h, d); return o; }); [-1, 1].forEach(s => aileronPerroquet((k, col, x, y, z, b, h, d) => { const o = a(k, col, s * 0.13 + x, 0.3 + y, z, p); o.scale.set(b, h, d); return o; }, s)); }
  }; SOMMET[31] = 0.5;

  // ── 32 L'Astronaute : un casque en bulle (matBulle), des cheveux courts, un micro
  ACCESSOIRES[32] = a => { const N = '#1d100a'; a('dome', N, 0, 0.1, -0.045); [[-0.2, 0.3, 0.12], [0, 0.35, 0.14], [0.2, 0.3, 0.12], [-0.28, 0.28, -0.1], [0.28, 0.28, -0.1], [0, 0.4, -0.08]].forEach(p => a('bigoudi', N, p[0], p[1], p[2]).scale.setScalar(0.85));
    const m = a('tige', '#e9edf5', -0.27, -0.13, 0.24); m.scale.set(0.9, 0.62, 0.9); m.rotation.set(1.2, 0, 0.75); a('boucle', '#17131c', -0.17, -0.19, 0.33).scale.setScalar(1.1);
    const c = a('colCasque', '#dfe5ef', 0, -0.4, 0); c.rotation.x = DEMI;
    const b = a('bulle', '#fff', 0, 0.01, 0); b.material = matBulle(); b.renderOrder = 3; b.castShadow = false; };
  SOMMET[32] = 0.48;

  // ── 33 Le Ninja : une cagoule noire, on ne voit que ses yeux ; un bandeau à la couleur du joueur, noué derrière
  ACCESSOIRES[33] = a => { const N = '#22202e'; ['cagouleHaut', 'cagouleTour', 'cagouleBas'].forEach(k => a(k, N, 0, 0, 0));
    a('bande', a.couleur, 0, 0.2, 0).scale.set(0.955, 0.95, 0.955); a('gros', a.couleur, 0.3, 0.2, -0.24).scale.setScalar(0.7);
    [[-0.5, 0.42, 0.24], [-1.15, 0.45, 0.12]].forEach(p => { const b = a('feuille', a.couleur, p[1] + 0.03, p[2] - 0.03, -0.3); b.rotation.z = -Math.PI - p[0]; b.rotation.y = 0.3; b.scale.set(1.15, 0.85, 1); });
    [-1, 1].forEach(s => { const q = a('meche', '#1b1424', s * 0.13, 0.142, 0.345); q.scale.set(0.62, 0.17, 0.3); q.rotation.z = s * 0.3; }); }; SOMMET[33] = 0.4;

  // ── 34 La Poule
  ACCESSOIRES[34] = a => [[0.4, 0.13, 0.95], [0.47, -0.02, 1.2], [0.38, -0.17, 1]].forEach(q => a('gros', '#e8202c', 0, q[0], q[1]).scale.set(0.62, 1.15 * q[2], 0.95)); SOMMET[34] = 0.42;

  // Pose l'accessoire i sur la tête hd. mat(couleur, sorte) rend le matériau (sorte « or » : métal doré).
  function accessoire(i, hd, mat, couleur) {                // couleur : celle du joueur (le bandeau du Ninja)
    const a = (k, col, x, y, z, parent, sorte) => mesh(geoAcc(k), mat(col, sorte), x, y, z, parent || hd);
    a.couleur = couleur || '#e0202a'; a.groupe = (x, y, z, rz, rx) => { const g = new THREE.Group(); g.position.set(x, y, z); g.rotation.set(rx || 0, 0, rz || 0); hd.add(g); return g; };
    a.petit = mat === matTrib; (ACCESSOIRES[i] || ACCESSOIRES[0])(a); return a;
  }
  // ───────── le Clown et le Magicien (demande du propriétaire, 25 décembre 2026) ─────────
  // Leurs coiffures sont dans ACCESSOIRES (27, 28) ; ici, ce qu'ils portent sur un vrai corps (aux pupitres, sur le podium), puis les
  // objets du Clown et le lapin. Tout est construit une fois et réutilisé.
  const AV_C = typeof AV_CLOWN === 'undefined' ? -1 : AV_CLOWN, AV_M = typeof AV_MAGICIEN === 'undefined' ? -1 : AV_MAGICIEN;
  const AV_P = typeof AV_PIRATE === 'undefined' ? -1 : AV_PIRATE;
  const MEMBRES = {};                                     // avatar : { manche, gant, jambe, soulier } (couleurs), s'il ne porte pas ce que porte tout le monde
  if (typeof AV_NINJA !== 'undefined') { MEMBRES[AV_VAMPIRE] = { soulier: '#17151f' }; MEMBRES[AV_PIRATE] = { manche: '#28407a' }; MEMBRES[AV_NINJA] = { manche: '#22202e', gant: '#22202e', soulier: '#22202e' }; }
  const membre = (av, quoi, sinon) => MEMBRES[av] && MEMBRES[av][quoi] || sinon;
  const manche3D = (av, col) => av === AV_M ? '#1a1826' : membre(av, 'manche', col), gant = (av, peau) => av === AV_M || av === AV_C ? '#fff' : membre(av, 'gant', peau);
  function tenue(av, col) { return typeof AV_NINJA !== 'undefined' && av === AV_NINJA ? '#22202e' : col; }   // le Ninja : tout en noir
  function soulier(av, parent, x, y, z) {                 // de grandes chaussures rouges, des souliers vernis, ou les baskets de tout le monde
    if (av === AV_P) { mesh(geoAcc('fut'), toon('#4a2413', { brille: 0.4 }), x, y + 0.24, z - 0.07, parent).scale.set(1.45, 0.62, 1.45); mesh(geoAcc('cercle'), toon('#6b3820'), x, y + 0.24, z - 0.07, parent).scale.set(0.33, 0.33, 1); parent.children[parent.children.length - 1].rotation.x = DEMI; mesh(geoAcc('basket'), toon('#4a2413', { brille: 0.4 }), x, y, z, parent).scale.set(1.05, 0.55, 1.65); return; }   // des bottes
    const cl = av === AV_C; mesh(geoAcc('basket'), toon(cl ? '#e0202a' : av === AV_M ? '#17151f' : membre(av, 'soulier', '#fff'), { brille: cl || av === AV_M ? 0.6 : 0 }), x * (cl ? 1.18 : 1), y + (cl ? 0.02 : 0), z + (cl ? 0.09 : 0), parent).scale.set(cl ? 1.35 : 1, cl ? 0.78 : 0.5, cl ? 2.3 : 1.6);
  }
  const COSTUMES = {};                                    // avatar : (m, clair, tronc, col) => ce qu'il porte sur le corps (voir les numéros)
  function costume(av, clair, tronc, col) {
    const m = (k, col, x, y, z, a, b, c, ex) => { const o = mesh(geoAcc(k), toon(col, ex), x, y, z, tronc); if (a) o.scale.set(a, b === undefined ? a : b, c === undefined ? a : c); return o; };
    if (COSTUMES[av]) return COSTUMES[av](m, clair, tronc, col);
    if (av === AV_M) {
      const cape = os(0, 0, 0, tronc);                    // noire dehors, rouge dedans : à part, elle seule se voit des deux côtés
      [['capeDehors', '#17151f'], ['capeDedans', '#d3142c'], ['colDehors', '#17151f'], ['colDedans', '#d3142c']].forEach(q => { const o = mesh(geoAcc(q[0]), toon(q[1], { brille: 0.5 }), 0, 0, 0, cape); o.material.side = THREE.DoubleSide; });
      m('cote', '#fff', 0, 1.18, 0.2, 0.5, 0.95, 0.56);
      [-1, 1].forEach(s => { m('noeud', '#d3142c', s * 0.09, 1.43, 0.3, 1, 1, 0.6, { brille: 0.8 }).rotation.z = s * DEMI; });
      m('bouton', '#d3142c', 0, 1.43, 0.33, 0.85, 0.85, 0.85, { brille: 1 }); [1.24, 1.1].forEach(y => m('bouton', '#17151f', 0, y, 0.372, 0.5));
    } else if (av === AV_C) {
      for (let k = 0; k < 14; k++) m('gros', k % 2 ? '#fff' : '#ffd23f', Math.sin(k * TOUR / 14) * 0.3, 1.47, Math.cos(k * TOUR / 14) * 0.27, 1, 0.62, 1);   // la collerette
      m('gros', '#e0202a', 0, 1.17, 0.37, 0.85); m('gros', '#e0202a', 0, 0.93, 0.4, 0.85);
      [[-0.24, 1.12, 0.27], [0.25, 1.05, 0.28], [-0.27, 0.82, 0.29], [0.24, 0.76, 0.31], [-0.37, 0.97, 0.12], [0.38, 0.88, 0.12]].forEach(p => m('gros', clair, p[0], p[1], p[2], 0.62));
    }
  }
  // Ce que le Clown sort de derrière son dos (mêmes noms que OBJETS_CLOWN dans server.py, plus la ventouse et le canard).
  const OBJETS = {
    canard: m => { const J = '#ffd21f', b = { brille: 0.8 }; m('gros', J, 0, 0, 0, 1.9, 1.35, 1.6, b); m('gros', J, 0.12, 0.19, 0, 1.2, 1.2, 1.2, b); m('meche', '#ff7a1f', 0.26, 0.18, 0, 0.8, 0.35, 0.7); [-1, 1].forEach(s => m('boucle', '#1b1530', 0.19, 0.23, s * 0.09)); m('oreille', J, -0.19, 0.09, 0).rotation.z = 0.9; },
    ventouse: m => { m('manche', '#e9b872', 0, 0.22, 0); m('dome', '#e0202a', 0, -0.24, 0, 0.5, 0.5, 0.5, { brille: 0.6 }); m('dome', '#7a0c14', 0, -0.24, 0, 0.47, -0.02, 0.47); m('col', '#c0101c', 0, -0.24, 0, 0.97, 0.97, 0.55).rotation.x = DEMI; },
    poireau: m => { m('fut', '#f4f6e4', 0, 0.05, 0); m('fut', '#a9d66b', 0, 0.2, 0, 1.1, 0.5, 1.1); [-1, 0, 1].forEach(s => { m('feuille', s ? '#2f8f3c' : '#46b04e', s * 0.09, 0.42, s ? 0 : 0.03).rotation.z = -s * 0.4; }); for (let k = 0; k < 5; k++) m('tige', '#fff', (k - 2) * 0.025, -0.46, 0, 1, 0.3, 1); },
    poisson: m => { m('gros', '#3aa0ff', 0, 0, 0, 2.5, 1.25, 0.75, { brille: 1.2 }); m('gros', '#dff1ff', 0.02, -0.04, 0, 2.1, 0.95, 0.8, { brille: 1 }); m('oreille', '#2478d0', -0.31, 0, 0, 1.1, 0.7, 0.4).rotation.z = -DEMI; m('oreille', '#2478d0', 0, 0.14, 0, 0.9, 0.5, 0.3); [-1, 1].forEach(s => { m('bouton', '#fff', 0.15, 0.035, s * 0.06); m('boucle', '#1b1530', 0.16, 0.035, s * 0.095, 0.8); }); },
    poulet: m => { const J = '#ffe07a'; m('gros', J, 0, -0.05, 0, 1.15, 1.9, 1.05, { brille: 0.5 }); m('fut', J, 0, 0.3, 0, 0.7, 0.55, 0.7); m('gros', J, 0, 0.36, 0, 0.9); [0, 1, 2].forEach(k => m('bouton', '#e0202a', -0.05 + k * 0.05, 0.46 - Math.abs(k - 1) * 0.02, 0)); m('oreilleIn', '#ff8a1f', 0, 0.35, 0.13, 0.7, 0.8, 0.7).rotation.x = DEMI;
      [-1, 1].forEach(s => { m('boucle', '#1b1530', s * 0.05, 0.4, 0.075, 0.8); m('tige', '#ff8a1f', s * 0.06, -0.3, 0, 1.2, 0.6, 1.2); m('bouton', '#ff8a1f', s * 0.06, -0.43, 0.03, 1, 0.4, 1.6); m('gros', '#ffd04a', s * 0.12, 0, 0, 0.35, 1.1, 0.7).rotation.z = s * 0.25; }); },
    banane: m => { m('banane', '#ffd93b', -0.2, 0, 0, 1, 1, 1, { brille: 0.5 }).rotation.z = -0.85; [-1, 1].forEach(s => m('bouton', '#6b4a1e', -0.2 + 0.3 * Math.cos(0.85), s * 0.3 * Math.sin(0.85), 0, 1.1)); },
    cactus: m => { m('calotte', '#d2691e', 0, -0.26, 0, 0.62, 0.9, 0.62).rotation.x = Math.PI; m('bande', '#e8833a', 0, -0.15, 0, 0.5, 0.6, 0.5); m('gros', '#3fa84a', 0, 0.09, 0, 1.25, 2.6, 1.25); [-1, 1].forEach(s => { m('gros', '#3fa84a', s * 0.17, 0.06 + s * 0.05, 0, 0.9, 0.5, 0.5); m('gros', '#3fa84a', s * 0.23, 0.14 + s * 0.05, 0, 0.5, 1, 0.5); }); m('gros', '#ff5aa5', 0, 0.36, 0, 0.6, 0.45, 0.6); [[-0.05, 0.2], [0.06, 0.1], [-0.05, 0], [0.05, -0.08]].forEach(p => [-1, 1].forEach(s => m('boucle', '#f4ffe0', p[0], p[1], s * 0.115, 0.45))); },
    reveil: m => { m('ecouteur', '#e0202a', 0, 0, 0, 1.9, 1.3, 1.9, { brille: 0.7 }).rotation.x = DEMI; m('ecouteur', '#fff', 0, 0, 0.012, 1.6, 1.3, 1.6).rotation.x = DEMI; m('barre', '#1b1530', 0, 0.06, 0.08, 1, 1, 1); m('barre', '#1b1530', 0.045, 0, 0.08, 1, 0.75, 1).rotation.z = -DEMI; [-1, 1].forEach(s => { m('melon', '#ffd23f', s * 0.14, 0.19, 0, 0.33, 0.33, 0.33, { brille: 1 }).rotation.z = -s * 0.6; m('tige', '#1c1033', s * 0.13, -0.23, 0, 1.3, 0.3, 1.3).rotation.z = s * 0.4; }); m('bouton', '#ffd23f', 0, 0.27, 0); },
    chaussette: m => { const R = ['#e0202a', '#fff']; for (let k = 0; k < 5; k++) m('bande', R[k % 2], 0, 0.3 - k * 0.09, 0, 0.27, 1.02, 0.27); m('gros', R[1], 0.02, -0.15, 0, 1.15, 1.05, 1.05); m('gros', R[0], 0.15, -0.18, 0, 1.3, 0.85, 1); m('gros', R[1], 0.27, -0.18, 0, 0.75, 0.78, 0.92); },
    saucisson: m => { m('gros', '#8f3a2c', 0, 0, 0, 1.05, 3.1, 1.05, { brille: 0.4 }); [-0.17, 0, 0.17].forEach(y => m('bande', '#f1e2c8', 0, y, 0, 0.275 - Math.abs(y) * 0.1, 0.18, 0.275 - Math.abs(y) * 0.1)); m('bouton', '#f1e2c8', 0, 0.32, 0); m('tige', '#f1e2c8', 0, 0.38, 0, 0.7, 0.3, 0.7); [[0.08, 0.09], [-0.07, -0.08], [0.02, 0.07]].forEach((p, k) => m('boucle', '#f6e6d8', p[0], p[1] - k * 0.06, 0.09, 0.6)); },
    lapin: m => { const B = '#fff'; m('gros', B, 0, 0, 0, 1.5, 1.4, 1.35); m('gros', B, 0, -0.2, 0, 1.4, 1.7, 1.2); m('boucle', '#ff7f9c', 0, -0.012, 0.155); m('bouton', '#fffdf0', 0, -0.095, 0.13, 0.5, 0.6, 0.4, { emissiveIntensity: 0.4 });
      [-1, 1].forEach(s => { m('gros', B, s * 0.075, 0.28, -0.01, 0.45, 1.9, 0.35).rotation.z = -s * 0.16; m('gros', '#ffb3cf', s * 0.077, 0.28, 0.02, 0.25, 1.5, 0.22).rotation.z = -s * 0.16; m('boucle', '#1b1530', s * 0.06, 0.03, 0.125); m('bouton', B, s * 0.035, -0.045, 0.125, 0.85); m('gros', B, s * 0.13, -0.13, 0.1, 0.5, 0.45, 0.6); }); },
  };
  const RESERVE = {};                                     // objets déjà construits, cachés entre deux parties
  function objet(nom) {
    if (RESERVE[nom]) return RESERVE[nom];
    const g = new THREE.Group();
    (OBJETS[nom] || OBJETS.poulet)((k, col, x, y, z, a, b, c, ex) => { const o = mesh(geoAcc(k), toon(col, ex), x, y, z, g); if (a) o.scale.set(a, b === undefined ? a : b, c === undefined ? a : c); return o; });
    souder(g); g.visible = false; scene.add(g); return RESERVE[nom] = g;
  }
  const coupeBis = i => RESERVE['coupe' + i] || (RESERVE['coupe' + i] = coupeG.clone());
  const matCandidat = (col, sorte) => { const m = toon(col, { brille: sorte === 'or' ? 1 : 0.25 }); if (sorte === 'or') m.side = THREE.DoubleSide; return m; };
  // liste : [{id, nom, avatar, couleur, ligne, tribune}] ; ceux qui ont « tribune » vont sur les gradins (dans l'ordre donné),
  // les autres aux pupitres (dans l'ordre donné). Tout est refait quand la composition ou l'ordre changent.
  P.joueurs = function (liste) {
    if (!P.ok) return;
    const sig = liste.map(j => j.id + ':' + j.avatar + j.couleur + (j.tribune ? 't' : '')).join('|');
    if (sig !== signature) {
      signature = sig; rangerGag();
      majTribune(liste.filter(j => j.tribune));
      liste = liste.filter(j => !j.tribune);
      Object.values(candidats).forEach(c => scene.remove(c.g));
      candidats = {};
      const dec = Math.floor((SIEGES.length - liste.length) / 2);
      liste.forEach((j, k) => {
        const s = SIEGES[Math.min(SIEGES.length - 1, k + dec)], col = j.couleur;
        const g = new THREE.Group(); g.position.set(s[0], 0, s[1]); scene.add(g); g.lookAt(2.5, 0, 16);
        const tex = canvasTex(256, 192, () => {});
        // le pupitre : arrondi, liseré lumineux à sa couleur, buzzer sur son socle
        const pod = new THREE.Group(); pod.position.set(0, 0.575, 0); g.add(pod);
        mesh(geoAcc('pupitre'), toon('#3a1a66', { brille: 0.5 }), 0, 0, 0, pod);
        mesh(geoAcc('bordPupitre'), toon(col, { brille: 0.7 }), 0, 0.6, 0, pod); mesh(geoAcc('filet'), toon(col, { emissiveIntensity: 0.8 }), 0, 0.02, 0.385, pod); mesh(geoAcc('socle'), toon(col, { emissiveIntensity: 0.35 }), 0, -0.53, 0, pod);
        mesh(geoAcc('socleBuzzer'), toon('#fff', { brille: 0.6 }), 0.44, 0.67, 0.12, pod); mesh(geoAcc('buzzer'), toon('#ff2d2d', { brille: 1 }), 0.44, 0.69, 0.12, pod);
        souder(pod);
        mesh(geoAcc('plaquePupitre'), new THREE.MeshBasicMaterial({ map: tex }), 0, 0.02, 0.418, pod);
        const guy = new THREE.Group(); guy.position.set(0, 0, -0.75); g.add(guy);
        const tronc = os(0, 0, 0, guy), clair = '#' + coul(col).clone().lerp(new THREE.Color('#ffffff'), 0.5).getHexString();
        const assis = ASSIS[j.avatar] || '', bebe = assis === 'bebe', animal = !!assis && !bebe, tn = peauDe(j.avatar), jambettes = []; let queue = null;
        if (bebe) {                                       // tout petit, assis sur le pupitre : même hauteur de tête que les autres
          mesh(geoAcc('corpsBebe'), toon(col, { brille: 0.12 }), 0, 0, 0, tronc).scale.z = 0.92;
          mesh(geoAcc('cote'), toon('#fff'), 0, 1.43, 0.19, tronc).scale.set(0.62, 0.42, 0.36); mesh(geoAcc('gros'), toon('#ff3d8b'), 0, 1.4, 0.285, tronc).scale.set(0.5, 0.45, 0.25);
          [-1, 1].forEach(sg => {
            const l = os(sg * 0.15, 1.33, 0.18, guy); l.rotation.order = 'YXZ'; l.rotation.y = sg * 0.35;
            const cu = mesh(geoAcc('cuisse'), toon(col, { brille: 0.12 }), 0, 0, 0, l); cu.rotation.x = -DEMI;
            mesh(geoAcc('chausson'), toon('#fff'), 0, 0.03, 0.27, l).scale.set(0.95, 1.35, 0.85); jambettes.push(l);
          });
        } else if (animal) {                              // un vrai animal : assis, les pattes de devant bien droites, un foulard à la couleur du joueur
          const p = POIL[assis];
          mesh(geoAcc('corpsAnimal'), toon(p.poil), 0, 0, 0, tronc).scale.z = 0.95; mesh(geoAcc('cote'), toon(p.clair), 0, 1.4, 0.115, tronc).scale.set(0.62, 0.78, 0.58);
          if (assis === 'poule') { mesh(geoAcc('cote'), toon(p.poil), 0, 1.4, 0, tronc).scale.set(1.1, 0.72, 1.02); [-1, 1].forEach(sg => [-0.6, 0, 0.6].forEach(a => { const d = mesh(geoAcc('boucle'), toon('#ff9a1f'), sg * 0.13 + a * 0.06, 1.265, 0.33, tronc); d.scale.set(0.8, 0.7, 2.2); d.rotation.y = a; })); }
          else [-1, 1].forEach(sg => { mesh(geoAcc('cote'), toon(assis === 'chien' && sg > 0 ? p.fonce : p.poil), sg * 0.23, 1.34, 0.0, tronc).scale.set(0.42, 0.42, 0.62); mesh(geoAcc('chausson'), toon(p.clair), sg * 0.27, 1.27, 0.2, tronc).scale.set(0.8, 0.5, 1.2); });
          foulard(tronc, toon(col, { brille: 0.12 }), 1.545, 0);
          queue = assis === 'poule' ? faireQueue(assis, toon, tronc, 0, 1.45, -0.2) : faireQueue(assis, toon, tronc, -0.2, 1.3, -0.1);
        } else {
        mesh(geoAcc('corps'), toon(tenue(j.avatar, col), { brille: 0.12 }), 0, 0, 0, tronc).scale.z = 0.9;
        mesh(geoAcc('col'), toon(tenue(j.avatar, clair)), 0, 1.46, 0, tronc).rotation.x = DEMI;
        [1.02, 0.86].forEach(y => mesh(geoAcc('bande2'), toon(tenue(j.avatar, clair) === clair ? clair : y > 1 ? tenue(j.avatar) : col), 0, y, 0, tronc).scale.set(1, 1, 0.9));
        mesh(geoAcc('cou'), toon(tn.cou), 0, 1.52, 0, tronc); costume(j.avatar, clair, tronc, col);
        }
        const hd = os(0, 1.85, 0, guy);
        mesh(geoAcc('tete'), toon(tn.peau), 0, 0, 0, hd).scale.set(1, 0.98, 0.98);
        const bras = [-1, 1].map(sg => {
          if (assis === 'poule') {                        // ses ailes : trois grandes plumes en éventail
            const pt = os(sg * 0.26, 1.52, 0.0, guy), co = os(0, 0, 0, pt), p = POIL.poule;
            mesh(geoAcc('cote'), toon(p.poil), sg * 0.03, -0.13, -0.02, pt).scale.set(0.24, 0.62, 0.6); [0, 1, 2].forEach(k => { const f = mesh(geoAcc('meche'), toon(k === 1 ? p.poil : p.fonce), sg * 0.045, -0.29 + k * 0.035, 0.07 - k * 0.09, pt); f.scale.set(0.4, 1.25, 0.62); f.rotation.x = k * 0.3 - 0.1; });
            pt.userData.coude = co; return pt;
          }
          if (animal) {                                   // ses pattes de devant : les mêmes bras, en plus petit et en poils
            const pt = os(sg * 0.13, 1.5, 0.17, guy), co = os(0, -0.27, 0, pt), p = POIL[assis]; pt.scale.setScalar(0.52);
            mesh(geoAcc('bras'), toon(p.poil), 0, 0, 0, pt); mesh(geoAcc('avantBras'), toon(p.poil), 0, 0, 0, co); mesh(geoAcc('main'), toon(p.clair), 0, -0.22, 0.03, co).scale.set(1.3, 1, 1.45);
            co.rotation.order = 'XZY'; pt.userData.coude = co; return pt;
          }
          mesh(geoAcc('oreillette'), toon(tn.oreille), sg * 0.355, 0.0, 0, hd).scale.set(0.6, 1, 0.8);
          const piv = bebe ? os(sg * 0.26, 1.47, 0.05, guy) : os(sg * 0.4, 1.38, 0.05, guy); if (bebe) piv.scale.setScalar(0.62); const av = os(0, -0.27, 0, piv);
          mesh(geoAcc('bras'), toon(manche3D(j.avatar, col), { brille: 0.12 }), 0, 0, 0, piv); mesh(geoAcc('avantBras'), toon(manche3D(j.avatar, col), { brille: 0.12 }), 0, 0, 0, av);
          mesh(geoAcc('poignet'), toon(tenue(j.avatar, clair)), 0, -0.17, 0, av); mesh(geoAcc('main'), toon(gant(j.avatar, tn.peau)), 0, -0.26, 0, av); mesh(geoAcc('pouce'), toon(gant(j.avatar, tn.peau)), -sg * 0.085, -0.22, 0.04, av).rotation.z = -sg * 0.7;
          av.rotation.order = 'XZY'; piv.userData.coude = av;   // y = la main pivote autour du bras (voir pouce())
          return piv;
        });
        visage(hd, 1, 1, tn);
        const chap = accessoire(j.avatar, hd, matCandidat, col).chapeau; if (chap) { chap.userData = { os: true, p: chap.position.clone(), r: chap.rotation.clone() }; hd.userData.chapeau = chap; }   // il bouge seul
        souder(guy);
        // Pour le gros plan : son aura (de grands rayons qui tournent).
        const aura = new THREE.Sprite(new THREE.SpriteMaterial({ map: lueur, color: new THREE.Color(col).lerp(new THREE.Color('#ffffff'), 0.35), transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending }));
        aura.position.set(0, 1.75, -1.5); g.add(aura);
        candidats[j.id] = { assis, animal, queue, jambettes, g, guy, tronc, bras, tex, col, aura, op: 1, saute: 0, salue: 0, ph: k * 1.3, n: k, texte: '', pod, hd, av: j.avatar, siege: s, ang: [[0, -0.35, 0], [0, 0.35, 0]], joie: 0, r: nouveauRessort(V3()) };
        installer(candidats[j.id]);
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
  // Le Bébé dit « areuh » : sa bouche s'ouvre et il se trémousse pendant `duree`. P.boucheDe(id) : où est sa bouche sur la page
  // ({ x, y } de 0 à 1, k = taille à l'écran), null hors de l'image. L'onomatopée elle-même est en HTML (majBebe, ecran.html).
  P.crier = (id, duree) => { const c = candidats[id]; if (c) { c.cri = temps + duree; c.criT0 = temps; } };
  P.boucheDe = id => {
    const c = candidats[id]; if (!P.ok || !actif || !c) return null;
    c.hd.updateWorldMatrix(true, false); camera.updateMatrixWorld();
    const p = c.hd.localToWorld(new THREE.Vector3(0, -0.12, 0.36)), d = p.distanceTo(camera.position); p.project(camera);
    return p.z > 1 || Math.abs(p.x) > 0.97 || Math.abs(p.y) > 0.95 ? null : { x: (p.x + 1) / 2, y: (1 - p.y) / 2, k: 1 / (d * Math.tan(camera.fov * Math.PI / 360)) };
  };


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
  const vif = (col, f) => toon(col, { emissiveIntensity: f === undefined ? 0.2 : f * 0.6, brille: 1 });
  function sansOmbre(o) { o.traverse(m => { m.castShadow = false; m.userData.ombre = false; }); return o; }

  // Au pupitre, le bébé est assis dessus (à côté du buzzer) ; sur le podium, il a sa chaise haute.
  function installer(c) { const la = c.assis && !PD && !CR; c.guy.position.x = la ? -0.2 : 0; c.guy.position.z = la ? -0.1 : -0.75; }
  function siegeHaut(c, parent) {
    if (c.assis === 'bebe') return chaiseHaute(c, parent);
    const bois = toon('#f0c48a', { brille: 0.4 }), col = toon(c.col, { brille: 0.5 });
    if (c.assis === 'poule') {                            // un nid de paille sur un tonneau
      mesh(geoAcc('tonneau'), toon('#a8642e', { brille: 0.3 }), 0, 0, 0, parent); [0.17, 0.98].forEach(y => mesh(geoAcc('cercle'), col, 0, y, 0, parent).rotation.x = DEMI);
      [[1.16, 1, '#d9a441'], [1.26, 1.08, '#f3dc94']].forEach(q => { const n = mesh(geoAcc('nid'), toon(q[2]), 0, q[0], 0, parent); n.rotation.x = DEMI; n.scale.set(q[1], q[1], 0.9); });
      for (let k = 0; k < 14; k++) { const a = k * TOUR / 14, b = mesh(geoAcc('tige'), toon(k % 2 ? '#fbeab0' : '#c9922a'), Math.cos(a) * 0.4, 1.23 + (k % 3) * 0.03, Math.sin(a) * 0.4, parent); b.scale.set(0.8, 0.75, 0.8); b.rotation.set(DEMI + (k % 3 - 1) * 0.35, 0, a + 0.5 * (k % 2 ? 1 : -1)); } return;
    }
    if (c.assis === 'chat') {                             // son arbre à chat : un poteau de corde, un plateau, une pelote
      mesh(geoAcc('plateauRond'), col, 0, 0.04, 0, parent); mesh(geoAcc('poteau'), bois, 0, 0.6, 0, parent); mesh(geoAcc('plateauRond'), col, 0, 1.19, 0.02, parent);
      for (let i = 0; i < 9; i++) mesh(geoAcc('corde'), toon(i % 2 ? '#e2ad6c' : '#fbe0b4'), 0, 0.17 + i * 0.11, 0, parent).rotation.x = DEMI;
      mesh(geoAcc('tige'), toon('#fff'), 0.3, 0.98, 0.22, parent); mesh(geoAcc('pelote'), toon('#ff3d8b'), 0.3, 0.75, 0.22, parent); return;
    }
    mesh(geoAcc('niche'), bois, 0, 0.55, 0, parent); mesh(geoAcc('toit'), col, 0, 1.15, 0.02, parent);                     // sa niche : il est assis sur le toit
    mesh(geoAcc('porte'), toon('#2a1245'), 0, 0.62, 0.378, parent); mesh(boite(0.5, 0.42, 0.012, 0.005), toon('#2a1245'), 0, 0.4, 0.373, parent);
  }
  function chaiseHaute(c, parent) {
    const bois = toon('#f0c48a', { brille: 0.4 });
    mesh(geoAcc('siege'), toon(c.col, { brille: 0.5 }), 0, 1.195, 0.02, parent); mesh(geoAcc('dossier'), toon(c.col, { brille: 0.5 }), 0, 1.5, -0.39, parent);
    [-1, 1].forEach(s => [-1, 1].forEach(q => { const p = mesh(geoAcc('piedChaise'), bois, s * 0.36, 0.6, q * 0.3, parent); p.rotation.set(-q * 0.09, 0, s * 0.09); }));
    mesh(geoAcc('barreau'), bois, 0, 0.5, 0.33, parent);
  }

  function construirePodium() {
    podG = new THREE.Group(); podG.position.set(POD.x, 0, POD.z); scene.add(podG);
    POD.H.forEach((h, r) => {
      mesh(boite(POD.L - 0.02, h, POD.PROF, 0.07), toon(POD.COUL[r], { brille: 0.6 }), POD.DX[r], h / 2, 0, podG); mesh(boite(POD.L, 0.1, POD.PROF + 0.05, 0.045), toon(['#ffc42e', '#c9d2e2', '#e08a4a'][r], { brille: 1 }), POD.DX[r], h - 0.045, 0, podG);   // un cube uni, rien dessus
      const tex = canvasTex(128, 128, (g, w) => {
        g.clearRect(0, 0, w, w); g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = '112px ' + DISPLAY;
        g.lineJoin = 'round'; g.lineWidth = 14; g.strokeStyle = '#2a1245'; g.strokeText(r + 1, w / 2, w / 2 + 6); g.fillStyle = '#fff'; g.fillText(r + 1, w / 2, w / 2 + 6);
      });
      const cote = Math.min(0.85, h - 0.75);            // le bas de la marche porte la plaque du candidat
      mesh(new THREE.PlaneGeometry(cote, cote), new THREE.MeshBasicMaterial({ map: tex, transparent: true }), POD.DX[r], (0.63 + h - 0.08) / 2, POD.PROF / 2 + 0.012, podG).castShadow = false;
    });
    souder(podG);
    // la coupe (origine : sous le pied)
    const or = vif('#ffcc1f', 0.35), orM = () => or;
    coupeG = new THREE.Group();
    mesh(new THREE.CylinderGeometry(0.17, 0.21, 0.08, 16), toon('#b3166b'), 0, 0.04, 0, coupeG);
    mesh(new THREE.CylinderGeometry(0.05, 0.08, 0.24, 8), orM(), 0, 0.2, 0, coupeG);
    mesh(new THREE.SphereGeometry(0.075, 10, 8), orM(), 0, 0.3, 0, coupeG);
    mesh(new THREE.CylinderGeometry(0.3, 0.1, 0.42, 18, 1, true), vif('#ffcc1f', 0.35), 0, 0.52, 0, coupeG).material.side = THREE.DoubleSide;
    mesh(new THREE.TorusGeometry(0.3, 0.03, 6, 18), orM(), 0, 0.73, 0, coupeG).rotation.x = Math.PI / 2;
    [-1, 1].forEach(s => { mesh(new THREE.TorusGeometry(0.14, 0.03, 6, 10, Math.PI), orM(), s * 0.27, 0.53, 0, coupeG).rotation.z = -s * Math.PI / 2; });
    souder(coupeG);
    // la couronne (origine : là où elle touche la tête)
    couronneG = new THREE.Group();
    mesh(new THREE.CylinderGeometry(0.25, 0.21, 0.14, 14, 1, true), vif('#ffcc1f', 0.35), 0, 0.07, 0, couronneG).material.side = THREE.DoubleSide;
    mesh(new THREE.SphereGeometry(0.21, 12, 8, 0, 7, 0, Math.PI / 2), toon('#d81b72'), 0, 0.06, 0, couronneG).scale.y = 0.75;
    const pointe = new THREE.ConeGeometry(0.06, 0.16, 6), perle = new THREE.SphereGeometry(0.045, 8, 6), rouge = vif('#ff2d2d', 0.4);
    for (let k = 0; k < 5; k++) {
      const a = k * Math.PI * 2 / 5 + Math.PI / 2, x = Math.cos(a) * 0.24, z = Math.sin(a) * 0.24;
      mesh(pointe, or, x, 0.21, z, couronneG); mesh(perle, rouge, x, 0.31, z, couronneG);
    }
    souder(couronneG);
  }

  // Pose le candidat en (x, z) à la hauteur h ; marche : sur une marche du podium (sa plaque passe sur la marche).
  function poser(c, x, z, h, marche) {
    c.hPod = h; c.g.rotation.set(0, 0, 0); c.guy.rotation.y = 0; c.g.position.set(x, h, z + 0.75);   // le personnage est 0,75 derrière l'origine du groupe
    if (!c.plaque) return;
    if (marche) { c.plaque.position.set(0, 0.33 - h, -0.75 + POD.PROF / 2 + 0.012); c.plaque.rotation.x = 0; }
    else { c.plaque.position.set(0, 0.2, 0.05); c.plaque.rotation.x = -0.95; }
  }

  function placerPodium() {
    PD.rangs = {}; let nbScene = 0;
    const rang = Object.keys(candidats).filter(id => PD.ids.some(i => String(i) === id)), m = rang.length;   // le rang d'attente
    PD.ids.forEach((id, k) => {
      const c = candidats[id]; if (!c) return;
      PD.rangs[id] = ++nbScene;                          // la dernière place d'une soirée (12e…) se met à la suite des 6 premières
      const marche = k < 3, x = marche ? POD.x + POD.DX[k] : POD.x + 3.15 + (nbScene - 4) * 1.25, z = marche ? POD.z : POD.z + 0.3;
      c.fin = { x, z, h: marche ? POD.H[k] : 0, marche }; delete c.mv;
      c.pod.visible = false; installer(c);
      c.hPod = 0; c.g.rotation.set(0, 0, 0);
      if (!c.jambes) {                                                   // derrière son pupitre il n'avait pas besoin de jambes
        c.jambes = new THREE.Group(); c.guy.add(c.jambes);
        if (c.assis) siegeHaut(c, c.jambes); else [-1, 1].forEach(s => {
          mesh(new THREE.CylinderGeometry(0.09, 0.08, 0.4, 8), toon(membre(c.av, 'jambe', '#1c1033')), s * 0.17, 0.22, 0, c.jambes);
          soulier(c.av, c.jambes, s * 0.17, 0.065, 0.07);
        });
        souder(c.jambes);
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
      rangerGag(); PD = null; avant = null; Object.values(candidats).forEach(installer); rangerTableau(); recadrer();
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
    souder(g);
    PD.med[id] = { g, rang, t0: performance.now() / 1000 };
    return true;
  };

  P.coupe = function (id, retard, lancer, gag) {   // retard (s) : la séquence démarre un peu plus tard (calée sur la voix)
    if (!P.ok || !PD || PD.coupe || !candidats[id]) return;
    // lancer : le gagnant tient le tableau et le jette avant de prendre la coupe (voir animerTableau)
    PD.coupe = { id, t0: performance.now() / 1000 + (retard || 0), dep: [host.position.x, host.position.z], lance: false, lancer: lancer || null, gag: gag || null };
  };

  // Place du présentateur pendant le podium. Rend { marche, rot, porte (-1 ou 0..1 : il tend la coupe), haut }.
  function hotePodium(dt) {
    const q = PD.coupe, tc = q ? reel - q.t0 : -1, p = host.position, r = { marche: false, rot: 0.45, porte: -1, haut: false };
    const entre = (a, b, e) => { p.x = a[0] + (b[0] - a[0]) * e; p.z = a[1] + (b[1] - a[1]) * e; };
    if (q && tc < 0) entre(q.dep, POD_DON, 0);              // la séquence n'a pas encore commencé
    else if (q && tc < 1.9) { entre(q.dep, POD_DON, ease(tc / 1.9)); r.marche = true; r.porte = 0; r.rot = Math.atan2(POD_DON[0] - q.dep[0], POD_DON[1] - q.dep[1]); }
    else if (q && tc < 3.1) { entre(q.dep, POD_DON, 1); r.porte = ease((tc - 1.9) / 0.5); r.rot = Math.atan2(POD.x - POD_DON[0], POD.z - POD_DON[1]); }
    else if (q && tc < 4.4) { entre(POD_DON, POD_HOTE, ease((tc - 3.1) / 1.3)); r.marche = true; r.haut = true; r.rot = 0.25; }
    else {
      const dx = POD_HOTE[0] - p.x, dz = POD_HOTE[1] - p.z, d = Math.hypot(dx, dz);
      if (d > 0.03) { const pas = Math.min(d, 4.5 * dt); p.x += dx / d * pas; p.z += dz / d * pas; r.marche = d > 0.15; if (r.marche) r.rot = Math.atan2(dx, dz); }
      r.haut = !!q;
      const T = q && q.gag && (NUMEROS[q.gag.genre] || q.gag.genre === 'magie' || q.gag.genre === 'jongle') ? T_GAG + dureeGag(q) : 0;   // il suit le numéro, bouche bée, puis se retourne vers le public
      if (T && !r.marche && tc > T_GAG && tc < T + 0.3) { r.rot = 1.05; r.haut = q.gag.genre === 'jongle' && Math.sin(tc * 1.4) > 0; }
      if (T && NUMEROS[q.gag.genre] && NUMEROS[q.gag.genre].hote && tc > T_GAG) NUMEROS[q.gag.genre].hote(r, tc - T_GAG);   // ce qu'il fait lui-même pendant le numéro
    }
    return r;
  }

  // Bras baissé, le pouce est du côté du corps ; bras levé, la main pivote d'un demi-tour pour que le pouce reste vers la TÊTE
  // (demande du propriétaire). z : l'angle du bras sur le côté. Même règle pour Jean-Mi (animerHote).
  const pouce = z => Math.PI * ease(-Math.cos(z) / 0.45);
  const droit = b => b.userData.coude.rotation.set(0, pouce(b.rotation.z), 0);   // le bras tendu (coupe, tableau)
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
      m.g.position.y = (1 - f) * 0.95 + 1.3 * (1 - s) + (c.assis ? 0.3 : 0); m.g.position.z = c.assis ? -0.06 : 0; m.g.scale.setScalar(s);
      if (c.couche) m.g.position.set(0, -0.5, 0.12);      // à quatre pattes : elle pend à son cou, plus bas
    });
    const q = PD.coupe, c = q && candidats[q.id]; if (!c || reel < q.t0) return;
    const tc = reel - q.t0, a = ease((tc - 2.2) / 0.5), b = ease((tc - 3.0) / 0.5);
    if (q.gag && tc >= T_GAG) return animerGag(q, c, tc - T_GAG, t);   // le Chat la jette, le Chien l'offre
    // Le candidat tend le bras, reçoit la coupe, puis la brandit (ses bras : priorité sur le salut et les sauts).
    const th = 0.35 + a * 1.1 + b * 1.4 + (b >= 1 ? Math.sin(t * 5) * 0.07 : 0);
    c.bras[1].rotation.set(0, 0, th); droit(c.bras[1]);
    if (b > 0) { c.bras[0].rotation.z = -0.35 - b * (2.2 + Math.sin(t * 9) * 0.25); droit(c.bras[0]); }
    const main = mainCoupe(c, th, vTmp), S = S_COUPE;
    if (tc < 3.0) {
      if (coupeG.parent !== scene) scene.add(coupeG);
      const dep = mainHote(vTmp2); dep.y += 0.14;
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
      couronner(c, ease((tc - 3.5) / 0.6));
    }
  }
  function couronner(c, e) {
    if (couronneG.parent !== c.hd) c.hd.add(couronneG);
    couronneG.position.set(0, (SOMMET[c.av] || 0.29) + (1 - e) * 0.7, 0); couronneG.rotation.set(0, (1 - e) * 7, 0.12 * e);
    couronneG.scale.setScalar((c.av === 5 ? 0.85 : 1) * (0.3 + 0.7 * e + Math.sin(e * Math.PI) * 0.25));
  }
  // Où est la coupe dans la main d'un candidat dont le bras droit est levé de th (repère c.guy).
  const S_COUPE = 1.2;
  const mainCoupe = (c, th, v) => c.assis === 'poule' ? v.set(0.3 + 0.42 * Math.sin(th), 1.5 - 0.34 * Math.cos(th), 0.1) : c.animal ? v.set(0.5 + 0.3 * Math.sin(th), 1.6 - 0.3 * Math.cos(th), 0.17) : c.assis ? v.set(0.4 + 0.33 * Math.sin(th), 1.47 - 0.33 * Math.cos(th), 0.05) : v.set(0.42 + 0.52 * Math.sin(th), 1.4 - 0.52 * Math.cos(th), 0.05);

  // ───────── ce que le Chat, le Chien, le Clown et le Magicien font de la coupe (demande du propriétaire) ─────────
  // P.coupe(id, retard, lancer, gag), gag = etat.prix.gag :
  //   {genre: 'jette', issue: 'public'|'candidat'|'jeanmi', cible}   le Chat regarde la coupe, détourne la tête et la jette ; elle
  //                       tombe dans le public, sur un candidat (K.-O. comme avec le tableau) ou sur la moumoute. Il se lèche la patte.
  //   {genre: 'fairplay', cible}   le Chien saute de sa niche, porte la coupe dans sa gueule à la dernière place, puis retourne chez lui.
  // P.surGag(quoi) : 'geste' (il la jette, il l'offre), puis 'fin' (elle est tombée, elle est donnée) : bruits et réplique (ecran.html).
  // P.tempsGag() : secondes entre le début de P.coupe et 'fin'. Tout se déduit de l'heure : un plateau refait en route s'y retrouve.
  const NUMEROS = {};
  const T_GAG = 4.6, T_JETTE = 1.7, T_VOL_COUPE = 1.1;
  P.surGag = null;
  const dire1 = (G, quoi, tard) => { if (G.dit[quoi]) return; G.dit[quoi] = true; if (!tard && P.surGag) P.surGag(quoi); };
  function trajetChien(q) {   // [x, z] : sa niche, le sol devant le podium, près de la dernière place ; et les heures de chaque moment
    const c = candidats[q.id], d = candidats[q.gag.cible], f = c.fin, g = d && d.fin || { x: POD.x + 3.5, z: POD.z, h: 0 }, s = g.x < f.x ? -1 : 1;
    const A = [f.x, f.z], B = [f.x + s * 0.7, POD.z + 1.85], C = [g.x - s * 0.95, g.z + (g.marche ? 1.25 : 0.85)], cours = 0.35 + Math.hypot(C[0] - B[0], C[1] - B[1]) * 0.16;
    const t1 = 0.55, t2 = t1 + 0.7, t3 = t2 + cours, t4 = t3 + 0.6, t5 = t4 + 1.7, t6 = t5 + cours, t7 = t6 + 0.7;
    return { A, B, C, s, haut: f.h + 1.24, t1, t2, t3, t4, t5, t6, t7 };
  }
  P.tempsGag = () => { const q = PD && PD.coupe; return !q || !q.gag || !candidats[q.id] || !candidats[q.id].fin ? 0 : T_GAG + (q.gag.genre === 'jette' ? T_JETTE + T_VOL_COUPE : q.gag.genre === 'fairplay' ? trajetChien(q).t4 : dureeGag(q)); };
  function tenir(c, th, t) {   // il brandit la coupe de la main droite
    c.bras[1].rotation.set(0, 0, th); droit(c.bras[1]);
    if (coupeG.parent !== c.guy) c.guy.add(coupeG);
    mainCoupe(c, th, coupeG.position); coupeG.rotation.set(0, 0, -0.28); coupeG.scale.setScalar(S_COUPE);
  }
  function animerGag(q, c, tg, t) {
    const G = q.G || (q.G = { dit: {}, tard: tg > 6 });
    if (couronneG.parent !== c.hd) couronner(c, 1);
    animerFumee(); if (NUMEROS[q.gag.genre]) return NUMEROS[q.gag.genre].anime(q, G, c, tg, t);
    if (q.gag.genre === 'magie') gagMagie(q, G, c, tg, t); else if (q.gag.genre === 'jongle') gagJongle(q, G, c, tg, t); else if (q.gag.genre === 'jette') gagChat(q, G, c, tg, t); else gagChien(q, G, c, tg, t);
  }
  function gagChat(q, G, c, tg, t) {
    const r = c.hd.rotation, v = c.hd.userData.peau.material.uniforms.visage.value;
    if (tg < T_JETTE && !G.de) {                          // il la baisse, la regarde… bof… et l'envoie promener sans même regarder
      const bas = ease(tg / 0.5), elan = ease((tg - (T_JETTE - 0.45)) / 0.3), jet = ease((tg - (T_JETTE - 0.15)) / 0.15);
      tenir(c, 2.85 - bas * 0.95 - elan * 0.5 + jet * 1.5, t); c.bras[0].rotation.set(-0.1, 0, -0.04);
      const bof = ease((tg - 0.85) / 0.35); r.x = -0.05 - 0.22 * bof; r.y = 0.6 * bas * (1 - bof) - 0.75 * bof; v.x = 0.35 + 0.5 * bof; v.y = 0; c.joie = 0;
      return;
    }
    if (!G.de) {
      dire1(G, 'geste', G.tard); c.guy.updateWorldMatrix(true, false); G.de = c.guy.localToWorld(mainCoupe(c, 2.9, new THREE.Vector3()));
      if (coupeG.parent !== scene) scene.add(coupeG); opacite(coupeG, 1); G.cam = camera.position.clone();
    }
    if (tg < T_JETTE + 5) { c.joie = 0; c.saute = 0; c.leche = temps + 0.3; }                                          // … et il se lèche la patte
    const cible = q.gag.issue === 'candidat' && candidats[q.gag.cible], e = (tg - T_JETTE) / T_VOL_COUPE, but = vTmp2;
    if (q.gag.issue === 'jeanmi') { host.updateMatrixWorld(true); hostParts.head.getWorldPosition(but); but.y += 0.45; }
    else if (cible) { cible.hd.updateWorldMatrix(true, false); cible.hd.getWorldPosition(but); but.y += 0.35; }
    else but.set(G.cam.x + 1.1, G.cam.y - 1.9, G.cam.z + 0.4);                                                        // dans le public : vers nous, puis sous la caméra
    if (!G.chute) {
      if (e < 1) {
        coupeG.position.lerpVectors(G.de, but, e); coupeG.position.y += Math.sin(e * Math.PI) * (q.gag.issue === 'public' ? 1.5 : 2.2);
        coupeG.rotation.set(e * 5, e * 2, -0.28 - e * 11); coupeG.scale.setScalar(S_COUPE); return;
      }
      G.chute = but.clone(); G.tp = G.tard ? reel - 9 : reel;
      if (cible) CAD.bonk = { id: String(q.gag.cible), t0: G.tp };
      if (q.gag.issue === 'jeanmi') CAD.moum = { t0: G.tp };
      dire1(G, 'fin', G.tard);
    }
    if (q.gag.issue === 'public') { coupeG.visible = false; return; }
    const f = Math.min(1, (reel - G.tp) / 0.7);           // elle rebondit et finit couchée par terre, à côté
    coupeG.position.set(G.chute.x + 0.75 * f, 0.36 + (G.chute.y - 0.36) * (1 - f) + Math.sin(f * Math.PI) * 0.6, G.chute.z + 0.6 * f);
    coupeG.rotation.set(0, 0.5 * f, -0.28 - Math.PI * 3.5 - (Math.PI / 2 - 0.28 - Math.PI * 0.5) * f); coupeG.scale.setScalar(S_COUPE);
  }
  // Le Chien quitte sa niche (elle reste où elle est, avec sa plaque) : son corps à quatre pattes prend le relais, puis il se rassoit.
  function quitterNiche(c, G) {
    c.guy.position.y = 0; c.guy.rotation.set(0, 0, 0); c.guy.scale.set(1, 1, 1); c.g.updateMatrixWorld(true);
    G.decor = [c.jambes, c.plaque]; G.decor.forEach(o => scene.attach(o)); quatreDe(c); coucher(c, true); G.c = c;
  }
  function rentrer(G) {
    const c = G.c; if (!G.decor || !c) return;
    c.guy.add(c.jambes); c.g.add(c.plaque); G.decor.forEach(o => { o.position.set(0, 0, 0); o.rotation.set(0, 0, 0); o.scale.set(1, 1, 1); }); G.decor = null;
    coucher(c, false); c.guy.rotation.set(0, 0, 0); if (c.fin) poser(c, c.fin.x, c.fin.z, c.fin.h, c.fin.marche);
  }
  // Plateau refait ou podium rangé pendant (ou après) la scène.
  function rangerGag() {
    const q = PD && PD.coupe; if (coupeG) coupeG.visible = true; if (!q || !q.G) return;
    if (NUMEROS[q.gag.genre]) { NUMEROS[q.gag.genre].ranger(q.G); rangerNumero(q.G); } else if (q.gag.genre === 'magie' || q.gag.genre === 'jongle') rangerNumero(q.G); else rentrer(q.G); q.G = null;
  }
  function gagChien(q, G, c, tg, t) {
    const D = G.D || (G.D = trajetChien(q)), d = candidats[q.gag.cible], ici = (x, y, z, cap) => { c.g.position.set(x, y, z + 0.75); c.guy.rotation.y = cap; };
    const entre = (a, b, e) => [a[0] + (b[0] - a[0]) * e, a[1] + (b[1] - a[1]) * e], cap = (a, b) => Math.atan2(b[0] - a[0], b[1] - a[1]);
    if (tg < D.t1) { tenir(c, 2.85 - ease(tg / D.t1) * 1.5, t); c.hd.rotation.y = D.s * 0.6 * ease(tg / 0.3); return; }     // il repère la dernière place
    if (tg < D.t7) {
      if (!G.decor) quitterNiche(c, G);
      c.saute = 0; c.guy.position.y = 0; c.guy.rotation.z = 0; c.guy.scale.set(1, 1, 1); c.hd.rotation.set(-0.12, 0, 0);
      const trot = Math.sin(t * 17), bond = (a, b, y0, y1, e, k) => { const p = entre(a, b, e); ici(p[0], y0 + (y1 - y0) * ease(e) + Math.sin(e * Math.PI) * 0.7, p[1], k); animerPattes(c, 0.9, 1); };
      const court = (a, b, e) => { const p = entre(a, b, e); ici(p[0], Math.abs(trot) * 0.1, p[1], cap(a, b)); animerPattes(c, trot, 1); };
      if (tg < D.t2) bond(D.A, D.B, D.haut, 0, (tg - D.t1) / (D.t2 - D.t1), D.s * 0.5);                                       // hop, par terre
      else if (tg < D.t3) court(D.B, D.C, (tg - D.t2) / (D.t3 - D.t2));
      else if (tg < D.t4 + 0.2) { ici(D.C[0], 0, D.C[1], D.s * 1.75); animerPattes(c, 0, 1); c.hd.rotation.x = -0.35; }        // il la tend
      else if (tg < D.t5) { ici(D.C[0], Math.abs(Math.sin(t * 9)) * 0.28, D.C[1], D.s * 0.7); animerPattes(c, Math.sin(t * 9), 0.6); }   // tout content
      else if (tg < D.t6) court(D.C, D.B, (tg - D.t5) / (D.t6 - D.t5));
      else bond(D.B, D.A, 0, D.haut, (tg - D.t6) / (D.t7 - D.t6), 0);
    } else if (G.decor) rentrer(G);
    if (tg < D.t3) {                                      // la coupe dans la gueule, couchée
      if (coupeG.parent !== c.hd) c.hd.add(coupeG);
      coupeG.position.set(0.22, -0.2, 0.44); coupeG.rotation.set(0, 0, DEMI); coupeG.scale.setScalar(0.95); return;
    }
    dire1(G, 'geste', G.tard);
    if (!d) { coupeG.visible = false; return dire1(G, 'fin', G.tard); }
    const e = ease((tg - D.t3) / (D.t4 - D.t3)), th = 1.2 + 1.65 * e + (e >= 1 ? Math.sin(t * 5) * 0.07 : 0);
    if (e < 1) {                                          // de la gueule du Chien à la main de la dernière place
      if (!G.de) { c.hd.updateWorldMatrix(true, false); G.de = c.hd.localToWorld(new THREE.Vector3(0, -0.2, 0.5)); if (coupeG.parent !== scene) scene.attach(coupeG); }
      d.bras[1].rotation.set(0, 0, th); droit(d.bras[1]); d.guy.updateWorldMatrix(true, false);
      coupeG.position.lerpVectors(G.de, d.guy.localToWorld(mainCoupe(d, th, vTmp)), e); coupeG.position.y += Math.sin(e * Math.PI) * 0.35;
      coupeG.rotation.set(0, 0, DEMI * (1 - e) - 0.28 * e); coupeG.scale.setScalar(0.95 + (S_COUPE - 0.95) * e); return;
    }
    if (!G.dit.fin) { if (!G.tard) { P.confettis(d.g.position.x, d.g.position.y + 3.4, d.g.position.z - 0.75); d.saute = temps + 3; } dire1(G, 'fin', G.tard); }
    tenir(d, th, t);
  }

  // ───────── les numéros du Clown et du Magicien ─────────
  //   {genre: 'magie'}    le Magicien lance la coupe à la dernière place, puis en sort une de son chapeau pour chacun, de plus en plus vite
  //                       (la tribune : une gerbe d'un coup ; Jean-Mi : la dernière). Le chapeau est vide… le lapin lui apporte la sienne.
  //   {genre: 'jongle', objets}  le Clown sort un premier objet de derrière son dos, le montre, puis jongle ; les autres arrivent un à un. Pour
  //                       finir : la coupe dans sa main, le canard sur sa couronne, la ventouse sur la moumoute.
  // Chaque position se déduit de l'heure seule (un plateau refait en route s'y retrouve) ; sauf « geste » et « fin », P.surGag dit aussi
  // 'numero' (Jean-Mi s'exclame), 'pouf', 'attrape', 'objet:<nom>', 'lance', 'tombe'. Durées : t_magie et T_GAG_COUPE (server.py).
  const T_JONGLE = 2.1, F_JONGLE = 8.6, T_RETOMBE = 1.0, JONGLE_ORDRE = [0, 3, 1, 4, 2, 5];   // coupe et premier objet : à l'opposé dans la ronde
  function tempsMagie(n, trib) {                          // n : ceux qui reçoivent une coupe un par un (Jean-Mi compris) ; heures de chaque lancer
    const t = [0.9]; let x = 3.3; for (let i = 1; i < n; i++) { t.push(x); x += Math.max(0.62, 1.15 - i * 0.14); }
    x = Math.max(x, 5.2); const gerbe = trib ? x : 0; if (trib) x += 2.0; return { t, gerbe, fin: x + 0.35 };
  }
  const recevants = q => PD.ids.filter(i => candidats[i] && String(i) !== String(q.id)).reverse();
  const dureeGag = q => NUMEROS[q.gag.genre] ? NUMEROS[q.gag.genre].duree(q) : q.gag.genre === 'magie' ? tempsMagie(recevants(q).length + 1, Object.keys(tribune).length > 0).fin + 1.0 : F_JONGLE + T_RETOMBE;
  const bras = (c, i, x, z, k) => { c.bras[i].rotation.set(x, 0, z); c.bras[i].userData.coude.rotation.set(k, 0, 0); };
  const arc = (o, a, b, e, h) => { o.position.lerpVectors(a, b, e); o.position.y += Math.sin(Math.min(1, Math.max(0, e)) * Math.PI) * h; };
  const cadrer = (G, nom, v) => { if (G.plan === nom) return; G.plan = nom; if (!G.tard && (cam.nom === 'podium' || cam.nom.indexOf('gag') === 0)) P.plan(nom, false, v || 4); };
  const Z_PUBLIC = z => Math.min(z, 16.2);                // la caméra reste devant le premier rang du public (17,2) : il lève les bras et ses bâtons
  function plansGag(c) {                                  // serrés sur le gagnant, et un ensemble un peu plus reculé pour voir voler les coupes
    const x = c.fin.x, h = c.fin.h, p = PLANS.podium, R = V3().fromArray(p.pos).sub(V3().fromArray(p.look)).multiplyScalar(1.14);
    PLANS.gagChapeau = { pos: [x - 0.4, h + 2.65, POD.z + 5.6], look: [x, h + 1.8, POD.z] };
    PLANS.gagJongle = { pos: [x - 0.3, h + 2.35, POD.z + 7.6], look: [x, h + 2.3, POD.z] };
    PLANS.gagHote = { pos: [POD_HOTE[0] + 1.0, 3.5, POD.z + 5.6], look: [POD_HOTE[0] + 0.35, 3.1, POD.z - 0.1] };   // Jean-Mi, quand il réagit
    PLANS.gagLarge = { pos: [p.look[0] + R.x, p.look[1] + 0.7 + R.y, Z_PUBLIC(p.look[2] + R.z)], look: [p.look[0], p.look[1] + 0.7, p.look[2]] };
  }
  const ECLATS = [];                                      // la pincée d'étoiles à chaque tour de magie
  function etincelles(p) {
    for (let k = 0; k < 9; k++) { if (!ECLATS[k]) { const m = ECLATS[k] = mesh(geoAcc('etincelle'), vif(['#ffd23f', '#fff', '#ff3d8b'][k % 3], 1), 0, 0, 0, scene); m.userData.p = V3(); sansOmbre(m); } ECLATS[k].userData.p.copy(p); ECLATS[k].userData.t0 = reel; }
  }
  function animerEtincelles() {
    ECLATS.forEach((m, k) => { const e = reel - m.userData.t0; m.visible = e < 0.9; if (!m.visible) return; const p = m.userData.p;
      m.position.set(p.x + Math.cos(k * 0.7) * 1.3 * e, p.y + (1.6 + (k % 3) * 0.7) * e - 2.2 * e * e, p.z + Math.sin(k * 0.7) * 1.1 * e); m.rotation.set(e * 5, e * 7, 0); m.scale.setScalar(1.25 * (1 - e / 0.9) + 0.01); });
  }
  // Une bouffée de fumée au point p (20 boules réutilisées, sans transparence : elles gonflent, montent et se dégonflent). Deux bouffées
  // peuvent se croiser. taille : 1 cache une tête, 2 cache quelqu'un tout entier. Elle vit environ 1,5 s.
  const FUMEE = []; let nFumee = 0;
  function fumee(p, taille) {
    for (let k = 0; k < 20; k++) {
      const i = nFumee++ % 40; let m = FUMEE[i]; if (!m) { m = FUMEE[i] = sansOmbre(mesh(geoAcc('fumee'), toon(['#ffffff', '#efe6fb', '#d9cdf0'][i % 3], { emissiveIntensity: 0.35 }), 0, 0, 0, scene)); m.userData.p = V3(); }
      const u = m.userData; u.p.copy(p); u.t0 = reel + (k % 5) * 0.02; u.s = taille || 1; u.k = k; m.visible = false;
    }
  }
  function animerFumee() {
    FUMEE.forEach(m => { const u = m.userData, e = (reel - u.t0) / 1.45, k = u.k; m.visible = e > 0 && e < 1; if (!m.visible) return;
      const a = k * 2.4, o = 1 - Math.pow(1 - Math.min(1, e * 1.25), 3), h = (k + 0.5) / 20 - 0.5, r = (0.14 + 0.32 * hasard(k * 13 + 1)) * o;
      m.position.set(u.p.x + Math.cos(a) * r * u.s, u.p.y + (h * 1.25 * o + 0.4 * e * e) * u.s, u.p.z + (Math.sin(a) * r * 0.8 + 0.12) * u.s);
      m.scale.setScalar(u.s * (0.34 + 0.3 * hasard(k * 5 + 2)) * ease(e / 0.11) * (1 - ease((e - 0.3 - 0.25 * hasard(k * 3)) / 0.45)) + 0.001); });
  }
  const sur = (o, parent) => { if (o.parent !== parent) parent.add(o); o.visible = true; };
  const LEVE = 2.85;                                      // le bras de qui brandit sa coupe
  function garder(c, k, t) {                              // le candidat c brandit SA coupe k
    const th = LEVE + Math.sin(t * 5 + c.n) * 0.07; c.bras[1].rotation.set(0, 0, th); droit(c.bras[1]);
    sur(k, c.guy); mainCoupe(c, th, k.position); k.rotation.set(0, 0, -0.28); k.scale.setScalar(S_COUPE); c.joie = 1;
  }
  const PUITS = V3(-0.1, 1.45, 0.62), SORTIE = V3(0.35, 2.45, 0.55);   // l'ouverture du chapeau, et la main qui vient d'en sortir une coupe
  function gagMagie(q, G, c, tg, t) {
    const hd = c.hd, ch = hd.userData.chapeau, vis = hd.userData.peau.material.uniforms.visage.value;
    if (!ch) return;
    if (!G.qui) { G.qui = recevants(q); G.gens = Object.keys(tribune).slice(0, 14); G.T = tempsMagie(G.qui.length + 1, G.gens.length > 0); G.c = c; G.de = []; coupeG.visible = false; plansGag(c); }
    const T = G.T, monde = p => { c.guy.updateWorldMatrix(true, false); return c.guy.localToWorld(p.clone()); }, regarde = x => Math.max(-0.7, Math.min(0.7, (x - c.g.position.x) * 0.35));
    cadrer(G, tg < 1.6 ? 'gagLarge' : tg < 2.9 ? 'gagChapeau' : tg < T.fin - 0.1 ? 'gagLarge' : tg < T.fin + 2.7 ? 'gagChapeau' : tg < T.fin + 5.7 ? 'gagHote' : 'podium', 5);
    c.saute = 0; c.joie = 0.2; c.guy.position.y = 0; c.guy.rotation.z = 0; c.guy.scale.set(1, 1, 1); hd.rotation.set(0.02, 0, 0); vis.y = 0.15;
    // le chapeau : ôté, retourné, tenu devant lui (la couronne descend d'un étage)
    const ote = ease((tg - 2.0) / 0.4), pose = ease((tg - 2.35) / 0.45);
    if (tg < 2.35) sur(ch, hd); else { sur(ch, c.guy); ch.position.set(-0.1 * pose, 2.12 + Math.sin(pose * Math.PI) * 0.35 - 0.77 * pose, 0.05 + 0.57 * pose); ch.rotation.set((Math.PI + 0.32) * pose, 0, 0); couronneG.position.y = 0.34 + 0.45 * (1 - pose); }
    if (tg < 2.0) bras(c, 0, 0, -0.35, -0.1); else if (tg < 2.8) bras(c, 0, -0.3 * ote * (1 - pose) - 0.72 * pose, -0.35 - 2.3 * ote * (1 - pose) + 0.15 * pose, -0.95 * ote); else bras(c, 0, -0.72, -0.2, -0.95);
    if (tg > 1.15 && tg < 2.0) { const e = ease((tg - 1.15) / 0.25); bras(c, 1, -0.9 * e, 0.25, -1.3 * e); hd.rotation.set(0.22 * e, 0.35 * e, 0); vis.y = 0; }   // tiens… plus de coupe
    if (tg > T.t[1] - 0.4) dire1(G, 'numero', G.tard);
    T.t.forEach((t0, i) => {
      const k = coupeBis(i), d = i < G.qui.length ? candidats[G.qui[i]] : null, e = (tg - t0) / 0.85;   // d nul : Jean-Mi
      if (tg < t0) {
        if (i === 0) {                                    // la vraie coupe : il la baisse, repère la dernière place, et la lance
          const th = LEVE - ease(tg / 0.4) - 0.5 * ease((tg - 0.65) / 0.22); c.bras[1].rotation.set(0, 0, th); droit(c.bras[1]); sur(k, c.guy); mainCoupe(c, th, k.position); k.rotation.set(0, 0, -0.28); k.scale.setScalar(S_COUPE); hd.rotation.y = 0.6 * ease(tg / 0.4); return;
        }
        const p = tg - (t0 - 0.55); if (p < 0) { k.visible = false; return; }
        if (p < 0.22) { k.visible = false; bras(c, 1, -0.95, -0.35, -0.7); hd.rotation.set(0.38, -0.08, 0); return; }          // la main plonge dans le chapeau…
        const u = ease((p - 0.22) / 0.33); bras(c, 1, -0.95 - 1.5 * u, -0.35 + 0.35 * u, -0.7 + 0.5 * u); hd.rotation.set(0.38 - 0.55 * u, 0, 0); vis.y = 0.9 * u;
        if (!G.dit['pouf' + i]) { if (!G.tard) etincelles(monde(PUITS)); G.dit['pouf' + i] = true; if (!G.tard && P.surGag) P.surGag('pouf'); }                                // … et en ressort une coupe
        sur(k, c.guy); k.position.copy(PUITS); k.position.y -= 0.3; k.position.lerp(SORTIE, u); k.scale.setScalar(S_COUPE * (0.55 + 0.45 * u)); k.rotation.set(0, u * 6, 0); return;
      }
      if (e < 1) {                                        // en vol
        if (!G.de[i]) G.de[i] = monde(i ? SORTIE : mainCoupe(c, LEVE - 1.5, V3()));
        const but = V3(); if (d) { d.guy.updateWorldMatrix(true, false); d.guy.localToWorld(mainCoupe(d, 2.6, but)); d.bras[1].rotation.set(0, 0, 1.4 + 1.3 * ease(e)); droit(d.bras[1]); d.joie = 0.6; } else { mainHote(but); but.y += 0.1; }
        sur(k, scene); arc(k, G.de[i], but, e, 1.25); k.rotation.set(0, 0, -(1 - e) * TOUR); k.scale.setScalar(S_COUPE);
        if (e < 0.45) { bras(c, 1, -1.9 + 0.7 * e, 0.5, -0.1); hd.rotation.y = regarde(but.x); vis.y = 0.5; } return;
      }
      if (!G.dit['recu' + i]) { G.dit['recu' + i] = true; if (!G.tard) { if (d) d.saute = temps + 1.1; if (P.surGag) P.surGag('attrape'); } }
      if (d) garder(d, k, t); else { sur(k, scene); mainHote(k.position); k.position.y += 0.1; k.rotation.set(0, 0, 0); k.scale.setScalar(S_COUPE); }
    });
    if (T.gerbe) {                                        // une fontaine de coupes pour la tribune
      if (tg > T.gerbe - 0.1 && tg < T.gerbe + 1.0) { bras(c, 0, -1.05, -0.2, -0.95); hd.rotation.set(-0.15, 0.5, 0); vis.y = 0.9; }
      G.gens.forEach((id, i) => {
        const g = tribune[id], k = coupeBis('t' + i), e = (tg - T.gerbe - i * 0.07) / 0.9; if (!g || e < 0) { k.visible = false; return; }
        if (i % 4 === 0 && !G.dit['g' + i]) { G.dit['g' + i] = true; if (!G.tard) { etincelles(monde(PUITS)); if (P.surGag) P.surGag('pouf'); } }
        sur(k, scene); vTmp.set(g.g.position.x, g.g.position.y + 1.28, g.g.position.z);                                 // au-dessus de sa tête : ces petits avatars n'ont pas de bras
        if (e < 1) { if (!G.puits) G.puits = monde(PUITS); arc(k, G.puits, vTmp, e, 1.9); k.rotation.set(0, 0, -(1 - e) * TOUR); } else { k.position.copy(vTmp); k.rotation.set(0, 0, Math.sin(t * 5 + i) * 0.12); if (!G.dit['t' + i]) { G.dit['t' + i] = true; if (!G.tard) g.saute = temps + 1.5; } }
        k.scale.setScalar(0.72);
      });
    }
    const lapin = objet('lapin'), der = coupeBis('fin'), f = tg - T.fin;
    if (f < 0.9) { lapin.visible = der.visible = false; if (f > 0) { hd.rotation.set(0.42, -0.08, 0.06 * Math.sin(f * 14)); vis.y = 0; bras(c, 1, -0.3, 0.2, -0.3); } }   // plus rien ? il cherche au fond
    else {
      if (!G.dit.pouf) { G.dit.pouf = true; if (!G.tard) etincelles(monde(PUITS)); if (!G.tard && P.surGag) P.surGag('pouf'); }
      const u = ease((f - 0.9) / 0.35), pr = ease((f - 1.6) / 0.4); sur(lapin, c.guy); sur(der, c.guy);
      lapin.position.copy(PUITS); lapin.position.y += -0.3 + 0.52 * u + (u < 1 ? Math.sin(u * Math.PI) * 0.12 : 0); lapin.rotation.set(0, Math.sin(t * 6) * 0.12, 0); lapin.scale.setScalar(1.05);
      if (pr < 1) { der.position.set(0.02, lapin.position.y + 0.5, PUITS.z); der.position.lerp(mainCoupe(c, LEVE, vTmp), pr); der.rotation.set(0, 0, -0.28 * pr); der.scale.setScalar(0.8 + (S_COUPE - 0.8) * pr); bras(c, 1, -(1 - pr), 0.3 + 2.55 * pr, -0.8 * (1 - pr)); }
      else { garder(c, der, t); if (!G.fete) { G.fete = true; if (!G.tard) feter(c); } }
      hd.rotation.set(-0.05, 0, 0); vis.y = 0.85;
      if (f >= 1.0) dire1(G, 'fin', G.tard);
    }
    animerEtincelles();
  }
  function feter(c) { P.confettis(c.g.position.x, c.g.position.y + 3.4, c.g.position.z - 0.75); Object.values(candidats).concat(Object.values(tribune)).forEach(x => { if (x !== c) x.saute = temps + 3; }); }
  function gagJongle(q, G, c, tg, t) {
    const hd = c.hd, vis = hd.userData.peau.material.uniforms.visage.value, noms = q.gag.objets || ['poulet', 'ventouse', 'poireau', 'canard', 'poisson'], n = 6, TR = 1.8, tj = tg - T_JONGLE;
    if (!G.o) { G.o = [coupeBis(0)].concat(noms.map(objet)); G.c = c; coupeG.visible = false; plansGag(c); }
    cadrer(G, tg < F_JONGLE - 0.1 ? 'gagJongle' : tg < F_JONGLE + 1.3 ? 'gagLarge' : tg < F_JONGLE + 5.6 ? 'gagHote' : 'podium', tg < F_JONGLE + 1.3 ? 4 : 5);
    const danse = ease(tj / 0.4); c.saute = 0; c.joie = 0.2; c.guy.position.y = Math.abs(Math.sin(t * 7)) * 0.05 * danse; c.guy.rotation.z = Math.sin(t * 3.5) * 0.03 * danse; c.guy.scale.set(1, 1, 1); c.g.updateMatrixWorld(true);
    const o0 = c.guy.getWorldPosition(V3()), S = 1.12, place = (k, v) => {   // la ronde : d'une main à l'autre, en cloche au-dessus de sa tête
      const u = ((tj / TR + JONGLE_ORDRE[k] / n) % 1 + 1) % 1, h = u < 0.5 ? 1 : -1, e = Math.max(0, ((u % 0.5) * 2 - 0.14) / 0.86);
      return v.set(o0.x + h * 0.78 * Math.cos(e * Math.PI) * (1 + 0.35 * Math.sin(e * Math.PI)), o0.y + 1.45 + Math.pow(4 * e * (1 - e), 0.8) * 2.2, o0.z + 0.5 + h * 0.14 * Math.sin(e * Math.PI));
    };
    // le premier objet est sorti et montré AVANT de jongler (demande du propriétaire) ; les autres entrent dans la ronde un à un
    const entre = k => k < 2 ? T_JONGLE : T_JONGLE + 0.95 + (k - 1) * 1.0, sort = k => k === 1 ? 0.55 : entre(k) - 0.75, tour3 = k => tg * (2.4 + k * 0.4) + k;
    let regard = 0;
    if (tg < F_JONGLE) {
      if (tj > 0) { const w = Math.sin(tj / TR * TOUR * 3); bras(c, 1, -0.5 + w * 0.2, 0.75, -0.95 - w * 0.25); bras(c, 0, -0.5 - w * 0.2, -0.75, -0.95 + w * 0.25); }
      else { const e = ease(tg / 0.45); bras(c, 1, -0.5 * e, LEVE + (0.75 - LEVE) * e, -0.95 * e); bras(c, 0, 0, -0.35, -0.1); }
      G.o.forEach((o, k) => {
        const s0 = sort(k), te = entre(k), v = place(k, V3()); sur(o, scene); o.scale.setScalar(k ? S : S_COUPE);
        if (k === 0) {                                    // la coupe : baissée dans sa main droite, puis lancée
          if (tj < 0) { o.position.copy(c.guy.localToWorld(mainCoupe(c, LEVE, V3()))).lerp(vTmp.set(o0.x + 0.78, o0.y + 1.5, o0.z + 0.5), ease(tg / 0.45)); o.rotation.set(0, 0, -0.28); }
          else { o.position.copy(v); o.rotation.set(0, 0, Math.sin(tj * 3) * 0.5); } return;
        }
        if (tg < s0) { o.visible = false; return; }
        if (!G.dit['o' + k]) { G.dit['o' + k] = true; if (!G.tard && P.surGag) P.surGag('objet:' + noms[k - 1]); }
        if (tg >= te) { o.position.copy(v); o.rotation.set(0, 0, tour3(k)); return; }
        const s = k % 2 ? -1 : 1, p = (tg - s0) / 0.75, u = ease(p / 0.42), w = k === 1 ? ease((tg - te + 0.3) / 0.3) : ease((p - 0.62) / 0.38);
        o.position.set(o0.x + s * 0.3, o0.y + 1.0, o0.z - 0.35).lerp(vTmp.set(o0.x + s * 0.95, o0.y + 1.95, o0.z + 0.2), u); o.position.x += s * Math.sin(u * Math.PI) * 0.35; o.rotation.set(0, k === 1 ? Math.sin(tg * 5) * 0.4 * (1 - w) : 0, -s * 0.2);   // de derrière son dos, tendu bien haut
        if (w > 0) { arc(o, vTmp.copy(o.position), v, w, k === 1 ? 0.1 : 0.5); o.rotation.z = tour3(k) * w; }
        if (w < 0.4) { bras(c, s > 0 ? 1 : 0, 0.55 * (1 - u) - 0.1, s * (0.55 + 1.45 * u), -0.5 * (1 - u) - 0.05); regard = s; }
      });
      if (tj > 0) dire1(G, 'geste', G.tard); if (tg > entre(2) + 0.3) dire1(G, 'numero', G.tard);
      hd.rotation.set(regard || tj < 0 ? 0 : -0.3, regard * 0.5, Math.sin(t * 3.5) * 0.06 * danse); vis.y = 0.55 + 0.3 * Math.sin(t * 6);
      return;
    }
    // tout retombe
    const f = tg - F_JONGLE, th = LEVE + Math.sin(t * 5) * 0.06, sol = [[-2.6, 1.35], [0.2, 1.7], [-0.9, 1.6]], droits = { poisson: 0.14, cactus: 0.42, reveil: 0.3 }; let nSol = 0;   // droits : posés tels quels (hauteur) ; les autres, couchés
    c.bras[1].rotation.set(0, 0, th); droit(c.bras[1]); bras(c, 0, 0, -1.75, -0.1); hd.rotation.set(0, f > 1.3 && f < 2.6 ? -0.6 : 0, 0); vis.y = f > 0.6 ? 0.9 : 0.2;
    if (!G.de) G.de = G.o.map(o => o.visible && !G.tard ? o.position.clone() : V3(o0.x, o0.y + 3, o0.z + 0.5));
    G.o.forEach((o, k) => {
      const nom = k ? noms[k - 1] : 'coupe', d = nom === 'coupe' ? 0.6 : nom === 'ventouse' ? T_RETOMBE : 0.85 + k * 0.08, e = Math.min(1, f / d), b = V3(); sur(o, scene); o.scale.setScalar(k ? S : S_COUPE);
      if (nom === 'coupe') { c.guy.localToWorld(mainCoupe(c, th, b)); o.rotation.set(0, 0, -0.28 * e); }
      else if (nom === 'canard') { hd.localToWorld(b.set(0.02, (SOMMET[c.av] || 0.4) + 0.4, 0)); o.rotation.set(0, -0.6 * e, (1 - e) * 9); }
      else if (nom === 'ventouse') { host.updateMatrixWorld(true); o.scale.setScalar(S + 0.35 * e); hostParts.head.localToWorld(b.set(-0.06, 1.27, 0.2)); o.rotation.set(0, 0, (1 - e) * 11 + 0.2 + (e >= 1 ? Math.sin((f - d) * 18) * 0.22 * Math.exp(-(f - d) * 2.2) : 0)); }
      else { const p = sol[nSol++ % 3]; b.set(o0.x + p[0], droits[nom] || 0.14, o0.z + p[1]); o.rotation.set(0, 0.4, (1 - e) * 9 + (droits[nom] ? 0 : 1.5)); }
      arc(o, G.de[k], b, e, k ? 0.9 : 0.35);
      if (e >= 1 && nom !== 'coupe' && nom !== 'canard' && nom !== 'ventouse') { const r = f - d; o.position.y += Math.abs(Math.sin(r * 8)) * 0.35 * Math.exp(-r * 4); dire1(G, 'tombe', G.tard); }
    });
    if (f >= T_RETOMBE) dire1(G, 'fin', G.tard);
    if (f > 1.4 && !G.fete) { G.fete = true; if (!G.tard) feter(c); }
  }
  // Tout ce que ces deux numéros ont sorti retourne dans la réserve, et le chapeau sur la tête.
  function rangerNumero(G) {
    Object.values(RESERVE).forEach(o => { o.visible = false; if (o.parent !== scene) scene.add(o); }); ECLATS.concat(FUMEE).forEach(m => { m.visible = false; });
    const ch = G.c && G.c.hd.userData.chapeau; if (ch) { G.c.hd.add(ch); ch.position.copy(ch.userData.p); ch.rotation.copy(ch.userData.r); }
  }

  // ───────── les numéros des personnages 29 à 34 ─────────
  // NUMEROS[genre] = { duree(q) : secondes après T_GAG jusqu'à 'fin' ; anime(q, G, c, tg, t) : à chaque image, tout se déduit de tg ;
  // ranger(G) : remet en place ce que le numéro a déplacé (les objets de RESERVE sont déjà rangés par rangerNumero) }.
  // ══════ 29 Le Vampire ══════
  // Il pose la coupe, s'enveloppe dans sa cape et tourne : pouf, une chauve-souris. Elle s'accroche à la coupe, trop lourde, zigzague, rase la
  // tête de Jean-Mi, s'épuise et tombe derrière le podium. Un silence… et une main brandit la coupe. Il réapparaît sur sa marche un peu après.
  COSTUMES[29] = (m, clair, tronc) => {
    const cap = os(0, 0, 0, tronc);
    [['capeDehors', '#1b1424'], ['capeDedans', '#b3122e'], ['colVDehors', '#1b1424'], ['colVDedans', '#b3122e']].forEach(q => { mesh(geoAcc(q[0]), toon(q[1], { brille: 0.4 }), 0, 0, 0, cap).material.side = THREE.DoubleSide; });
    m('cote', '#fff', 0, 1.18, 0.2, 0.5, 0.95, 0.56); [-1, 1].forEach(s => { m('noeud', '#d3142c', s * 0.09, 1.43, 0.32, 1, 1, 0.6, { brille: 0.8 }).rotation.z = s * DEMI; });   // le plastron et son nœud
    m('bouton', '#ffd23f', 0, 1.43, 0.36, 0.9, 0.9, 0.7, { brille: 1.2 }); m('bande2', '#1b1424', 0, 0.86, 0, 1.03, 1.1, 0.94);
  };
  function chauveSouris() {                               // sa tête de vampire, en tout petit et tout rond ; ses deux ailes battent
    if (RESERVE.chauve) return RESERVE.chauve;
    const g = new THREE.Group(), N = '#3a2a58', P1 = '#e9e4f2', m = (k, col, x, y, z, a, b, c, ex) => { const o = mesh(geoAcc(k), toon(col, ex), x, y, z, g); o.scale.set(a, b, c); return o; };
    m('cote', N, 0, 0, 0, 1.05, 1.08, 0.95); m('cote', P1, 0, -0.03, 0.1, 0.86, 0.78, 0.72); m('pique', N, 0, 0.17, 0.295, 1.3, 0.17, 0.4).rotation.x = Math.PI + 0.45;
    [-1, 1].forEach(s => { m('oreille', N, s * 0.19, 0.36, 0, 0.95, 1.15, 0.7).rotation.z = -s * 0.32; m('oreilleIn', '#ff9dbb', s * 0.185, 0.34, 0.06, 0.9, 1.15, 0.5).rotation.z = -s * 0.32;
      m('gros', '#fff', s * 0.105, 0.03, 0.27, 0.9, 1.05, 0.5); m('bouton', '#d3142c', s * 0.095, 0.02, 0.316, 0.95, 1.1, 0.5); m('boucle', '#1b1530', s * 0.09, 0.02, 0.338, 0.75, 0.85, 0.4); m('boucle', '#fff', s * 0.09 + 0.02, 0.045, 0.35, 0.3, 0.3, 0.3, { emissiveIntensity: 1 });
      m('meche', N, s * 0.11, 0.135, 0.29, 0.75, 0.2, 0.3).rotation.z = -s * 0.35; m('pique', '#fff', s * 0.05, -0.145, 0.3, 0.32, 0.1, 0.32).rotation.x = Math.PI; m('bouton', '#ff9dbb', s * 0.19, -0.07, 0.262, 1, 0.7, 0.4);
      m('tige', N, s * 0.16, -0.36, 0.02, 1.5, 0.45, 1.5); m('gros', N, s * 0.17, -0.45, 0.04, 0.55, 0.4, 0.7); });
    m('meche', '#7a2433', 0, -0.1, 0.305, 0.75, 0.2, 0.25);
    g.userData.ailes = [-1, 1].map(s => { const a = os(s * 0.22, 0.04, -0.06, g); const q = mesh(geoAcc('aile'), toon('#5b3f8c', { brille: 0.3 }), 0, 0, 0, a); q.material.side = THREE.DoubleSide; q.scale.set(s, 1, 1);
      [[0.62, 0.52, 0.8], [0.78, -0.28, 0.85], [0.42, -0.34, 0.54]].forEach((p, k) => { const b = mesh(geoAcc('tige'), toon(N), s * p[0] / 2, 0.1 + p[1] / 2 - 0.05, 0.012, a); b.scale.set(1.2, p[2] * 2.6, 1.2); b.rotation.z = -s * Math.atan2(p[0], p[1] - 0.1); b.scale.y = Math.hypot(p[0], p[1] - 0.1) / 0.38; b.position.set(s * p[0] / 2, 0.1 + (p[1] - 0.1) / 2, 0.012); }); return a; });
    souder(g); g.visible = false; scene.add(g); return RESERVE.chauve = g;
  }
  function mainVampire() {
    if (RESERVE.mainV) return RESERVE.mainV;
    const g = new THREE.Group(), m = (k, col, y, a, b) => { const o = mesh(geoAcc(k), toon(col), 0, y, 0, g); o.scale.set(a, b, a); return o; };
    m('bras', '#1b1424', -0.1, 1.25, 1.7); m('poignet', '#fff', -0.02, 1.75, 1.3); m('poignet', '#b3122e', -0.08, 1.7, 1); m('main', '#e9e4f2', 0.09, 1.45, 1.4); const p = m('pouce', '#e9e4f2', 0.16, 1.5, 1.4); p.position.set(-0.12, 0.14, 0.05); p.rotation.z = 0.5;
    souder(g); g.visible = false; scene.add(g); return RESERVE.mainV = g;
  }
  const VA = { pose: 0.75, voile: 1.15, tour: 1.7, pouf: 2.35, prend: 3.35, part: 4.9, frole: 6.35, bout: 8.2, choc: 8.75, main: 10.0, fin: 10.45, retour: 16.2 };
  function trajetVampire(P0, tete) {                      // le vol de la chauve-souris, coupe aux pattes (heures en fraction de part → bout)
    return new THREE.CatmullRomCurve3([P0, V3(P0.x + 0.15, P0.y + 1.35, 4.2), V3(P0.x - 0.85, P0.y + 1.55, 4.4), V3(P0.x - 1.9, P0.y + 1.75, 4.5), tete, V3(tete.x - 0.5, tete.y + 0.95, 3.9), V3(P0.x - 1.6, P0.y + 1.8, 4.5), V3(P0.x + 1.0, P0.y + 1.65, 4.2), V3(P0.x + 1.0, P0.y + 1.9, 2.6), V3(P0.x - 0.45, P0.y + 1.55, 1.75)]);
  }
  NUMEROS.vampire = {
    duree: () => VA.fin,
    anime(q, G, c, tg, t) {
      if (fete && tg < VA.retour) tg = VA.retour + 1;      // l'écran final n'attend pas : il est déjà revenu saluer
      const H = c.fin.h, X = c.fin.x, Z = c.fin.z, hd = c.hd, vis = hd.userData.peau.material.uniforms.visage.value, chauve = chauveSouris(), mainV = mainVampire();
      if (!G.c) { G.c = c; plansGag(c); const T = V3(POD_HOTE[0] + 0.1, 4.5, POD_HOTE[1] + 0.15); G.sol = V3(X + 0.42, H, Z + 0.36); G.traj = trajetVampire(V3(G.sol.x, H + 1.35, G.sol.z), T);
        G.pans = [-1, 1].map(s => { const k = 'pan' + s; if (!RESERVE[k]) { RESERVE[k] = mesh(geoAcc('pan'), toon(s > 0 ? '#1b1424' : '#241a30', { brille: 0.4 }), 0, 0, 0, scene); RESERVE[k].material.side = THREE.DoubleSide; } return RESERVE[k]; }); }
      const ici = tg < VA.pouf + 0.24 || tg >= VA.retour + 0.24; c.guy.visible = ici; c.saute = 0; c.joie = 0; c.guy.position.y = 0; c.guy.rotation.set(0, 0, 0); c.guy.scale.set(1, 1, 1);
      cadrer(G, tg < VA.prend - 0.3 ? 'gagChapeau' : tg < VA.part - 0.2 ? 'gagJongle' : tg < VA.fin + 1.5 ? 'gagLarge' : tg < VA.fin + 5.2 ? 'gagHote' : 'podium', tg < VA.fin ? 4 : 5);
      G.pans.forEach(p => { p.visible = false; }); chauve.visible = mainV.visible = false;
      if (tg >= VA.retour) {                              // de retour sur sa marche, comme si de rien n'était
        if (!G.dit.retour) { dire1(G, 'retour', G.tard); if (!G.tard) fumee(V3(X, H + 1.2, Z), 2); }
        if (ici) { tenir(c, LEVE + Math.sin(t * 5) * 0.07, t); vis.y = 0.6; c.joie = 0.5; hd.rotation.set(-0.05, 0, 0.1 * Math.sin(t * 3)); } else coupeG.visible = false;
        if (ici) coupeG.visible = true; return;
      }
      if (tg < VA.pouf + 0.24) {                          // il la pose, un sourire à canines, la cape, la vrille
        const b = ease(tg / VA.pose), v = ease((tg - VA.voile) / 0.5), r = Math.max(0, Math.min(tg, VA.pouf) - VA.tour) / (VA.pouf - VA.tour);
        bras(c, 1, -0.75 * Math.sin(b * Math.PI * 0.5) * (1 - v), LEVE * (1 - b) + 0.3 * b - 0.2 * v, -0.35 * b * (1 - v)); bras(c, 0, -0.9 * Math.sin(v * Math.PI), -0.2 + 0.1 * v, -1.2 * Math.sin(v * Math.PI));
        c.guy.scale.y = 1 - 0.12 * Math.sin(Math.min(1, tg / VA.pose / 1.15) * Math.PI); hd.rotation.set(0.3 * Math.sin(b * Math.PI), 0.1, 0); vis.y = 0.45 * b * (1 - v); vis.x = 0.25 * v;
        c.guy.rotation.y = r * r * TOUR * 2; if (tg > VA.voile) dire1(G, 'geste', G.tard);
        if (coupeG.parent !== scene) scene.add(coupeG); c.guy.updateWorldMatrix(true, false);
        coupeG.position.copy(c.guy.localToWorld(mainCoupe(c, LEVE, vTmp))).lerp(G.sol, b); coupeG.position.z += Math.sin(b * Math.PI) * 0.25; coupeG.rotation.set(0, 0, -0.28 * (1 - b)); coupeG.scale.setScalar(S_COUPE);
        if (v > 0) G.pans.forEach((p, i) => { sur(p, c.guy); p.rotation.set(0, (i ? 1 : -1) * (2.3 - 1.62 * v), 0); const k = 0.96 + i * 0.03; p.scale.set(k, 0.55 + 0.45 * v, k); p.position.y = 0.02; });
      }
      if (tg < VA.pouf) return;
      if (!G.dit.pouf) { dire1(G, 'pouf', G.tard); if (!G.tard && tg < VA.pouf + 1) fumee(V3(X, H + 1.1, Z + 0.15), 2.2); }
      if (tg > VA.pouf + 0.7) dire1(G, 'numero', G.tard);
      if (coupeG.parent !== scene) scene.add(coupeG); coupeG.visible = true; coupeG.scale.setScalar(S_COUPE);
      const corps = chauve.position, ailes = chauve.userData.ailes, PEND = 1.32; let batt = 15, ecart = 0.75, rz = 0, ry = 0;
      if (tg < VA.bout) { sur(chauve, scene); chauve.scale.setScalar(1.25 * ease((tg - VA.pouf - 0.25) / 0.25) + 0.001); }
      if (tg < VA.prend) {                                // elle sort de la fumée, repère la coupe et descend dessus
        const e = ease((tg - VA.pouf - 0.75) / (VA.prend - VA.pouf - 0.75)), h = ease((tg - VA.pouf) / 0.6);
        corps.set(X - 0.1 + (G.sol.x - X + 0.1) * e, H + 1.3 + 1.05 * h * (1 - e) + (PEND - 1.3) * e + Math.sin(tg * 9) * 0.06, Z + 0.55 + (G.sol.z - Z - 0.55) * e); rz = Math.sin(tg * 6) * 0.12;
        coupeG.position.copy(G.sol); coupeG.rotation.set(0, 0, 0);
      } else if (tg < VA.part) {                          // hisse… et ho : elle la soulève d'un rien, deux fois, et la lâche presque
        const u = (tg - VA.prend) / (VA.part - VA.prend), f = Math.pow(Math.max(0, Math.sin(u * Math.PI * 3)), 0.8) * (u > 0.66 ? 0 : 0.2) + (u > 0.66 ? 0 : 0), w = Math.sin(tg * 38) * 0.035; batt = 34; ecart = 1.0; dire1(G, 'hisse', G.tard);
        corps.set(G.sol.x + w, H + PEND + f, G.sol.z); rz = w * 3; coupeG.position.set(G.sol.x + w * 0.6, H + f, G.sol.z); coupeG.rotation.set(0, 0, Math.sin(tg * 21) * 0.1 * (f > 0.02 ? 1 : 0.35));
      } else if (tg < VA.bout) {
        const e = (tg - VA.part) / (VA.bout - VA.part), e2 = e < 0.2 ? e * e * 2.5 : e * 1.125 - 0.125, d = V3(); batt = 26; G.traj.getPoint(Math.min(1, e2), corps); G.traj.getTangent(Math.min(1, e2), d);
        const agite = Math.sin(tg * 11) * 0.09; corps.y += agite; corps.x += Math.sin(tg * 7.3) * 0.08; rz = -d.x * 0.35 + Math.sin(tg * 13) * 0.12; ry = d.x * 0.5;
        const bal = -d.x * 0.5 + Math.sin(tg * 8) * 0.18; coupeG.position.set(corps.x + Math.sin(bal) * PEND, corps.y - Math.cos(bal) * PEND, corps.z); coupeG.rotation.set(0, 0, bal);
        const p = Math.exp(-Math.pow((tg - VA.frole) / 0.33, 2)); // Jean-Mi plonge sous la coupe
        const o = hostParts; o.body.position.y -= 0.42 * p; o.body.rotation.x += 0.5 * p; o.head.rotation.x += 0.35 * p; o.banane.rotation.x -= 0.5 * Math.exp(-Math.pow((tg - VA.frole - 0.25) / 0.3, 2)) * Math.cos(tg * 22); o.jambes.forEach(j => { j.scale.y = 1 - 0.3 * p; j.position.y -= 0.32 * p; });
        if (p > 0.5) dire1(G, 'frole', G.tard);
      } else if (tg < VA.choc) {                          // plus de forces : elle reste en l'air un instant… et tombe derrière
        const e = (tg - VA.bout) / (VA.choc - VA.bout), k = e < 0.35 ? 0 : (e - 0.35) / 0.65; G.traj.getPoint(1, corps); corps.y -= k * k * 4.4; corps.z = 1.75; rz = k * 3; batt = e < 0.35 ? 2 : 40; ecart = 1.2;
        sur(chauve, scene); chauve.scale.setScalar(1.25); coupeG.position.set(corps.x, corps.y - PEND, corps.z); coupeG.rotation.set(0, 0, -k * 2); dire1(G, 'chute', G.tard);
      } else {
        if (!G.dit.tombe) { dire1(G, 'tombe', G.tard); if (!G.tard) { fumee(V3(X, H + 0.15, 1.95), 1.5); etincelles(V3(X, H + 0.5, 2.1)); } }
        coupeG.visible = false;
        if (tg > VA.main) {                               // … une main, puis la coupe, bien haut
          const e = (tg - VA.main) / 0.45, u = ease(e) + Math.sin(Math.min(1, e) * Math.PI) * 0.18, bal = tg > VA.fin ? Math.sin(t * 6) * 0.14 : 0; sur(mainV, scene); coupeG.visible = true;
          mainV.position.set(X, H - 0.95 + 1.5 * u, 2.12); mainV.rotation.set(0, 0, bal); mainV.scale.setScalar(1.5); mainV.updateMatrixWorld(true);
          coupeG.position.copy(mainV.localToWorld(vTmp.set(0, 0.13, 0))); coupeG.rotation.set(0, 0, bal); coupeG.scale.setScalar(S_COUPE * 1.05);
        }
        if (tg >= VA.fin) { if (!G.fete) { G.fete = true; if (!G.tard) feter(c); } dire1(G, 'fin', G.tard); }
        animerEtincelles(); return;
      }
      const b = Math.sin(tg * batt); ailes.forEach((a, i) => { const s = i ? 1 : -1; a.rotation.set(0, -s * 0.25 - s * b * 0.25, s * (0.12 + b * ecart * 0.75)); });
      chauve.rotation.set(0, ry, rz);
      sur(couronneG, chauve); couronneG.position.set(0, 0.3, 0); couronneG.rotation.set(0, 0, 0.16); couronneG.scale.setScalar(0.72);   // elle a gardé la couronne
    },
    ranger(G) { const c = G.c; if (!c) return; c.guy.visible = true; c.guy.rotation.y = 0; if (hostParts.jambes) hostParts.jambes.forEach(j => { j.scale.y = 1; }); if (RESERVE.chauve && couronneG.parent === RESERVE.chauve) couronner(c, 1); },
  };
  // ══════ fin Le Vampire ══════

  // ══════ 30 Le Robot ══════
  // {genre: 'robot'}  Il scanne la coupe, l'avale par la trappe de son ventre… et surchauffe (la tête tourne, la vapeur sort par les oreilles).
  // La trappe saute : une rafale de petites coupes, pour chacun et pour le public, comme une machine à sous ; la vraie sort la dernière.
  // P.surGag : 'geste' (il la scanne), 'avale', 'numero' (il chauffe), 'trappe', 'tir' (chaque petite coupe), 'attrape', 'fin'.
  Object.assign(GEOS, {
    teteRobot: () => boite(0.8, 0.7, 0.74, 0.1), ecranRobot: () => boite(0.62, 0.48, 0.06, 0.09), plaqueRobot: () => new THREE.CylinderGeometry(0.13, 0.16, 0.06, 14),
    oeilRobot: () => new THREE.CylinderGeometry(0.075, 0.075, 0.02, 18).rotateX(Math.PI / 2).scale(1, 1.25, 1), boucheRobot: () => boite(0.26, 0.13, 0.02, 0.04),
    torseRobot: () => boite(0.88, 0.92, 0.75, 0.12), trappe: () => boite(0.46, 0.36, 0.05, 0.05), fondTrappe: () => boite(0.4, 0.3, 0.03, 0.04), poignee: () => boite(0.16, 0.035, 0.03, 0.012),
    rayon: () => new THREE.ConeGeometry(1, 1, 20, 1, true).translate(0, -0.5, 0), vapeur: () => new THREE.SphereGeometry(0.16, 10, 8),
  });
  MEMBRES[30] = { manche: '#aeb7c6', gant: '#5d6780', jambe: '#6d7890', soulier: '#5d6780' };
  COSTUMES[30] = (m, clair, tronc, col) => {
    m('torseRobot', '#c3cbd8', 0, 0.91, 0, 1, 1, 1, { brille: 1 }); m('rouleau', '#8b95a8', 0, 1.4, 0, 0.62).rotation.x = DEMI;
    [-1, 1].forEach(s => { m('chignon', col, s * 0.44, 1.35, 0.04, 0.9, 0.82, 0.95, { brille: 0.7 }); [1.29, 0.52].forEach(y => m('boucle', '#7d8799', s * 0.36, y, 0.365, 0.8)); });
    m('fondTrappe', '#2a0f1e', 0, 0.72, 0.368);
    const U = tronc.userData, tr = U.trappe = os(-0.22, 0.72, 0.392, tronc), sur0 = (g, k, c, x, y, z, a, b, d, ex) => { const o = mesh(geoAcc(k), toon(c, ex), x, y, z, g); if (a) o.scale.set(a, b, d); return o; };
    sur0(tr, 'trappe', col, 0.22, 0, 0, 1, 1, 1, { brille: 0.8 }); sur0(tr, 'poignee', '#fff', 0.3, 0, 0.045, 1, 1, 1);
    U.voyants = [0, 1].map(n => { const g = os(0, 0, 0, tronc); [-1, 1].forEach(s => [1.17, 1.04, 0.91].forEach((y, k) => { if ((k + (s > 0)) % 2 === n) sur0(g, 'bouton', ['#ff3d5a', '#ffd23f', '#3dff8b'][k], s * 0.32, y, 0.378, 0.85, 0.85, 0.6, { emissiveIntensity: 1 }); })); return g; });
    [-1, 1].forEach(s => [1.17, 1.04, 0.91].forEach(y => m('bouton', '#5d6780', s * 0.32, y, 0.37, 0.8, 0.8, 0.5)));
  };
  const R0 = { voit: 0.45, mange: 2.35, clac: 3.25, chauffe: 3.9, boum: 6.3, rafale: 2.7, sort: 9.3, fin: 9.95 };
  const mainBras = (x, z, v) => { const a = -Math.cos(z) * 0.56; return v.set(0.4 + Math.sin(z) * 0.56, 1.38 + a * Math.cos(x), 0.05 + a * Math.sin(x)); };   // la main droite, le bras tendu tourné de (x, z)
  function vapeurs(c, force, dt0, sources) {              // de petits nuages ronds qui montent ; force 0..1 ; tout vient de l'heure
    for (let k = 0; k < 14; k++) {
      const o = RESERVE['vapeur' + k] || (RESERVE['vapeur' + k] = mesh(geoAcc('vapeur'), toon(k % 3 ? '#f3f0fa' : '#cfc8de', { emissiveIntensity: 0.35 }), 0, 0, 0, scene)), u = (dt0 * 1.25 + k / 14) % 1, ne = dt0 - u / 1.25, S = sources[k % sources.length];
      if (ne < 0 || force <= 0) { o.visible = false; continue; }
      sur(o, c.guy); o.position.set(S[0] + S[3] * u * 0.75 + Math.sin(k * 2.4 + u * 4) * 0.07, S[1] + u * (0.35 + 0.5 * S[4]), S[2] + Math.cos(k * 1.7) * 0.1); o.scale.setScalar(Math.max(0.01, force * (0.45 + 1.25 * u) * (u > 0.7 ? (1 - u) / 0.3 : 1)));
    }
  }
  NUMEROS.robot = {
    duree: () => R0.fin,
    anime(q, G, c, tg, t) {
      const hd = c.hd, vis = hd.userData.peau.material.uniforms.visage.value, U = c.tronc.userData, guy = c.guy, alerte = hd.userData.alerte; if (!U.trappe) return;
      if (!G.c) { G.c = c; plansGag(c); G.gens = Object.keys(tribune).slice(0, 14); G.pour = recevants(q).concat(G.gens); G.n = G.pour.length + 24; G.ordre = [];
        for (let i = 0, a = 0, b = 0; i < G.n; i++) G.ordre.push(a < G.pour.length && (i % 2 || b >= 24) ? { id: G.pour[a++] } : { pluie: b++ }); }
      cadrer(G, tg < R0.boum - 0.05 ? 'gagChapeau' : tg < R0.fin + 1.4 ? 'gagLarge' : tg < R0.fin + 5.6 ? 'gagHote' : 'podium', tg < R0.boum + 1 ? 6 : 5);
      const chauffe = ease((tg - R0.chauffe) / 1.9) * (tg < R0.boum ? 1 : 0), tir = tg > R0.boum && tg < R0.boum + R0.rafale, trem = chauffe * 0.05 + (tir ? 0.035 : 0);
      c.saute = 0; c.joie = tg > R0.fin ? 1 : 0; vis.x = 0; vis.y = 0; vis.z = 0; guy.position.y = tir ? Math.abs(Math.sin(tg * 29)) * 0.06 : 0; guy.rotation.z = Math.sin(tg * 61) * trem; guy.scale.set(1, 1, 1); hd.rotation.set(0, 0, 0);
      bras(c, 0, 0, -0.2, -0.15); bras(c, 1, 0, 0.2, -0.15);
      // les voyants et les yeux
      const cad = tg < R0.chauffe ? 1.5 : tir ? 14 : tg < R0.boum ? 3 + 9 * chauffe : 3, un = Math.floor(tg * cad) % 2; U.voyants[0].visible = !un; U.voyants[1].visible = !!un; alerte.visible = tg > R0.chauffe + 0.9 && tg < R0.boum + 0.25;
      // la trappe : elle s'ouvre, avale, claque ; elle saute pour la rafale
      const o1 = ease((tg - (R0.mange - 0.3)) / 0.25) * (1 - ease((tg - R0.clac + 0.12) / 0.12)), o2 = ease((tg - R0.boum) / 0.1) * (1 - ease((tg - R0.fin - 0.4) / 0.3));
      U.trappe.rotation.y = -2.1 * o1 - (2.1 + (tir ? Math.sin(tg * 40) * 0.2 : 0)) * o2 - (chauffe > 0.4 && Math.sin(tg * 23) > 0.3 ? 0.35 * chauffe : 0);
      const rayon = RESERVE.rayon || (RESERVE.rayon = mesh(geoAcc('rayon'), new THREE.MeshBasicMaterial({ color: '#39f0ff', transparent: true, opacity: 0.62, depthWrite: false, side: THREE.DoubleSide }), 0, 0, 0, scene)); rayon.visible = false; rayon.castShadow = false;
      if (tg < R0.clac) {
        const a = ease(tg / 0.4), b = ease((tg - R0.mange) / 0.35), d = ease((tg - R0.mange - 0.35) / 0.4), X = -0.75 * a - 0.35 * b, Z = 2.85 - 1.75 * a - 1.45 * b;
        bras(c, 1, X, Z, 0); if (a >= 1 && d <= 0) hd.rotation.set(0.12, 0.62 * (1 - b), 0); else hd.rotation.y = 0.62 * a * (1 - b); if (d > 0) hd.rotation.x = 0.3;
        mainBras(X, Z, coupeG.position); coupeG.rotation.set(0, 0, -0.28 * (1 - a)); coupeG.scale.setScalar(S_COUPE); if (coupeG.parent !== guy) guy.add(coupeG); coupeG.visible = true;
        if (b > 0) { const p = coupeG.position; vTmp2.set(0, 0.62, 0.85); p.lerp(vTmp2, b); coupeG.rotation.x = -DEMI * 0.9 * b; if (d > 0) { p.z = 0.85 - 0.75 * d; p.y = 0.62 + 0.08 * d; coupeG.scale.setScalar(S_COUPE * (1 - 0.72 * d)); if (d >= 1) coupeG.visible = false; } }
        if (tg > R0.voit && b <= 0) {                     // le rayon balaie la coupe de haut en bas, deux fois
          dire1(G, 'geste', G.tard); const y = 0.45 + Math.cos((tg - R0.voit) * 6.6) * 0.38; vTmp.copy(coupeG.position); vTmp.y += y; sur(rayon, guy); rayon.position.set(0.24, 1.9, 0.33); vTmp.sub(rayon.position); const l = vTmp.length(); rayon.quaternion.setFromUnitVectors(BAS, vTmp.normalize()); rayon.scale.set(0.26, l * 1.12, 0.06); vis.x = 0.25;
        }
        vis.y = b > 0 ? 0.8 * (1 - d) : 0; if (d > 0.5) dire1(G, 'avale', G.tard);
      } else if (tg < R0.chauffe) {                       // miam : il se tapote le ventre, les yeux fermés
        const e = tg - R0.clac; coupeG.visible = false; bras(c, 1, -0.75, -0.45 + Math.sin(e * 20) * 0.1, -0.75); vis.x = 1; hd.rotation.set(-0.1, 0, Math.sin(e * 10) * 0.08); const g = Math.sin(Math.min(1, e / 0.35) * Math.PI) * 0.09; guy.scale.set(1 + g, 1 - g * 0.6, 1 + g);
      } else if (tg < R0.boum) {                          // il chauffe : la tête tourne de plus en plus vite, il gonfle, la vapeur sort par les oreilles
        const e = tg - R0.chauffe, w = Math.max(0, e - 0.6); coupeG.visible = false; if (e > 0.3) dire1(G, 'numero', G.tard);
        hd.rotation.set(0, e < 0.6 ? Math.sin(e * 30) * 0.25 : w * w * 5.2, Math.sin(tg * 47) * 0.07 * chauffe); hd.position.y = 1.85 + 0.12 * chauffe * Math.abs(Math.sin(tg * 19)); vis.y = 0.5 + 0.5 * Math.sin(tg * 25);
        const g = chauffe * 0.13; guy.scale.set(1 + g, 1 - g * 0.25, 1 + g); [0, 1].forEach(i => bras(c, i, Math.sin(tg * 21 + i * 3) * 0.5 * chauffe, (i ? 1 : -1) * (0.2 + 1.1 * chauffe), Math.sin(tg * 26 + i) * 0.6 * chauffe));
      } else {
        const p = ease((tg - R0.boum) / 0.2); if (tir) { vis.y = 0.95; hd.rotation.set(-0.22, Math.sin(tg * 5) * 0.3, Math.sin(tg * 33) * 0.06); guy.rotation.x = -0.1 * p; [0, 1].forEach(i => bras(c, i, Math.sin(tg * 14 + i * 3) * 0.25, (i ? 1 : -1) * (1.9 + 0.3 * Math.sin(tg * 14)), -0.3)); }
      }
      if (tg >= R0.boum || tg < R0.chauffe) hd.position.y = 1.85; if (!tir) guy.rotation.x = 0;
      const vap = tg > R0.chauffe + 0.5 ? (tg < R0.boum + 0.4 ? 0.35 + 0.65 * chauffe + (tir ? 0.6 : 0) : Math.max(0, 0.75 - (tg - R0.boum - 0.4) * 0.16)) : 0; vapeurs(c, vap, tg - R0.chauffe - 0.5, [[-0.5, 1.88, 0, -1, 0.5], [0.5, 1.88, 0, 1, 0.5], [0, 2.3, -0.1, 0.1, 1.3]]);
      if (tg > R0.boum) dire1(G, 'trappe', G.tard);
      // la rafale
      guy.updateWorldMatrix(true, false); const bouche = guy.localToWorld(V3(0, 0.72, 0.5));
      G.ordre.forEach((o, i) => {
        const k = coupeBis('r' + i), t0 = R0.boum + 0.1 + R0.rafale * i / G.n, d = o.id !== undefined && candidats[o.id], g = o.id !== undefined && !d && tribune[o.id], pub = o.pluie !== undefined && o.pluie % 3 === 0, e = (tg - t0) / (pub ? 0.85 : 0.95);
        if (e < 0) { k.visible = false; return; } if (!G.dit['r' + i]) { G.dit['r' + i] = true; if (!G.tard && P.surGag && i % 2 === 0) P.surGag('tir'); }
        const but = V3(), h1 = hasard(i * 3 + 1), h2 = hasard(i * 7 + 2); let S = 0.62;
        if (d) { d.guy.updateWorldMatrix(true, false); d.guy.localToWorld(mainCoupe(d, LEVE, but)); } else if (g) but.set(g.g.position.x, g.g.position.y + 1.28, g.g.position.z);
        else if (pub) but.set(PLANS.gagLarge.pos[0] + (h1 - 0.5) * 5, PLANS.gagLarge.pos[1] - 0.6 - h2 * 1.6, PLANS.gagLarge.pos[2] - 1.2);
        else { but.set(POD.x - 3.1 + ((o.pluie * 0.381) % 1) * 7.2, 0.13, POD.z + 1.5 + h2 * 1.9); }
        if (e >= 1) {
          if (d) { garder(d, k, t); k.scale.setScalar(0.78); if (!G.dit['p' + i]) { G.dit['p' + i] = true; if (!G.tard) { d.saute = temps + 1.5; if (P.surGag) P.surGag('attrape'); } } return; }
          if (pub) { k.visible = false; return; }
          sur(k, scene); k.position.copy(but); k.scale.setScalar(S); if (g) { k.rotation.set(0, 0, Math.sin(t * 5 + i) * 0.12); if (!G.dit['p' + i]) { G.dit['p' + i] = true; if (!G.tard) g.saute = temps + 1.5; } return; }
          const b = Math.min(1, (e - 1) / 0.45); k.position.y += Math.sin(b * Math.PI) * 0.45; k.position.x += (h1 - 0.5) * 0.7 * b; k.rotation.set(DEMI * (0.2 + b * 0.8), 0, h1 * 6 + b * 3); return;                      // elle rebondit et reste par terre
        }
        if (d) { d.bras[1].rotation.set(0, 0, 1.4 + 1.45 * ease(e)); droit(d.bras[1]); }
        sur(k, scene); if (!G['b' + i]) G['b' + i] = bouche.clone(); arc(k, G['b' + i], but, e, pub ? 1.6 : 1.5 + h1); k.rotation.set(e * 7, 0, -(1 - e) * TOUR); k.scale.setScalar(S * (0.5 + 0.5 * Math.min(1, e * 4)));
      });
      // … et la vraie, la dernière, qui retombe dans sa main
      if (tg >= R0.boum + R0.rafale) {
        const e = (tg - R0.sort) / (R0.fin - R0.sort - 0.05); coupeG.visible = e > 0;
        if (e <= 0) { const w = tg - R0.boum - R0.rafale; hd.rotation.set(0.35, 0, 0); vis.y = 0; vis.x = w % 0.3 < 0.12 ? 1 : 0; bras(c, 1, -0.9, -0.3, -0.8); if (w > 0.15) guy.position.y = Math.abs(Math.sin(w * 16)) * 0.05; }   // hoquet… il en reste une
        else if (e < 1) { const v = mainCoupe(c, LEVE, V3()); if (coupeG.parent !== guy) guy.add(coupeG); vTmp.set(0, 0.72, 0.5); arc(coupeG, vTmp, v, e, 1.5); coupeG.rotation.set(0, 0, -0.28 - (1 - e) * TOUR); coupeG.scale.setScalar(S_COUPE * (0.4 + 0.6 * ease(e * 2))); bras(c, 1, 0, 1 + 1.85 * ease(e * 1.5), 0); hd.rotation.set(-0.3, 0.3, 0); vis.y = 1; dire1(G, 'pouf', G.tard); }
        else { tenir(c, LEVE + Math.sin(t * 5) * 0.07, t); bras(c, 0, 0, -2.5 - Math.sin(t * 9) * 0.2, -0.2); vis.y = 0.7 + 0.2 * Math.sin(t * 8); hd.rotation.set(-0.08, 0, Math.sin(t * 4) * 0.07); if (!G.fete) { G.fete = true; if (!G.tard) feter(c); } dire1(G, 'fin', G.tard); }
      }
    },
    ranger(G) {
      const c = G.c; coupeG.visible = true; if (!c) return; const U = c.tronc.userData; c.hd.position.y = 1.85; c.guy.rotation.x = c.guy.rotation.z = 0; c.guy.position.y = 0; c.guy.scale.set(1, 1, 1);
      if (U.trappe) { U.trappe.rotation.y = 0; U.voyants.forEach(v => { v.visible = true; }); } if (c.hd.userData.alerte) c.hd.userData.alerte.visible = false;
    },
  };
  // ══════ fin Le Robot ══════

  // ══════ 31 Le Pirate ══════
  // Un perroquet sur l'épaule gauche. Il gagne : il met la coupe sous clé dans son coffre… et le perroquet lui vole la clé. Course
  // autour du plateau (devant les autres, derrière Jean-Mi), puis l'oiseau se pose sur la moumoute, la clé au bec, et y reste.
  // Événements : 'coffre' (il tombe du ciel), 'clac' (le couvercle), 'cle' (elle tourne), 'vol' (« krôa ! »), 'saut', 'cogne'.
  COSTUMES[AV_P] = (m, clair, tronc) => {
    m('cote', '#fff', 0, 1.2, 0.2, 0.55, 0.9, 0.56); [1.4, 1.3, 1.2].forEach((y, k) => m('meche', '#fff', 0, y, 0.33 + k * 0.03, 1.25 - k * 0.15, 0.55, 0.6));      // le jabot
    const b = m('bande2', '#4a2413', 0, 0.78, 0, 1.03, 1.45, 0.94); b.material.side = THREE.DoubleSide; const o = m('cadre', '#ffd23f', 0, 0.78, 0.405, 0.95, 0.95, 0.8, { brille: 1 }); o.rotation.z = Math.PI / 4;
const mt = m('manteau', '#28407a', 0, 0, 0, 1, 1, 0.94, { brille: 0.3 }); mt.material.side = THREE.DoubleSide; [-1, 1].forEach(q => [1.24, 1.04, 0.84, 0.64].forEach(y => m('bouton', '#ffd23f', q * (0.335 + (1.24 - y) * 0.06), y, 0.29 + (1.24 - y) * 0.09, 0.8, 0.8, 0.6, { brille: 1 })));   // le grand manteau, ouvert devant
    const g = os(-0.56, 1.5, 0.02, tronc); tronc.userData.perroquet = g; g.rotation.y = 0.25;
    const piece = q => (k, col, x, y, z, a, h, d) => { const f = mesh(geoAcc(k), toon(col, { brille: 0.35 }), x, y, z, q); f.scale.set(a, h, d); return f; };
    plumage(piece(g)); g.userData.ailes = [-1, 1].map(q => { const l = os(q * 0.13, 0.31, -0.01, g); aileronPerroquet(piece(l), q); return l; });
  };
  const battre = (g, z) => g.userData.ailes.forEach((l, i) => { l.rotation.z = (i ? 1 : -1) * z; });
  function perroquetPose(c, t) {                          // sur l'épaule : il se dandine ; si le bras se lève, il volette au-dessus
    const g = c.tronc.userData.perroquet; if (g.parent !== c.tronc) return;
    const h = Math.max(0, Math.min(1, (-c.bras[0].rotation.z - 1.0) / 0.8)); g.userData.h = (g.userData.h || 0) + (h - (g.userData.h || 0)) * 0.15; const v = g.userData.h;
    g.position.set(-0.56 - v * 0.12, 1.5 + v * (0.62 + Math.sin(t * 6) * 0.06), 0.02); g.rotation.set(0, 0.25 + Math.sin(t * 0.9 + c.ph) * 0.3, Math.sin(t * 2.3 + c.ph) * 0.07); battre(g, v > 0.05 ? v * (1.35 + Math.sin(t * 30) * 0.8) : Math.max(0, Math.sin(t * 1.1 + c.ph) - 0.93) * 9);
  }
  function construireCoffre() {
    if (RESERVE.coffre) return RESERVE.coffre;
    const g = new THREE.Group(), B = '#8a4a20', O = '#ffd23f', or = { brille: 1 }, m = (k, col, x, y, z, p, ex) => mesh(geoAcc(k), toon(col, ex), x, y, z, p || g);
    m('coffre', B, 0, 0.22, 0); m('dessous', '#2a1208', 0, 0.436, 0); [[-0.26, 0.05], [0.02, 0.1], [0.28, 0.02], [0.14, -0.12], [-0.14, -0.1]].forEach(q => m('gros', O, q[0], 0.43, q[1], g, or).scale.set(1.3, 0.5, 1.1)); [-0.36, 0.36].forEach(x => m('ferrure', O, x, 0.225, 0, g, or));
    const l = os(0, 0.44, -0.28, g); g.userData.couvercle = l; m('dessous', '#5a2c12', 0, 0.005, 0.28, l); m('couvercle', '#a35a28', 0, 0, 0.28, l).rotation.set(0, 0, DEMI); [-0.36, 0.36].forEach(x => { m('arcFer', O, x, 0, 0.28, l, or).rotation.set(0, 0, DEMI); });
    const s = m('ecouteur', O, 0, 0.4, 0.285, g, or); s.rotation.x = DEMI; s.scale.set(0.95, 0.5, 1.15); m('boucle', '#241a33', 0, 0.42, 0.315).scale.setScalar(0.9); m('barre', '#241a33', 0, 0.375, 0.312).scale.set(1, 0.6, 1);
    souder(g); scene.add(g); return RESERVE.coffre = g;
  }
  OBJETS.cle = m => { const O = '#ffd23f', b = { brille: 1 }; m('anneauCle', O, 0, 0.3, 0, 1, 1, 1, b); m('manche', O, 0, 0.04, 0, 0.75, 0.68, 0.75, b); m('barre', O, 0.05, -0.12, 0, 3.6, 0.42, 2, b); m('barre', O, 0.045, -0.02, 0, 3, 0.36, 2, b); };   // origine : au milieu ; l'anneau en haut
  const T_PIR = { coffre: 0.75, pose: 1.25, ferme: 2.15, cle: 2.55, brandit: 3.35, vol: 4.05, saute: 4.75, court: 5.35 };
  function trajetPirate(q) {                              // le chemin de la course, et l'heure de chaque moment
    const n = Math.min(8, PD.ids.filter(i => candidats[i]).length), R = n > 3 ? Math.min(5.2, POD.x + 3.15 + (n - 4) * 1.25) : 2.9, z = POD.z, H = POD_HOTE;
    const C = new THREE.CatmullRomCurve3([[POD.x, z + 1.75], [(POD.x + R) / 2, z + 1.7], [R, z + 2.1], [R + 0.2, z + 3.0], [R - 1.2, z + 3.45], [-1.2, z + 3.0], [H[0] - 0.1, z + 2.1], [H[0] - 1.25, z + 0.6], [H[0] - 0.6, z - 1.15], [H[0] + 0.75, z - 1.1], [H[0] + 1.3, z + 0.3], [H[0] + 0.95, z + 1.35]].map(p => V3(p[0], 0, p[1])));
    const L = C.getLength(), d = L / 4.5, fin = T_PIR.court + d + 0.55; return { C, L, d, arrive: T_PIR.court + d, fin, renonce: fin + 2.6, remonte: fin + 4.4 };
  }
  const surTete = v => { host.updateMatrixWorld(true); return hostParts.head.localToWorld(v.set(0.02, 0.93, 0.2)); };
  NUMEROS.pirate = {
    duree: q => trajetPirate(q).fin,
    anime(q, G, c, tg, t) {
      const pq = c.tronc.userData.perroquet, hd = c.hd, vis = hd.userData.peau.material.uniforms.visage.value;
      if (!G.T) {
        G.T = trajetPirate(q); G.c = c; G.x = c.fin.x; G.h = c.fin.h; G.z = c.fin.z; plansGag(c); G.co = construireCoffre(); G.cle = objet('cle');
        PLANS.gagCoffre = { pos: [G.x - 0.5, G.h + 2.7, POD.z + 5.4], look: [G.x, G.h + 1.25, POD.z] };
        if (!c.pieds) { c.pieds = []; deuxPieds(c, false, c.guy); } c.pieds.forEach(p => { p.visible = false; });
      }
      const T = G.T, co = G.co, cle = G.cle, l = co.userData.couvercle, bruit = (quoi, h) => { if (tg >= h) dire1(G, quoi, G.tard || tg > h + 1); };
      cadrer(G, tg < 0.5 ? 'gagJongle' : tg < T_PIR.vol + 0.35 ? 'gagCoffre' : tg < T.fin + 0.4 ? 'gagLarge' : tg < T.fin + 5.2 ? 'gagHote' : 'podium', tg > T.fin ? 5 : 4);
      c.saute = 0; c.joie = 0; c.guy.position.y = 0; c.guy.rotation.set(0, 0, 0); c.guy.scale.set(1, 1, 1); hd.rotation.set(0, 0, 0); vis.y = 0;
      const recul = ease((tg - 0.45) / 0.3) * 0.33, main = V3(), S = 1.1;
      // le coffre tombe du ciel, s'ouvre, avale la coupe, se referme
      const tombe = Math.min(1, Math.max(0, (tg - 0.45) / (T_PIR.coffre - 0.45))), r = tg - T_PIR.coffre;
      sur(co, scene); co.visible = tg > 0.45; co.position.set(G.x, G.h + (1 - tombe * tombe) * 5 + (r > 0 ? Math.abs(Math.sin(r * 10)) * 0.22 * Math.exp(-r * 6) : 0), G.z + 0.42); co.rotation.set(0, 0, r > 0 ? Math.sin(r * 22) * 0.07 * Math.exp(-r * 6) : 0); co.scale.set(1, 1, 1);
      const ouvre = ease((r - 0.05) / 0.25) * (1 - Math.pow(Math.min(1, Math.max(0, (tg - T_PIR.ferme + 0.15) / 0.15)), 2)); l.rotation.x = -1.95 * ouvre;
      if (tg > 0.45) bruit('geste', 0.45); bruit('coffre', T_PIR.coffre); bruit('clac', T_PIR.ferme); bruit('cle', T_PIR.cle + 0.3); bruit('numero', T_PIR.brandit + 0.05); bruit('vol', T_PIR.vol);
      if (tg < T_PIR.ferme) {
        const v = ease((tg - T_PIR.pose) / 0.55); sur(coupeG, c.guy);
        c.g.position.z = G.z + 0.75 - recul;
        const th = LEVE - ease((tg - 0.1) / 0.4) * 0.5 * (1 - v) - v * 1.9; c.bras[1].rotation.set(-1.0 * v, 0, th * (1 - 0.6 * v)); if (v) c.bras[1].userData.coude.rotation.set(-0.35 * v, 0, 0); else droit(c.bras[1]);
        mainCoupe(c, th, coupeG.position); coupeG.position.lerp(vTmp.set(0, 0.08, 0.42 + recul), v); coupeG.position.y += Math.sin(v * Math.PI) * 0.45; coupeG.rotation.set(0, 0, -0.28 * (1 - v)); coupeG.scale.setScalar(S_COUPE - 0.35 * v);
        if (tg < T_PIR.pose) { hd.rotation.y = 0.55 * Math.sin(Math.min(1, tg / 1.2) * TOUR); if (tg > 0.5 && tg < 1.1) hd.rotation.set(-0.2, 0.15, 0); } else hd.rotation.x = 0.3 * v;   // personne ne regarde ?…
        if (tg < 0.45) { bras(c, 0, 0, -0.3, -0.2); }
      } else { coupeG.visible = false; c.g.position.z = G.z + 0.75 - recul; }
      // la clé : sortie, tournée dans la serrure, brandie
      cle.visible = false;
      if (tg >= T_PIR.ferme && tg < T_PIR.vol + 0.12) {
        const a = ease((tg - T_PIR.ferme - 0.1) / 0.3), b = ease((tg - T_PIR.brandit + 0.15) / 0.3), tourne = Math.max(0, Math.min(1, (tg - T_PIR.cle - 0.15) / 0.55));
        bras(c, 0, -0.55 * a * (1 - b), -0.3 - 0.6 * b, -0.9 * a * (1 - b) - 0.9 * b); hd.rotation.x = 0.32 * a * (1 - b) - 0.05 * b; vis.y = b * 0.85;
        const th = 0.35 + 2.3 * b; if (b > 0) { c.bras[1].rotation.set(-0.95 * a * (1 - b), 0, th * b + 0.05); c.bras[1].userData.coude.rotation.set(-0.4 * (1 - b), 0, 0); } else bras(c, 1, -0.95 * a, -0.1, -0.5 * a);
        c.guy.rotation.x = 0.16 * a * (1 - b); c.guy.updateWorldMatrix(true, false); c.guy.localToWorld(mainCoupe(c, th, main)); main.y += 0.3;
        sur(cle, scene); cle.visible = a > 0; cle.scale.setScalar(S * (0.3 + 0.7 * a)); vTmp.set(G.x, G.h + 0.42, G.z + 0.98);
        if (b < 1) { cle.position.copy(vTmp).lerp(main, b); cle.rotation.set(DEMI * (1 - b), tourne * TOUR * (1 - b), 0); cle.rotation.order = 'XYZ'; } else { cle.position.copy(main); cle.rotation.set(0, Math.sin(t * 5) * 0.5, 0); }
        G.main = main.clone();
      }
      // le perroquet
      if (tg >= T_PIR.vol - 0.55) {
        const P0 = V3(G.x - 0.5, G.h + 1.55, G.z - 0.1), M = V3(G.x + 0.62, G.h + 2.35, G.z), av = Math.max(0, tg - T_PIR.court) * 4.5 + 1.7, sP = Math.min(1, av / T.L);
        sur(pq, scene); let y = 0, e;
        if (tg < T_PIR.vol) { e = ease((tg - T_PIR.vol + 0.55) / 0.55); arc(pq, P0, M, e, 0.55); pq.rotation.set(0.25, DEMI * 0.8, 0); }
        else if (tg < T_PIR.court) { e = ease((tg - T_PIR.vol) / (T_PIR.court - T_PIR.vol)); vTmp2.copy(T.C.getPointAt(Math.min(1, 1.7 / T.L))).setY(2.35); arc(pq, M, vTmp2, e, 0.9); pq.rotation.set(0.2, 1.2 + e * 5.5, 0); }                   // un tour pour le narguer
        else {
          const u = T.C.getPointAt(sP), d = T.C.getTangentAt(sP), z = Math.max(0, tg - (T.fin - 0.6)) / 0.6; y = 2.35 + Math.sin(tg * 5) * 0.22;
          pq.position.set(u.x, y, u.z); pq.rotation.set(0.35, Math.atan2(d.x, d.z), Math.sin(tg * 2.6) * 0.25);
          if (z > 0) { e = ease(z); surTete(vTmp2); pq.position.lerp(vTmp2, e); pq.position.y += Math.sin(Math.min(1, z) * Math.PI) * 0.55; pq.rotation.x *= 1 - e; pq.rotation.z *= 1 - e; pq.rotation.y = 0.35 * e + pq.rotation.y * (1 - e); }
        }
        const pose = tg - T.fin; if (pose >= 0) { sur(pq, hostParts.head); pq.position.set(0.02, 0.93, 0.2); pq.rotation.set(0, 0.35 + Math.sin(t * 0.8) * 0.35, Math.sin(t * 2.6) * 0.09); battre(pq, Math.max(1.6 * Math.exp(-pose * 3), Math.max(0, Math.sin(t * 1.3) - 0.85) * 7)); }
        else battre(pq, 1.45 + Math.sin(t * 32) * 0.95);
        const dodu = 1.15 + 0.15 * ease((tg - T_PIR.vol) / 0.5); pq.scale.setScalar(dodu);
        if (tg >= T_PIR.vol) { sur(cle, pq); cle.scale.setScalar(0.82); cle.position.set(0.02, 0.36, 0.25); cle.rotation.set(0.1, 0, DEMI + Math.sin(t * 7) * 0.08); }
      }
      // le Pirate
      if (tg >= T_PIR.vol && tg < T_PIR.saute) {                    // hé ! ma clé !
        const e = ease((tg - T_PIR.vol) / 0.25); hd.rotation.set(-0.4 * e, tg < T_PIR.vol + 0.35 ? 0.4 : 0.7 * Math.sin((tg - T_PIR.vol) * 5), 0); vis.y = e; c.guy.position.y = Math.abs(Math.sin((tg - T_PIR.vol) * 9)) * 0.12;
        c.bras[1].rotation.set(0, 0, 2.65); droit(c.bras[1]); bras(c, 0, 0, -2.3 * e, -0.2);
      }
      const court = tg >= T_PIR.saute && tg < T.remonte + 0.7; c.jambes.visible = !court; c.pieds.forEach(p => { p.visible = court; }); c.hPod = court ? 0 : G.h;
      if (court) {
        const bat = Math.sin(tg * 15), allure = m => { c.pieds.forEach((p, i) => { p.rotation.x = m * (i ? bat : -bat) * 1.0; }); c.guy.position.y = m * Math.abs(bat) * 0.14; c.guy.rotation.x = 0.2 * m; c.guy.rotation.z = m * bat * 0.07; };
        const tendu = () => { const w = Math.sin(tg * 11) * 0.3; bras(c, 0, -2.1 + w, -0.25, -0.25); bras(c, 1, -2.1 - w, 0.25, -0.25); hd.rotation.x = -0.3; vis.y = 0.6 + 0.4 * Math.sin(tg * 9); };
        const A = V3(G.x, G.h, G.z - 0.33), B = T.C.getPointAt(0), F = T.C.getPointAt(1), cap = Math.atan2(POD_HOTE[0] - F.x, POD_HOTE[1] - F.z); let y = 0, p;
        if (tg < T_PIR.court) { const e = (tg - T_PIR.saute) / (T_PIR.court - T_PIR.saute); p = A.lerp(B, e); y = G.h * (1 - ease(e)) + Math.sin(e * Math.PI) * 1.15; c.guy.rotation.y = 1.0 * e; allure(0.7); tendu(); }
        else if (tg < T.arrive) { const e = ((tg - T_PIR.court) / T.d), u = T.C.getTangentAt(e); p = T.C.getPointAt(e); allure(1); c.guy.rotation.y = Math.atan2(u.x, u.z); tendu(); }
        else if (tg < T.renonce) {                          // il saute, il saute… trop haut
          const f = tg - T.arrive, s = Math.max(0, Math.sin(f * 7.5)); p = F; y = s * 0.55; c.guy.rotation.y = cap; tendu(); c.guy.scale.set(1, 1 + (s ? 0.05 : -0.08 * Math.abs(Math.sin(f * 7.5))), 1); [0, 1, 2].forEach(k => bruit('saut' + k, T.arrive + k * 0.84));
        } else if (tg < T.remonte) {                        // tant pis : il rentre, tête basse
          const e = (tg - T.renonce) / (T.remonte - T.renonce); p = F.lerp(B, ease(e)); allure(0.45); c.guy.rotation.y = Math.atan2(B.x - POD_HOTE[0], B.z - POD_HOTE[1]) * Math.min(1, e * 6) + cap * (1 - Math.min(1, e * 6)); hd.rotation.x = 0.4; bras(c, 0, 0.1, -0.1, -0.1); bras(c, 1, 0.1, 0.1, -0.1);
        } else { const e = (tg - T.remonte) / 0.7; p = B.lerp(A, e); y = G.h * ease(e) + Math.sin(e * Math.PI) * 0.8; c.guy.rotation.y = Math.PI * (1 - ease((e - 0.4) / 0.6)); allure(0.4); }
        c.g.position.set(p.x, y, p.z + 0.75); if (tg < T.arrive || tg > T.renonce) ombre(p.x, 0, p.z, 1.0, 0.85);
      } else if (tg >= T.remonte + 0.7) {                   // de retour derrière son coffre… fermé à clé : il tire, il tire
        c.g.position.set(G.x, G.h, G.z + 0.42); const u = (tg - T.remonte - 0.7) % 4.2; vis.y = 0;
        if (u < 2.1) { const f = Math.sin(u * 13) * Math.min(1, u * 3); c.guy.rotation.x = 0.28; bras(c, 0, -0.85, -0.02, -0.35); bras(c, 1, -0.85, 0.02, -0.35); c.guy.position.y = Math.abs(f) * 0.05; hd.rotation.set(-0.15, 0, f * 0.12); vis.x = Math.max(vis.x, 0.75); co.position.y += Math.abs(f) * 0.05; co.rotation.z = f * 0.05; if (u < 0.1) G.dit.cogne = false; else dire1(G, 'cogne', G.tard); }
        else { bras(c, 0, 0, -0.75, -1.9); bras(c, 1, 0, 0.75, -1.9); hd.rotation.set(0.05, -0.5, 0.12); }                                                                    // … puis il fusille l'oiseau du regard
      }
      if (tg >= T.fin) dire1(G, 'fin', G.tard);
      // Jean-Mi le suit des yeux ; l'oiseau sur la tête, il lève les siens
      if (tg > T_PIR.vol && tg < T.fin && tg > 1) { const dx = pq.position.x - host.position.x, dz = pq.position.z - host.position.z; let a = Math.atan2(dx, dz) - host.rotation.y; if (a > Math.PI) a -= TOUR; if (a < -Math.PI) a += TOUR; if (pq.parent === scene) { hostParts.head.rotation.y = Math.max(-0.9, Math.min(0.9, a)); hostParts.head.rotation.x = -0.12; } }
    },
    ranger(G) {
      const c = G.c; if (!c) return; const p = c.tronc.userData.perroquet; c.tronc.add(p); p.position.set(-0.56, 1.5, 0.02); p.rotation.set(0, 0.25, 0); p.scale.setScalar(1);
      if (coupeG.parent) coupeG.parent.remove(coupeG); if (!CR) c.pieds.forEach(x => { x.visible = false; x.rotation.x = 0; }); c.guy.rotation.set(0, 0, 0);
      if (c.hPod !== undefined && c.fin) { c.jambes.visible = true; poser(c, c.fin.x, c.fin.z, c.fin.h, c.fin.marche); }   // (podium déjà rangé : il est à son pupitre)
    },
  };
  // ══════ fin Le Pirate ══════

  // ══════ 32 L'Astronaute ══════
  // {genre: 'astronaute'}  Il sort un gros bouton rouge et l'écrase avec la coupe : plus de gravité ! Tout le monde monte en tournant, la
  // moumoute quitte Jean-Mi. Le bouton dérive jusqu'à Jean-Mi, qui tape dessus en se débattant : tout retombe d'un coup, la moumoute la
  // dernière, à l'envers sur sa tête ; il la redresse après sa réplique.
  // P.surGag : 'bouton' (il le sort), 'geste' (clic), 'monte', 'numero', 'clic' (Jean-Mi), 'boum', 'attrape', 'moumoute', 'fin'.
  Object.assign(GEOS, {
    bulle: () => new THREE.SphereGeometry(0.54, 28, 18, 0, TOUR, 0, 2.42), colCasque: () => new THREE.TorusGeometry(0.36, 0.05, 8, 26), sac: () => boite(0.62, 0.72, 0.26, 0.09), boitier: () => boite(0.36, 0.2, 0.08, 0.04),
    socleG: () => boite(0.5, 0.16, 0.46, 0.05), manchon: () => new THREE.CylinderGeometry(0.13, 0.13, 0.07, 14),
  });
  // Le verre : presque rien au milieu (on voit le visage), un liseré clair au bord et un reflet. Un seul objet, sans texture.
  function matBulle() {
    const m = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { opacite: { value: 1 } },
      vertexShader: 'varying vec3 vN; varying vec3 vV; varying vec3 vP; void main() { vec4 p = modelViewMatrix * vec4(position, 1.0); vN = normalMatrix * normal; vV = -p.xyz; vP = position; gl_Position = projectionMatrix * p; }',
      fragmentShader: 'uniform float opacite; varying vec3 vN; varying vec3 vV; varying vec3 vP; void main() { vec3 n = normalize(vN); float r = 1.0 - max(dot(n, normalize(vV)), 0.0); r *= r;' +
        ' float s = smoothstep(0.035, 0.0, abs(length(n.xy - vec2(0.0, 0.0)) - 0.74)) * smoothstep(0.80, 0.9, dot(normalize(n.xy), vec2(-0.75, 0.66))) + smoothstep(0.075, 0.05, length(n.xy - vec2(-0.36, 0.62)));' +
        ' gl_FragColor = vec4(mix(vec3(0.72, 0.92, 1.0), vec3(1.0), min(1.0, s)), opacite * min(0.95, 0.07 + r * 0.75 + s * 0.85)); }' });
    return m;
  }
  MEMBRES[32] = { manche: '#f4f6fb', gant: '#cfd7e6', jambe: '#f4f6fb', soulier: '#cfd7e6' };
  COSTUMES[32] = (m, clair, tronc, col) => {
    const B = '#f4f6fb'; m('corps', B, 0, -0.02, 0, 1.075, 1.02, 0.98, { brille: 0.3 }); m('bande2', col, 0, 0.62, 0, 1.075, 1.1, 0.985); m('bande2', col, 0, 0.52, 0, 1.03, 0.5, 0.94);
    m('sac', '#dfe5ef', 0, 1.05, -0.45); [-1, 1].forEach(s => { m('fut', col, s * 0.2, 1.05, -0.6, 1.1, 1.15, 1.1, { brille: 0.7 }); m('chignon', B, s * 0.42, 1.36, 0.04, 0.78, 0.75, 0.85); });
    m('boitier', '#dfe5ef', 0, 0.78, 0.43); [['#ff3d5a', -0.1], ['#ffd23f', 0], ['#39c8ff', 0.1]].forEach(q => m('bouton', q[0], q[1], 0.79, 0.475, 0.75, 0.75, 0.6, { emissiveIntensity: 0.6 }));
  };
  OBJETS.gravite = m => { m('socleG', '#ffd23f', 0, 0, 0, 1, 1, 1, { brille: 0.6 }); [-0.16, 0, 0.16].forEach(x => { m('barre', '#17131c', x, 0, 0.235, 2.2, 1.15, 1).rotation.z = -0.5; }); m('manchon', '#e9edf5', 0, 0.1, 0, 1.45, 1, 1.45); };
  OBJETS.champignon = m => { m('melon', '#ff1f2f', 0, 0, 0, 0.58, 0.55, 0.58, { brille: 1.2, emissiveIntensity: 0.25 }); };
  const A0 = { sort: 0.35, clic: 1.75, jm: 7.35, boum: 7.5, rattrape: 8.05, moum: 8.75, fin: 9.1 };
  // La moumoute se redresse une fois la réaction de Jean-Mi dite : q.gag.replique, sa durée (donnée par ecran.html).
  const redresse = q => A0.fin + Math.max(3.2, (q.gag.replique || 3.5) + 0.3);
  // Où en est l'apesanteur pour le n-ième : { y (hauteur), r (tour déjà fait, 0..1), v (0..1 : il flotte), s (écrasement à l'arrivée) }
  function flotte(n, tg, haut) {
    const s = A0.clic + 0.1 + n * 0.13, tb = A0.boum + n * 0.03, m = ease((tg - s) / 2.6), f = Math.max(0, tg - tb), y0 = haut * m + Math.sin(tg * 1.9 + n * 1.7) * 0.1 * m;
    if (tg < tb) return { y: y0, r: Math.min(1, Math.max(0, (tg - s) / (tb - s))), v: m, s: 0 };
    const e = Math.min(1, f / 0.36), b = (f - 0.36) / 0.35; return { y: y0 * (1 - e * e) + (b > 0 && b < 1 ? Math.sin(b * Math.PI) * 0.16 : 0), r: 1, v: 1 - e, s: b > -0.1 && b < 0.5 ? Math.sin((b + 0.1) / 0.6 * Math.PI) : 0 };
  }
  // Pose un corps qui flotte : il tourne autour de son ventre (à « mi » de haut), pas autour de ses pieds.
  function suspendre(o, base, mi, y, rz, s) { o.rotation.z = rz; o.position.set(base.x + Math.sin(rz) * mi, base.y + y + mi * (1 - Math.cos(rz)), base.z); o.scale.set(1 + s * 0.16, 1 - s * 0.26, 1 + s * 0.16); }
  NUMEROS.astronaute = {
    duree: () => A0.fin,
    hote(r, tg) { r.haut = tg > A0.clic + 0.5 && tg < A0.boum; r.rot = tg < A0.clic + 0.4 ? 1.05 : tg < A0.boum + 0.3 ? 0.55 : 0.35; },
    anime(q, G, c, tg, t) {
      const hd = c.hd, vis = hd.userData.peau.material.uniforms.visage.value, guy = c.guy, base = objet('gravite'), cap = objet('champignon');
      if (!G.c) {
        G.c = c; plansGag(c); const p = PLANS.gagLarge, R = V3().fromArray(p.pos).sub(V3().fromArray(p.look)).multiplyScalar(1.12); PLANS.gagApesanteur = { pos: [p.look[0] + R.x, p.look[1] + 0.35 + R.y, Z_PUBLIC(p.look[2] + R.z)], look: [p.look[0], p.look[1] + 0.55, p.look[2]] };
        G.eux = PD.ids.filter(i => candidats[i] && String(i) !== String(q.id)); G.trib = {}; Object.keys(tribune).forEach(i => { G.trib[i] = { g: tribune[i], q: tribune[i].g.quaternion.clone() }; });
      }
      cadrer(G, tg < A0.clic + 0.35 ? 'gagChapeau' : tg < A0.rattrape + 0.3 ? 'gagApesanteur' : tg < redresse(q) + 1.6 ? 'gagHote' : 'podium', tg < A0.clic + 1.5 ? 4 : 6);
      const vol = tg > A0.clic + 0.1 && tg < A0.boum + 0.8;
      // tous les autres : chacun part à son tour ; un sur trois fait un tour complet
      G.eux.forEach((id, i) => {
        const d = candidats[id], n = i + 1; if (!d) return;
        if (!vol) { if (G.vol) this.pose(d); return; }
        const f = flotte(n, tg, (d.fin && d.fin.marche ? 1.0 : 1.75) + hasard(n * 5) * 0.7), sens = n % 2 ? 1 : -1, sw = Math.sin(tg * 0.9 + n * 2) * 0.35;
        d.saute = 0; d.salue = 0; d.joie = 0; suspendre(d.guy, { x: 0, y: 0, z: -0.75 + f.v * (n % 3 === 1 ? 1.15 : n % 3 === 2 ? 0.5 : 0) }, 1.15, f.y, (n % 3 === 1 ? sens * TOUR * ease(f.r) : f.v * (sens * 0.55 + sw)), f.s); d.guy.rotation.y = f.v * Math.sin(tg * 0.7 + n) * 0.7;
        if (f.v > 0) d.bras.forEach((b, k) => { b.rotation.set(Math.sin(tg * 5 + n + k * 2) * 0.5 * f.v, 0, (k ? 1 : -1) * (0.2 + f.v * (1.5 + 0.5 * Math.sin(tg * 4 + n + k)))); b.userData.coude.rotation.set(-0.3, 0, 0); });
        const w = d.hd.userData.peau.material.uniforms.visage.value; w.y = f.v > 0.1 ? 0.75 : f.s; if (f.s > 0.1) w.x = 1; if (d.jambettes) d.jambettes.forEach((l, k) => { l.rotation.x = -0.3 + Math.sin(tg * 6 + k * 3) * 0.5; });
      });
      Object.keys(G.trib).forEach((id, i) => {
        const T = G.trib[id], g = T.g.g; if (tribune[id] !== T.g) return; if (!vol) { if (G.vol) { g.quaternion.copy(T.q); g.scale.y = g.scale.x; } return; }
        const f = flotte(i % 7, tg, 0.7 + hasard(i * 3 + 1) * 1.2); g.position.y = T.g.y + f.y; g.quaternion.copy(T.q); g.rotateZ(i % 4 === 1 ? TOUR * ease(f.r) : f.v * Math.sin(tg * 0.9 + i * 2) * 0.7); g.scale.y = g.scale.x * (1 - f.s * 0.25);
      });
      // Jean-Mi (ses pieds pédalent) et la moumoute, qui monte plus haut que lui et retombe la dernière, à l'envers
      const H = flotte(2, tg, 1.35), mo = hostParts.moumoute;
      if (vol) { host.position.y = H.y; host.rotation.z = H.v * Math.sin(tg * 1.15 + 0.4) * 0.3; host.scale.set(1 + H.s * 0.1, 1 - H.s * 0.18, 1 + H.s * 0.1); if (H.v > 0.05) hostParts.jambes.forEach((j, k) => { j.rotation.x = Math.sin(tg * 6.5 + k * Math.PI) * 0.65 * H.v; j.rotation.z = (k ? 0.16 : -0.16) * H.v; }); }
      else { host.position.y = 0; host.rotation.z = 0; host.scale.set(1, 1, 1); }
      const mv = ease((tg - A0.clic - 1.3) / 1.6), mc = Math.max(0, tg - A0.moum + 0.32) / 0.32, dr = ease((tg - redresse(q)) / 0.35), trav = 1 - dr;
      if (tg > A0.clic + 1.2 && mc < 1) { const h = 1.05 * mv + Math.sin(tg * 2.3) * 0.08 * mv, x = tg - A0.clic - 1.2; mo.position.set(Math.sin(tg * 1.3) * 0.16 * mv, (h + (tg > A0.boum ? 1.2 * ease((tg - A0.boum) / 0.4) : 0)) * (1 - mc * mc) + 0.06 * mc, 0); mo.rotation.set(0, x * 1.1 * mv, Math.sin(tg * 1.7) * 0.35 * mv); G.lacet = mo.rotation.y; }
      else if (mc >= 1) {                                 // posée de travers, devant derrière ; puis il la remet droite d'un petit saut
        const j = Math.min(1, (tg - A0.moum) / 0.4), b = Math.sin(j * Math.PI * 2) * 0.12 * (1 - j); mo.position.set(0.06 * trav, 0.05 * trav + Math.max(0, b) + Math.sin(dr * Math.PI) * 0.35, 0.02 * trav); mo.rotation.set(0.1 * trav, 2.35 * trav, -0.42 * trav + b); mo.scale.set(1, 1, 1);
        dire1(G, 'moumoute', G.tard);
      } else { mo.position.set(0, 0, 0); mo.rotation.set(0, 0, 0); }
      // l'astronaute
      c.saute = 0; c.joie = tg > A0.fin ? 1 : 0; vis.y = 0; const F = flotte(0, tg, 0.95), nage = F.v;
      if (vol) suspendre(guy, { x: 0, y: 0, z: -0.75 }, 1.2, F.y, -0.75 * F.v * ease((tg - A0.clic - 0.6) / 2) + Math.sin(tg * 1.2) * 0.12 * F.v, F.s); else this.pose(c);
      couronneG.position.y = SOMMET[32] + 0.42 * mv * (tg < A0.boum ? 1 : 1 - ease((tg - A0.boum - 0.15) / 0.3)); couronneG.rotation.y = mv * (tg < A0.boum ? tg : 0);
      const s = ease((tg - A0.sort) / 0.4), leve = ease((tg - 1.15) / 0.3), tape = ease((tg - A0.clic + 0.13) / 0.13), libre = tg > A0.clic + 0.35;
      sur(cap, scene); sur(base, scene);
      if (!libre) {                                       // il le sort, le présente, lève la coupe… et l'écrase
        const th = 2.85 - ease(tg / 0.35) * 1.5 + leve * 1.1; vTmp.set(-0.32, 1.12, 0.72);
        if (tape <= 0) { tenir(c, th, t); } else { const X = -1.0 * tape, Z = 2.45 - 2.75 * tape; bras(c, 1, X, Z, 0); if (coupeG.parent !== guy) guy.add(coupeG); mainCoupe(c, 2.45, coupeG.position); vTmp2.set(-0.12, 1.32, 0.72); coupeG.position.lerp(vTmp2, tape); coupeG.rotation.set(0, 0, -0.28 * (1 - tape)); }
        const o = s; sur(base, guy); sur(cap, guy); base.position.set(-0.55, 0.9, -0.45).lerp(vTmp.set(-0.12, 1.1, 0.72), o); base.visible = cap.visible = tg > A0.sort; base.scale.setScalar(0.4 + 0.75 * o); base.rotation.set(0.25, 0, 0);
        cap.position.copy(base.position); cap.position.y += 0.15 * base.scale.x * (1 - 0.45 * (tg > A0.clic - 0.03 ? 1 : 0)); cap.position.z += 0.03; cap.scale.copy(base.scale); cap.rotation.copy(base.rotation); if (s > 0) dire1(G, 'bouton', G.tard);
        bras(c, 0, -1.05 * s, -0.2 + 0.55 * s, -0.25 * s); hd.rotation.set(0.28 * s * (1 - leve), -0.15 * s, 0); vis.y = leve * 0.8; if (tg > A0.clic) dire1(G, 'geste', G.tard);
      } else {
        guy.updateWorldMatrix(true, false);
        if (tg > A0.clic + 0.6) dire1(G, 'monte', G.tard); if (tg > A0.clic + 1.7) dire1(G, 'numero', G.tard);
        // le bouton dérive jusqu'à la main de Jean-Mi ; il tape dessus sans le vouloir
        const x0 = c.g.position.x - 0.12, y0 = c.fin.h + 1.1, z0 = POD.z + 0.72, e = Math.min(1, (tg - A0.clic - 0.35) / (A0.jm - A0.clic - 0.35)), chute = Math.min(1, Math.max(0, tg - A0.jm - 0.1) / 0.6), bx = POD_HOTE[0] + 0.95;
        base.position.set(x0 + (bx - x0) * ease(e), y0 + (3.75 - y0) * ease(e) + Math.sin(e * Math.PI) * 0.9, z0 + 0.35 * Math.sin(e * Math.PI) + (POD_HOTE[1] + 0.5 - z0) * e); base.rotation.set(0.25 + Math.sin(e * 5) * 0.5 * (1 - e), Math.sin(e * 6) * 0.6, e * TOUR);
        if (chute > 0) { base.position.y = 3.75 + (0.1 - 3.75) * chute * chute; base.position.x = bx + 0.55 * chute; base.position.z += 0.75 * chute; base.rotation.set(0, 0.4 * chute, 0); }
        base.scale.setScalar(1.15); cap.quaternion.copy(base.quaternion); cap.scale.copy(base.scale); cap.position.set(0, 0.15 * 1.15 * (tg > A0.jm && tg < A0.jm + 0.3 ? 0.5 : 1), 0).applyQuaternion(base.quaternion).add(base.position);
        if (tg > A0.jm) dire1(G, 'clic', G.tard); if (tg > A0.boum + 0.3) dire1(G, 'boum', G.tard);
        // la coupe s'échappe ; il nage après elle ; elle retombe dans sa main
        const fuit = ease((tg - A0.clic - 0.5) / 2.2), rt = (tg - A0.boum) / (A0.rattrape - A0.boum);
        if (rt < 1) {
          if (coupeG.parent !== scene) scene.add(coupeG); const a = tg * 0.95; vTmp.set(c.g.position.x - 0.12, c.fin.h + 1.32, POD.z + 0.72); vTmp2.set(c.g.position.x + 1.2 + Math.sin(a) * 0.25, c.fin.h + 3.65 + Math.sin(tg * 1.7) * 0.12, POD.z + 0.35 + Math.cos(a) * 0.25);
          coupeG.position.lerpVectors(vTmp, vTmp2, fuit); coupeG.rotation.set(Math.sin(a) * 0.5 * fuit, 0, -fuit * (tg - A0.clic) * 0.9); coupeG.scale.setScalar(S_COUPE);
          if (rt > 0) { if (!G.rz) { G.rz = coupeG.rotation.z % TOUR; G.p = coupeG.position.clone(); } arc(coupeG, G.p, guy.localToWorld(mainCoupe(c, LEVE, V3())), rt, 0.5); coupeG.rotation.set(0, 0, G.rz * (1 - rt) - 0.28 * rt); bras(c, 1, 0, 1.6 + 1.25 * ease(rt), 0); hd.rotation.set(-0.25, 0.35, 0); vis.y = 0.8; }
          else { [0, 1].forEach(k => { const u = Math.sin(tg * 4.2 + k * Math.PI); bras(c, k, -0.5 + u * 0.5, (k ? 1 : -1) * (1.7 + 0.45 * u), -0.3); }); hd.rotation.set(-0.2 * nage, 0.45 * nage, 0.12); vis.y = tg < 4 ? 0.85 : 0.35 + 0.35 * Math.sin(tg * 5); }
        } else { tenir(c, LEVE + Math.sin(t * 5) * 0.07, t); bras(c, 0, 0, -2.5 - Math.sin(t * 9) * 0.2, -0.2); vis.y = 0.8; hd.rotation.set(-0.06, 0, Math.sin(t * 4) * 0.06); dire1(G, 'attrape', G.tard); if (!G.fete) { G.fete = true; if (!G.tard) feter(c); } }
      }
      if (vol) G.vol = true; else if (tg > A0.boum) G.vol = false;
      if (tg > A0.fin) dire1(G, 'fin', G.tard);
    },
    pose(d) { d.guy.position.x = 0; d.guy.position.z = -0.75; d.guy.position.y = 0; d.guy.rotation.set(0, 0, 0); d.guy.scale.set(1, 1, 1); },
    ranger(G) {                                           // absolument tout, même au milieu du vol
      coupeG.visible = true; host.position.y = 0; host.rotation.x = host.rotation.z = 0; host.scale.set(1, 1, 1); remettreMoumoute(); hostParts.jambes.forEach(j => { j.rotation.set(0, 0, 0); });
      Object.values(candidats).forEach(d => { if (!d.couche) { d.guy.position.y = 0; d.guy.rotation.set(0, 0, 0); d.guy.scale.set(1, 1, 1); installer(d); } });
      Object.values(G.trib || {}).forEach(T => { T.g.g.quaternion.copy(T.q); T.g.g.position.y = T.g.y; T.g.g.scale.y = T.g.g.scale.x; });
    },
  };
  // ══════ fin L'Astronaute ══════

  // ══════ 33 Le Ninja ══════
  // Volontairement tout simple (demande du propriétaire) : une boule au sol, un écran de fumée, et il a disparu avec la coupe (et la couronne, et la
  // médaille). Sa marche reste vide jusqu'à l'écran final, où il revient saluer (ou jusqu'à son prix spécial : P.revenir).
  COSTUMES[typeof AV_NINJA === 'undefined' ? -1 : AV_NINJA] = m => { const N = '#2f2c40'; [-1, 1].forEach(s => { const r = m('feuille', N, s * 0.09, 1.25, 0.33, 1.3, 0.95, 1); r.rotation.set(-0.22, 0, s * 0.5); }); m('gros', '#3b3750', 0, 0.94, 0.4, 0.8, 0.6, 0.5); };
  const NI = { sort: 0.8, jette: 1.45, sol: 1.65, parti: 1.95, fin: 3.7 };
  NUMEROS.ninja = {
    duree: () => NI.fin,
    anime(q, G, c, tg, t) {
      const H = c.fin.h, X = c.fin.x, Z = c.fin.z, hd = c.hd, vis = hd.userData.peau.material.uniforms.visage.value;
      if (!G.c) { G.c = c; plansGag(c); if (!RESERVE.boule) { RESERVE.boule = mesh(geoAcc('gros'), toon('#ff4b3a', { brille: 1, emissiveIntensity: 0.35 }), 0, 0, 0, scene); } }
      const boule = RESERVE.boule, revient = !!fete || !!q.revient, dedans = tg < NI.parti || revient; boule.visible = false;
      cadrer(G, tg < NI.sol ? 'gagChapeau' : tg < NI.fin + 0.5 ? 'gagJongle' : tg < NI.fin + 4.4 ? 'gagHote' : 'podium', 5);
      if (revient && !G.revenu) { G.revenu = true; if (!G.tard && tg > NI.parti) fumee(V3(X, H + 1.2, Z), 2.2); }
      c.guy.visible = coupeG.visible = dedans; if (!dedans) c.saute = 0;
      if (revient) return tenir(c, LEVE + Math.sin(t * 5) * 0.07, t);
      if (tg < NI.parti) {
        const b = ease(tg / 0.4), l = ease((tg - NI.sort) / 0.3), j = ease((tg - NI.jette) / 0.14); c.saute = 0; c.joie = 0; c.guy.position.y = 0; c.guy.rotation.z = 0; c.guy.scale.set(1, 1 - 0.05 * b - 0.08 * j, 1);
        tenir(c, LEVE - 0.12 * b, t); hd.rotation.set(0.12 * j, (tg < 0.45 ? -0.75 * ease(tg / 0.2) : tg < NI.sort + 0.1 ? 0.75 : 0.75 * (1 - l)) , 0); vis.y = 0; vis.x = 0.28;   // un œil à gauche, un œil à droite
        bras(c, 0, -0.5 * l * (1 - j) - 1.0 * j, -0.2 - 2.4 * l * (1 - j) - 0.1 * j, -0.5 * l * (1 - j));
        if (tg > NI.sort + 0.1) { c.bras[0].updateWorldMatrix(true, true); const main = c.bras[0].userData.coude.localToWorld(V3(0, -0.36, 0.06)), e = (tg - NI.jette - 0.05) / (NI.sol - NI.jette - 0.05); sur(boule, scene); boule.scale.setScalar(1.25);
          if (e > 0) { if (!G.de) G.de = main.clone(); boule.position.lerpVectors(G.de, vTmp.set(X, H + 0.08, Z + 0.45), Math.min(1, e * e)); boule.visible = e < 1; } else boule.position.copy(main); }
        if (tg > NI.jette) dire1(G, 'geste', G.tard);
      }
      if (tg > NI.sol && !G.dit.pouf) { dire1(G, 'pouf', G.tard); if (!G.tard) { fumee(V3(X, H + 1.15, Z + 0.25), 2.3); fumee(V3(X, H + 1.0, Z + 0.35), 2.7); } }
      if (tg > NI.parti) {                                // Jean-Mi : la marche, l'autre côté, la marche… plus personne
        const f = tg - NI.sol - 1.1; if (f > 0 && tg < NI.fin + 0.3) hostParts.head.rotation.y += Math.sin(Math.min(1, f / 1.4) * TOUR) * 0.7;
        if (tg > NI.fin) dire1(G, 'fin', G.tard);
      }
    },
    ranger(G) { if (G.c) G.c.guy.visible = true; },
  };
  // ══════ fin Le Ninja ══════

  // ══════ 34 La Poule ══════
  // Elle gagne : elle s'installe dans la coupe et la couve, très sérieusement. Ça tremble… ça saute : un œuf en or, et un poussin,
  // la coquille sur la tête. Elle le montre, dans la coupe au bout de son aile.
  // Événements : 'assise', 'tremble', 'pop' (elle s'envole), 'crac', 'piou' (juste avant 'fin').
  OBJETS.oeuf = m => { m('gros', '#fffaf0', 0, 0, 0, 2.0, 2.55, 2.0, { brille: 0.8 }); for (let k = 0; k < 11; k++) { const y = (k - 5) * 0.042, r = Math.sqrt(1 - y * y / 0.065) * 0.2, a = k * 2.4; m('bouton', '#ffc21f', Math.sin(a) * r, y, Math.cos(a) * r, 0.55, 0.55, 0.55, { brille: 1 }); } };   // blanc à pois d'or
  OBJETS.coquilleBas = m => { m('coque', '#fffaf0', 0, 0, 0, 1.02, -1.02, 1.02, { brille: 0.8 }); for (let k = 0; k < 7; k++) m('bouton', '#ffc21f', Math.sin(k * 0.9) * 0.185, -0.07 - (k % 2) * 0.03, Math.cos(k * 0.9) * 0.185, 0.55, 0.55, 0.55); };
  OBJETS.poussin = m => {                                 // origine : sous lui
    const J = '#ffe02e', b = { emissiveIntensity: 0.12 }; m('gros', J, 0, 0.16, 0, 1.85, 1.6, 1.75, b); m('gros', J, 0, 0.4, 0.02, 1.6, 1.5, 1.5, b); m('oreilleIn', '#ff8a1f', 0, 0.37, 0.19, 0.75, 0.6, 0.55).rotation.x = DEMI;
    [-1, 1].forEach(s => { m('bouton', '#1b1530', s * 0.07, 0.425, 0.145, 0.75, 0.95, 0.5); m('boucle', '#fff', s * 0.07 + 0.012, 0.445, 0.168, 0.36, 0.36, 0.3, { emissiveIntensity: 1 }); m('boucle', '#ff9a8a', s * 0.12, 0.37, 0.12, 0.9, 0.6, 0.4); const a = m('gros', '#ffc61a', s * 0.185, 0.2, 0, 0.45, 0.95, 0.85); a.rotation.z = s * 0.45; });
    const c = m('coque', '#fffaf0', 0.015, 0.475, -0.01, 0.92, 0.85, 0.92, { brille: 0.8 }); c.rotation.set(-0.12, 0, -0.16); [[0.02, 0.63, 0.1], [-0.11, 0.57, 0.11], [0.13, 0.55, 0.11]].forEach(p => m('bouton', '#ffc21f', p[0], p[1], p[2], 0.55));
  };
  const T_POU = { saute: 0.95, assise: 1.35, tremble: 4.7, pop: 6.3, crac: 7.15, eclot: 7.75, fin: 8.3, pose: 8.9 };
  const NB_PLUMES = 9;
  const hauteurPoule = (c, y, q) => {                     // elle seule (son nid ne bouge pas)
    c.tronc.position.y = y; c.hd.position.y = 1.85 + y; c.bras.forEach(b => { b.position.y = 1.52 + y; }); const m = PD && q && PD.med[q.id]; if (m) m.g.position.y += y;
  };
  NUMEROS.poule = {
    duree: () => T_POU.fin,
    anime(q, G, c, tg, t) {
      const hd = c.hd, vis = hd.userData.peau.material.uniforms.visage.value, bruit = (quoi, h) => { if (tg >= h) dire1(G, quoi, G.tard || tg > h + 1); };
      if (!G.oeuf) { G.oeuf = objet('oeuf'); G.bas = objet('coquilleBas'); G.pou = objet('poussin'); G.c = c; plansGag(c); const x = c.fin.x, h = c.fin.h;
        PLANS.gagNid = { pos: [x - 0.35, h + 2.35, POD.z + 5.1], look: [x, h + 1.75, POD.z] }; PLANS.gagPoussin = { pos: [x + 0.35, h + 2.6, POD.z + 5.0], look: [x - 0.05, h + 2.3, POD.z] };
        G.pl = []; for (let k = 0; k < NB_PLUMES; k++) { const n = 'plume' + k; if (!OBJETS[n]) OBJETS[n] = m => m('meche', k % 3 ? '#ffffff' : '#f0c896', 0, 0, 0, 0.55, 1.35, 0.16); G.pl.push(objet(n)); } }
      cadrer(G, tg < T_POU.pop + 0.15 ? 'gagNid' : tg < T_POU.crac - 0.1 ? 'gagJongle' : tg < T_POU.fin + 2.6 ? 'gagPoussin' : tg < T_POU.fin + 5.6 ? 'gagHote' : 'podium', 4);
      bruit('geste', T_POU.saute); bruit('assise', T_POU.assise); bruit('numero', 2.7); bruit('tremble', T_POU.tremble); bruit('pop', T_POU.pop); bruit('crac', T_POU.crac); bruit('piou', T_POU.eclot); bruit('fin', T_POU.fin);
      c.saute = 0; c.joie = 0; c.guy.position.y = 0; c.guy.rotation.set(0, 0, 0); c.guy.scale.set(1, 1, 1); c.tronc.scale.set(1, 1, 1); c.tronc.rotation.set(0, 0, 0); hd.rotation.set(0, 0, 0); vis.y = 0;
      const ailes = z => c.bras.forEach((b, i) => { b.rotation.set(0, 0, (i ? 1 : -1) * z); }), saccade = (f, a) => { const k = Math.floor(t * f), e = ease((t * f - k) / 0.25), g = n => (hasard(n * 13 + 5) - 0.5) * 2 * a; return g(k - 1) + (g(k) - g(k - 1)) * e; };
      const DANS = V3(0, 0.78, 0), th = LEVE, haut = 0.27; let y = 0, coupe = 1;                   // DANS : la coupe calée au fond du nid
      const quitte = ease((tg - T_POU.pose) / 0.55);
      if (tg < T_POU.assise) {                                 // elle l'examine d'un œil, puis de l'autre… et hop, dessous
        const e = ease((tg - T_POU.saute + 0.1) / 0.3), s = (tg - T_POU.saute + 0.1) / (T_POU.assise - T_POU.saute + 0.1), f = Math.max(0, Math.min(1, s)); coupe = e;
        c.bras[1].rotation.set(0, 0, th - 0.75 * ease(tg / 0.3) * (1 - e) - (th - 0.5) * e); c.bras[0].rotation.set(0, 0, -0.1 - e * 1.6 - (e ? Math.sin(t * 34) * 0.6 : 0)); if (e) c.bras[1].rotation.z = 1.6 + Math.sin(t * 34) * 0.6;
        y = Math.sin(f * Math.PI) * 1.05 + haut * f; if (tg < T_POU.saute - 0.1) { hd.rotation.set(-0.12, 0.75, tg < 0.45 ? 0.3 : -0.35); }
      } else if (tg < T_POU.pop) {
        const f = tg - T_POU.assise, g = ease((tg - T_POU.tremble) / (T_POU.pop - T_POU.tremble)), rem = f < 1.35 ? Math.sin(f * 14) * (1 - f / 1.35) : tg < T_POU.tremble ? 0.35 * Math.sin(f * 2.2) : 0, tr = g > 0 ? Math.sin(t * 58) : 0;   // elle se cale bien au fond
        y = haut - 0.1 * Math.abs(rem) + Math.abs(Math.sin(t * 21)) * 0.16 * g * g; const gonfle = 1.14 + 0.03 * Math.sin(t * 2.4) + 0.12 * g;
        c.tronc.scale.set(gonfle, 1, gonfle); c.tronc.rotation.set(0, rem * 0.3, 0); c.guy.rotation.z = rem * 0.09 + tr * 0.035 * g; c.guy.position.x = tr * 0.025 * g;
        ailes(0.5 + 0.1 * Math.abs(rem) + g * 0.35 + tr * 0.12 * g);
        if (g > 0) { hd.rotation.set(-0.1 * g, 0, tr * 0.06); vis.y = g; vis.x = 0; }
        else if (f < 1.35) { hd.rotation.set(0.05, rem * 0.25, 0); vis.x = Math.max(vis.x, 0.25); }
        else { const m = f - 1.35, cote = m < 0.7 ? 0.95 : m < 1.35 ? -0.95 : 0; G.cou = (G.cou || 0) + (cote - (G.cou || 0)) * 0.35; hd.rotation.set(m > 1.35 ? 0.1 : 0, G.cou, -G.cou * 0.12); vis.x = Math.max(vis.x, m < 1.35 ? 0.38 : 0.88); }   // on ne regarde pas ! … puis elle médite
      } else if (tg < T_POU.pose) {                            // hop ! Elle volette au-dessus et regarde ce qui se passe dessous
        const f = tg - T_POU.pop, m = ease(f / 0.35); y = haut + m * 1.2 + Math.sin(t * 7) * 0.08; c.tronc.rotation.x = -0.1; ailes(1.65 + Math.sin(t * 36) * 0.85); hd.rotation.set(0.62 * ease((f - 0.3) / 0.3), 0, Math.sin(t * 3) * 0.12); vis.y = f < 0.5 ? 1 : 0.35;
        c.guy.rotation.z = -0.06; const dx = -0.62 * ease((tg - T_POU.crac + 0.5) / 0.5); c.tronc.position.x = dx; hd.position.x = dx; c.bras.forEach((b, i) => { b.position.x = (i ? 0.26 : -0.26) + dx; });
      } else {                                             // elle se rassoit, la coupe et le poussin au bout de l'aile, très fière
        const dx = -0.62 * (1 - quitte); y = (haut + 1.2) * (1 - quitte); c.tronc.position.x = dx; hd.position.x = dx; c.bras.forEach((b, i) => { b.position.x = (i ? 0.26 : -0.26) + dx; });
        if (quitte < 1) ailes(1.5 + Math.sin(t * 36) * 0.8); else { c.bras[1].rotation.set(0, 0, 2.55 + Math.sin(t * 4) * 0.05); c.bras[0].rotation.set(0, 0, -0.35 - Math.abs(Math.sin(t * 5)) * 0.4); c.tronc.scale.set(1.1, 1.02, 1.1); hd.rotation.set(-0.06, saccade(1.1, 0.5) + 0.2, saccade(1.1, 0.15)); vis.y = Math.max(0, Math.sin(t * 9)) * (Math.sin(t * 1.7) > 0 ? 0.7 : 0); }
      }
      hauteurPoule(c, y, q); if (tg >= T_POU.pop && PD.med[q.id]) PD.med[q.id].g.position.x = c.tronc.position.x;
      // la coupe : dans son aile, dans le nid, de nouveau dans son aile
      sur(coupeG, c.guy); coupeG.scale.setScalar(S_COUPE); const tremble = tg > T_POU.tremble && tg < T_POU.pop ? Math.sin(t * 47) * 0.05 * ease((tg - T_POU.tremble) / 1.2) : tg >= T_POU.pop && tg < T_POU.eclot ? Math.sin(tg * 26) * 0.07 : 0;
      if (tg < T_POU.assise) { mainCoupe(c, th - 0.75 * ease(tg / 0.3), coupeG.position); coupeG.position.lerp(DANS, coupe); coupeG.rotation.set(0, 0, -0.28 * (1 - coupe)); }
      else { mainCoupe(c, 2.55, vTmp); vTmp.x += 0.12; const sort = tg >= T_POU.pop ? 0.33 * ease((tg - T_POU.pop) / 0.25) : 0; coupeG.position.copy(DANS); coupeG.position.y += sort; coupeG.position.lerp(vTmp, quitte); coupeG.position.y += Math.sin(quitte * Math.PI) * 0.35; coupeG.rotation.set(0, 0, tremble * (1 - quitte) - 0.12 * quitte); }
      // l'œuf, puis le poussin (repère de la coupe : son bord est à 0,73)
      const f = tg - T_POU.pop, cr = tg - T_POU.crac, ec = tg - T_POU.eclot; G.oeuf.visible = G.bas.visible = G.pou.visible = false;
      if (f >= 0 && ec < 0) { sur(G.oeuf, coupeG); const e = ease(f / 0.3); G.oeuf.position.set(0, 0.45 + 0.42 * e + Math.sin(Math.min(1, f / 0.5) * Math.PI) * 0.35, 0); G.oeuf.rotation.set(0, 0.3, cr > 0 ? Math.sin(cr * 40) * (0.12 + cr * 0.3) : Math.sin(f * 9) * 0.1); const g = 1 + (cr > 0 ? 0.12 * cr / 0.6 : 0); G.oeuf.scale.setScalar(g); }
      if (ec >= 0) {
        const e = ease(ec / 0.25), b = Math.exp(-ec * 4) * Math.sin(ec * 18); sur(G.bas, coupeG); G.bas.position.set(0, 0.8, 0); G.bas.rotation.set(0, 0, 0); G.bas.scale.setScalar(1); sur(G.pou, coupeG);
        G.pou.position.set(0, 0.62 + 0.12 * e + Math.sin(Math.min(1, ec / 0.4) * Math.PI) * 0.3 + Math.abs(Math.sin(t * 6)) * 0.035, 0); G.pou.rotation.set(0, tg > T_POU.pose ? Math.sin(t * 1.3) * 0.45 : 0.1, Math.sin(t * 6) * 0.07); G.pou.scale.set(e * (1 - b * 0.15), e * (1 + b * 0.25), e * (1 - b * 0.15));
        if (!G.ecl) { G.ecl = true; if (!G.tard && ec < 0.5) { coupeG.updateWorldMatrix(true, false); etincelles(coupeG.localToWorld(V3(0, 1.0, 0))); } }
      }
      animerEtincelles();
      G.pl.forEach((p, k) => {                             // les plumes : elles jaillissent, puis tombent en se balançant
        const e = f - 0.02 * k; p.visible = e > 0 && e < 4.2; if (!p.visible) return; if (p.parent !== scene) scene.add(p); const a = k * 2.4, r = (0.5 + (k % 3) * 0.35) * (1 - Math.exp(-e * 4)); p.scale.setScalar(1);
        p.position.set(c.fin.x + Math.cos(a) * r + Math.sin(e * 3 + k) * 0.22, Math.max(c.fin.h + 0.05, c.fin.h + 1.7 + 1.3 * (1 - Math.exp(-e * 4)) - e * 0.72), c.fin.z + 0.35 + Math.sin(a) * r * 0.6); p.rotation.set(Math.sin(e * 3 + k) * 0.8, k + e, Math.cos(e * 3 + k) * 1.1);
      });
      if (tg > T_POU.pose + 0.6 && !G.fete) { G.fete = true; if (!G.tard) feter(c); }
    },
    ranger(G) {
      const c = G.c; if (!c) return; c.tronc.position.set(0, 0, 0); c.tronc.scale.set(1, 1, 1); c.tronc.rotation.set(0, 0, 0); c.hd.position.set(0, c.couche ? c.quatre.tete[0] : 1.85, c.couche ? c.quatre.tete[1] : 0); c.guy.position.x = 0; c.guy.rotation.set(0, 0, 0); installer(c);
      c.bras.forEach((b, i) => { b.position.set(i ? 0.26 : -0.26, 1.52, 0); });
    },
  };
  // ══════ fin La Poule ══════

  // ───────── les quatre fêtes, pour tous les personnages sans numéro à eux (une chance sur quatre chacune) ─────────
  // ══════ fête : triomphe ══════
  // Les autres se rassemblent devant le podium, le gagnant saute dans leurs bras ; hip, hourra ! deux fois ; la troisième, il part trop haut et sort
  // de l'écran. Tout le monde regarde en l'air… il retombe dans leurs bras, puis la coupe, sur sa tête. Un ou deux joueurs : Jean-Mi donne la main.
  // P.surGag : 'geste', 'hip' et 'hourra' (trois fois), 'attrape' (à chaque réception), 'disparu', 'numero', 'coupe', 'fin'.
  const redire = (G, cle, quoi) => { if (G.dit[cle]) return; G.dit[cle] = true; if (!G.tard && P.surGag) P.surGag(quoi); };
  const TR = { saut: 1.5, recu: 2.1, lance: [2.8, 4.05, 5.65], air: [0.85, 1.05, 2.75], haut: [1.15, 1.9, 9], debout: 8.6, coupe: 9.2, fin: 9.5, descend: 10.0, rentre: 10.35 };
  const TR_C = { x: POD.x, z: POD.z + 2.35 };             // là où ils le lancent
  // Les places autour de lui (dx, dz), selon le nombre de porteurs ; de gauche à droite, pour que les chemins ne se croisent pas.
  const TR_PLACES = [[], [[0.8, -0.35]], [[-0.8, -0.35], [0.8, -0.35]], [[-1.0, -0.2], [0, -0.7], [1.0, -0.2]], [[-1.5, 0.15], [-0.52, -0.6], [0.52, -0.6], [1.5, 0.15]],
    [[-1.85, 0.4], [-0.98, -0.4], [0, -0.7], [0.98, -0.4], [1.85, 0.4]], [[-1.9, 0.5], [-1.45, -0.45], [-0.5, -0.7], [0.5, -0.7], [1.45, -0.45], [1.9, 0.5]], [[-2.2, 0.5], [-1.7, -0.45], [-0.85, -0.7], [0, -0.75], [0.85, -0.7], [1.7, -0.45], [2.2, 0.5]]];
  // Déplace un candidat sans emporter sa plaque ; sol : la hauteur de ce qu'il a sous les pieds (son ombre).
  function mener(d, x, y, z, sol) {
    const f = d.fin; d.g.position.set(x, y, z + 0.75); d.hPod = sol;
    if (f.marche) d.plaque.position.set(f.x - x, 0.33 - y, f.z - z - 0.75 + POD.PROF / 2 + 0.012); else d.plaque.position.set(f.x - x, 0.2 - y, f.z - z + 0.05);
  }
  // Tourne un corps autour de son ventre, à « mi » de haut, et l'écrase de s.
  function corps(d, y, rx, ry, rz, mi, s) {
    const g = d.guy; g.rotation.set(rx, ry, rz); vTmp.set(0, mi, 0).applyEuler(g.rotation); g.position.set(-vTmp.x, y + mi - vTmp.y, -0.75 - vTmp.z); g.scale.set(1 + s * 0.5, 1 - s, 1 + s * 0.5);
  }
  const yeux = d => d.hd.userData.peau.material.uniforms.visage.value;
  const brasFete = (d, g0, g1) => d.animal && d.assis !== 'poule' ? [bras(d, 0, -Math.abs(g0) * 0.85, -0.1, 0), bras(d, 1, -Math.abs(g1) * 0.85, 0.1, 0)] : [g0, g1].forEach((z, k) => { d.bras[k].rotation.set(0, 0, z); droit(d.bras[k]); });
  function toutPoser() { Object.values(candidats).forEach(d => { if (d.couche) return; d.guy.rotation.set(0, 0, 0); d.guy.scale.set(1, 1, 1); d.guy.position.y = 0; installer(d); if (d.hPod !== undefined && d.fin) poser(d, d.fin.x, d.fin.z, d.fin.h, d.fin.marche); }); }
  function hoteDroit() { host.position.y = 0; host.rotation.x = host.rotation.z = 0; host.scale.set(1, 1, 1); }
  // Tout ce qui se déduit de l'heure : la hauteur du gagnant au-dessus des bras, et l'effort des porteurs (accroupis, puis bras tendus).
  function lancerTriomphe(tg) {
    let y = 0, k = -1, e = 0, plie = 0;
    TR.lance.forEach((t0, i) => {
      const u = (tg - t0) / TR.air[i], el = i === 2 ? 0.4 : 0.28;
      if (tg > t0 - el && tg < t0) plie = Math.sin((tg - t0 + el) / el * Math.PI * 0.5) * (i === 2 ? 1.5 : 1); else if (tg >= t0 && tg < t0 + 0.12) plie = -0.5 * Math.sin((tg - t0) / 0.12 * Math.PI);
      if (u >= 0 && u < 1) { k = i; e = u; y = 4 * u * (1 - u) * TR.haut[i]; }
      if (u >= 1 && u < 1.35) plie = Math.sin((u - 1) / 0.35 * Math.PI) * (i === 2 ? 1.7 : 0.8);
    });
    if (tg > TR.recu && tg < TR.recu + 0.3) plie = Math.sin((tg - TR.recu) / 0.3 * Math.PI) * 0.8;
    return { y: y - Math.max(0, plie) * 0.2, k, e, plie };
  }
  NUMEROS.triomphe = {
    duree: () => TR.fin,
    hote(r, tg) {
      const n = PD.ids.filter(i => candidats[i]).length - 1, p = host.position; if (tg < 0.1) return;
      r.rot = tg < TR.fin - 0.3 || (n < 2 && tg < TR.rentre) ? 1.05 : 0.35; r.haut = tg > TR.recu && tg < TR.fin;
      if (n > 1) return;                                  // il en manque : Jean-Mi vient porter, à gauche ; tout seul, il le soulève à bout de bras
      const a = [TR_C.x - (n ? 1.75 : 0.3), TR_C.z - (n ? 0.2 : 0.35)], e = ease((tg - 0.15) / 1.35) * (1 - ease((tg - TR.rentre) / 1.3));
      p.x = POD_HOTE[0] + (a[0] - POD_HOTE[0]) * e; p.z = POD_HOTE[1] + (a[1] - POD_HOTE[1]) * e; r.marche = e > 0.02 && e < 0.98; r.rot = r.marche ? (tg < 3 ? 1.1 : -1.4) : tg > TR.fin - 0.3 ? 0.3 : 1.05; r.haut = !r.marche && tg > 1.4 && tg < TR.rentre;
    },
    anime(q, G, c, tg, t) {
      const hd = c.hd, vis = yeux(c), bebe = c.assis;
      if (!G.c) {
        G.c = c; plansGag(c); const p = PLANS.gagLarge, R = V3().fromArray(p.pos).sub(V3().fromArray(p.look));
        PLANS.gagTriomphe = { pos: [(p.look[0] + TR_C.x) / 2, p.look[1] + 0.8 + R.y, Z_PUBLIC(p.look[2] + R.z * 1.16)], look: [(p.look[0] + TR_C.x) / 2 - 0.2, p.look[1] + 0.4, p.look[2]] };
        PLANS.gagPorte = { pos: [TR_C.x - 1.2, 3.9, TR_C.z + 7.4], look: [TR_C.x - 0.6, 3.25, TR_C.z] };
        G.eux = PD.ids.filter(i => candidats[i] && String(i) !== String(q.id)).slice(0, 7).sort((a, b) => candidats[a].fin.x - candidats[b].fin.x); G.pl = TR_PLACES[G.eux.length];
        if (!G.eux.length) { PLANS.gagPorte.pos[2] += 1.6; PLANS.gagPorte.look[1] += 0.45; }
      }
      const L = lancerTriomphe(tg), solo = G.eux.length < 2;
      cadrer(G, tg < TR.debout - 0.1 ? 'gagTriomphe' : tg < TR.rentre + (solo ? 1.0 : 0.75) ? 'gagPorte' : tg < TR.fin + 4.8 ? 'gagHote' : 'podium', tg < 1 ? 5 : 4);
      const perdu = tg > TR.lance[2] + 0.5 && tg < TR.lance[2] + TR.air[2] - 0.12;   // il est sorti de l'écran
      // les porteurs : ils accourent, le lancent, lèvent la tête, puis rentrent chez eux
      G.eux.forEach((id, i) => {
        const d = candidats[id]; if (!d) return; const f = d.fin, pl = G.pl[i], X = TR_C.x + pl[0], Z = TR_C.z + pl[1], va = Math.min(1, Math.max(0, (tg - 0.12 - i * 0.05) / 1.2)), rv = Math.min(1, Math.max(0, (tg - TR.rentre - i * 0.06) / 1.3)), w = yeux(d);
        d.saute = 0; d.salue = 0; d.joie = 0;
        const en = va < 1 ? va : rv > 0 ? 1 - rv : 1, k = ease(en), route = (va > 0 && va < 1) || (rv > 0 && rv < 1);
        if (en <= 0) { mener(d, f.x, f.h, f.z, f.h); corps(d, 0, 0, 0, 0, 0, 0); if (rv >= 1) d.joie = 1; return; }
        const affole = perdu && tg > TR.lance[2] + 1.35 ? Math.sin(tg * 6 + i * 1.3) * 0.22 : 0, bond = route ? Math.abs(Math.sin(en * Math.PI * 4)) * 0.26 + (f.h ? Math.sin(Math.min(1, en * 1.6) * Math.PI) * 0.5 : 0) : 0;
        const haut = f.h * (1 - ease(en * 1.7)) + bond; mener(d, f.x + (X - f.x) * k + affole, Math.max(0, haut), f.z + (Z - f.z) * k, route && en < 0.35 ? f.h : 0);
        const versLui = Math.atan2(-pl[0], -pl[1] + 1.6) * 0.45, pli = d.assis ? L.plie * 0.05 : L.plie * 0.15;
        corps(d, d.assis ? Math.max(0, -L.plie) * 0.3 : 0, 0, route ? (va < 1 ? Math.atan2(X - f.x, Z - f.z) : Math.atan2(f.x - X, f.z - Z)) * Math.min(1, 6 * en * (1 - en)) : versLui, affole ? Math.sin(tg * 12 + i) * 0.05 : 0, 0, route ? 0 : pli);
        if (route) { const g = Math.sin(en * Math.PI * 8) * 0.5; brasFete(d, -0.5 - g * 0.3, 0.5 - g * 0.3); w.y = 0.4; return; }
        const lev = 2.75 - Math.max(0, L.plie) * 0.55; brasFete(d, -lev, lev);
        d.hd.rotation.set(tg > TR.fin + 0.6 ? -0.1 : perdu ? -0.62 : -0.38, 0, perdu ? Math.sin(tg * 2 + i) * 0.1 : 0); w.y = perdu ? 0.45 : L.k >= 0 ? 0.95 : 0.4; if (perdu) w.x = 0;
      });
      Object.values(tribune).forEach(x => { if (L.k >= 0 && !perdu) x.saute = temps + 0.3; else if (perdu) { x.saute = 0; } });
      // Jean-Mi : il suit des yeux, et plie avec les autres s'il porte
      if (tg > TR.recu && tg < TR.fin) { hostParts.head.rotation.x = perdu ? -0.5 : -0.16 - Math.min(0.3, L.y * 0.12); if (solo) host.scale.set(1 + Math.max(0, L.plie) * 0.05, 1 - L.plie * 0.09, 1 + Math.max(0, L.plie) * 0.05); } else host.scale.set(1, 1, 1);
      // le gagnant
      c.saute = 0; c.joie = tg > TR.fin ? 1 : 0; vis.y = 0; hd.rotation.set(0, 0, 0);
      const seul = !G.eux.length, PORTE = seul ? (bebe ? 3.4 : 2.7) : bebe ? 2.2 : 1.42, mi = 1.15, couche = bebe ? 0.12 : DEMI - 0.12, f = c.fin, C = TR_C; coupeG.visible = true;
      let brandit = LEVE;
      if (tg < TR.saut) {                                 // il les voit arriver : à gauche, à droite… et il prend son élan
        const pr = ease((tg - TR.saut + 0.35) / 0.3); mener(c, f.x, f.h, f.z, f.h); corps(c, 0, 0, 0, 0, 0, 0.17 * pr); hd.rotation.set(0.15, Math.sin(tg * 5) * 0.5 * (1 - pr), 0); vis.y = 0.3 + 0.5 * pr; bras(c, 0, 0, -0.5 - 1.8 * pr, -0.2);
      } else if (tg < TR.recu) {
        const e = (tg - TR.saut) / (TR.recu - TR.saut); dire1(G, 'geste', G.tard); mener(c, f.x + (C.x - f.x) * e, 0, f.z + (C.z - f.z) * e, e < 0.4 ? f.h : 0);
        corps(c, f.h + (PORTE - f.h) * e + Math.sin(e * Math.PI) * 1.0, -0.35 * e, 0, couche * ease(e), mi, 0); vis.y = 1; bras(c, 0, 0, -2.6, -0.1);
      } else if (tg < TR.debout) {
        const fou = Math.sin(tg * 13), tour = L.k === 1 ? TOUR * ease(L.e) : L.k === 2 ? TOUR * 3 * L.e : 0; redire(G, 'recu', 'attrape'); mener(c, C.x, 0, C.z, 0);
        corps(c, PORTE + L.y, -0.35, 0, couche + tour + (L.k === 0 ? Math.sin(L.e * TOUR) * 0.25 : 0), mi, 0); c.guy.visible = !perdu;
        vis.y = L.k >= 0 ? 1 : 0.6; hd.rotation.set(-0.1, 0, L.k < 0 ? Math.sin(tg * 9) * 0.08 : fou * 0.12); bras(c, 0, L.k >= 0 ? fou * 0.5 : 0, -2.3 - 0.4 * Math.sin(tg * 11), -0.2); if (c.jambettes) c.jambettes.forEach((l, i) => { l.rotation.x = -0.3 + Math.sin(tg * 12 + i * 3) * 0.5; });
        TR.lance.forEach((t0, i) => { if (tg > t0 - 0.75) redire(G, 'hip' + i, 'hip'); if (tg > t0) redire(G, 'hourra' + i, 'hourra'); if (tg > t0 + TR.air[i]) redire(G, 'att' + i, 'attrape'); });
        if (perdu) {
          redire(G, 'disparu', 'disparu'); if (!G.brille && tg > TR.lance[2] + 0.75) { G.brille = true; if (!G.tard) etincelles(V3(C.x - 0.3, 6.1, C.z - 1.5)); }
          if (tg > TR.lance[2] + 0.95) dire1(G, 'numero', G.tard);
        }
        if (tg > TR.lance[2] + 0.7) { brandit = 0; coupeG.visible = false; bras(c, 1, -fou * 0.5, 2.3 + 0.4 * Math.sin(tg * 11 + 2), -0.2); }
      } else {                                            // debout sur leurs mains ; la coupe retombe, pile sur sa tête ; plus tard il remonte sur sa marche
        const e = ease((tg - TR.debout) / 0.4), pof = tg > TR.coupe ? Math.sin(Math.min(1, (tg - TR.coupe) / 0.3) * Math.PI) : 0, de = Math.min(1, Math.max(0, (tg - TR.descend) / 0.55)), deb = seul ? 3.4 : bebe ? 2.2 : 2.02;
        c.guy.visible = true; const k = ease(de); mener(c, C.x + (f.x - C.x) * k, 0, C.z + (f.z - C.z) * k, de > 0.6 ? f.h : 0);
        const y = (PORTE + (deb - PORTE) * e) * (1 - k) + f.h * k + Math.sin(de * Math.PI) * 0.9; brandit = 0;
        if (de >= 1) { mener(c, f.x, f.h, f.z, f.h); corps(c, Math.abs(Math.sin(t * 6)) * 0.06, 0, 0, 0, 0, 0); } else corps(c, y, -0.35 * (1 - e), 0, couche * (1 - e) + Math.sin(tg * 5) * 0.05 * (1 - k), mi * (1 - e), pof * 0.13);
        const h = Math.max(0, TR.coupe - tg) / 0.42, S0 = (SOMMET[c.av] || 0.29) - 0.12 + 0.73 * S_COUPE, trav = tg > TR.coupe ? 0.14 + Math.sin((tg - TR.coupe) * 16) * 0.2 * Math.exp(-(tg - TR.coupe) * 5) : 0;
        const dv = tg > TR.coupe; brasFete(c, -2.5 - Math.sin(t * 8) * 0.2 * dv, 2.5 + Math.sin(t * 8) * 0.2 * dv); vis.y = tg < TR.coupe ? 0.5 : 0.8; hd.rotation.set(tg < TR.coupe ? -0.25 : 0.12 * pof, 0, tg > TR.fin ? Math.sin(t * 4) * 0.05 : 0);
        if (h < 1) { if (coupeG.parent !== hd) hd.add(coupeG); coupeG.position.set(0, S0 + h * 3.6, 0); coupeG.rotation.set(0, 0, Math.PI + trav + h * 5); coupeG.scale.setScalar(S_COUPE); } else coupeG.visible = false;
        couronneG.visible = tg < TR.coupe; if (tg > TR.coupe) { dire1(G, 'coupe', G.tard); vis.x = pof; if (!G.fete) { G.fete = true; if (!G.tard) P.confettis(C.x, 5.2, C.z); } }
      }
      if (brandit) tenir(c, brandit, t);
      if (tg > TR.fin) dire1(G, 'fin', G.tard);
    },
    ranger(G) { coupeG.visible = couronneG.visible = true; if (G.c) G.c.guy.visible = true; hoteDroit(); toutPoser(); },
  };
  // ══════ fin triomphe ══════

  // ══════ fête : danse ══════
  // Le gagnant invente une danse ridicule, la coupe en guise de maraca ; les autres la copient un par un ; Jean-Mi s'y met le dernier, à contretemps,
  // et continue tout seul quand la musique s'arrête. P.surGag : 'geste' et 'musique' (elle part), 'copie' (à chaque danseur), 'numero', 'stop', 'fin'.
  const DA = { go: 0.45, temps: 0.45, copie: 2.3, dernier: 5.0, hote: 5.6, stop: 7.65, vu: 8.95, fin: 9.5 };
  // Une pose de la danse au temps b (en battements) : figure 0 la poule, 1 la toupie, 2 le twist, 3 la pose finale. a : 0..1, il s'y met.
  function pasDeDanse(b, fig) {
    const s = Math.sin(b * Math.PI), u = Math.abs(s), v = Math.sin(b * Math.PI * 2);
    if (fig === 0) return { y: u * 0.1, ry: s * 0.3, rz: s * 0.2, sy: 0.14 * (1 - u), b0: -0.75 - 0.75 * Math.abs(v), b1: 2.15 + 0.6 * s, hx: 0.3 * v, hy: s * 0.35 };
    if (fig === 1) return { y: u * 0.3, ry: b * TOUR / 4, rz: 0.12 * s, sy: 0.12 * (1 - u), b0: -1.6 - 0.25 * v, b1: 2.85, hx: -0.15, hy: 0 };
    if (fig === 2) return { y: 0, ry: s * 0.75, rz: Math.sin(b * Math.PI / 2) * 0.16, sy: 0.1 + 0.09 * Math.sin(b * Math.PI / 2), b0: -1.5 + 0.9 * s, b1: 1.95 + 0.9 * s, hx: 0.1, hy: -s * 0.6 };
    return { y: 0, ry: 0.25, rz: -0.2, sy: 0.05, b0: -0.75, b1: 2.6, hx: -0.12, hy: 0.35 };
  }
  const figure = b => [0, 1, 2, 0][Math.min(3, Math.floor(b / 4))];
  function danser(d, m, a) {
    const k = d.assis ? 0.9 : 1; corps(d, (m.y + (d.assis ? m.sy * 0.6 : 0)) * a, 0, m.ry * a, m.rz * a * k, 0, d.assis ? m.sy * 0.25 * a : m.sy * a);
    d.hd.rotation.set(m.hx * a, m.hy * a, -m.rz * a * 0.7); d.saute = 0; d.salue = 0; d.joie = 0;
  }
  NUMEROS.danse = {
    duree: () => DA.fin,
    hote(r, tg) {
      const b = (tg - DA.hote) / DA.temps * 0.8; r.haut = tg > DA.hote && tg < DA.vu && Math.sin(b * 1.7) > -0.3;
      r.rot = tg < DA.hote ? 1.05 : tg < DA.vu ? 0.35 + Math.sin(b * Math.PI * 0.5 + 1) * 0.75 : 0.35;
    },
    anime(q, G, c, tg, t) {
      const vis = yeux(c), J = hostParts.jambes;
      if (!G.c) { G.c = c; plansGag(c); G.eux = PD.ids.filter(i => candidats[i] && String(i) !== String(q.id)); }
      cadrer(G, tg < DA.copie - 0.1 ? 'gagJongle' : tg < DA.stop + 0.25 ? 'gagLarge' : tg < DA.fin + 4.2 ? 'gagHote' : 'podium', 5);
      const b = Math.max(0, (tg - DA.go) / DA.temps), fini = tg > DA.stop, pose = ease((tg - DA.stop) / 0.12), n = G.eux.length, lache = ease((tg - DA.fin - 0.3) / 0.4);
      const M = fini ? pasDeDanse(0, 3) : pasDeDanse(b, figure(b));
      if (tg > DA.go) { dire1(G, 'geste', G.tard); dire1(G, 'musique', G.tard); } if (tg > DA.stop) dire1(G, 'stop', G.tard); if (tg > DA.hote + 0.3) dire1(G, 'numero', G.tard);
      // le gagnant
      danser(c, M, (fini ? pose : ease((tg - DA.go) / 0.25)) * (1 - lache)); c.joie = tg > DA.fin ? 1 : 0; vis.y = tg < DA.go ? 0 : 0.45 + 0.4 * Math.abs(Math.sin(b * Math.PI)); vis.x = 0;
      const a0 = tg < DA.go ? 0 : 1, th = tg < DA.go ? LEVE - 0.7 * ease(tg / DA.go) : lache > 0 ? M.b1 + (LEVE - M.b1) * lache + Math.sin(t * 5) * 0.07 * lache : M.b1; brasFete(c, lache > 0 ? -2.4 - Math.sin(t * 9) * 0.2 : -0.35 + (M.b0 + 0.35) * a0, th); tenir(c, th, t);
      if (fini && !G.fete) { G.fete = true; if (!G.tard) feterDanse(c); }
      // les autres : ils le regardent, bouche bée, puis chacun s'y met à son tour
      G.eux.forEach((id, i) => {
        const d = candidats[id]; if (!d) return; const s = DA.copie + (n > 1 ? i * (DA.dernier - DA.copie) / (n - 1) : 0.4), w = yeux(d), a = ease((tg - s) / 0.3) * (1 - lache), cote = d.fin.x < c.fin.x ? 1 : -1;
        if (tg < s || lache >= 1) { if (tg < s) { d.saute = 0; d.joie = 0; d.guy.rotation.set(0, 0, 0); d.hd.rotation.set(-0.08, cote * 0.65 * ease((tg - 0.5) / 0.4), Math.sin(b * Math.PI) * 0.08); w.y = tg > 1 ? 0.25 : 0; } else if (tg < DA.fin + 0.8) installer(d); return; }
        redire(G, 'copie' + i, 'copie'); danser(d, M, a); brasFete(d, M.b0 * a - 0.16 * (1 - a), M.b1 * a + 0.16 * (1 - a)); w.y = 0.4 + 0.45 * Math.abs(Math.sin(b * Math.PI)); w.x = 0;
        if (d.jambettes) d.jambettes.forEach((l, k) => { l.rotation.x = -0.3 + Math.sin(b * Math.PI + k * 3) * 0.5; });
      });
      Object.values(tribune).forEach((x, i) => { if (tg > DA.copie + 0.8 + i * 0.25 && !fini) x.saute = temps + 0.2; });
      // Jean-Mi : plus lent, à contretemps ; il danse encore quand tout le monde s'est arrêté… puis il s'en aperçoit
      const h = (tg - DA.hote) / DA.temps * 0.8 + 0.45, av = ease((tg - DA.hote) / 0.4) * (1 - ease((tg - DA.vu) / 0.12)), z = Math.sin(h * Math.PI), u = Math.abs(z);
      if (av > 0) { host.position.y = u * 0.2 * av; host.rotation.z = z * 0.17 * av; host.scale.set(1 + (1 - u) * 0.05 * av, 1 - (1 - u) * 0.09 * av, 1 + (1 - u) * 0.05 * av); J.forEach((j, k) => { j.rotation.z = (k ? 1 : -1) * Math.max(0, k ? z : -z) * 0.75 * av; j.rotation.x = -Math.max(0, k ? z : -z) * 0.35 * av; }); hostParts.head.rotation.set(0.1 * av, z * 0.4 * av, -z * 0.22 * av); }
      else { hoteDroit(); if (tg > DA.vu && tg < DA.fin) { hostParts.head.rotation.set(0.05, 0.75 * Math.sin((tg - DA.vu) / (DA.fin - DA.vu) * Math.PI), 0); hostParts.sourcils.position.y = 0.3; } }
      if (tg > DA.fin) dire1(G, 'fin', G.tard);
    },
    ranger() { coupeG.visible = true; hoteDroit(); hostParts.jambes.forEach(j => { j.rotation.set(0, 0, 0); }); toutPoser(); },
  };
  function feterDanse(c) { P.confettis(c.g.position.x, c.g.position.y + 3.4, c.g.position.z - 0.75); }
  // ══════ fin danse ══════

  // ══════ fête : paillettes ══════
  // {genre: 'paillettes'}  Il secoue la coupe comme une bouteille de champagne : un jet de paillettes d'or balaie les autres, la tribune, le
  // public… et finit sur Jean-Mi, doré de la tête aux pieds. Il le reste pour sa réplique (q.gag.replique : sa durée), puis il s'ébroue.
  // P.surGag : 'geste' (il secoue), 'numero', 'pop' (le jet part), 'touche' (Jean-Mi), 'dore' (statue), 'fin', 'ebroue'. Durée fixe.
  const PA = { geste: 0.45, pop: 2.6, jm: 4.75, bout: 6.35, fin: 7.6 }, NB_PA = 420;
  const finPaillettes = q => PA.fin + Math.max(4.6, (q.gag.replique || 4) + 0.6);
  function dorer(g, v) { if (Math.abs((g.userData.dore || 0) - v) < 0.012 && v > 0 && v < 1 || (g.userData.dore || 0) === v) return; g.userData.dore = v; g.traverse(o => { if (o.isMesh && o.material.uniforms && o.material.uniforms.dore) o.material.uniforms.dore.value = v; }); }
  function gerbe() {                                      // toutes les paillettes en un seul objet
    if (RESERVE.gerbe) return RESERVE.gerbe;
    const m = new THREE.InstancedMesh(new THREE.PlaneGeometry(0.14, 0.14), new THREE.MeshBasicMaterial({ side: THREE.DoubleSide }), NB_PA), C = ['#ffc21f', '#fff0a8', '#ffa200', '#ffdc4a'].map(x => new THREE.Color(x).convertSRGBToLinear());
    for (let k = 0; k < NB_PA; k++) m.setColorAt(k, C[k % 4]); m.frustumCulled = false; m.visible = false; scene.add(m); return RESERVE.gerbe = m;
  }
  const paO = new THREE.Object3D(), paA = V3(), paB = V3();
  NUMEROS.paillettes = {
    duree: () => PA.fin,
    hote(r, tg) {
      if (fete) { r.rot = 0.4; return; }
      r.marche = false;
      if (tg < PA.pop) { r.rot = 1.05; r.haut = tg > 1.5; } else if (tg < PA.jm - 0.2) { r.rot = 1.05; r.haut = Math.sin(tg * 5) > 0; } else if (tg < PA.bout) { r.rot = 0.75; r.haut = true; } else { r.rot = 0.4; r.haut = true; }
    },
    vise(G, b, v) {                                       // où le jet tombe à l'instant b
      const K = G.K; let i = 0; while (i < K.length - 2 && b > K[i + 1][0]) i++;
      const e = ease((b - K[i][0]) / (K[i + 1][0] - K[i][0])); v.lerpVectors(K[i][1], K[i + 1][1], e);
      if (b > PA.jm) v.y += Math.sin((b - PA.jm) * 5.5) * 0.95 - 0.35;   // Jean-Mi : de la tête aux pieds
      return v;
    },
    anime(q, G, c, tg, t) {
      if (fete) tg = Math.max(tg, 60);
      const hd = c.hd, vis = hd.userData.peau.material.uniforms.visage.value, X = c.fin.x, H = c.fin.h, Z = c.fin.z, g = gerbe(), EB = finPaillettes(q);
      if (!G.c) {
        G.c = c; plansGag(c); G.eux = PD.ids.map(i => candidats[i]).filter(d => d && d !== c && d.fin); G.trib = Object.values(tribune);
        const sol = G.eux.filter(d => !d.fin.marche).sort((a, b) => b.fin.x - a.fin.x), tete = d => V3(d.fin.x, d.fin.h + 1.75, d.fin.z + 0.1), K = [[PA.pop, V3(X + 2.4, H + 3.4, Z + 1)]];
        sol.forEach((d, i) => { d.tPa = 3.0 + (i + 0.5) * 0.7 / sol.length; K.push([d.tPa, tete(d)]); });
        if (G.trib.length) K.push([3.85, V3(4.6, 2.0, -0.7)]);
        K.push([4.02, V3(X + 1.6, 2.4, Z + 7)], [4.2, V3(X - 0.8, 2.4, Z + 7)]);
        G.eux.filter(d => d.fin.marche).sort((a, b) => b.fin.x - a.fin.x).forEach(d => { d.tPa = d.fin.x > X ? 4.36 : 4.56; K.push([d.tPa, tete(d)]); });
        K.push([PA.jm, V3(POD_HOTE[0], 2.35, POD_HOTE[1] + 0.3)], [PA.bout + 1, V3(POD_HOTE[0], 2.35, POD_HOTE[1] + 0.3)]); G.K = K;
      }
      const bruit = (quoi, h) => { if (tg > h) dire1(G, quoi, G.tard); };
      cadrer(G, tg < PA.pop - 0.1 ? 'gagJongle' : tg < PA.bout + 0.1 ? 'gagLarge' : tg < EB - 0.5 ? 'gagHote' : 'podium', tg < PA.pop ? 4 : 6);
      bruit('geste', PA.geste); bruit('numero', 1.45); bruit('pop', PA.pop); bruit('touche', PA.jm); bruit('dore', PA.bout + 0.15);
      // le gagnant : la coupe à deux mains, il secoue de plus en plus vite, puis il arrose
      const jet = tg > PA.pop && tg < PA.bout, w = Math.max(0, tg - PA.geste), force = ease(w / 1.6), rend = ease((tg - PA.bout - 0.1) / 0.4);
      c.saute = 0; c.guy.position.y = 0; c.guy.rotation.set(0, 0, 0); c.guy.scale.set(1, 1, 1); c.joie = tg > PA.pop ? 1 : 0.3;
      if (rend >= 1) { tenir(c, LEVE + Math.sin(t * 5) * 0.07, t); bras(c, 0, 0, -2.5 - Math.sin(t * 9) * 0.2, -0.2); vis.y = 0.75; }
      else {
        const prend = ease(tg / 0.4) * (1 - rend), sec = tg < PA.pop && tg > PA.geste ? Math.sin(w * (9 + w * 5)) * force : 0; let cy = 0, inc = 0;
        if (tg > PA.pop) { this.vise(G, Math.min(tg, PA.bout), paA); cy = Math.atan2(paA.x - X, paA.z - Z); cy = Math.max(-1.5, Math.min(1.5, cy)); inc = ease((tg - PA.pop) / 0.12) * (1 - rend); cy *= inc; }
        const recul = jet ? 0.05 * Math.sin(tg * 41) : 0; c.guy.rotation.y = cy; c.guy.rotation.z = sec * 0.07; c.guy.position.y = Math.abs(sec) * 0.1; c.guy.rotation.x = -0.1 * inc;
        const ha = -0.75 - 0.42 * sec - 0.65 * inc; bras(c, 0, ha * prend, 0.42 * prend - 0.2 * (1 - prend), -0.35 * prend); bras(c, 1, ha * prend, LEVE * (1 - prend) - 0.42 * prend, -0.35 * prend);
        if (coupeG.parent !== c.guy) c.guy.add(coupeG); mainCoupe(c, LEVE, coupeG.position); paB.set(0.12 * (1 - inc), 0.66 + sec * 0.2 + inc * 0.5, 0.62 + recul); coupeG.position.lerp(paB, prend); coupeG.rotation.set(0.95 * inc, 0, -0.28 - 0.12 * prend * (1 - inc) + 0.28 * inc + sec * 0.2); coupeG.scale.setScalar(S_COUPE);
        hd.rotation.set(tg < PA.pop ? 0.18 * prend + sec * 0.1 : -0.12, 0, tg < PA.pop ? 0 : Math.sin(tg * 7) * 0.08); vis.x = tg < PA.pop ? 0.35 * force : 0; vis.y = tg < PA.pop ? 0.25 * force : 0.9;
      }
      // le jet : chaque paillette naît, vole vers le point visé à sa naissance, rebondit et retombe en papillonnant
      const L = 1.5, V = 0.42, eb = tg - EB; g.visible = tg > PA.geste + 0.5 && tg < PA.bout + L || eb > 0 && eb < 1.3;
      if (g.visible) {
        c.guy.updateWorldMatrix(true, false); const bouche = c.guy.localToWorld(V3(0, 1.75, 1.15)), petit = c.guy.localToWorld(V3(0.4, 1.5, 0.7));
        for (let k = 0; k < NB_PA; k++) {
          const a = hasard(k) * TOUR, r = hasard(k + 500), h = hasard(k + 900); let s = 0;
          if (eb > 0) { const f = eb - r * 0.35; if (f > 0) { const v = 1.2 + 2.2 * h; paO.position.set(POD_HOTE[0] + Math.cos(a) * (0.35 + v * f * 0.8), 0.7 + 2.6 * r + 1.6 * f - 3.4 * f * f, POD_HOTE[1] + Math.sin(a) * (0.35 + v * f * 0.8)); s = paO.position.y > 0.05 ? 1 : 0; } }
          else {
            const n = Math.floor((tg - k * L / NB_PA) / L), b = n * L + k * L / NB_PA, f = tg - b;
            if (b > PA.pop && b < PA.bout) {
              this.vise(G, b, paB); paB.x += Math.cos(a) * r * 0.55; paB.y += (h - 0.5) * 0.9; paB.z += Math.sin(a) * r * 0.35; const e = Math.min(1, f / V);
              paO.position.lerpVectors(bouche, paB, e); paO.position.y += Math.sin(e * Math.PI) * 0.5; s = 0.7 + 0.7 * e;
              if (f > V) { const d = f - V; paO.position.x += Math.cos(a) * d * (0.5 + h); paO.position.z += Math.abs(Math.sin(a)) * d * 0.9; paO.position.y += d * 1.1 * h - d * d * 3.2; s = paO.position.y > 0.05 ? 1.2 : 0; }
            } else if (b > PA.geste + 0.4 && b < PA.pop && k % 5 === 0 && f < 0.8) { paO.position.set(petit.x + Math.cos(a) * f * 0.7, petit.y + f * 1.6 - f * f * 3, petit.z + Math.sin(a) * f * 0.6); s = 0.8; }   // ça mousse déjà
          }
          paO.rotation.set(tg * 9 + k, tg * 7 + k * 2, 0); paO.scale.setScalar(s || 0.0001); paO.updateMatrix(); g.setMatrixAt(k, paO.matrix);
        }
        g.instanceMatrix.needsUpdate = true;
      }
      // les autres : arrosés, ils se protègent, puis ils sautent de joie, mouchetés d'or
      const part = 1 - ease((tg - EB) / 0.7);
      G.eux.forEach(d => {
        const f = tg - d.tPa, p = f > -0.25 && f < 0.75 ? Math.sin((f + 0.25) * Math.PI) : 0, w = d.hd.userData.peau.material.uniforms.visage.value; dorer(d.guy, Math.max(0, 0.26 * ease(f / 0.3) * part));
        if (f < 0.75) d.saute = 0; else if (f < 1.6 && !G.tard) d.saute = Math.max(d.saute, temps + 0.4);
        if (p > 0) { w.x = p; w.y = 0.6 * p; d.guy.rotation.z += (d.fin.x > X ? -1 : 1) * 0.2 * p; if (!d.animal) [0, 1].forEach(k => bras(d, k, -1.9 * p, (k ? -0.35 : 0.35) * p, -0.9 * p)); d.hd.rotation.x = -0.2 * p; }
        else if (tg < PA.pop && tg > 1.2) { w.y = 0.35; d.hd.rotation.y = Math.max(-0.7, Math.min(0.7, (X - d.fin.x) * 0.5)); }
      });
      G.trib.forEach((T, i) => { const f = tg - 3.75 - (i % 5) * 0.05; dorer(T.g, Math.max(0, 0.3 * ease(f / 0.3) * part)); if (f > 0.3 && f < 1.2 && !G.tard) T.saute = temps + 0.3; });
      // Jean-Mi : il se débat, puis plus rien ne bouge… une statue
      const o = hostParts, hv = o.head.userData.peau.material.uniforms.visage.value, f = tg - PA.jm; dorer(host, tg > EB + 0.55 ? 0 : Math.max(0, 1.02 * Math.min(1, f / (PA.bout - PA.jm - 0.15)) * part));
      if (f > -0.1 && tg < PA.bout) { hv.x = 1; hv.y = Math.max(hv.y, 0.55 + 0.3 * Math.sin(tg * 17)); o.body.rotation.z += Math.sin(tg * 13) * 0.1; o.body.rotation.x -= 0.14; o.head.rotation.y += Math.sin(tg * 11) * 0.35; o.banane.rotation.x -= 0.35 + Math.sin(tg * 23) * 0.2; }
      else if (tg > PA.bout && tg < PA.fin) { const u = tg - PA.bout; o.head.rotation.set(0, 0, 0); o.body.rotation.set(0, 0, 0); hv.x = u < 0.45 || (u > 0.62 && u < 0.7) || (u > 0.8 && u < 0.88) ? 1 : 0; }   // il cligne des yeux, incrédule
      else if (eb > 0 && eb < 0.75) { o.body.rotation.y += Math.sin(eb * 34) * 0.45; o.head.rotation.y -= Math.sin(eb * 34) * 0.5; o.head.rotation.z += Math.sin(eb * 34 + 1) * 0.2; hv.x = 1; }
      bruit('fin', PA.fin); bruit('ebroue', EB);
    },
    ranger(G) { dorer(host, 0); (G.eux || []).forEach(d => dorer(d.guy, 0)); (G.trib || []).forEach(T => dorer(T.g, 0)); },
  };
  // ══════ fin paillettes ══════

  // ══════ fête : photo ══════
  // {genre: 'photo'}  « Venez ! » : tout le monde se serre autour du gagnant (la tribune devant, Jean-Mi arrive en courant), trois bips, un flash,
  // et chacun fait sa grimace. La photo est la vraie : UNE image de la scène rendue dans une petite cible, puis affichée sur l'écran du
  // plateau, encadrée. Elle est posée devant l'écran, dont le contenu ne change pas.
  // P.surGag : 'geste' (il appelle), 'numero', 'bip0' à 'bip2', 'flash', 'photo' (elle tombe sur l'écran), 'fin', 'range'. Durée fixe.
  const PH = { geste: 0.3, part: 0.6, la: 2.5, bip: [3.0, 3.6, 4.2], flash: 4.85, photo: 5.75, rentre: 7.3, chez: 8.5, fin: 8.9, range: 15.5 };
  Object.assign(GEOS, { apBoite: () => boite(0.66, 0.46, 0.3, 0.07), apPied: () => new THREE.CylinderGeometry(0.03, 0.022, 2.1, 7), cadrePhoto: () => boite(10.6, 7.1, 0.12, 0.12), langue: () => boite(0.1, 0.17, 0.035, 0.017) });
  OBJETS.appareil = m => { const N = '#2b2140'; m('apBoite', N, 0, 0, 0, 1, 1, 1, { brille: 0.7 }); m('ecouteur', '#17131c', 0, 0, -0.22, 1.7, 2, 1.7).rotation.x = DEMI; m('boitier', '#8fd8ff', 0, -0.02, 0.13, 1.15, 1.35, 1, { emissiveIntensity: 0.35 }); m('boitier', '#ff3d8b', 0, 0.28, 0, 0.7, 0.5, 2); m('ecouteur', '#ffd23f', 0.22, 0.25, 0, 0.55, 0.5, 0.55);
    [[0.24, 0.12], [-0.24, 0.12], [0, -0.28]].forEach(p => { const b = m('apPied', '#ffd23f', p[0] * 1.25, -1.2, p[1] * 1.25); b.rotation.set(-p[1] * 1.05, 0, p[0] * 1.05); }); };
  OBJETS.lampePhoto = m => { m('bouton', '#ff2020', 0, 0, 0, 1.5, 1.5, 1.5, { emissiveIntensity: 1 }); };
  [0, 1, 2].forEach(k => { OBJETS['langue' + k] = m => { m('langue', '#ff5f7d', 0, 0, 0).rotation.x = -0.35; }; });
  let PHOTO = null;                                       // { cible, oeil, cadre, tirage, flash } : construit une seule fois
  function labo() {
    if (PHOTO) return PHOTO;
    const w = 640, h = 360, cible = renderer.capabilities.isWebGL2 ? new THREE.WebGLMultisampleRenderTarget(w, h) : new THREE.WebGLRenderTarget(w, h); cible.texture.encoding = THREE.sRGBEncoding;
    const cadre = new THREE.Group(); mesh(geoAcc('cadrePhoto'), toon('#fffaf0', { emissiveIntensity: 0.55 }), 0, -0.42, 0, cadre);
    const tirage = mesh(new THREE.PlaneGeometry(9.8, 5.51), new THREE.MeshBasicMaterial({ map: cible.texture }), 0, 0.14, 0.075, cadre);
    const mot = canvasTex(768, 96, (g, W, H) => { g.fillStyle = '#fffaf0'; g.fillRect(0, 0, W, H); g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillStyle = '#b3166b'; g.font = 'italic bold 64px ' + TEXT; g.fillText('♥ La photo de famille ♥', W / 2, H / 2 + 4); });
    mesh(new THREE.PlaneGeometry(8.4, 1.05), new THREE.MeshBasicMaterial({ map: mot }), 0, -3.24, 0.075, cadre); cadre.visible = false; scene.add(cadre);
    const flash = mesh(new THREE.PlaneGeometry(4, 3), new THREE.MeshBasicMaterial({ color: '#fff', transparent: true, depthTest: false, depthWrite: false }), 0, 0, 0, scene); flash.renderOrder = 99; flash.frustumCulled = false; flash.visible = false;
    return PHOTO = { cible, oeil: new THREE.PerspectiveCamera(27, w / h, 0.5, 80), cadre, tirage, flash };
  }
  NUMEROS.photo = {
    duree: () => PH.fin,
    hote(r, tg) {
      if (fete) { r.rot = 0.4; return; }                  // l'écran final n'attend pas
      const G = PD && PD.coupe && PD.coupe.G; if (!G || !G.jm) return; const d = [G.jm[0] - POD_HOTE[0], G.jm[1] - POD_HOTE[1]], va = tg > 1.35 && tg < PH.la + 0.1, re = tg > PH.rentre && tg < PH.chez;
      r.marche = va || re; r.haut = tg > PH.flash - 0.15 && tg < PH.photo || tg > PH.fin; r.rot = va ? Math.atan2(d[0], d[1]) : re ? Math.atan2(-d[0], -d[1]) : tg < 1.35 ? 1.05 : tg < PH.photo ? 0.12 : tg < PH.rentre ? 2.7 : 0.4;
      this.placeHote(G, tg);
    },
    placeHote(G, tg) { const e = tg < 5 ? ease((tg - 1.35) / (PH.la + 0.1 - 1.35)) : 1 - ease((tg - PH.rentre) / (PH.chez - PH.rentre)); host.position.x = POD_HOTE[0] + (G.jm[0] - POD_HOTE[0]) * e; host.position.z = POD_HOTE[1] + (G.jm[1] - POD_HOTE[1]) * e; },
    prepare(q, G, c) {
      const X = c.fin.x, eux = PD.ids.map(i => candidats[i]).filter(d => d && d !== c && d.fin), sol = eux.filter(d => !d.fin.marche).sort((a, b) => a.fin.x - b.fin.x), T = Object.values(tribune), pas = sol.length > 4 ? 0.98 : 1.08;
      G.c = c; plansGag(c); labo(); G.places = eux.filter(d => d.fin.marche).map((d, k) => ({ d, k, x: d.fin.x + (d.fin.x < X ? 0.36 : -0.36), z: d.fin.z + 0.1, h: d.fin.h, pr: 0, cote: d.fin.x < X ? 1 : -1 }));
      sol.forEach((d, i) => G.places.push({ d, k: i + 2, x: X + 0.15 + (i - (sol.length - 1) / 2) * pas, z: POD.z + 1.75, h: 0, pr: i * 0.13, cote: i < (sol.length - 1) / 2 ? 1 : i > (sol.length - 1) / 2 ? -1 : 0 }));
      G.jm = sol.length ? [Math.min(X + 0.15 - (sol.length - 1) / 2 * pas - 1.15, X - 1.6), POD.z + 1.7] : [eux.length ? X - 2.25 : X - 1.3, POD.z + 1.35];
      const pt = Math.min(0.78, 6.6 / Math.max(1, T.length)); G.trib = T.map((o, i) => ({ o, i, q: o.g.quaternion.clone(), de: o.g.position.clone(), a: V3(X - 0.1 + (i - (T.length - 1) / 2) * pt, 0, POD.z + 2.75) }));
      G.tetes = {}; Object.values(candidats).forEach(d => { G.tetes[d.n] = d.hd.scale.clone(); });
      // l'œil de l'appareil : tout le groupe, au plus juste
      const xs = G.places.map(p => p.x).concat([G.jm[0], X], G.trib.map(p => p.a.x)), a = Math.min.apply(null, xs) - 0.6, b = Math.max.apply(null, xs) + 0.6, o = labo().oeil, v = Math.tan(27 * Math.PI / 360), bas = T.length ? 2.55 : 2.72, D = Math.max((b - a) / 2 / (v * 16 / 9), (T.length ? 2.6 : 2.1) / v) + 0.8;
      o.position.set((a + b) / 2, 3.5, POD.z + 1 + D); o.lookAt((a + b) / 2, bas + (T.length ? 0 : 0.12), POD.z + 1); o.updateMatrixWorld(true);
      PLANS.gagPhoto = { pos: [(a + b) / 2 + 0.35, 3.5, POD.z + 2.2 + D * 0.72], look: [(a + b) / 2 + 0.35, 2.35, POD.z] }; G.ap = V3((a + b) / 2 + 0.6 + (b - a) * 0.31, 2.15, POD.z + 2.2 + D * 0.72 - 4.0);
      PLANS.gagEcran = { pos: [0.3, 5.7, POD.z + 4.3], look: [0, 6.0, -11] };
    },
    // Tout le monde à l'heure tg (rien d'autre ne compte : la photo est prise en rejouant l'heure du flash).
    jouer(q, G, c, tg, t) {
      const gr = tg > PH.flash - 0.12 ? ease((tg - PH.flash + 0.12) / 0.1) * (1 - ease((tg - PH.photo + 0.15) / 0.25)) : 0, vu = ease((tg - PH.photo) / 0.4) * (1 - ease((tg - PH.rentre + 0.1) / 0.3)), pret = tg > PH.la && tg < PH.flash;
      const face = (d, k, cote) => {                      // la pose, puis la grimace du k-ième
        const hd = d.hd, v = hd.userData.peau.material.uniforms.visage.value, S = G.tetes[d.n], B = (i, x, z, u) => { if (!d.animal) bras(d, i, x, z, u); }; d.saute = 0; d.salue = 0; d.joie = 0; hd.scale.copy(S);
        if (pret) { v.x = 0; v.y = 0.3; hd.rotation.set(-0.04, 0, -cote * 0.12 + Math.sin(tg * 2.3 + k) * 0.04); d.guy.rotation.z = -cote * 0.09 + Math.sin(tg * 5 + k * 2) * 0.015; }
        if (vu > 0) { d.guy.rotation.y = Math.PI * vu * (cote < 0 ? -1 : 1); hd.rotation.set(-0.3 * vu, 0, 0); v.y = 0.6 * vu; }
        if (!gr) return; const g = k % 6; v.x = 0; v.y = 0; d.guy.rotation.z = -cote * 0.12;
        if (g === 0) { hd.scale.set(S.x * 1.28, S.y * 0.8, S.z); hd.rotation.set(0, 0, 0.3); v.y = 1; B(0, 0, -2.5, -1.5); B(1, 0, 2.5, -1.5); }                 // la tête écrasée, les bras en l'air
        else if (g === 1) { v.x = 1; v.y = 0.55; hd.rotation.set(-0.15, 0.2, -0.38); B(1, 0, 2.75, 0); }                                                       // les yeux fermés, évidemment
        else if (g === 2) { hd.scale.set(S.x * 0.84, S.y * 1.24, S.z); v.y = 1; hd.rotation.set(-0.1, -0.25, 0.12); B(0, -2.6, 0.3, -1.3); B(1, -2.6, -0.3, -1.3); }   // le cri
        else if (g === 3) { hd.rotation.set(0.05, 0.65, -0.3); v.y = 0.35; B(0, 0, -2.9, 0); B(1, -1.6, -0.2, -0.6); }                                        // il regarde ailleurs
        else if (g === 4) { hd.scale.set(S.x * 1.12, S.y * 0.88, S.z); hd.rotation.set(0.1, -0.1, 0.45); v.x = 0.55; v.y = 0.8; B(0, 0, -1.9, -2.0); B(1, 0, 1.9, -2.0); }
        else { hd.rotation.set(-0.35, 0, -0.15); v.x = 0.75; v.y = 1; B(0, 0, -2.2, -0.9); B(1, 0, 2.9, 0); }
        if (gr < 1) hd.scale.lerp(S, 1 - gr);
        const l = !d.animal && d.assis !== 'bebe' && g !== 2 && g !== 5 && (g === 3 ? 0 : g === 4 ? 1 : g === 0 ? 2 : -1), o = l !== false && l >= 0 && objet('langue' + l); if (o && !G.lg[l]) { G.lg[l] = true; sur(o, hd); o.position.set(0.02, -0.24, 0.335); o.rotation.set(0, 0, 0); o.scale.setScalar(1.15 * gr + 0.01); }
      };
      G.lg = {}; [0, 1, 2].forEach(k => { objet('langue' + k).visible = false; });
      G.places.forEach(p => {
        const d = p.d, f = d.fin, D = Math.hypot(p.x - f.x, p.z - f.z), va = Math.min(1, Math.max(0, (tg - PH.part - p.pr) / (PH.la - PH.part - 0.55))), re = Math.min(1, Math.max(0, (tg - PH.rentre - p.pr * 0.5) / (PH.chez - PH.rentre - 0.3))), e = ease(va) - ease(re), bouge = va > 0 && va < 1 || re > 0 && re < 1, sens = re > 0 ? -1 : 1, u = re > 0 ? re : va, sauts = Math.max(1, Math.round(D * 1.3));
        d.guy.position.y = 0; d.guy.rotation.set(0, 0, 0); d.guy.scale.set(1, 1, 1);
        d.g.position.set(f.x + (p.x - f.x) * e, f.h + (bouge ? Math.abs(Math.sin(u * Math.PI * sauts)) * (d.assis ? 0.22 : 0.3) : 0), f.z + (p.z - f.z) * e + 0.75); if (d.plaque) d.plaque.visible = f.marche || e < 0.02;
        face(d, p.k, p.cote);
        if (bouge) { d.guy.rotation.y = f.marche ? 0 : Math.atan2(sens * (p.x - f.x), sens * (p.z - f.z)) * Math.sin(Math.min(1, u * 1.15) * Math.PI); d.guy.rotation.z = Math.sin(u * Math.PI * sauts * 2) * 0.05; d.joie = 0.6; }
      });
      G.trib.forEach(p => {
        const o = p.o, g = o.g, va = ease((tg - PH.part - (p.i % 6) * 0.08) / 1.35), re = ease((tg - PH.rentre - (p.i % 6) * 0.03) / 1.0), e = va - re, v = g.userData.peau.material.uniforms.visage.value; g.position.lerpVectors(p.de, p.a, e); g.position.y += Math.sin(e * Math.PI) * 1.3 + (pret ? Math.abs(Math.sin(tg * 3 + p.i)) * 0.03 : 0); g.quaternion.copy(p.q); if (e > 0) g.quaternion.slerp(paO.quaternion.set(0, 0, 0, 1), e);
        if (gr) { g.rotateZ((p.i % 2 ? 1 : -1) * 0.32 * gr); v.y = p.i % 3 ? 1 : 0.3; v.x = p.i % 3 === 1 ? 1 : 0; } if (vu) g.rotateY(Math.PI * vu); if (e > 0.5) ombre(g.position.x, 0, g.position.z, 0.85, 0.7);
      });
      // le gagnant, au milieu : il appelle, il pose, la coupe bien haut
      c.guy.position.y = 0; c.guy.rotation.set(0, 0, 0); c.guy.scale.set(1, 1, 1); const v = c.hd.userData.peau.material.uniforms.visage.value; face(c, 0, 0);
      tenir(c, LEVE + (gr ? 0 : Math.sin(tg * 5) * 0.05), t); if (tg < PH.la) { const w = Math.sin(tg * 9) * 0.5; bras(c, 0, -0.5, -1.7, -0.9 + w); v.y = 0.75; c.hd.rotation.y = Math.sin(tg * 2.5) * 0.5; c.guy.position.y = Math.abs(Math.sin(tg * 5)) * 0.06; }
      else if (pret) bras(c, 0, 0, -0.75, -1.9); else if (gr) bras(c, 0, 0, -2.4, -1.6); else if (tg > PH.chez) { bras(c, 0, 0, -2.5 - Math.sin(t * 9) * 0.2, -0.2); v.y = 0.7; c.joie = 1; }
      // Jean-Mi se penche dans le cadre ; au flash, il a les yeux fermés et la moumoute qui décolle
      const o = hostParts, hv = o.head.userData.peau.material.uniforms.visage.value, mo = o.moumoute, dc = tg > PH.flash - 0.12 ? Math.max(0, Math.sin(Math.min(1, (tg - PH.flash + 0.12) / 0.95) * Math.PI)) : 0;
      if (tg > PH.la && tg < PH.photo) { o.body.rotation.set(0, 0, -0.13); o.head.rotation.set(0, 0.05, -0.1); }
      if (gr) { hv.x = 1; hv.y = 0.9 * gr; o.head.rotation.set(-0.12, 0.1, 0.22); } if (!G.moLibre || dc > 0) { mo.position.y = 0.34 * dc; mo.rotation.z = 0.28 * dc; G.moLibre = dc <= 0; }
      if (vu) o.head.rotation.x = -0.25;
      return gr;
    },
    anime(q, G, c, tg, t) {
      if (fete) tg = Math.max(tg, 60);
      if (!G.c) this.prepare(q, G, c);
      const L = labo(), ap = objet('appareil'), la = objet('lampePhoto'), bruit = (quoi, h) => { if (tg > h) dire1(G, quoi, G.tard); };
      if (tg >= PH.flash && !G.prise && tg < PH.range) {  // clic : une seule image, à l'heure exacte du flash
        G.prise = true; const hp = host.position.clone(), hr = host.rotation.y, n = ombres.count; this.jouer(q, G, c, PH.flash + 0.06, t); this.placeHote(G, PH.flash); host.rotation.y = 0.12;
        ap.visible = la.visible = L.cadre.visible = L.flash.visible = P.conf.visible = false; ombres.instanceMatrix.needsUpdate = true;
        const vieux = renderer.getRenderTarget(); renderer.setRenderTarget(L.cible); renderer.render(scene, L.oeil); renderer.setRenderTarget(vieux);
        host.position.copy(hp); host.rotation.y = hr; ombres.count = n;
      }
      cadrer(G, tg < PH.part + 0.2 ? 'gagLarge' : tg < PH.photo - 0.15 ? 'gagPhoto' : tg < PH.chez - 0.25 ? 'gagEcran' : tg < PH.fin + 4.2 ? 'gagHote' : 'podium', tg < PH.photo - 0.2 ? 4 : 6);
      this.jouer(q, G, c, tg, t);
      bruit('geste', PH.geste); bruit('numero', 1.3); PH.bip.forEach((h, i) => bruit('bip' + i, h)); bruit('flash', PH.flash); bruit('photo', PH.photo);
      // l'appareil sur son trépied, et sa lampe rouge
      const m = ease((tg - 1.0) / 0.5) * (1 - ease((tg - PH.photo) / 0.4)); ap.visible = m > 0.01; sur(ap, scene); ap.visible = m > 0.01; ap.position.set(G.ap.x, G.ap.y - 3.2 * (1 - m), G.ap.z); ap.scale.setScalar(1); ap.rotation.set(0, 0.28, 0);
      sur(la, scene); la.visible = ap.visible && PH.bip.some(h => tg > h && tg < h + 0.3); la.position.set(G.ap.x - 0.2, G.ap.y + 0.29, G.ap.z + 0.12); la.scale.setScalar(1.4);
      // un seul flash, doux
      const e = (tg - PH.flash) / 0.65; L.flash.visible = e >= 0 && e < 1; if (L.flash.visible) { L.flash.material.opacity = 0.72 * (1 - e) * (1 - e); L.flash.quaternion.copy(camera.quaternion); L.flash.position.set(0, 0, -1).applyQuaternion(camera.quaternion).add(camera.position); }
      // la photo tombe devant l'écran, se balance, et se développe
      const f = tg - PH.photo, u = tg - PH.range; L.cadre.visible = !!G.prise && f > 0 && u < 0.7;
      if (L.cadre.visible) { const b = Math.min(1, f / 0.4), z = Math.exp(-Math.max(0, f - 0.4) * 2.2); L.cadre.position.set(0, 6.5 + 7.5 * (1 - b * b) + Math.abs(Math.sin(Math.max(0, f - 0.4) * 9)) * 0.35 * z * (f > 0.4 ? 1 : 0) + 8 * (u > 0 ? ease(u / 0.7) : 0), -10.6); L.cadre.scale.setScalar(1.12); L.cadre.rotation.z = -0.035 + Math.sin(f * 6) * 0.05 * z; L.tirage.material.color.setScalar(0.03 + 0.97 * ease((f - 0.45) / 0.8)); }
      bruit('fin', PH.fin); bruit('range', PH.range);
      if (tg > PH.fin && !G.fete) { G.fete = true; if (!G.tard) feter(c); }
    },
    ranger(G) {
      if (!G.c) return; if (PHOTO) PHOTO.cadre.visible = PHOTO.flash.visible = false; remettreMoumoute();
      G.trib.forEach(p => { p.o.g.position.copy(p.de); p.o.g.quaternion.copy(p.q); });
      Object.values(candidats).forEach(d => { if (G.tetes[d.n]) d.hd.scale.copy(G.tetes[d.n]); if (d.couche) return; d.guy.position.y = 0; d.guy.rotation.set(0, 0, 0); d.guy.scale.set(1, 1, 1); installer(d); if (d.hPod !== undefined && d.fin) { d.plaque.visible = true; poser(d, d.fin.x, d.fin.z, d.fin.h, d.fin.marche); } });
    },
  };
  // ══════ fin photo ══════

  // ───────── la course (Un, deux, trois… Paillettes !) ─────────
  // Usage (depuis ecran.html) :
  //   P.course([{id, couleur}])   tout le monde descend sur la ligne de départ, au fond ; Jean-Mi au premier plan, à gauche.
  //                       À rappeler sans crainte. P.course(null) : chacun retrouve son pupitre ou la tribune.
  //   P.coureur(id, p, marche, arrive)   à chaque image : où il en est (0 : départ, 1 : Jean-Mi), s'il avance, s'il est arrivé.
  //   P.reculer(id)       pris ! Il s'envole en arrière jusqu'à sa nouvelle place (celle donnée ensuite par P.coureur).
  //   P.auDessus(id)      où est sa tête sur la page ({ x, y } de 0 à 1, k : taille), pour l'étiquette de son nom.
  // Les huit premiers sont les candidats des pupitres ; ceux de la tribune (plus de 8 joueurs) courent aussi, en version simple.
  const COU = { z0: -7.4, z1: 2.3, x0: 0.5, x1: 2.0, l0: 14.5, l1: 10.2, hote: [-4.9, 4.0] };
  let CR = null, lignesG = null;
  const voie = (k, n, p) => { const e0 = Math.min(2.3, COU.l0 / n), e1 = Math.min(1.75, COU.l1 / n), d = k - (n - 1) / 2; return (COU.x0 + d * e0) * (1 - p) + (COU.x1 + d * e1) * p; };
  function tracerVoies(liste) {
    if (lignesG) { scene.remove(lignesG); lignesG.traverse(o => { if (o.geometry) o.geometry.dispose(); }); }
    lignesG = new THREE.Group(); scene.add(lignesG);
    const n = liste.length, pos = [], col = [], idx = [];
    liste.forEach((j, k) => {   // un couloir à sa couleur, qui se resserre vers Jean-Mi
      const c = coul(j.couleur), m = 0.44, a = (kk, p) => voie(k + kk, n, p), z0 = COU.z0 - 0.5, z1 = COU.z1 + 0.6, o = k * 4;
      const larg = n === 1 ? 0.8 : 0;
      [[a(-m, 0) - larg, z0], [a(m, 0) + larg, z0], [a(m, 1) + larg, z1], [a(-m, 1) - larg, z1]].forEach(q => { pos.push(q[0], 0.02, q[1]); col.push(c.r, c.g, c.b); });
      idx.push(o, o + 2, o + 1, o, o + 3, o + 2);
    });
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pos), 3)); g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(col), 3)); g.setIndex(idx);
    const v = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.5, depthWrite: false, side: THREE.DoubleSide })); lignesG.add(v);
    // l'arrivée : un damier ; le départ : un trait blanc
    const damier = canvasTex(512, 64, (x, w, h) => { for (let i = 0; i < 32; i++) for (let q = 0; q < 4; q++) { x.fillStyle = (i + q) % 2 ? '#fff' : '#2a1245'; x.fillRect(i * w / 32, q * h / 4, w / 32, h / 4); } });
    const L1 = Math.min(1.75, COU.l1 / n) * n + 0.4, L0 = Math.min(2.3, COU.l0 / n) * n + 0.3;
    [[L1, 0.75, COU.x1, COU.z1 + 0.55, damier], [L0, 0.18, COU.x0, COU.z0 + 0.55, null]].forEach(q => {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(q[0], q[1]).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial(q[4] ? { map: q[4] } : { color: '#fff' })); m.position.set(q[2], 0.035, q[3]); lignesG.add(m);
    });
  }
  function deuxPieds(c, petit, hote) {
    [-1, 1].forEach(s => {
      const l = new THREE.Group(); l.position.set(s * (petit ? 0.12 : 0.17), petit ? 0.1 : 0.42, 0); hote.add(l);
      if (!petit) mesh(new THREE.CylinderGeometry(0.09, 0.08, 0.4, 8), toon('#1c1033'), 0, -0.2, 0, l);
      if (petit) mesh(new THREE.SphereGeometry(0.1, 10, 8), matTrib('#fff'), 0, -0.07, 0.07, l).scale.set(1, 0.5, 1.6); else soulier(c.av, l, 0, -0.355, 0.07);
      if (!petit) souder(l); c.pieds.push(l);
    });
  }
  function descendre(c, id) {   // quitte son pupitre (ou la tribune) : debout, deux pieds qui marchent
    const petit = !c.guy;
    c.cr = { p: 0, marche: false, arrive: false, vol: null, x: null, pas: hasard(+id || 1) * 6, elan: 0, base: petit ? { p: c.g.position.clone(), q: c.g.quaternion.clone(), s: c.g.scale.x } : null };
    if (petit) { c.g.rotation.set(0, 0, 0); c.g.scale.setScalar(c.cr.base.s * 1.42); }
    else { c.pod.visible = false; installer(c); c.g.rotation.set(0, 0, 0); }
    if (!c.pieds) {
      const hote = petit ? c.g : c.guy; c.pieds = [];
      if (c.assis) {                                      // le Bébé rampe, le Chat et le Chien trottent : un corps à quatre pattes prend la place du corps assis
        c.pieds.push(quatreDe(c).g);
      }
      else deuxPieds(c, petit, hote);
    }
    c.pieds.forEach(x => { x.visible = true; }); coucher(c, true);
  }
  function quatreDe(c) {
    if (c.quatre) return c.quatre;
    const petit = !c.guy; c.quatre = quatrePattes(c.assis, c.col, petit ? matTrib : x => toon(x, { brille: 0.12 }), petit ? c.g : c.guy);
    if (petit) c.quatre.g.scale.setScalar(0.694); return c.quatre;
  }
  // Le corps assis s'efface derrière le corps à quatre pattes (et l'inverse) ; la tête descend à sa place.
  function coucher(c, oui) {
    if (!c.quatre) return;
    c.couche = oui; c.quatre.g.visible = oui;
    const h = c.hd || c.tete4, t = c.quatre.tete, e = c.hd ? 1 : 0.694;
    (c.hd ? [c.tronc, ...c.bras, ...c.jambettes] : [c.corps4]).forEach(x => { x.visible = !oui; });
    if (oui) h.position.set(0, t[0] * e, t[1] * e); else h.position.set(0, c.hd ? 1.85 : 0.98, 0);
  }
  function remonter(c) {
    coucher(c, false);
    if (c.pieds) c.pieds.forEach(x => { x.visible = false; x.rotation.x = 0; });
    if (!c.guy) { c.g.position.copy(c.cr.base.p); c.g.quaternion.copy(c.cr.base.q); c.g.scale.setScalar(c.cr.base.s); delete c.cr; return; }
    delete c.cr; c.pod.visible = true; c.saute = 0; c.guy.rotation.set(0, 0, 0); c.guy.scale.set(1, 1, 1);
    c.g.position.set(c.siege[0], 0, c.siege[1]); c.g.lookAt(2.5, 0, 16); installer(c);
  }
  const figurant = id => candidats[id] || tribune[id];
  P.course = function (liste) {
    if (!P.ok) return;
    const sig = liste && liste.length ? liste.map(j => j.id + j.couleur).join('|') : '';
    if (sig === (CR ? CR.sig : '')) return;
    if (!sig) {
      CR = null; if (lignesG) lignesG.visible = false;
      Object.values(candidats).concat(Object.values(tribune)).forEach(c => { if (c.cr) remonter(c); });
      if (gradins) gradins.visible = Object.keys(tribune).length > 0;
      hostParts.desk.visible = true; delete P.h.z; P.h.cache = false; host.position.set(P.h.x, 0, 1.6);
      return;
    }
    CR = { sig, ids: liste.map(j => String(j.id)) }; tracerVoies(liste);
    hostParts.desk.visible = false; P.h.x = COU.hote[0]; P.h.z = COU.hote[1]; host.position.set(COU.hote[0], 0, COU.hote[1]);
  };
  P.placeHoteCourse = () => { if (CR) { P.h.x = COU.hote[0]; P.h.z = COU.hote[1]; } };
  P.coureur = function (id, p, marche, arrive) {
    const c = figurant(id); if (!CR || !c || !c.cr) return;
    const q = c.cr; q.cible = p; q.marche = marche; if (arrive && !q.arrive) { q.arrive = true; c.saute = temps + 3; } if (!arrive) q.arrive = false;
  };
  P.reculer = function (id) { const c = figurant(id); if (CR && c && c.cr) c.cr.vol = { t0: reel, de: c.cr.p }; };
  P.auDessus = function (id) {
    const c = figurant(id); if (!P.ok || !actif || !c || !c.cr) return null;
    const p = c.g.position, h = c.quatre ? (c.quatre.tete[0] + 0.62) * (c.guy ? 1 : 0.694 * c.g.scale.x) : c.guy ? 2.25 + ((SOMMET[c.av] || 0.29) - 0.29) : 1.95 * c.cr.base.s, v = vTmp.set(p.x, h + (c.cr.haut || 0), c.guy ? p.z - 0.75 : p.z), d = v.distanceTo(camera.position); v.project(camera);
    return { x: (v.x + 1) / 2, y: (1 - v.y) / 2, k: 1 / (d * Math.tan(camera.fov * Math.PI / 360)) };
  };
  // Les places de tout le monde, à chaque image. Celui qui avance sautille sur la pointe des pieds ; à l'arrêt, une vraie statue.
  function animerCourse(t, dtr) {
    if (gradins) gradins.visible = false;
    const n = CR.ids.length;
    CR.ids.forEach((id, k) => {
      const c = figurant(id); if (!c) return;
      if (!c.cr) descendre(c, id);
      const q = c.cr, cible = q.cible || 0, v = q.vol, e = v ? Math.min(1, (reel - v.t0) / 0.75) : 1;
      if (v) { q.p = v.de + (cible - v.de) * ease(e); q.haut = Math.sin(e * Math.PI) * 1.15; if (e >= 1) q.vol = null; }
      else { q.p += (cible - q.p) * (1 - Math.exp(-dtr * 14)); q.haut = 0; }
      q.elan += ((q.marche && !v ? 1 : 0) - q.elan) * Math.min(1, dtr * 14); if (q.marche) q.pas += dtr * 11;
      const x = voie(k, n, q.p), z = COU.z0 + (COU.z1 - COU.z0) * q.p + (q.arrive ? 0.35 : 0);
      c.g.position.set(x, q.haut, c.guy ? z + 0.75 : z);
      if (!c.guy) {   // les petits de la tribune : ils se dandinent
        const s = Math.sin(q.pas), y = q.elan * Math.abs(s) * 0.12 + (q.arrive ? Math.abs(Math.sin(t * 7 + k)) * 0.35 : 0);
        c.g.position.y += y; c.g.rotation.set(v ? -0.5 * Math.sin(e * Math.PI) : q.elan * 0.12, 0, q.elan * s * 0.12);
        if (c.quatre) { animerPattes(c, s, Math.max(q.elan, q.arrive ? 1 : 0)); if (c.quatre.queue && (q.marche || q.arrive)) c.quatre.queue.rotation.z = Math.sin(t * (c.assis === 'chien' ? 16 : 3)) * 0.4; }
        else c.pieds.forEach((l, i) => { l.position.y = 0.1 + q.elan * Math.max(0, i ? s : -s) * 0.12; l.position.z = q.elan * (i ? s : -s) * 0.12; });
        const vi = c.g.userData.peau.material.uniforms.visage.value; vi.y += ((v || q.arrive ? 0.8 : 0) - vi.y) * Math.min(1, dtr * 12); if (q.marche) vi.x = clignement(t, k * 0.77);
        ombre(x, 0, z, 0.95 - y * 0.6, 0.8 - y * 0.5);
      }
    });
  }
  const STATUES = [[[0, -1.5, -0.2], [0, 1.5, -0.2]], [[-1.45, -0.15, -0.2], [0.5, 0.2, -0.9]], [[0, -2.5, -0.5], [-0.3, 0.5, -1.4]], [[-0.4, -0.9, -1.7], [-0.4, 0.9, -1.7]]];   // figé en pleine action
  function animerCoureur(c, t, dtr) {
    const q = c.cr, s = Math.sin(q.pas), m = q.elan, v = q.vol, e = v ? Math.min(1, (reel - v.t0) / 0.75) : 0, k = 1 - Math.exp(-dtr * (q.marche ? 12 : 26));
    c.guy.position.y = m * Math.abs(s) * 0.12; c.guy.rotation.set(v ? -0.55 * Math.sin(e * Math.PI) : c.quatre ? 0 : 0.16 * m, c.quatre ? c.biais || 0 : 0, m * s * 0.07); c.guy.scale.set(1, 1, 1);
    if (c.quatre) {                                       // il se dandine : on voit son derrière d'un côté puis de l'autre
      if (q.marche) { c.biais = 0.3 + Math.sin(q.pas * 0.5) * 0.3; if (c.quatre.queue) c.quatre.queue.rotation.z = Math.sin(t * (c.assis === 'chien' ? 16 : 3)) * 0.4; }
      if (v) c.quatre.pattes.forEach((l, i) => { l.rotation.x = Math.sin(t * 24 + i * 1.7) * 1.1; }); else animerPattes(c, s, m);
    }
    else c.pieds.forEach((l, i) => { l.rotation.x = v ? -0.7 : m * (i ? s : -s) * 0.75 + (1 - m) * (c.n % 2 === i ? -0.35 : 0); });
    const r = c.hd.rotation; r.x += ((v ? -0.25 : m * 0.05) - r.x) * k; r.y += ((q.marche ? -0.12 + Math.sin(q.pas * 0.35) * 0.25 : r.y) - r.y) * k; r.z += (m * s * 0.05 - r.z) * k;
    const vi = c.hd.userData.peau.material.uniforms.visage.value; if (q.marche) vi.x = clignement(t, c.ph * 0.77); else if (vi.x < 0.5) vi.x = 0; vi.y += ((v ? 0.95 : 0) - vi.y) * k;
    // les bras : à pas de loup, mains en avant ; à l'arrêt, une statue ; en vol, ils moulinent
    const st = STATUES[c.n % STATUES.length];
    const pose = v ? [[0, -2.4 + Math.sin(t * 22) * 0.6, -0.4], [0, 2.4 + Math.sin(t * 22) * 0.6, -0.4]] : q.marche ? [[-1.05 + s * 0.3, -0.22, -1.25], [-1.05 - s * 0.3, 0.22, -1.25]] : st;
    c.bras.forEach((b, i) => { const a = c.ang[i], p = pose[i]; for (let h = 0; h < 3; h++) a[h] += (p[h] - a[h]) * k; a[3] = 0; b.rotation.set(a[0], 0, a[1]); b.userData.coude.rotation.set(a[2], pouce(a[1]), 0); });
    ombre(c.g.position.x, 0, c.g.position.z - 0.75, 1.15 - q.haut * 0.3, 0.95 - q.haut * 0.25);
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
  P.revenir = id => { const q = PD && PD.coupe; if (q && String(q.id) === String(id)) q.revient = true; };   // le Ninja, appelé pour un prix spécial : il réapparaît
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
        m.opacity = u.opacity * op; if (m.uniforms && m.uniforms.opacite) m.uniforms.opacite.value = m.opacity; m.depthWrite = op < 1 ? op > 0.2 : u.depthWrite;
      });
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
    souder(g); CAD.g = g;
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
  function placeRemise(c) { c.g.updateWorldMatrix(true, false); const p = c.g.localToWorld(vTmp3.set(0, 0, -0.75)); return [p.x - 1.6, p.z - 0.6, p.x, p.z]; }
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
    if (c.assis && nom === 'pupitre') { cible[2] = -0.3; cible[3] = 0.04; }                                            // à côté de lui : son visage reste visible
    if (nom === 'fier') { cible[1] += Math.sin(t * (fete ? 7 : 5)) * (fete ? 0.4 : 0.15); cible[6] += Math.sin(t * 5) * 0.12; }   // il l'agite
    if (nom === 'calin') cible[6] += Math.sin(t * 4) * 0.12;                                                         // il le berce
    if (!CAD.p) CAD.p = cible.slice(); else CAD.p = CAD.p.map((x, i) => x + (cible[i] - x) * k);
    const q = CAD.p, bras = c.bras[0];
    bras.rotation.set(q[0], 0, q[1]); bras.updateMatrix(); droit(bras);
    const main = vTmp.set(0, -0.55, 0).applyMatrix4(bras.matrix);
    if (nom === 'calin') { c.bras[1].rotation.set(-1.45, 0, -0.95); droit(c.bras[1]); c.guy.rotation.z = Math.sin(t * 4) * 0.06; }   // les deux bras, et il se balance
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
    let nom = PD || CR ? 'podium' : 'pupitre';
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
      const dep = mainHote(vTmp3); dep.y += 0.3;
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
        c.hd.userData.peau.material.uniforms.visage.value.x = 1;                     // les yeux fermés
        c.guy.rotation.z = Math.sin(t * 9) * 0.22 * (1 - chute);                    // …il tangue…
        c.guy.rotation.x = -1.5 * chute + rebond;                                     // …tombe à la renverse, et y reste
        c.bras.forEach((br, k) => { br.rotation.z = (k ? 1 : -1) * (0.35 + 1.0 * chute) + Math.sin(t * 2 + k) * 0.05 * chute; });   // bras en croix
      }
    }
    const m = CAD.moum, mo = hostParts.moumoute;
    if (m) {
      const tm = reel - m.t0;
      if (!m.de) { host.updateMatrixWorld(true); m.de = mo.getWorldPosition(new THREE.Vector3()); scene.attach(mo); m.sol = new THREE.Vector3(m.de.x - 1.3, 0.25, m.de.z + 0.6); }
      if (tm < 0.9) {                                                            // elle s'envole en tournoyant…
        const e = tm / 0.9; mo.position.lerpVectors(m.de, m.sol, e); mo.position.y += Math.sin(e * Math.PI) * 1.4; mo.rotation.set(e * 6, e * 3, e * 9);
      } else { mo.position.copy(m.sol); mo.rotation.set(Math.PI, 0, 0.3); }   // …atterrit à l'envers, et y RESTE (demande du
                                                                                  // propriétaire) : Jean-Mi chauve jusqu'à rangerTableau
    }
  }
  function remettreMoumoute() { const mo = hostParts.moumoute; if (mo.parent !== hostParts.head) hostParts.head.add(mo); mo.position.set(0, 0, 0); mo.rotation.set(0, 0, 0); }
  // Tout ce que le tableau jeté a dérangé revient à sa place (P.podium(null) : nouvelle partie, retour aux pupitres).
  function rangerTableau() {
    CAD.vol = null; CAD.moum = null; remettreMoumoute();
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
    course: { pos: [0.4, 6.7, 15.2], look: [0.4, 3.15, -1] },
    podium: { pos: [1.6, 3.5, 12.4], look: [1.6, 1.95, 3] },   // recalculé par P.podium selon le nombre de candidats
  };
  const cam = { pos: new THREE.Vector3(), look: new THREE.Vector3(), posG: new THREE.Vector3(), lookG: new THREE.Vector3(), posI: new THREE.Vector3(), lookI: new THREE.Vector3(), t0: 0, v: 2.6, nom: '' };
  let coupeFranche = false;   // gros plan pris d'un coup (défilé des candidats) : les autres disparaissent sans fondu
  P.plan = function (nom, instant, vitesse) {
    if (!P.ok || (nom === cam.nom && !instant)) return;
    if (instant && (nom.indexOf('joueur:') === 0 || cam.nom.indexOf('joueur:') === 0)) coupeFranche = true;
    let s = PLANS[nom];
    if (!s && nom.indexOf('joueur:') === 0 && tribune[nom.slice(7)]) {
      // un joueur de la tribune : cadré sur son gradin (dans la moitié droite, comme aux pupitres)
      const p = tribune[nom.slice(7)].g.position;
      s = { pos: [p.x - 0.2, p.y + 1.9, p.z + 3.4], look: [p.x - 0.75, p.y + 0.75, p.z] };
    }
    if (!s && nom === 'tribune' && Object.keys(tribune).length) {
      const ps = Object.values(tribune).map(t => t.g.position), cx = ps.reduce((a, p) => a + p.x, 0) / ps.length, cz = ps.reduce((a, p) => a + p.z, 0) / ps.length;
      const k = 0.72 + 0.03 * ps.length;   // plus près quand ils sont peu
      s = { pos: [cx - 0.3, 1.2 + 5.6 * k, cz + 8.2 * k], look: [cx, 1.35, cz] };   // en hauteur : par-dessus les pupitres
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
    cam.nom = nom; cam.v = vitesse || 2.6; cam.t0 = temps;
    cam.posG.fromArray(s.pos); cam.lookG.fromArray(s.look);
    if (instant) { cam.pos.copy(cam.posG); cam.look.copy(cam.lookG); cam.posI.copy(cam.posG); cam.lookI.copy(cam.lookG); }
  };

  // ───────── la régie : Clari-Minette, qui lit les questions (réglage « lecture ») ─────────
  // Un petit décor à part (x = 60), construit seulement si l'on en a besoin et dessiné seulement quand la caméra y est.
  // P.regie(humeur) : ce qu'elle fait en se croyant hors antenne ('tel', 'dort', 'mange', 'danse', 'cartes'), 'bonsoir' (surprise, elle salue, tablette en main), 'bouton' (elle a
  // coupé le micro), 'adieu', 'anecdote' (elle raconte, tablette en main). P.regieLevres : la mesure de sa voix, comme P.h.levres pour le présentateur.
  const RX = 60, RG = { g: null, humeur: 'tel', t0: 0, tEcran: -9, tete: nouveauRessort(V3()), corps: nouveauRessort(V3()) };
  PLANS.regie = { pos: [RX + 0.5, 3.0, 6.3], look: [RX + 0.15, 2.45, 0] };
  PLANS.regieGros = { pos: [RX + 0.75, 2.75, 4.3], look: [RX + 0.3, 2.2, 0] };
  const enRegie = () => cam.nom.indexOf('regie') === 0;
  P.regie = function (humeur) {
    if (!P.ok) return;
    if (!RG.g) construireRegie();
    if (humeur && humeur !== RG.humeur) { RG.avant = RG.humeur; RG.humeur = humeur; RG.t0 = temps; }
  };
  function dessinerEcrans(g, w, h) {   // le mur d'écrans : une seule image, redessinée quelques fois par seconde
    const t = temps, L = w / 3, H = h / 2;
    g.fillStyle = '#120a24'; g.fillRect(0, 0, w, h);
    const cadre = (i, j, fond, fn) => {
      const x = i * L + 8, y = j * H + 8, l = L - 16, k = H - 16;
      g.save(); g.beginPath(); g.rect(x, y, l, k); g.clip(); g.fillStyle = fond; g.fillRect(x, y, l, k); g.translate(x, y); fn(l, k); g.restore();
    };
    // la mire
    cadre(0, 0, '#000', (l, k) => ['#fff', '#ffd23f', '#17c9b2', '#4bd66b', '#ff3d8b', '#e33', '#5b8cff'].forEach((c, n) => { g.fillStyle = c; g.fillRect(n * l / 7, 0, l / 7 + 1, k * 0.72); g.fillStyle = ['#5b8cff', '#111', '#ff3d8b', '#111', '#17c9b2', '#111', '#fff'][n]; g.fillRect(n * l / 7, k * 0.72, l / 7 + 1, k * 0.28); }));
    // l'antenne : Jean-Mi, en direct (sans le son, quand elle a appuyé)
    cadre(1, 0, '#7a1fa0', (l, k) => {
      const x = l / 2 + Math.sin(t * 2) * 8, y = k * 0.52;
      g.fillStyle = '#cf1766'; g.beginPath(); g.ellipse(x, k * 1.05, l * 0.24, k * 0.34, 0, 0, 7); g.fill();
      g.fillStyle = '#ffc9a3'; g.beginPath(); g.arc(x, y, k * 0.23, 0, 7); g.fill();
      g.fillStyle = '#3a1d0c'; g.beginPath(); g.ellipse(x + 4, y - k * 0.21, k * 0.29, k * 0.15, -0.15, 0, 7); g.fill();
      g.fillStyle = '#1b1530'; [-1, 1].forEach(s => { g.beginPath(); g.arc(x + s * k * 0.08, y - k * 0.01, k * 0.03, 0, 7); g.fill(); });
      g.fillStyle = '#7a2433'; g.beginPath(); g.ellipse(x, y + k * 0.11, k * 0.07, k * (0.015 + 0.05 * Math.abs(Math.sin(t * 9))), 0, 0, 7); g.fill();
      const muet = RG.humeur === 'bouton';
      g.fillStyle = muet || t % 1 < 0.6 ? '#ff2d3f' : '#7a1020'; g.fillRect(8, k - 38, muet ? 124 : 92, 28);
      g.fillStyle = '#fff'; g.font = 'bold 18px ' + TEXT; g.textAlign = 'left'; g.textBaseline = 'middle'; g.fillText(muet ? 'MICRO OFF' : 'DIRECT', 18, k - 23);
    });
    // les niveaux du son
    cadre(2, 0, '#06281f', (l, k) => { for (let n = 0; n < 12; n++) { const v = 2 + Math.floor(6 * Math.abs(Math.sin(t * (2 + n * 0.37) + n * 1.9))); for (let q = 0; q < v; q++) { g.fillStyle = q > 6 ? '#ff3d3d' : q > 4 ? '#ffd23f' : '#4bd66b'; g.fillRect(10 + n * (l - 20) / 12, k - 14 - q * (k - 24) / 8, (l - 20) / 12 - 4, (k - 24) / 8 - 4); } } });
    // une réussite : elle joue aux cartes pendant l'émission
    cadre(0, 1, '#0c7a3e', (l, k) => { for (let n = 0; n < 6; n++) for (let q = 0; q <= n % 4; q++) { const x = 10 + n * (l - 20) / 6, y = 12 + q * 18; g.fillStyle = '#fff'; g.fillRect(x, y, l / 6 - 9, k * 0.42); g.fillStyle = (n + q) % 2 ? '#e33' : '#222'; g.font = 'bold 20px ' + TEXT; g.textAlign = 'left'; g.textBaseline = 'top'; g.fillText(['7♥', 'R♠', '4♦', 'V♣', 'A♥', '9♠'][(n + q * 2) % 6], x + 4, y + 2); } });
    // un chat
    cadre(1, 1, '#ffd9a8', (l, k) => {
      const x = l / 2, y = k * 0.6; g.fillStyle = '#f08a3c';
      [-1, 1].forEach(s => { g.beginPath(); g.moveTo(x + s * k * 0.32, y - k * 0.48); g.lineTo(x + s * k * 0.33, y - k * 0.05); g.lineTo(x + s * k * 0.05, y - k * 0.26); g.fill(); });
      g.beginPath(); g.ellipse(x, y, k * 0.36, k * 0.31, 0, 0, 7); g.fill();
      g.fillStyle = '#1b1530'; const ouvert = t % 3 > 0.25 ? 1 : 0.1; [-1, 1].forEach(s => { g.beginPath(); g.ellipse(x + s * k * 0.14, y - k * 0.05, k * 0.035, k * 0.06 * ouvert + 1, 0, 0, 7); g.fill(); });
      g.fillStyle = '#ff6078'; g.beginPath(); g.arc(x, y + k * 0.07, k * 0.03, 0, 7); g.fill();
      g.strokeStyle = '#7a3c10'; g.lineWidth = 2; [-1, 1].forEach(s => [-0.04, 0.03, 0.1].forEach(d => { g.beginPath(); g.moveTo(x + s * k * 0.14, y + k * 0.08 + d * k * 0.4); g.lineTo(x + s * k * 0.48, y + k * 0.05 + d * k); g.stroke(); }));
    });
    // le conducteur de l'émission
    cadre(2, 1, '#fff7dc', (l, k) => { g.fillStyle = '#d81b72'; g.font = 'bold 20px ' + TEXT; g.textAlign = 'left'; g.textBaseline = 'top'; g.fillText('À FAIRE', 14, 10); g.fillStyle = '#2a1245'; g.font = 'bold 17px ' + TEXT;
      ['✔ Lire les questions', '✔ Nourrir le chat', '✔ Laquer la moumoute', '☐ Demander une prime'].forEach((x, n) => fitLigne(g, x, 14, 40 + n * (k - 48) / 4, l - 24)); });
  }
  function fitLigne(g, x, a, b, l) { g.fillText(x, a, b, l); }
  function construireRegie() {
    const g = RG.g = new THREE.Group(); g.position.set(RX, 0, 0); scene.add(g);
    const PEAU = '#f6c19a', CHEV = '#e8562a', laque = { brille: 0.8 }, VEST = '#17b3a4';
    // ── le décor : murs, mur d'écrans, pupitre ──
    const d = new THREE.Group(); g.add(d);
    mesh(new THREE.BoxGeometry(20, 12, 0.2), toon('#2c1a52'), 0, 4, -3.4, d);
    mesh(new THREE.BoxGeometry(20, 0.1, 9), toon('#1d1038'), 0, 0, 0, d);
    [-1, 1].forEach(s => { mesh(boite(0.16, 7, 0.16, 0.05), toon('#ff3d8b', { emissiveIntensity: 0.9 }), s * 4.75, 3.5, -3.1, d); mesh(boite(0.16, 7, 0.16, 0.05), toon('#17c9b2', { emissiveIntensity: 0.9 }), s * 5.15, 3.5, -3.1, d); });
    mesh(boite(8.7, 3.75, 0.3, 0.14), toon('#3b3358', { brille: 0.5 }), 0, 3.78, -2.75, d);
    mesh(boite(7.6, 0.24, 1.7, 0.1), toon('#6b3fb5', { brille: 0.6 }), 0, 1.18, 1.35, d);
    mesh(boite(7.6, 1.1, 0.2, 0.08), toon('#4a2a86'), 0, 0.55, 2.1, d);
    const COUL = ['#ff3d8b', '#ffd23f', '#17c9b2', '#5b8cff'];
    [-1, 1].forEach(s => {   // deux consoles inclinées : curseurs et boutons lumineux
      const c = new THREE.Group(); c.position.set(s > 0 ? 2.75 : -2.45, 1.36, 1.35); c.rotation.x = 0.28; d.add(c);
      mesh(boite(2.2, 0.16, 1.25, 0.05), toon('#241a3d', { brille: 0.4 }), 0, 0, 0, c);
      for (let k = 0; k < 6; k++) {
        mesh(new THREE.BoxGeometry(0.05, 0.02, 0.55), toon('#0c0718'), -0.88 + k * 0.35, 0.09, 0.22, c);
        mesh(boite(0.2, 0.1, 0.12, 0.03), toon(COUL[(k + (s > 0 ? 1 : 0)) % 4], { emissiveIntensity: 0.4 }), -0.88 + k * 0.35, 0.13, 0.4 - 0.36 * hasard(k * 3 + s), c);
        mesh(GEO.joue, toon(COUL[(k * 3 + 1) % 4], { emissiveIntensity: 0.7 }), -0.88 + k * 0.35, 0.1, -0.35, c).scale.set(1.5, 1, 1.5);
      }
    });
    // le gros bouton rouge, sa plaque, la tasse, le beignet entamé
    mesh(boite(0.86, 0.14, 0.72, 0.06), toon('#ffd23f', { brille: 0.7 }), 1.0, 1.36, 0.98, d);
    mesh(new THREE.CylinderGeometry(0.11, 0.13, 0.36, 12), toon('#fff'), -0.98, 1.48, 1.5, d); mesh(new THREE.TorusGeometry(0.08, 0.025, 6, 12), toon('#fff'), -1.12, 1.48, 1.5, d);
    mesh(new THREE.TorusGeometry(0.13, 0.065, 8, 16, 5.1), toon('#ff8fc0', { brille: 0.6 }), -0.42, 1.37, 1.75, d).rotation.x = Math.PI / 2;
    mesh(boite(1.06, 0.34, 0.06, 0.05), toon('#ffd23f', { brille: 0.7 }), 1.0, 1.7, 0.56, d); mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.3, 8), toon('#ffd23f'), 1.0, 1.42, 0.56, d);
    souder(d);
    const bouton = RG.bouton = os(1.0, 1.43, 0.98, g); mesh(tour([[0.27, 0], [0.27, 0.08], [0.2, 0.17], [0.001, 0.19]], 20), toon('#ff2238', { emissiveIntensity: 0.35, brille: 1 }), 0, 0, 0, bouton); souder(bouton);
    const plaque = canvasTex(256, 64, (c, w, h) => { c.fillStyle = '#2a1245'; c.fillRect(0, 0, w, h); c.fillStyle = '#ffd23f'; c.textAlign = 'center'; c.textBaseline = 'middle'; fitText(c, 'MICRO JEAN-MI', w - 16, 34, DISPLAY); c.fillText('MICRO JEAN-MI', w / 2, h / 2 + 2); });
    mesh(new THREE.PlaneGeometry(0.96, 0.24), new THREE.MeshBasicMaterial({ map: plaque }), 1.0, 1.7, 0.6, g);
    RG.mur = canvasTex(1024, 432, dessinerEcrans);
    mesh(new THREE.PlaneGeometry(8.4, 3.5), new THREE.MeshBasicMaterial({ map: RG.mur }), 0, 3.78, -2.58, g);
    // ── Clari-Minette ──
    const c = RG.c = new THREE.Group(); c.position.set(-0.15, 0, 0.05); g.add(c);
    const body = RG.body = os(0, 0.12, 0, c);
    mesh(boite(1.15, 1.7, 0.2, 0.16), toon('#ff5aa5'), 0, 1.75, -0.5, c);                                  // le dossier de sa chaise
    mesh(tour([[0.001, 0.8], [0.36, 0.85], [0.40, 1.1], [0.36, 1.35], [0.43, 1.65], [0.46, 1.82], [0.40, 1.96], [0.2, 2.06], [0.12, 2.12]], 20), toon(VEST, { brille: 0.5 }), 0, 0, 0, body).scale.z = 0.8;
    mesh(new THREE.TorusGeometry(0.24, 0.085, 8, 18), toon('#ffd23f'), 0, 2.03, 0.03, body).rotation.x = Math.PI / 2 - 0.2;   // foulard
    [1.72, 1.52, 1.32].forEach(y => mesh(GEO.joue, toon('#fff', { brille: 1 }), 0, y, 0.345 - (1.72 - y) * 0.12, body).scale.set(0.7, 0.7, 0.5));
    const head = RG.head = os(0, 2.52, 0, body), tn = Object.assign({ yeux: '#2f9e6b' }, teint(PEAU));
    mesh(new THREE.SphereGeometry(0.42, 22, 16), toon(PEAU), 0, 0, 0, head).scale.set(0.97, 1.04, 0.96);
    mesh(new THREE.CylinderGeometry(0.13, 0.16, 0.24, 12), toon(tn.cou), 0, -0.45, -0.02, head);
    visage(head, 1.16, 1.1, tn);
    // sa permanente rousse : une calotte et des boules
    mesh(new THREE.SphereGeometry(0.47, 20, 14, 0, 7, 0, 1.75), toon(CHEV, laque), 0, 0.09, -0.08, head);
    [[-0.42, 0.12, -0.02, 0.2], [0.42, 0.12, -0.02, 0.2], [-0.47, -0.14, -0.04, 0.2], [0.47, -0.14, -0.04, 0.2], [-0.4, -0.38, -0.08, 0.19], [0.4, -0.38, -0.08, 0.19], [-0.24, 0.42, 0.12, 0.2], [0.05, 0.47, 0.16, 0.21], [0.3, 0.4, 0.1, 0.19], [-0.36, 0.32, 0, 0.19], [0.4, 0.3, -0.02, 0.18], [0, -0.3, -0.36, 0.3], [-0.12, 0.33, 0.33, 0.13], [0.12, 0.34, 0.33, 0.12]]
      .forEach(p => mesh(new THREE.SphereGeometry(p[3], 12, 9), toon(CHEV, laque), p[0], p[1], p[2], head));
    // lunettes papillon
    [-1, 1].forEach(s => { const l = mesh(new THREE.TorusGeometry(0.128, 0.021, 6, 18), toon('#5b2bd6', { brille: 1 }), s * 0.155, 0.05, 0.42, head); l.scale.set(1.08, 0.92, 1); l.rotation.y = s * 0.16;
      mesh(gelule(0.028, 0.016, 0.1, 6), toon('#5b2bd6', { brille: 1 }), s * 0.26, 0.13, 0.4, head).rotation.z = s * 2.3; });
    mesh(new THREE.BoxGeometry(0.06, 0.022, 0.02), toon('#5b2bd6'), 0, 0.07, 0.45, head);
    // le casque à oreilles de chat, son petit micro, les créoles
    mesh(new THREE.TorusGeometry(0.56, 0.042, 8, 24, Math.PI), toon('#ff3d8b', { brille: 0.8 }), 0, 0.06, -0.02, head);
    [-1, 1].forEach(s => {
      const e = mesh(new THREE.CylinderGeometry(0.17, 0.17, 0.13, 18), toon('#ff3d8b', { brille: 0.8 }), s * 0.56, 0, 0, head); e.rotation.z = Math.PI / 2;
      mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.03, 16), toon('#ffd23f', { emissiveIntensity: 0.6 }), s * 0.64, 0, 0, head).rotation.z = Math.PI / 2;
      const o = mesh(new THREE.ConeGeometry(0.15, 0.27, 4), toon('#ff3d8b'), s * 0.31, 0.63, -0.02, head); o.rotation.set(0, Math.PI / 4, 0); o.rotation.z = -s * 0.42;
      const i = mesh(new THREE.ConeGeometry(0.08, 0.17, 4), toon('#ffd0e4', { emissiveIntensity: 0.3 }), s * 0.31, 0.61, 0.07, head); i.rotation.set(0, Math.PI / 4, 0); i.rotation.z = -s * 0.42;
      mesh(new THREE.TorusGeometry(0.08, 0.014, 5, 14), toon('#ffd23f', { brille: 1 }), s * 0.47, -0.32, 0.12, head);
    });
    const tige = mesh(new THREE.TorusGeometry(0.4, 0.017, 5, 14, 1.2), toon('#2b2140'), 0.15, -0.2, 0.06, head); tige.rotation.set(Math.PI / 2 - 0.12, 0, 0.1);
    mesh(GEO.joue, toon('#2b2140', { brille: 0.6 }), 0.26, -0.24, 0.43, head).scale.set(1.1, 0.9, 0.9);
    // les bras (main gauche à l'écran : téléphone puis tablette ; l'autre : gestes et bouton)
    RG.bras = [-1, 1].map(s => {
      const haut = os(s * 0.47, 1.82, 0, body), bas = os(0, -0.42, 0, haut);
      mesh(gelule(0.145, 0.115, 0.42, 12), toon(VEST, { brille: 0.5 }), 0, 0, 0, haut); mesh(gelule(0.115, 0.095, 0.3, 12), toon(VEST, { brille: 0.5 }), 0, 0, 0, bas);
      const m = os(0, -0.45, 0, bas);
      mesh(new THREE.SphereGeometry(0.105, 12, 9), toon(PEAU), 0, 0, 0, m).scale.set(1, 1.05, 0.72);
      [-1, 0, 1].forEach(k => mesh(gelule(0.036, 0.03, 0.12, 6), toon(PEAU), k * 0.06, -0.08, 0, m).rotation.z = k * 0.2); mesh(gelule(0.036, 0.03, 0.09, 6), toon(PEAU), -s * 0.08, -0.01, 0.02, m).rotation.z = -s * 1.0;
      return { haut, bas, main: m, r: nouveauRessort(V3(s * 0.7, 1.2, 0.4)) };
    });
    const tel = RG.tel = os(0, 0, 0, body);   // un vieux combiné rose
    mesh(boite(0.13, 0.62, 0.13, 0.05), toon('#ffd23f', { brille: 0.7 }), 0, 0, 0, tel); [-1, 1].forEach(s => mesh(new THREE.CylinderGeometry(0.13, 0.11, 0.12, 14), toon('#ffd23f', { brille: 0.7 }), 0.08, s * 0.27, 0, tel).rotation.z = Math.PI / 2);
    const tab = RG.tab = os(0, 0, 0, body);
    mesh(boite(0.62, 0.84, 0.05, 0.05), toon('#2b2140', { brille: 0.7 }), 0, 0, 0, tab); mesh(etoile(0.13, 0.06, 5, 0.01), toon('#ffd23f', { emissiveIntensity: 0.6 }), 0, 0, 0.035, tab);
    const bei = RG.beignet = os(0, 0, 0, body); mesh(new THREE.TorusGeometry(0.17, 0.085, 10, 20, 5.3), toon('#ff8fc0', { brille: 0.7 }), 0, 0, 0, bei); mesh(new THREE.TorusGeometry(0.17, 0.075, 10, 20, 5.3), toon('#d99a55'), 0, 0, -0.035, bei);
    for (let k = 0; k < 7; k++) mesh(new THREE.BoxGeometry(0.05, 0.016, 0.016), toon(['#ffd23f', '#17c9b2', '#fff'][k % 3], { emissiveIntensity: 0.4 }), Math.cos(k * 0.72) * 0.17, Math.sin(k * 0.72) * 0.17, 0.085, bei).rotation.z = k * 1.3;
    const jeu = RG.jeu = os(0, 0, 0, body);   // son jeu de cartes, en éventail (on en voit le dos)
    for (let k = 0; k < 5; k++) { const p = new THREE.Group(); p.rotation.z = (2 - k) * 0.24; p.position.z = k * 0.012; jeu.add(p); mesh(boite(0.24, 0.36, 0.012, 0.004), toon('#fff'), 0, 0.24, 0, p); mesh(boite(0.19, 0.31, 0.012, 0.004), toon(k % 2 ? '#e33' : '#5b8cff'), 0, 0.24, 0.006, p); }
    souder(c);
  }
  const rC = V3(), RPLI = [V3(-0.7, -0.7, -0.3), V3(0.7, -0.7, -0.3)];
  function animerRegie(t, dt) {
    if (!RG.g) return;
    RG.g.visible = enRegie(); if (!RG.g.visible) return;
    if (t - RG.tEcran > 0.2) { RG.tEcran = t; RG.mur.redraw(); }
    const h = RG.humeur, r = t - RG.t0, lev = P.regieLevres ? P.regieLevres() : null, bo = lev ? lev.o : 0, parle = !!lev;
    const sursaut = h === 'bonsoir' ? Math.max(0, 1 - Math.abs(r - 0.16) / 0.16) : 0, B = RG.bras, dort = h === 'dort', danse = h === 'danse', S = Math.sin(t * 7);
    const tient = h === 'bonsoir' && r < 0.45 ? RG.avant : h;   // surprise : elle garde l'objet en main un instant, puis le cache
    RG.body.position.y = 0.12 + sursaut * 0.2 + Math.sin(t * 2.3) * 0.008 + (danse ? Math.abs(S) * 0.06 : 0);
    // le corps : de côté au téléphone, affalée sur le pupitre, de face à l'antenne, penchée sur le bouton
    if (dort) rC.set(0.4 + Math.sin(t * 1.6) * 0.02, 0.1, 0.1); else if (danse) rC.set(0, S * 0.12, S * 0.1); else if (h === 'cartes') rC.set(0.12, 0.2, 0);
    else rC.set(h === 'bouton' ? 0.13 : 0, h === 'tel' ? 0.55 : h === 'bouton' ? 0.18 : 0, h === 'bouton' ? -0.1 : h === 'tel' ? 0.05 : 0);
    const c = ressort(RG.corps, rC, dt, 90, 13); RG.body.rotation.set(c.x, c.y, c.z);
    // la tête (y > 0 : vers la droite de l'écran)
    if (h === 'tel') rC.set(0.05 + Math.sin(t * 4.6) * (parle ? 0.07 : 0.02), 0.12 + Math.sin(t * 1.7) * 0.12, 0.12);
    else if (dort) rC.set(0.05 + Math.sin(t * 1.6) * 0.04, 0.25, 0.55);
    else if (h === 'mange') rC.set(0.04 + Math.sin(t * 9) * 0.03, -0.1, 0.1);
    else if (danse) rC.set(-0.12, 0.15 * S, -0.22 * S);
    else if (h === 'cartes') rC.set(0.24 + Math.sin(t * 2) * 0.03, -0.12 + Math.sin(t * 1.3) * 0.15, 0.05);
    else if (h === 'bouton') rC.set(r < 0.9 ? 0.16 : -0.02, r < 0.9 ? 0.35 : -0.2, r < 0.9 ? 0 : 0.2);
    else rC.set(-sursaut * 0.2 + Math.sin(t * 5.1) * (parle ? 0.05 : 0.01), 0.04 + Math.sin(t * 1.9) * 0.08, Math.sin(t * 2.6) * 0.07);
    const e = ressort(RG.tete, rC, dt, 100, 12); RG.head.rotation.set(e.x, e.y, e.z);
    const vis = RG.head.userData.peau.material.uniforms.visage.value;
    vis.x = dort || danse ? 1 : sursaut || (h === 'bonsoir' && r < 0.9) ? 0 : clignement(t, 0.6); vis.y += (bo - vis.y) * (1 - Math.exp(-dt * 40)); if (vis.y < 0.02) vis.y = 0; vis.w += ((lev ? lev.f : 0) - vis.w) * (1 - Math.exp(-dt * 25));
    // main gauche de l'image : ce qu'elle tient, puis cachée sous le pupitre, puis la tablette
    const cache = h === 'bonsoir' && r > 0.12 && r < 1.0;
    if (h === 'tel') rC.set(-0.66, 2.32, 0.4); else if (cache) rC.set(-0.6, 1.0, 0.35); else if (dort) rC.set(-0.3, 1.5, 0.62); else if (danse) rC.set(-0.72, 2.45 + S * 0.25, 0.35);
    else if (h === 'cartes') rC.set(-0.36, 1.62, 0.62); else if (h === 'mange') rC.set(-0.5, 1.38, 0.66); else rC.set(-0.56, 1.6 + Math.sin(t * 2.1) * 0.02, 0.62);
    bouge(B[0], rC, dt, 130, 17, RPLI[0], 0.42, 0.45);
    RG.tel.visible = tient === 'tel'; RG.jeu.visible = tient === 'cartes'; RG.beignet.visible = tient === 'mange'; RG.tab.visible = h === 'bouton' || h === 'adieu' || h === 'anecdote' || (h === 'bonsoir' && r > 0.8);
    RG.tel.position.copy(B[0].r.p); RG.tel.position.x -= 0.02; RG.tel.position.y += 0.1; RG.tel.position.z += 0.1; RG.tel.rotation.set(0.1, -0.5, -0.2);
    RG.jeu.position.copy(B[0].r.p); RG.jeu.position.z += 0.1; RG.jeu.rotation.set(-0.2, 0.1, 0.1);
    RG.tab.position.copy(B[0].r.p); RG.tab.position.y += 0.22; RG.tab.position.z += 0.08; RG.tab.rotation.set(-0.25, 0.35, 0.1);
    // l'autre main : elle raconte, mange, abat une carte, salue, montre sa tablette, ou écrase le bouton
    const appuie = h === 'bouton' && r < 0.95, croque = Math.max(0, Math.sin(t * 2.2));
    if (h === 'tel') rC.set(0.82 + Math.sin(t * 3.3) * 0.12, 1.72 + Math.sin(t * 5.2) * 0.14, 0.55);
    else if (dort) rC.set(0.36, 1.5, 0.62);
    else if (danse) rC.set(0.72, 2.45 - S * 0.25, 0.35);
    else if (h === 'mange') rC.set(0.42 - croque * 0.14, 1.95 + croque * 0.2, 0.68);
    else if (h === 'cartes') rC.set(0.42, 1.5 + Math.abs(Math.sin(t * 2.6)) * 0.3, 0.72);
    else if (appuie) rC.set(1.0, 1.52, 0.9);
    else if (h === 'bouton') rC.set(0.34, 2.12, 0.5);                                              // la main devant la bouche : oups
    else if (h === 'adieu') rC.set(0.92 + Math.sin(t * 10) * 0.17, 2.58, 0.34);                    // au revoir
    else if (h === 'anecdote') rC.set(0.72 + Math.sin(t * 2.7) * 0.1, 2.28 + Math.sin(t * 4.1) * 0.13, 0.55);   // le doigt levé : elle raconte
    else if (r < 0.5) rC.set(0.75, 2.2, 0.45);
    else if (r < 3.1) rC.set(0.95 + Math.sin(t * 11) * 0.16, 2.6, 0.32);                           // coucou
    else rC.set(0.7 + Math.sin(t * 3.1) * 0.12, 1.8 + Math.sin(t * 4.4) * 0.12, 0.65);
    bouge(B[1], rC, dt, 150, 18, RPLI[1], 0.42, 0.45);
    RG.beignet.position.copy(B[1].r.p); RG.beignet.position.y += 0.12; RG.beignet.position.z += 0.1; RG.beignet.rotation.set(0, -0.35, 0.6);
    RG.bouton.scale.y = appuie ? 0.45 : 1;
  }

  // ───────── effets ─────────
  P.applaudir = duree => { applaudit = temps + (duree || 3); };
  let tConf = -99;
  P.confettis = function (x, y, z) { if (P.ok) { confMat.uniforms.o.value.set(x, y - 0.6, z); tConf = temps; } };
  P.confettisSur = id => { const c = candidats[id]; if (c) P.confettis(c.g.position.x, c.g.position.y + 3.4, c.g.position.z); };
  P.actif = v => {
    actif = v; if (v || !hostParts) return;
    // Plus d'image à venir : on lui ferme la bouche, sinon elle resterait figée ouverte et reviendrait ainsi à l'écran suivant.
    const vis = hostParts.head.userData.peau.material.uniforms.visage.value; vis.y = vis.w = P.bouche = 0;
  };

  // Un candidat : respiration, regards, coudes, sauts avec élan et réception. « joie » (0..1) monte et descend en douceur.
  function animerCandidat(c, id, t, dtr) {
    const debout = PD || CR, saute = c.saute > t, salut = c.salue > t, gagnant = fete && fete.id === id, ph = c.ph, k = 1 - Math.exp(-dtr * 11);
    c.joie += ((saute || gagnant ? 1 : salut || fete ? 0.6 : 0) - c.joie) * k;
    // saut : accroupi, envol, étirement, réception (trois styles selon le candidat, pour que la foule ne soit pas synchrone)
    let y = 0, sy = 1 + Math.sin(t * 2.1 + ph) * 0.012, rz = 0, ry = 0;
    const u = (t * 1.55 + c.n * 0.37) % 1;
    if (saute) {
      if (u < 0.22) sy = 1 - 0.17 * Math.sin(u / 0.22 * Math.PI * 0.5);
      else if (u < 0.82) { const e = (u - 0.22) / 0.6; y = 4 * e * (1 - e) * (0.42 + (c.n % 3) * 0.06); sy = 1 + 0.1 * Math.cos(e * Math.PI); if (c.n % 3 === 1) rz = Math.sin(e * Math.PI) * 0.14 * (Math.floor(t * 1.55 + c.n * 0.37) % 2 ? 1 : -1); }
      else sy = 1 - 0.13 * Math.sin((u - 0.82) / 0.18 * Math.PI);
    } else if (fete) { rz = Math.sin(t * 3.4 + ph) * 0.07; }
    if (debout && !saute) y = 0; else if (!saute) y = Math.abs(Math.sin(t * 2 + ph)) * 0.02;
    c.guy.position.y = y; c.guy.rotation.z = rz; const sx = 1 / Math.sqrt(sy); c.guy.scale.set(sx, sy, sx);
    if (c.couche) { animerPattes(c, Math.sin(t * 9), 0.5 * c.joie); c.biais = 0; }                                    // arrivé : il bondit à quatre pattes
    else if (c.assis) {                                    // assis : il s'écrase et se penche autour du pupitre, pas du sol ; ses jambes gigotent
      if (!debout) { c.guy.position.y += 1.24 * (1 - sy * Math.cos(rz)); c.guy.position.x = -0.2 + 1.24 * Math.sin(rz); }
      else c.guy.position.y *= 0.4;                       // la chaise haute sautille, pas plus
      const vif = 0.12 + 0.5 * c.joie; c.jambettes.forEach((l, i) => { l.rotation.x = -0.05 - Math.max(0, Math.sin(t * (2.6 + 8 * (c.joie > 0.3)) + ph + i * 2.6)) * vif; });
    }
    // la tête cherche du regard : la caméra, l'animateur, un voisin ; elle suit avec du ressort
    const q = Math.floor(t * 0.42 + ph * 3.1), o = hasard(q * 7 + c.n * 31), calme = 1 - c.joie;
    hT.set((o < 0.25 ? 0.1 : -0.02) * calme - c.joie * 0.12, (debout ? 0.25 : 1) * calme * (o < 0.45 ? 0 : o < 0.75 ? -0.6 : 0.45), Math.sin(t * 1.3 + ph) * 0.05 + (saute ? Math.sin(t * 9 + ph) * 0.07 : 0));
    const r = ressort(c.r, hT, dtr, 70, 12); c.hd.rotation.set(r.x, r.y, r.z);
    const v = c.hd.userData.peau.material.uniforms.visage.value; v.x = clignement(t, ph * 0.77); v.y += ((c.joie > 0.35 ? 0.72 + 0.2 * Math.sin(t * 8 + ph) : 0) - v.y) * k; v.z = r.y * 0.012;
    if (c.cri > t) { v.y = 0.35 + 0.6 * Math.abs(Math.sin((t - c.criT0) * 7)); c.hd.rotation.x = -0.16 + Math.sin((t - c.criT0) * 7) * 0.06; c.hd.rotation.y *= 0.3; }   // « areuh ! »
    if (c.animal) {
      const chat = c.assis === 'chat', crie = c.cri > t, e = crie ? (t - c.criT0) / (c.cri - c.criT0) : 0;
      if (chat && !crie) v.x = Math.max(v.x, 0.42 * (1 - c.joie));                                                         // blasé : les paupières à moitié baissées
      if (crie && chat) { v.y = Math.sin(Math.min(1, e * 1.15) * Math.PI); v.x = v.y * 0.75; c.hd.rotation.x = -0.28 * v.y; }   // un long miaou, les yeux mi-clos
      if (crie && !chat) { const w = Math.max(0, Math.sin(e * Math.PI * 4)); v.y = w; c.hd.rotation.x = -0.3 * w; c.guy.position.y += w * 0.09; }   // deux aboiements qui le soulèvent
      [c.queue, c.quatre && c.quatre.queue].forEach(q => { if (q) q.rotation.z = (q === c.queue && c.assis !== 'poule' ? 0.55 : 0) + (chat ? Math.sin(t * 1.5 + ph) * 0.3 : Math.sin(t * (9 + 9 * c.joie) + ph) * 0.45); });
    }
    // bras [x, z, coude] : mains posées sur le pupitre, le long du corps sur le podium, en l'air dans la joie
    const pose = debout ? [[0, -0.16, -0.25], [0, 0.16, -0.25]] : [[-0.62, -0.16, -0.95], [-0.62, 0.16, -0.95]];
    if (c.assis) { const tape = Math.sin(t * 5.2 + ph) * (Math.sin(t * 0.7 + ph) > 0.35 ? 0.45 : 0.05); pose[0] = [-0.85 + tape, -0.22, -0.35]; pose[1] = [-0.85 + tape, 0.22, -0.35]; }   // par moments, il tape sur ses genoux
    if (c.animal) {
      pose[0] = [-0.1, -0.04, 0]; pose[1] = [-0.1, 0.04, 0];
      const toilette = c.assis === 'chat' && !(c.cri > t) && (c.leche > t || (calme > 0.9 && (t + ph * 5) % 17 < 3));                         // de temps en temps, il se lèche la patte
      if (toilette) { pose[1] = [-1.95 + Math.sin(t * 8) * 0.18, -0.35, -0.75]; c.hd.rotation.x = 0.22 + Math.sin(t * 8) * 0.07; c.hd.rotation.y = 0.2; v.x = Math.max(v.x, 0.8); }
    }
    const lev = Math.sin(t * 9.7 + ph) * 0.16;
    if (gagnant) { pose[0] = [0, -2.55 - lev, -0.2]; pose[1] = [0, 2.55 + lev, -0.2]; }
    else if (saute) { if (c.n % 3 === 2) { pose[0] = [-1.9 + Math.sin(t * 13) * 0.5, -0.25, -1.5]; pose[1] = [-1.9 - Math.sin(t * 13) * 0.5, 0.25, -1.5]; } else { pose[0] = [0, -2.6 - lev, -0.35]; pose[1] = [0, 2.6 - lev, -0.35]; } }
    else if (salut || fete) { pose[1] = [0, 2.35 + Math.sin(t * 8.5 + ph) * 0.2, 0]; pose[1][3] = Math.sin(t * 8.5 + ph - 0.9) * 0.5; }   // l'avant-bras suit le bras avec du retard
    c.bras.forEach((b, i) => { const a = c.ang[i], p = pose[i]; a[0] += (p[0] - a[0]) * k; a[1] += (p[1] - a[1]) * k; a[2] += (p[2] - a[2]) * k; a[3] = (a[3] || 0) + ((p[3] || 0) - (a[3] || 0)) * k; b.rotation.set(a[0], 0, a[1]); b.userData.coude.rotation.set(a[2], pouce(a[1]), a[3]); });
    if (c.tronc.userData.perroquet) perroquetPose(c, t);
    // son ombre
    if (c.op > 0.5 && c.guy.visible) { const p = c.g.position; if (!debout) { ombre(p.x, 0, p.z, 2.3, 1.9); } else ombre(p.x, c.mv || (PD && c.couche) ? 0 : c.hPod || 0, p.z - 0.75, 1.15 - y * 0.6, 0.95 - y * 0.5); }
  }
  // La qualité se règle seule : on mesure le temps réel entre deux images et on baisse (ou remonte) la finesse du rendu 3D.
  // Le texte des questions n'est pas concerné : il est en HTML, toujours net.
  const NIVEAUX = [1.5, 1.25, 1, 0.8, 0.62, 0.5], Q = { n: 1, cale: 0, somme: 0, nb: 0, calme: 0, plafond: 0, fixe: false };
  P.qualite = v => { if (v === undefined) return NIVEAUX[Q.n]; Q.fixe = v !== null; if (Q.fixe) { renderer.setPixelRatio(v); taille(); } };
  function regler(ecoule) {
    if (Q.fixe || ecoule > 0.45 || document.hidden) return;
    Q.somme += ecoule; if (++Q.nb < 24) return;
    const m = Q.somme / Q.nb; Q.somme = Q.nb = 0;
    if (m > (Q.cale ? 0.046 : 0.036) && Q.n < NIVEAUX.length - 1) { Q.n += m > 0.07 ? 2 : 1; Q.n = Math.min(Q.n, NIVEAUX.length - 1); Q.plafond = Q.n; Q.calme = 0; }
    else if (m < (Q.cale ? 0.036 : 0.0185) && Q.n > Q.plafond && ++Q.calme > 12) { Q.n--; Q.calme = 0; } else return;
    renderer.setPixelRatio(Math.min(NIVEAUX[Q.n], Q.n < 2 ? window.devicePixelRatio || 1 : 9)); taille();
  }
  const oCam = V3();
  function image(ms) {
    requestAnimationFrame(image);
    if (ms - tPrec < Q.cale) return;                      // sans carte graphique : 30 images/s au plus, le processeur sert aussi au son
    const dtr = Math.min((ms - tPrec) / 1000 || 0, 0.5), dt = Math.min(dtr, 0.05); tPrec = ms; reel = ms / 1000;
    if (!actif) return;
    regler(dtr);
    temps += dt; const t = temps;
    if (P.surImage) P.surImage(t, dt);
    uT.value = t; uClap.value += ((applaudit > t ? 1 : 0) - uClap.value) * Math.min(1, dt * 5);
    faisceaux.forEach((b, i) => {
      const rz = Math.sin(t * 0.55 + b.phase) * 0.42, rx = -0.42 + Math.cos(t * 0.42 + b.phase) * 0.22; b.pivot.rotation.set(rx, 0, rz);
      // où l'axe du projecteur touche le sol (direction (0,-1,0) tournée par rx puis rz)
      const dx = Math.sin(rz), dy = -Math.cos(rz) * Math.cos(rx), dz = -Math.cos(rz) * Math.sin(rx), l = 12.6 / -dy; uSol.ronds.value[i].set(b.pivot.position.x + dx * l, b.pivot.position.z + dz * l, 0.24, 0);
    });
    ombres.count = 0;
    animerHote(t, dtr);
    const kf = coupeFranche ? 1 : 1 - Math.exp(-dtr * 6); coupeFranche = false;                   // fondus : environ un demi-seconde, même sur une machine lente
    Object.keys(candidats).forEach(id => {
      const c = candidats[id];
      // Gros plan : le candidat en vedette garde son aura, les autres disparaissent. Sur le podium : seul P.enAvant cache.
      const moi = vedette === id, cible = PD ? (avant && !avant.ids.has(id) ? OP_CACHE : 1) : vedette && candidats[vedette] && !moi ? 0 : 1;
      if (c.op !== cible || c.op < 1) { c.op = approche(c.op, cible, kf); opacite(c.g, c.op); }
      const am = c.aura.material; am.opacity += ((moi ? 0.5 : 0) - am.opacity) * 0.12; c.aura.visible = am.opacity > 0.01; am.rotation = t * 0.12;
      const ta = 6.4 + Math.sin(t * 3) * 0.3; c.aura.scale.set(ta, ta, 1);
      if (c.op > 0) { if (CR && c.cr && !c.cr.arrive) animerCoureur(c, t, dtr); else animerCandidat(c, id, t, dtr); }
    });
    fonduTrib.op = approche(fonduTrib.op, PD && avant ? OP_CACHE : 1, kf);
    if (fonduTrib.op < 1 || fonduTrib.vu < 1) Object.values(tribune).forEach(c => opacite(c.g, fonduTrib.op));
    fonduTrib.vu = fonduTrib.op;
    if (PD && avant && reel - tRayon > 0.25) { tRayon = reel; hoteDevant = hoteCache(); }
    const q = PD && PD.coupe, cibleH = PD && avant && hoteDevant && !(q && reel - q.t0 < 5) ? OP_FOND : 1;
    if (fonduHote.op !== cibleH || fonduHote.op < 1) { fonduHote.op = approche(fonduHote.op, cibleH, kf); opacite(host, fonduHote.op); }
    // écran final : la tribune (sans bras) sautille de joie, chacun à son tour
    Object.values(tribune).forEach(c => { if (fete && c.saute <= t && Math.sin(t * 0.9 + c.ph * 2.3) > 0.6) c.saute = t + 0.8; });
    if (!CR) Object.values(tribune).forEach(c => { const v = c.g.userData.peau.material.uniforms.visage.value; v.x = clignement(t, c.ph * 0.77); v.y += ((c.saute > t ? 0.8 : 0) - v.y) * Math.min(1, dt * 12);
      c.g.position.y = c.y + (c.saute > t ? Math.abs(Math.sin(t * 8 + c.ph)) * 0.4 : Math.abs(Math.sin(t * 2 + c.ph)) * 0.04); });
    if (CR) animerCourse(t, dtr);
    animerRegie(t, dtr);
    animerTableau(t, dtr);   // avant la coupe : elle a la priorité sur les bras du gagnant
    animerPodium(t);
    animerSuites(t);
    ombres.instanceMatrix.needsUpdate = true;
    const tc = t - tConf; confMat.uniforms.t.value = tc; P.conf.visible = tc < 9;
    // caméra : départ et arrivée en douceur (deux suivis en cascade), puis elle flotte et avance un peu, comme sur une grue
    const k = 1 - Math.exp(-dt * cam.v * 1.9);
    cam.posI.lerp(cam.posG, k); cam.lookI.lerp(cam.lookG, k); cam.pos.lerp(cam.posI, k); cam.look.lerp(cam.lookI, k);
    oCam.subVectors(cam.look, cam.pos); const D = oCam.length(), av = 0.045 * (1 - Math.exp(-(t - cam.t0) * 0.16));
    camera.position.copy(cam.pos).addScaledVector(oCam, av);
    camera.position.x += Math.sin(t * 0.31) * D * 0.007; camera.position.y += Math.sin(t * 0.43 + 1) * D * 0.004;
    camera.lookAt(cam.look);
    renderer.render(scene, camera);
  }

  function taille() {
    const w = holder.clientWidth, h = holder.clientHeight;
    renderer.setSize(w, h); camera.aspect = w / h; camera.updateProjectionMatrix();
  }

  P.init = function (conteneur) {
    holder = conteneur;
    // Sans carte graphique (rendu logiciel) ou sur une télé, on part tout de suite d'un réglage léger.
    let puce = ''; try { const g = document.createElement('canvas').getContext('webgl'), x = g.getExtension('WEBGL_debug_renderer_info'); puce = x ? String(g.getParameter(x.UNMASKED_RENDERER_WEBGL)) : ''; const l = g.getExtension('WEBGL_lose_context'); if (l) l.loseContext(); } catch (e) { /* tant pis */ }
    const lent = /swiftshader|llvmpipe|softpipe|basic render/i.test(puce), tele = /tizen|web0s|webos|smart-?tv|bravia|android tv|aft/i.test(navigator.userAgent);
    if (lent) Q.n = Q.plafond = 3; else if (tele) Q.n = Q.plafond = 2;
    if (lent || tele) Q.cale = 30;
    try { renderer = new THREE.WebGLRenderer({ antialias: !lent, powerPreference: 'high-performance' }); } catch (e) { return false; }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, NIVEAUX[Q.n]));
    renderer.outputEncoding = THREE.sRGBEncoding; renderer.debug.checkShaderErrors = false;   // vérifier chaque shader bloque le démarrage (Windows, télé)
    P.infos = () => ({ appels: renderer.info.render.calls, tri: renderer.info.render.triangles, finesse: renderer.getPixelRatio(), images: renderer.info.render.frame });
    holder.appendChild(renderer.domElement);
    scene = new THREE.Scene(); scene.background = new THREE.Color('#170a2c');
    camera = new THREE.PerspectiveCamera(42, 1, 0.1, 120);
    decor(); construireHote();
    P.ok = true;
    P.ecran('LE GRAND QUIZ', ['DU SALON']);
    P.plan('lobby', true);
    window.addEventListener('resize', taille); taille();
    renderer.compile(scene, camera);   // tous les shaders d'un coup : la puce les prépare en parallèle
    requestAnimationFrame(image);
    return true;
  };
  return P;
})();
