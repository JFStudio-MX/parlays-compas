// Prueba de «Una por partido»: el armador de la página contra fuerza bruta.
//   node pruebas/una_por_partido.mjs
// Lee mejorJornada y cambioJornada tal como están en plantilla.html (no hay copia que se pueda quedar vieja).
// Si existe PARLAYS.html, también arma con sus partidos de verdad.
import {existsSync, readFileSync} from 'node:fs';
import {dirname, join} from 'node:path';
import {fileURLToPath} from 'node:url';

const RAIZ = join(dirname(fileURLToPath(import.meta.url)), '..');
const plantilla = readFileSync(join(RAIZ, 'plantilla.html'), 'utf8');
const codigo = plantilla.match(/\/\/ <una-por-partido>[^\n]*\n([\s\S]*?)\/\/ <\/una-por-partido>/)[1];
const {mejorJornada, cambioJornada, probUna} = new Function(codigo + '\nreturn {mejorJornada, cambioJornada, probUna};')();

const dec = a => a > 0 ? 1 + a / 100 : 1 + 100 / -a;
let fallas = 0, hechas = 0;
const revisar = (ok, que) => { hechas++; if (!ok){ fallas++; console.error('FALLA: ' + que); } };
const cerca = (a, b) => Math.abs(a - b) < 1e-9;

// ---- fuerza bruta: todas las combinaciones, una opción por partido
function fuerzaBruta(grupos, objetivo){
  const meta = Math.log(objetivo) - 1e-9;
  let mejor = null, n = 0;
  const ir = (i, lp, ld) => {
    if (i === grupos.length){ n++; if (ld >= meta && (mejor === null || lp > mejor)) mejor = lp; return; }
    for (const x of grupos[i]) ir(i + 1, lp + x[0], ld + x[1]);
  };
  ir(0, 0, 0);
  return {mejor, n};
}
// para jornadas grandes: todas las combinaciones de cada mitad y luego la mejor pareja (también es exacto)
function porMitades(grupos, objetivo){
  const meta = Math.log(objetivo) - 1e-9, m = grupos.length >> 1;
  const todas = gs => gs.reduce((es, xs) => es.flatMap(e => xs.map(x => [e[0] + x[0], e[1] + x[1]])), [[0, 0]]);
  const a = todas(grupos.slice(0, m)).sort((x, y) => x[1] - y[1]), b = todas(grupos.slice(m)).sort((x, y) => y[1] - x[1]);
  let mejor = null, k = 0, tope = -Infinity;  // a: de menos a más pago · b: de más a menos; tope = lo más probable de b que ya alcanza
  for (const [lp, ld] of a){
    while (k < b.length && ld + b[k][1] >= meta){ if (b[k][0] > tope) tope = b[k][0]; k++; }
    if (tope > -Infinity && (mejor === null || lp + tope > mejor)) mejor = lp + tope;
  }
  return {mejor, n: a.length * b.length};
}
function comparar(grupos, objetivo, nombre, metodo = fuerzaBruta){
  const t = performance.now(), r = mejorJornada(grupos, objetivo), ms = performance.now() - t, f = metodo(grupos, objetivo);
  if (f.mejor === null) revisar(r === null, `${nombre}: no se puede y aun así armó algo`);
  else {
    revisar(r && cerca(r.lp, f.mejor), `${nombre}: armó ${r && Math.exp(r.lp)} y lo mejor es ${Math.exp(f.mejor)}`);
    if (r){
      revisar(r.ops.length === grupos.length && r.ops.every((x, i) => grupos[i].includes(x)), `${nombre}: no trae exactamente una pata por partido`);
      revisar(Math.exp(r.ld) >= objetivo * (1 - 1e-8), `${nombre}: no llega a la paga`);
    }
  }
  return {r, ms, n: f.n};
}

