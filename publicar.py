# -*- coding: utf-8 -*-
"""Versión para los compas: la misma página, sin tus apuestas, con los datos CIFRADOS.
Solo se ve con la clave del grupo (variable de entorno CLAVE_PARLAYS; en GitHub es un "secret").
Cifrado: AES-256-GCM con llave derivada por PBKDF2-SHA256; el navegador lo abre con WebCrypto.
Lo usa la GitHub Action (python parlays.py --publico) y deja publico/index.html, que Vercel publica."""
import base64
import gzip
import hashlib
import json
import os
import re

from nucleo import AQUI

ITERACIONES = 310_000
SALIDA_PUBLICA = AQUI / "publico" / "index.html"

CANDADO = """<div id="candado" style="position:fixed;inset:0;z-index:100;background:#0c1016;display:grid;place-items:center;padding:20px;font:15px/1.45 Geist,'Segoe UI',system-ui,-apple-system,Roboto,sans-serif;color:#f3f6fa">
  <form id="cform" style="width:min(360px,100%);display:grid;gap:12px;text-align:center">
    <div style="display:flex;justify-content:center;align-items:center;gap:8px;font:italic 800 34px/1 'Barlow Condensed','Arial Narrow',Geist,sans-serif;letter-spacing:.01em"><svg aria-hidden="true" viewBox="0 0 32 32" width="37" height="35" fill="#ffcc59"><path fill-rule="evenodd" d="M8 3h16c6 0 8 4 6 10-1.8 5.3-5.2 8-11 8h-5l-2.5 8h-7l5-14h10q3 0 4-3c.5-1.7-.2-2.8-2.1-2.8H6z"/><path d="M2 11h6l-2 5H0z"/></svg>PARLAYS</div>
    <div style="font-size:18px;font-weight:650">De los compas</div>
    <label for="cclave" style="color:#abb7c8;font-size:14px">Pon la clave del grupo</label>
    <input id="cclave" type="password" autocomplete="current-password" style="background:#161c25;border:1px solid #333e4c;border-radius:10px;min-height:48px;padding:12px 14px;color:#f3f6fa;font:inherit;font-size:16px;text-align:center">
    <button id="cboton" style="background:#ffcc59;color:#211906;border:0;border-radius:10px;min-height:48px;padding:12px;font:inherit;font-weight:700;font-size:16px;cursor:pointer">Entrar</button>
    <div id="cerr" role="status" style="color:#ff8490;font-size:13px;min-height:18px"></div>
  </form>
</div>
<script>
const CAJA = __CAJA__;
async function abrirCaja(clave){
  const b = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
  const base = await crypto.subtle.importKey('raw', new TextEncoder().encode(clave), 'PBKDF2', false, ['deriveKey']);
  const llave = await crypto.subtle.deriveKey({name: 'PBKDF2', salt: b(CAJA.sal), iterations: CAJA.iter, hash: 'SHA-256'},
    base, {name: 'AES-GCM', length: 256}, false, ['decrypt']);
  const comprimido = await crypto.subtle.decrypt({name: 'AES-GCM', iv: b(CAJA.nonce)}, llave, b(CAJA.datos));
  const txt = await new Response(new Blob([comprimido]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
  window.__D = JSON.parse(txt);
  localStorage.setItem('parlays_clave', clave);
  document.getElementById('candado').remove();
  const s = document.createElement('script');
  s.textContent = document.getElementById('app').textContent;
  document.body.appendChild(s);
}
async function intentar(clave, silencioso){
  const err = document.getElementById('cerr'), btn = document.getElementById('cboton');
  btn.disabled = true; btn.textContent = 'Abriendo…'; err.textContent = '';
  try { await abrirCaja(clave); }
  catch (e) {
    btn.disabled = false; btn.textContent = 'Entrar';
    if (!silencioso) err.textContent = 'Clave incorrecta';
    localStorage.removeItem('parlays_clave');
  }
}
document.getElementById('cform').addEventListener('submit', e => { e.preventDefault(); intentar(document.getElementById('cclave').value.trim()); });
const guardada = localStorage.getItem('parlays_clave');
if (guardada) intentar(guardada, true);
</script>
"""


def _b64(b):
    return base64.b64encode(b).decode("ascii")


def cifrar(texto, clave):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # pip install cryptography (en la Action)
    sal, nonce = os.urandom(16), os.urandom(12)
    llave = hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), sal, ITERACIONES, 32)
    datos = AESGCM(llave).encrypt(nonce, gzip.compress(texto.encode("utf-8"), 9), None)
    return {"sal": _b64(sal), "nonce": _b64(nonce), "datos": _b64(datos), "iter": ITERACIONES}


