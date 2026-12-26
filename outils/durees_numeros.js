// Durées des numéros à la remise des prix, lues dans web/plateau.js (NUMEROS) : pour test_coupe.py, qui les compare à server.py.
//   node outils/durees_numeros.js   →  {"vampire": 10.45, …, "pirate": [durée à 1 joueur sur scène, à 2, … à 8]}
const fs = require('fs'), path = require('path'), W = path.join(__dirname, '..', 'web');
const js = fs.readFileSync(path.join(W, 'plateau.js'), 'utf8'), THREE = require(path.join(W, 'three.min.js'));
const prend = (re) => { const m = js.match(re); if (!m) throw new Error('introuvable dans plateau.js : ' + re); return m[0]; };
const fin = nom => new Function(prend(new RegExp('const ' + nom + ' = \\{[^}]*\\}')) + '; return ' + nom + '.fin;')();
const pirate = new Function('THREE', 'n', 'const V3 = (x, y, z) => new THREE.Vector3(x, y, z), candidats = {}, PD = { ids: [] }; for (let i = 0; i < n; i++) { PD.ids.push(i); candidats[i] = {}; }' +
  prend(/const POD = \{[^}]*\};/) + prend(/const POD_HOTE = [^;]*;/) + prend(/const T_PIR = \{[^}]*\};/) + prend(/function trajetPirate\(q\) \{[\s\S]*?\n  \}/) + ' return trajetPirate({}).fin;');
const d = { vampire: fin('VA'), robot: fin('R0'), astronaute: fin('A0'), ninja: fin('NI'), poule: fin('T_POU'), triomphe: fin('TR'), danse: fin('DA'), paillettes: fin('PA'), photo: fin('PH'), pirate: [] };
for (let n = 1; n <= 8; n++) d.pirate.push(+pirate(THREE, n).toFixed(3));
console.log(JSON.stringify(d));