// ---- jornadas inventadas (con azar fijo, para que siempre salga lo mismo)
let semilla = 20261223;
const azar = () => { semilla = (semilla * 1664525 + 1013904223) % 4294967296; return semilla / 4294967296; };
const entero = (a, b) => a + Math.floor(azar() * (b - a + 1));
function partido(){  // ganador + hándicap + total, con momios redondos como los de la casa
  const p = .12 + azar() * .76, xs = [];
  const lado = (q, k) => { const c = Math.pow(q, 1 / k), m = c >= .5 ? -Math.round(100 * c / (1 - c)) : Math.round(100 * (1 - c) / c); xs.push([Math.log(q), Math.log(dec(m))]); };
  const mercados = entero(1, 3);
  lado(p, 1.07); lado(1 - p, 1.07);
  for (let i = 1; i < mercados; i++){ const q = .47 + azar() * .06; lado(q, 1.07); lado(1 - q, 1.07); }
  return xs;
}
let imposibles = 0;
for (let k = 0; k < 600; k++){
  const grupos = Array.from({length: entero(1, 6)}, partido);
  const maximo = grupos.reduce((a, xs) => a * Math.exp(Math.max(...xs.map(x => x[1]))), 1);
  const objetivo = Math.max(1.05, Math.pow(maximo, azar() * 1.05));  // desde casi nada hasta un poco más de lo que se puede
  const {r} = comparar(grupos, objetivo, `inventada ${k}`);
  if (!r){ imposibles++; continue; }
  // el cambio sugerido: el mejor de cambiar UNA sola pata para llegar al piso
  const piso = Math.exp(r.ld) * (1 + azar() * .3), c = cambioJornada(grupos, r, piso);
  let mejor = null, sube = false;
  r.ops.forEach((a, i) => grupos[i].forEach(b => {
    if (b[1] <= a[1] + 1e-12) return;
    sube = true;
    if (r.ld - a[1] + b[1] >= Math.log(piso) - 1e-9) mejor = Math.max(mejor ?? -Infinity, r.lp - a[0] + b[0]);
  }));
  revisar(sube === (c !== null), `cambio ${k}: ${sube ? 'sí había' : 'no había'} otra opción que pagara más`);
  if (c) revisar(c.llega === (mejor !== null) && (mejor === null || cerca(c.lp, mejor)), `cambio ${k}: no es el mejor`);
}
// casos de orilla: justo lo máximo, un centavo más, y puras opciones iguales
const iguales = Array.from({length: 16}, () => [[Math.log(.5), Math.log(dec(-110))], [Math.log(.5), Math.log(dec(-110))]]);
revisar(mejorJornada(iguales, Math.pow(dec(-110), 16)) !== null, 'justo lo máximo sí se puede');
revisar(mejorJornada(iguales, Math.pow(dec(-110), 16) * 1.001) === null, 'más de lo máximo no se puede');
console.log(`Inventadas: 600 jornadas de 1 a 6 partidos (${imposibles} sin solución, también detectadas).`);

// ---- partidos de verdad
const ruta = join(RAIZ, 'PARLAYS.html');
if (existsSync(ruta)){
  const linea = readFileSync(ruta, 'utf8').match(/const D = (.*);\r?\n/)[1], D = JSON.parse(linea);
  const jornadas = {};
  for (const j of D.juegos) if (j.una?.length) (jornadas[`${j.liga_nombre} · ${new Date(j.fecha).toLocaleDateString('es-MX')}`] ??= []).push(j);
  // las firmas (con las que se califican solas) tienen que ser las mismas que las de la app
  let firmas = 0;
  for (const j of D.juegos) for (const o of j.una || []){
    const p = Object.values(D.picks).find(p => p.juego === j.id && p.fam === o.fam && p.real && p.momio === o.m);
    if (p){ firmas++; revisar(p.k === o.k, `firma distinta en ${o.t}`); }
  }
  for (const [nombre, js] of Object.entries(jornadas)){
    const grupos = js.map(j => j.una.map(o => [Math.log(probUna(o) + (o.pa || 0)), Math.log(dec(o.m)), o]));
    const maximo = grupos.reduce((a, xs) => a * Math.exp(Math.max(...xs.map(x => x[1]))), 1);
    const metas = [2, 10, 100, 1000].filter(m => m < maximo).concat(maximo * .9);
    const chica = grupos.slice(0, 5);  // la jornada chica: fuerza bruta de verdad
    for (const m of metas) comparar(chica, Math.min(m, 40), `${nombre} (primeros ${chica.length}) a ${m.toFixed(1)}x`);
    if (grupos.length > 5 && grupos.length <= 15) for (const m of metas){
      const {r, ms, n} = comparar(grupos, m, `${nombre} a ${m.toFixed(1)}x`, porMitades);
      if (js[0].tipo === 'nba' && r) console.log(`${nombre}, ${js.length} partidos a ${Math.round(m).toLocaleString('es-MX')}x: 1 de cada ${Math.round(Math.exp(-r.lp)).toLocaleString('es-MX')}, paga ${Math.round(Math.exp(r.ld)).toLocaleString('es-MX')}x (${ms.toFixed(1)} ms; ${n.toExponential(1)} combinaciones revisadas)`);
    }
  }
  console.log(`De verdad: ${Object.keys(jornadas).length} jornadas de PARLAYS.html; ${firmas} firmas iguales a las de la app.`);
} else console.log('(sin PARLAYS.html: solo se probaron jornadas inventadas)');

console.log(fallas ? `${fallas} de ${hechas} revisiones fallaron.` : `Todo bien: ${hechas} revisiones.`);
process.exit(fallas ? 1 : 0);
