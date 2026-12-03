# -*- coding: utf-8 -*-
"""Partidos EN VIVO: marcador, reloj y momios del momento.

De dónde sale:
- Marcador y reloj: el mismo scoreboard de ESPN que ya se baja para los partidos que vienen.
- Momios en vivo: el proveedor 200 de ESPN, "DraftKings - Live Odds" (ganador, hándicap y total).
  ESPN lo guarda ~10 min en su caché; con un parámetro que cambia en cada petición (?_=hora)
  contesta lo del momento (se mueve cada ~30 s con el marcador).
- Respaldo en fútbol: el momio "current" que ya viene en el scoreboard.

Cada corrida deja la foto del momento en la página (pestaña En vivo). Con la página abierta, el navegador
vuelve a pedir lo mismo a ESPN cada minuto: plantilla.html tiene los mismos lectores en JavaScript
(juegoVivoDe, momiosCore, momiosSB). Si cambias uno, cambia el otro.
"""
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from nucleo import B, BASE, INDIVIDUALES, LIGAS, NCAA, a_mx, americano, get_json, num

CORE = "https://sports.core.api.espn.com/v2/sports"
PROVEEDOR_VIVO = 200  # "DraftKings - Live Odds"
HILOS = 4


def _am(d, *ruta):
    for k in ruta:
        d = d.get(k) if isinstance(d, dict) else None
    return d


def _linea(x):
    """'o212.5' / 'u212.5' / '+3.5' -> número ('OFF' o vacío -> None)."""
    return num(str(x if x is not None else "").lstrip("ou") or None)


def leer_core(o):
    """Momios del momento de 'DraftKings - Live Odds' (API central de ESPN). 'OFF' = mercado cerrado -> None."""
    if not o:
        return None
    h, a = o.get("homeTeamOdds") or {}, o.get("awayTeamOdds") or {}
    cur, ab = o.get("current") or {}, o.get("open") or {}
    m = {
        "ml_L": americano(_am(h, "current", "moneyLine", "american")),
        "ml_V": americano(_am(a, "current", "moneyLine", "american")),
        "ml_E": americano(_am(cur, "draw", "american")),
        "sp_L": _linea(_am(h, "current", "pointSpread", "american")),
        "sp_L_m": americano(_am(h, "current", "spread", "american")),
        "sp_V_m": americano(_am(a, "current", "spread", "american")),
        "total": _linea(_am(cur, "total", "american")),
        "over_m": americano(_am(cur, "over", "american")),
        "under_m": americano(_am(cur, "under", "american")),
        # con lo que abrió el mercado en vivo: prácticamente el cierre de antes del partido
        "antes": {"ml_L": americano(_am(h, "open", "moneyLine", "american")),
                  "ml_V": americano(_am(a, "open", "moneyLine", "american")),
                  "ml_E": americano(_am(ab, "draw", "american")),
                  "sp_L": _linea(_am(h, "open", "pointSpread", "american")),
                  "total": _linea(_am(ab, "total", "american"))},
    }
    return _limpio(m)


def leer_scoreboard(comp):
    """Respaldo (fútbol): el scoreboard trae 'current' (en vivo) y 'close' (antes del partido)."""
    o = next((x for x in comp.get("odds") or [] if isinstance(x, dict)), None)
    if not o:
        return None
    ml, ps, tot = o.get("moneyline") or {}, o.get("pointSpread") or {}, o.get("total") or {}
    c = lambda d, lado, campo, cual="current": _am(d, lado, cual, campo)
    m = {
        "ml_L": americano(c(ml, "home", "odds")), "ml_V": americano(c(ml, "away", "odds")),
        "ml_E": americano(c(ml, "draw", "odds")),
        "sp_L": _linea(c(ps, "home", "line")),
        "sp_L_m": americano(c(ps, "home", "odds")), "sp_V_m": americano(c(ps, "away", "odds")),
        "total": _linea(c(tot, "over", "line")),
        "over_m": americano(c(tot, "over", "odds")), "under_m": americano(c(tot, "under", "odds")),
        "antes": {"ml_L": americano(c(ml, "home", "odds", "close")), "ml_V": americano(c(ml, "away", "odds", "close")),
                  "ml_E": americano(c(ml, "draw", "odds", "close")),
                  "sp_L": _linea(c(ps, "home", "line", "close")), "total": _linea(c(tot, "over", "line", "close"))},
    }
    return _limpio(m)


def _limpio(m):
    """None si no hay ningún momio abierto (para no pintar una tabla vacía)."""
    if m["sp_L"] is None:
        m["sp_L_m"] = m["sp_V_m"] = None
    if m["total"] is None:
        m["over_m"] = m["under_m"] = None
    abiertos = [m[k] for k in ("ml_L", "ml_V", "ml_E", "sp_L_m", "sp_V_m", "over_m", "under_m")]
    return m if any(x is not None for x in abiertos) else None


