# -*- coding: utf-8 -*-
"""«Una por partido» (pestaña Parlays): las opciones de equipo de cada partido que SÍ traen momio de la casa.

Aquí solo se juntan las opciones (ganador, hándicap y total); la página escoge una por partido (mejorJornada en
plantilla.html), porque depende de cuánto metas y cuánto quieras cobrar.
- Sin apuestas de jugador: la casa les cobra más comisión (k≈1.09–1.11 contra k≈1.07 de estas) y en 15 patas se nota.
- La probabilidad es la de la casa sin su comisión (nucleo.sin_vig_pot). La historia de los equipos no entra: contra
  momio real no ha servido.
- Las líneas enteras (total 224, hándicap -7) no entran: si cae exacto se anula la pata y el boleto ya no llega a la meta.

Segunda opinión (solo NBA): Kalshi y Polymarket, dos mercados públicos y sin clave donde la gente se apuesta entre sí.
La página promedia la casa con ellos (probUna en plantilla.html) y enseña las dos opiniones. Se piden desde aquí porque
Kalshi no contesta consultas hechas por una página web."""
import gzip
import json
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

from historial import clave, firma
from mercados import regla_equipo
from nucleo import sin_vig_pot

UNIDAD = {"nba": "puntos", "nfl": "puntos", "nhl": "goles", "futbol": "goles"}


def _media(x):
    """¿Es una línea de .5? (con las enteras se puede empatar; las de .25 y .75 se pagan a la mitad)"""
    return x is not None and abs(x) % 1 == 0.5


def opciones(j, picks=()):
    """[{fam, lado, t, sub, m: momio, p: probabilidad sin comisión, r: regla, k: firma, pa: lo que suma el Pago Anticipado}]"""
    m, base = j.get("momios") or {}, j["base"]
    L, V = j["L"]["corto"], j["V"]["corto"]
    pa = {p["fam"]: p["pa"]["extra"] for p in picks if p["fam"] in ("ml_L", "ml_V") and p.get("pa")}
    out = []

    def mercado(*lados):  # todos los lados del mercado hacen falta para quitar la comisión; sin texto = no se ofrece
        ps, _ = sin_vig_pot(*[x[4] for x in lados])
        for (fam, orden, texto, sub, momio), p in zip(lados, ps):
            if not texto or p is None:
                continue
            r = regla_equipo(fam, orden, j)
            o = {"fam": fam, "lado": fam[-1] if fam[-1] in "LV" else None, "t": texto, "sub": sub, "m": momio,
                 "p": round(p, 4), "r": r, "k": firma(clave({"juego": j["id"], "regla": r}))}
            if pa.get(fam):
                o["pa"] = pa[fam]
            out.append(o)

    gana = ("Resultado final" if base == "futbol" else "Ganador (incl. prórroga)")
    ml = [("ml_L", 0, f"Gana {L}", gana, m.get("ml_L")), ("ml_V", 0, f"Gana {V}", gana, m.get("ml_V"))]
    if base == "futbol":
        ml.insert(1, ("emp", 0, "Empate", gana, m.get("ml_E")))
    mercado(*ml)

    s = m.get("sp_L")
    if _media(s):
        lados = [("hcp_L", -s, f"{L} {s:+g}", "Hándicap", m.get("sp_L_m")),
                 ("hcp_V", s, f"{V} {-s:+g}", "Hándicap", m.get("sp_V_m"))]
        if base == "futbol" and abs(s) == 0.5:  # -0.5 es lo mismo que «gana»; +0.5 en la casa se llama doble oportunidad
            fav, otro = (0, 1) if s < 0 else (1, 0)
            lado, equipo = ("V", V) if otro else ("L", L)
            lados[fav] = lados[fav][:2] + (None,) + lados[fav][3:]
            lados[otro] = (f"dc_{lado}", 0, f"{equipo} o empate", "Doble oportunidad", lados[otro][4])
        mercado(*lados)

    T = m.get("total")
    if _media(T):
        mercado(("tot_o", T, f"Más de {T:g} {UNIDAD[base]}", "Total del partido", m.get("over_m")),
                ("tot_u", -T, f"Menos de {T:g} {UNIDAD[base]}", "Total del partido", m.get("under_m")))
    return out


# --------------------------------------------------------------------------- segunda opinión (NBA)

KALSHI = "https://api.elections.kalshi.com/trade-api/v2/events"
POLY = "https://gamma-api.polymarket.com/markets"
SIGLAS = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}  # ESPN -> las de ellos
MESES = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
ANCHO_MAX = 0.06  # con más de 6 centavos entre compra y venta casi nadie lo está operando: no se toma en cuenta