def publicar(datos, plantilla):
    clave = (os.environ.get("CLAVE_PARLAYS") or "").strip()
    if len(clave) < 6:
        raise SystemExit("Falta la clave del grupo: define CLAVE_PARLAYS (mínimo 6 caracteres).")
    pub = dict(datos)
    pub["apuestas"], pub["estado_ap"] = [], {}
    pub["config"] = {**datos["config"], "publico": True, "odds_api": False, "telegram": False}
    caja = cifrar(json.dumps(pub, ensure_ascii=False), clave)
    html, n = re.subn(r"<script>\r?\nconst D = /\*__DATOS__\*/null;",
                      lambda m: CANDADO.replace("__CAJA__", json.dumps(caja))
                      + '<script type="text/plain" id="app">\nconst D = window.__D;', plantilla, count=1)
    if n != 1:
        raise SystemExit("No encontré dónde poner los datos en plantilla.html.")
    # para que se pueda instalar como app en el cel (manifest, íconos y service worker viven en publico/)
    html = html.replace("<title>", '<link rel="manifest" href="/manifest.webmanifest">'
                        '<link rel="apple-touch-icon" href="/apple-touch-icon.png">'
                        '<link rel="icon" href="/icono-192.png">'
                        "<script>if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js');</script><title>", 1)
    SALIDA_PUBLICA.parent.mkdir(exist_ok=True)
    SALIDA_PUBLICA.write_text(html, "utf-8")
    return SALIDA_PUBLICA


# ---------------------------------------------------------------------------
# Versión para LA GENTE (carpeta gente/): abierta (sin clave), con aviso de +18, sin fotos ni escudos,
# sin apuestas y sin el parlay de la tarde. Los datos van comprimidos, no cifrados.
#   python publicar.py   -> la arma con los datos de PARLAYS.html, sin volver a bajar nada
SALIDA_GENTE = AQUI / "gente" / "index.html"
ARCHIVOS_APP = ("apple-touch-icon.png", "icono-192.png", "icono-512.png", "icono-maskable.png", "sw.js")

AVISO_JUEGO = ("Es una herramienta gratis de estadísticas. No es una casa de apuestas, no recibe dinero y nada de lo que "
               "sale aquí es garantía: casi todos los parlays se pierden. Si apuestas, que sea dinero que no te haga falta. "
               'Si se te sale de las manos, llama gratis a la Línea de la Vida: <a href="tel:8009112000" '
               'style="color:#ffcc59;white-space:nowrap">800 911 2000</a> (24 horas).')

PUERTA = """<div id="puerta" style="position:fixed;inset:0;z-index:100;overflow:auto;background:#0c1016;display:grid;place-items:center;padding:20px;font:15px/1.5 Geist,'Segoe UI',system-ui,-apple-system,Roboto,sans-serif;color:#f3f6fa">
  <div style="width:min(400px,100%);display:grid;gap:14px;text-align:center">
    <div style="justify-self:center;width:76px;height:76px;border-radius:50%;border:3px solid #ffcc59;color:#ffcc59;display:grid;place-items:center;font:800 30px/1 'Barlow Condensed','Arial Narrow',Geist,sans-serif">+18</div>
    <div style="font-size:23px;font-weight:700">Solo para mayores de edad</div>
    <div style="color:#abb7c8;font-size:14px">__AVISO__</div>
    <button id="psi" style="background:#ffcc59;color:#211906;border:0;border-radius:10px;min-height:48px;padding:13px;font:inherit;font-weight:700;font-size:16px;cursor:pointer">Tengo 18 años o más</button>
    <button id="pno" style="background:none;color:#abb7c8;border:1px solid #333e4c;border-radius:10px;min-height:46px;padding:12px;font:inherit;cursor:pointer">Soy menor de edad</button>
    <div id="perr" role="status" style="color:#ff8490;font-size:13px;min-height:18px"></div>
  </div>
</div>
<script>
const CAJA = "__CAJA__";
async function entrar(){
  const si = document.getElementById('psi'), err = document.getElementById('perr');
  si.disabled = true; si.textContent = 'Abriendo…'; err.textContent = '';
  try {
    const b = Uint8Array.from(atob(CAJA), c => c.charCodeAt(0));
    window.__D = JSON.parse(await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).text());
  } catch (e) {
    si.disabled = false; si.textContent = 'Tengo 18 años o más';
    err.textContent = 'No se pudo abrir. Actualiza tu navegador e intenta otra vez.';
    return;
  }
  try { localStorage.setItem('parlays_mayor', '1'); } catch (e) {}
  document.getElementById('puerta').remove();
  const s = document.createElement('script');
  s.textContent = document.getElementById('app').textContent;
  document.body.appendChild(s);
}
document.getElementById('psi').addEventListener('click', entrar);
document.getElementById('pno').addEventListener('click', () => {
  document.getElementById('psi').remove(); document.getElementById('pno').remove();
  document.getElementById('perr').textContent = 'Esta página es solo para mayores de 18 años.';
});
let yaDijo = null;
try { yaDijo = localStorage.getItem('parlays_mayor'); } catch (e) {}
if (yaDijo) entrar();
</script>
"""

PIE = """<footer style="max-width:1320px;margin:-90px auto 0;padding:0 20px calc(160px + env(safe-area-inset-bottom));color:#abb7c8;font-size:12.5px;line-height:1.5"><b style="color:#ffcc59">+18</b> · __AVISO__</footer>
"""