def momios_vivo(sport, liga, eid, comp=None):
    o = get_json(f"{CORE}/{sport}/leagues/{liga}/events/{eid}/competitions/{eid}/odds/{PROVEEDOR_VIVO}"
                 f"?_={int(time.time())}")
    try:
        m = leer_core(o)
    except Exception:
        m = None
    if m is None and comp is not None:
        try:
            m = leer_scoreboard(comp)
        except Exception:
            m = None
    return m


def _equipo(c):
    t = c.get("team") or {}
    rank = (c.get("curatedRank") or {}).get("current") or 99
    return {"id": str(t.get("id")), "abbr": t.get("abbreviation") or (t.get("displayName") or "")[:3].upper(),
            "corto": t.get("shortDisplayName") or t.get("name") or t.get("displayName"),
            "nombre": t.get("displayName"),
            "logo": t.get("logo") or ((t.get("logos") or [{}])[0].get("href")),
            "color": t.get("color"), "color2": t.get("alternateColor"), "rank": rank if rank <= 25 else None}


def juego_vivo(e, liga):
    """Un evento del scoreboard -> partido en vivo (None si no está en juego)."""
    comp = (e.get("competitions") or [None])[0]
    if not comp:
        return None
    tp = (comp.get("status") or {}).get("type") or {}
    if tp.get("state") != "in":
        return None
    cs = {c.get("homeAway"): c for c in comp.get("competitors") or []}
    if "home" not in cs or "away" not in cs:
        return None
    sport, nombre, tipo = LIGAS[liga]
    rank = lambda c: (c.get("curatedRank") or {}).get("current") or 99
    if liga in NCAA and min(rank(cs["home"]), rank(cs["away"])) > 25:
        return None  # NCAA: solo partidos con equipos del top 25 (igual que antes del partido)
    st = comp.get("status") or {}
    return {"id": str(e["id"]), "liga": liga, "liga_nombre": nombre, "tipo": tipo, "base": BASE[tipo], "sport": sport,
            "fecha": e["date"], "L": _equipo(cs["home"]), "V": _equipo(cs["away"]),
            "mar": {"L": int(num(cs["home"].get("score")) or 0), "V": int(num(cs["away"].get("score")) or 0),
                    "reloj": st.get("displayClock"), "periodo": st.get("period"),
                    "det": tp.get("shortDetail") or "", "nombre": tp.get("name") or ""},
            "mom": None, "_comp": comp}


def ligas_pagina(ligas):
    """Para que el navegador sepa a qué liga de ESPN pedirle: liga -> [deporte ESPN, nombre, tipo, base]."""
    return {l: [LIGAS[l][0], LIGAS[l][1], LIGAS[l][2], BASE[LIGAS[l][2]]] for l in ligas if l not in INDIVIDUALES}


def buscar(ligas, ahora):
    """Partidos en juego ahorita, con marcador y momios en vivo."""
    hoy = ahora.date()
    ligas = [l for l in ligas if l not in INDIVIDUALES]

    def de_liga(liga):
        sport = LIGAS[liga][0]
        res = {}
        for k in (-1, 0, 1):  # ESPN ordena por fecha del este de EU: un partido de noche puede caer en otro día
            url = f"{B}/{sport}/{liga}/scoreboard?dates={hoy + timedelta(days=k):%Y%m%d}"
            sb = get_json(url, ttl=15 * 60)  # lo mismo que ya bajó buscar_partidos: sale del disco
            posibles = False
            for e in (sb or {}).get("events", []):
                try:
                    estado = e["competitions"][0]["status"]["type"].get("state")
                    dt = a_mx(e["date"])
                except Exception:
                    continue
                # en juego, o guardado como "por empezar" pero su hora ya pasó (la copia en disco puede tener minutos)
                if estado == "in" or (estado == "pre" and ahora - timedelta(hours=6) < dt <= ahora + timedelta(minutes=2)):
                    posibles = True
                    break
            if not posibles:
                continue
            sb = get_json(url, ttl=40)  # fresco: solo las ligas y días donde puede haber algo en juego
            for e in (sb or {}).get("events", []):
                try:
                    g = juego_vivo(e, liga)
                except Exception:
                    g = None
                if g:
                    res[g["id"]] = g
        return list(res.values())

    with ThreadPoolExecutor(HILOS) as ex:
        juegos = [g for lista in ex.map(de_liga, ligas) for g in lista]

    def poner_momios(g):
        g["mom"] = momios_vivo(g["sport"], g["liga"], g["id"], g.pop("_comp", None))
        return g

    with ThreadPoolExecutor(HILOS) as ex:
        juegos = list(ex.map(poner_momios, juegos))
    juegos.sort(key=lambda g: (g["fecha"], g["id"]))
    return juegos