def _bajar(url):
    req = urllib.request.Request(url, headers={"User-Agent": "asistente-parlays", "Accept": "application/json",
                                               "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=30) as r:
        datos = r.read()
        return json.loads(gzip.decompress(datos) if r.headers.get("Content-Encoding") == "gzip" else datos)


def _medio(compra, venta):
    """Precio de en medio (0 a 1) = probabilidad; None si nadie compra o vende, o si están muy separados."""
    try:
        a, b = float(compra), float(venta)
    except (TypeError, ValueError):
        return None
    return (a + b) / 2 if 0 < a < b < 1 and b - a <= ANCHO_MAX else None


def _codigo(j):
    """(fecha del Este, siglas de la visita, siglas del local): así nombran los dos cada partido."""
    f = datetime.fromisoformat(j["fecha"].replace("Z", "+00:00")) - timedelta(hours=5)
    return f, *(SIGLAS.get(j[l]["abbr"], j[l]["abbr"]) for l in ("V", "L"))


def _kalshi():
    """{"26DEC23CHAORL": {"ganador": {"ORL": .6}, "total": {207.5: .53}, "hcp": {("ORL", 3.5): .51}}}"""
    out = {}
    for serie, cual in (("KXNBAGAME", "ganador"), ("KXNBATOTAL", "total"), ("KXNBASPREAD", "hcp")):
        cursor = ""
        for _ in range(5):
            q = {"series_ticker": serie, "with_nested_markets": "true", "status": "open", "limit": 200}
            d = _bajar(f"{KALSHI}?{urllib.parse.urlencode({**q, 'cursor': cursor} if cursor else q)}")
            for e in d.get("events") or []:
                dest = out.setdefault(e["event_ticker"].split("-", 1)[1], {"ganador": {}, "total": {}, "hcp": {}})[cual]
                for k in e.get("markets") or []:
                    p = _medio(k.get("yes_bid_dollars"), k.get("yes_ask_dollars"))
                    if p is None:
                        continue
                    eq, x = k["ticker"].rsplit("-", 1)[1], k.get("floor_strike")
                    dest[eq if cual == "ganador" else x if cual == "total" else (eq.rstrip("0123456789"), x)] = p
            cursor = d.get("cursor")
            if not cursor:
                break
            time.sleep(0.3)
        time.sleep(0.3)
    return out


def _de_kalshi(k, V, L, s, T):
    """{fam: probabilidad} de un partido. Kalshi va de 2 en 2 puntos: si falta la línea, el promedio de las vecinas."""
    def en(d, x, llave=lambda x: x):
        if llave(x) in d:
            return d[llave(x)]
        a, b = d.get(llave(x - 1)), d.get(llave(x + 1))
        return (a + b) / 2 if a and b else None
    out, g = {}, k["ganador"]
    if g.get(L) and g.get(V):
        out["ml_L"], out["ml_V"] = g[L] / (g[L] + g[V]), g[V] / (g[L] + g[V])
    if _media(s):
        fav = L if s < 0 else V
        p = en(k["hcp"], abs(s), lambda x: (fav, x))
        if p:
            out["hcp_L"], out["hcp_V"] = (p, 1 - p) if s < 0 else (1 - p, p)
    if _media(T):
        p = en(k["total"], T)
        if p:
            out["tot_o"], out["tot_u"] = p, 1 - p
    return out


def _polymarket(juegos):
    """{id del partido: {fam: probabilidad}}, pidiendo solo la línea que da la casa."""
    pedir = {}
    for j in juegos:
        f, V, L = _codigo(j)
        base, m = f"nba-{V.lower()}-{L.lower()}-{f:%Y-%m-%d}", j["momios"]
        txt = lambda x: f"{abs(x):g}".replace(".", "pt")
        pedir[base] = (j["id"], "ml_V", "ml_L")  # el primer resultado es la visita
        s, T = m.get("sp_L"), m.get("total")
        if _media(s):
            pedir[f"{base}-spread-{'home' if s < 0 else 'away'}-{txt(s)}"] = (
                j["id"], *(("hcp_L", "hcp_V") if s < 0 else ("hcp_V", "hcp_L")))
        if _media(T):
            pedir[f"{base}-total-{txt(T)}"] = (j["id"], "tot_o", "tot_u")
    out, slugs = {}, list(pedir)
    for i in range(0, len(slugs), 45):
        q = urllib.parse.urlencode([("slug", s) for s in slugs[i:i + 45]] + [("limit", 100)])
        for k in _bajar(f"{POLY}?{q}"):
            p = _medio(k.get("bestBid"), k.get("bestAsk"))
            if k.get("slug") in pedir and p:
                gid, a, b = pedir[k["slug"]]
                out.setdefault(gid, {}).update({a: p, b: 1 - p})
        time.sleep(0.3)
    return out


def segunda_opinion(juegos):
    """Le pone a cada opción de NBA lo que dicen Kalshi (o["ks"]) y Polymarket (o["pm"]). -> cuántas la traen.
    Si un sitio falla, se queda sin esa opinión y todo lo demás sigue igual."""
    nba = [j for j in juegos if j["tipo"] == "nba" and j.get("una")]
    if not nba:
        return 0
    try:
        kalshi = _kalshi()
    except Exception as e:
        print(f"   (Kalshi: {e})")
        kalshi = {}
    try:
        poly = _polymarket(nba)
    except Exception as e:
        print(f"   (Polymarket: {e})")
        poly = {}
    n = 0
    for j in nba:
        f, V, L = _codigo(j)
        k = kalshi.get(f"{f:%y}{MESES[f.month - 1]}{f:%d}{V}{L}")
        ks = _de_kalshi(k, V, L, j["momios"].get("sp_L"), j["momios"].get("total")) if k else {}
        for o in j["una"]:
            for nombre, x in (("ks", ks), ("pm", poly.get(j["id"], {}))):
                if x.get(o["fam"]):
                    o[nombre] = round(x[o["fam"]], 3)
            n += "ks" in o or "pm" in o
    return n


def armar(juegos, picks):
    """Pone j["una"] en cada partido. picks: {id: pick} (de ahí sale cuánto suma el Pago Anticipado)."""
    for j in juegos:
        if j.get("base") in UNIDAD and j.get("momios"):
            j["una"] = opciones(j, [picks[i] for i in j["picks"]])
    return segunda_opinion(juegos)