def _siglas(nombre):
    x = re.split(r"[\s-]+", (nombre or "").strip())
    return (x[0][:1] + x[-1][:1] if len(x) > 1 else x[0][:3]).upper()


def _llave(url):
    """El mismo escudo viene con varias direcciones (500/, scoreboard/…): deporte + archivo."""
    m = re.search(r"/teamlogos/([^/]+)/.*?([^/]+?)(?:\.png)?(?:[?&].*)?$", url)
    return f"{m[1]}/{m[2].lower()}" if m else url


def sin_imagenes(datos):
    """Copia de los datos con cada foto o escudo cambiado por "mono:SIGLAS:color" (la página dibuja un círculo)."""
    datos = json.loads(json.dumps(datos, ensure_ascii=False))
    mapa = {}
    equipos = list(datos["equipos"].values())
    for j in datos["juegos"] + datos["directo"]["juegos"]:
        equipos += [j["L"], j["V"]]
    for e in equipos:
        url, color = _llave(e.get("logo") or ""), e.get("color") or ""
        if url and (url not in mapa or not mapa[url].split(":")[2]):
            txt = _siglas(e.get("nombre")) if "/headshots/" in url else (e.get("abbr") or _siglas(e.get("nombre")))
            mapa[url] = f"mono:{txt.replace(':', '')}:{color}"
    juegos = {j["id"]: j for j in datos["juegos"]}
    for p in datos["picks"].values():
        if p.get("foto"):
            eq = (juegos.get(p["juego"]) or {}).get(p.get("lado")) or {}
            p["foto"] = f"mono:{_siglas(p.get('quien'))}:{eq.get('color') or ''}"

    def cambiar(x, nombre=""):
        if isinstance(x, dict):
            return {k: cambiar(v, x.get("nombre") or x.get("corto") or "") for k, v in x.items()}
        if isinstance(x, list):  # en tablas y rivales el escudo va justo después del nombre
            return [cambiar(v, x[i - 1] if i and isinstance(x[i - 1], str) else nombre) for i, v in enumerate(x)]
        if isinstance(x, str) and "espncdn.com" in x:
            return mapa.get(_llave(x)) or f"mono:{_siglas(nombre).replace(':', '')}:"
        return x
    return cambiar(datos)


def publicar_gente(datos, plantilla):
    pub = sin_imagenes(datos)
    pub["apuestas"], pub["estado_ap"], pub["tarde"] = [], {}, None
    pub["config"] = {"casa": "Sin PA", "pa": datos["config"]["pa"], "tope": 0, "casas_pa": datos["config"]["casas_pa"],
                     "odds_api": False, "telegram": False, "publico": True, "gente": True}
    # en público "seguro" suena a promesa: ese parlay se llama "Más probable" (aquí y en el historial)
    for x in (pub.get("historial") or {}).get("por_parlay") or []:
        if x["nombre"] == "Seguro":
            x["nombre"] = "Más probable"
    js = json.dumps(pub, ensure_ascii=False)
    if "espncdn.com" in js:
        raise SystemExit("Versión para la gente: quedó una imagen de ESPN en los datos.")
    caja = _b64(gzip.compress(js.encode("utf-8"), 9))
    puerta = PUERTA.replace("__AVISO__", AVISO_JUEGO).replace("__CAJA__", caja)
    html, n = re.subn(r"<script>\r?\nconst D = /\*__DATOS__\*/null;",
                      lambda m: PIE.replace("__AVISO__", AVISO_JUEGO) + puerta
                      + '<script type="text/plain" id="app">\nconst D = window.__D;', plantilla, count=1)
    if n != 1:
        raise SystemExit("No encontré dónde poner los datos en plantilla.html.")
    html = html.replace("hacer('Seguro',", "hacer('Más probable',").replace("lo más seguro de", "lo más probable de").replace("los compas", "el grupo")
    html = html.replace("<title>", '<link rel="manifest" href="/manifest.webmanifest">'
                        '<link rel="apple-touch-icon" href="/apple-touch-icon.png">'
                        '<link rel="icon" href="/icono-192.png">'
                        '<meta name="description" content="Herramienta gratis de estadísticas deportivas. Solo mayores de 18 años.">'
                        "<script>if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js');</script><title>", 1)
    carpeta = SALIDA_GENTE.parent
    carpeta.mkdir(exist_ok=True)
    for a in ARCHIVOS_APP:
        (carpeta / a).write_bytes((AQUI / "publico" / a).read_bytes())
    man = json.loads((AQUI / "publico" / "manifest.webmanifest").read_text("utf-8"))
    man["name"] = man["short_name"] = "Parlays"
    (carpeta / "manifest.webmanifest").write_text(json.dumps(man, ensure_ascii=False, indent=2), "utf-8")
    SALIDA_GENTE.write_text(html, "utf-8")
    return SALIDA_GENTE


if __name__ == "__main__":
    ultimo = (AQUI / "PARLAYS.html").read_text("utf-8")
    d, _ = json.JSONDecoder().raw_decode(ultimo[ultimo.index("const D = ") + len("const D = "):])
    print(publicar_gente(d, (AQUI / "plantilla.html").read_text("utf-8")))
