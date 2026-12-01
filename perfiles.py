# -*- coding: utf-8 -*-
"""Perfiles de equipos y jugadores para la página (pestaña Equipos).

Todo sale de lo que la app ya baja, sin pedirle más a ESPN:
- calendario de cada equipo: resultados de toda la temporada, récord y lugar en la liga;
- los últimos 10 partidos guardados (cache/partidos): 1er tiempo, córners, tarjetas, tiros, ventaja máxima
  y las stats de cada jugador;
- el resumen previo de cada partido: tabla de la liga (en NBA/NFL/NHL, por división) y enfrentamientos directos;
- el historial de la app: cómo le ha ido con las apuestas de ese equipo o jugador.
Formato compacto (listas en vez de diccionarios) para que la página no crezca de más."""
import re

from nucleo import B, LIGAS, get_json, num, rasgos

MAX_RESULTADOS = 30
# columnas de stats por deporte (las que no tenga el jugador no se guardan)
COLS = {"nba": ["min", "pts", "reb", "ast", "pra", "tpm", "stl", "blk"],
        "nhl": ["min", "gol", "asis", "pto", "sog", "sv", "ga"],
        "nfl": ["patt", "pyd", "ptd", "ratt", "ruy", "tgt", "recs", "rey", "td"],
        "futbol": ["tit", "tir", "tap", "gol", "tar"]}
SEG_FOTO = {"nba": "nba", "nfl": "nfl", "nhl": "nhl", "futbol": "soccer", "ncaab": "mens-college-basketball",
            "ncaaf": "college-football"}
# columnas de la tabla de posiciones: nombre de ESPN -> encabezado
COLS_TABLA = [("rank", "#"), ("gamesPlayed", "PJ"), ("wins", "G"), ("ties", "E"), ("losses", "P"),
              ("otLosses", "PT"), ("winPercent", "%"), ("gamesBehind", "JD"), ("pointsFor", "PF"),
              ("pointsAgainst", "PC"), ("pointDifferential", "DIF"), ("points", "Pts"), ("streak", "Racha")]


def _n(x):
    """3.0 -> 3 (la página pesa menos)."""
    return int(x) if isinstance(x, float) and x.is_integer() else x


def clave(tipo, tid):
    return f"{tipo}:{tid}"


def _score(c):
    s = c.get("score")
    if isinstance(s, dict):
        return num(s.get("value") if s.get("value") is not None else s.get("displayValue"))
    return num(s)


def _logo(t):
    if not isinstance(t, dict):
        return None
    return t.get("logo") or ((t.get("logos") or [{}])[0].get("href"))


def lugar_es(txt, liga_es=None):
    """'8th in English League One' -> '8º en English League One' (en fútbol, con el nombre de la liga en español)."""
    m = re.match(r"^(T-)?(\d+)(?:st|nd|rd|th) in (.+)$", (txt or "").strip())
    if not m:
        return txt or ""
    donde = liga_es or (m.group(3).replace(" Division", "").replace(" Conference", " (conferencia)"))
    return f"{m.group(2)}º{' (empatado)' if m.group(1) else ''} en {donde}"


def tabla_de_resumen(s):
    """Tabla de posiciones que trae el resumen previo de ESPN (fútbol: la liga completa; NBA/NFL/NHL: la división)."""
    st = (s or {}).get("standings") or {}
    grupos = []
    for g in st.get("groups") or []:
        es = (g.get("standings") or {}).get("entries") or []
        if not es:
            continue
        nombre = re.sub(r"^\d{4}(-\d{2})?\s+", "", (g.get("header") or g.get("name") or "").replace(" Standings", "")).strip()
        stats0 = {x.get("name") for x in es[0].get("stats") or []}
        cols = [(k, h) for k, h in COLS_TABLA if k in stats0]
        if "wins" not in stats0:  # NCAA: récord de la temporada y contra su conferencia
            cols = [(k, h) for k, h in (("overall", "Récord"), ("vs. Conf.", "Conf.")) if k in stats0] + cols
        filas = []
        for e in es:
            t = e.get("team")
            nom = t if isinstance(t, str) else (t or {}).get("displayName")
            lg = e.get("logo")
            if isinstance(lg, list):
                lg = (lg[0] or {}).get("href") if lg else None
            vals = {x.get("name"): x.get("displayValue") for x in e.get("stats") or []}
            filas.append([str(e.get("id") or (t or {}).get("id") if not isinstance(t, str) else e.get("id")),
                          nom, lg] + [vals.get(k) for k, _ in cols])
        grupos.append({"nombre": nombre, "cols": [h for _, h in cols], "filas": filas})
    return {"grupos": grupos} if grupos else None


LIGAS_ES = {"Spanish LALIGA 2": "LaLiga 2", "English League One": "League One (Inglaterra)",
            "English League Two": "League Two (Inglaterra)", "Italian Serie B": "Serie B (Italia)",
            "German 2. Bundesliga": "2. Bundesliga", "French Ligue 2": "Ligue 2 (Francia)"}


PAISES = {"Spanish": "España", "German": "Alemania", "Italian": "Italia", "English": "Inglaterra", "French": "Francia",
          "Dutch": "Países Bajos", "Portuguese": "Portugal", "Scottish": "Escocia", "Belgian": "Bélgica", "Turkish": "Turquía",
          "Mexican": "México", "Brazilian": "Brasil", "Argentine": "Argentina", "Saudi": "Arabia", "Japanese": "Japón",
          "Austrian": "Austria", "Swiss": "Suiza", "Greek": "Grecia", "Danish": "Dinamarca"}


def nombre_liga(lh, resumen, respaldo):
    """Nombre de la liga del equipo: la de la app; si no la cubre, la que dice ESPN ('8th in Spanish LALIGA 2')."""
    if lh in LIGAS:
        return LIGAS[lh][1]
    m = re.match(r"^(?:T-)?\d+(?:st|nd|rd|th) in (.+)$", (resumen or "").strip())
    if not m:
        return f"{respaldo} · otras divisiones"
    n = m.group(1)
    if n in LIGAS_ES:
        return LIGAS_ES[n]
    pais, _, resto = n.partition(" ")
    return f"{resto} ({PAISES[pais]})" if pais in PAISES and resto else n


def _resultados(eventos, tid, tipo, rivales):
    """Temporada completa desde el calendario: [fecha, rival abbr, rival id, local, gf, gc, comp].
    El nombre y logo de cada rival van una sola vez en rivales['tipo:id'] = [nombre, logo]."""
    out = []
    for e in eventos or []:
        comp = (e.get("competitions") or [{}])[0]
        if not comp.get("status", {}).get("type", {}).get("completed"):
            continue
        cs = comp.get("competitors") or []
        yo = next((c for c in cs if str(c.get("id") or (c.get("team") or {}).get("id")) == tid), None)
        el = next((c for c in cs if c is not yo), None)
        if not yo or not el:
            continue
        gf, gc = _score(yo), _score(el)
        if gf is None or gc is None:
            continue
        t = el.get("team") or {}
        lg = e.get("league") or {}
        rid = str(t.get("id") or el.get("id") or "")
        rivales.setdefault(f"{tipo}:{rid}", [t.get("shortDisplayName") or t.get("displayName"), _logo(t)])
        out.append([e.get("date", "")[:10], t.get("abbreviation") or "?", rid, 1 if yo.get("homeAway") == "home" else 0,
                    _n(gf), _n(gc), lg.get("abbreviation") or lg.get("shortName") or ""])
    out.sort(key=lambda r: r[0], reverse=True)
    return out[:MAX_RESULTADOS]


def _app(regs):
    """{(tipo, 'eq'|'jug', id): [n, ganadas, suma est]} de lo ya calificado y mostrado."""
    out = {}
    for r in regs:
        if r.get("estado") not in ("gano", "perdio") or not any(not c.startswith("sombra:") for c in r.get("cats", [])):
            continue
        g = r.get("regla") or {}
        claves = []
        if g.get("k") == "jug" and g.get("pid"):
            claves.append((r["deporte"], "jug", str(g["pid"])))
            claves.append((r["deporte"], "eq", str(g.get("tid"))))
        elif g.get("k") == "eq":
            for t in r.get("eqs") or [g.get("tid")]:
                claves.append((r["deporte"], "eq", str(t)))
        for k in claves:
            x = out.setdefault(k, [0, 0, 0.0])
            x[0] += 1
            x[1] += r["estado"] == "gano"
            x[2] += r.get("est", 0)
    return out


def _app_txt(x):
    return {"n": x[0], "g": x[1], "est": round(x[2] / x[0], 3)} if x and x[0] else None


MAX_JUG = {"futbol": 18, "nfl": 18, "nba": 15, "nhl": 20}
CLAVE_FUT = ("tir", "tap", "gol", "tar")


def armar(juegos, calendarios, recs_equipo, lesiones, regs):
    """-> (equipos, jugadores, rivales). juegos: los de la página (con L/V y liga_hist)."""
    app = _app(regs)
    equipos, jugadores, rivales = {}, {}, {}
    for g in juegos:
        if g["tipo"] == "ufc":
            continue
        base, tipo = g["base"], g["tipo"]
        for lado in ("L", "V"):
            e = g[lado]
            tid, lh = e["id"], e.get("liga_hist")
            k = clave(tipo, tid)
            if k in equipos:
                equipos[k]["prox"].append(g["id"])
                if g["liga"] not in equipos[k]["ligas"]:
                    equipos[k]["ligas"].append(g["liga"])
                continue
            sch = get_json(f"{B}/{g['sport']}/{lh}/teams/{tid}/schedule", ttl=3 * 3600) if lh and lh != "all" else None
            info = (sch or {}).get("team") or {}
            eventos = (sch or {}).get("events") or calendarios.get((lh, tid)) or []
            # últimos 10 con detalle, y los jugadores alineados con esos mismos partidos
            val = [(rec, f) for rec in recs_equipo.get((lh, tid), []) for f in [rasgos(rec, tid, base)] if f]
            det = []
            for _, f in val:
                fila = [f["fecha"][:10], f["rival"], 1 if f["local"] else 0, f["pf"], f["pa"],
                        f.get("m1f"), f.get("m1c"), f.get("mlf"), f.get("mlc")]
                if base == "futbol":
                    fila += [f.get("corf"), f.get("corc"), f.get("tarf"), f.get("tarc"), f.get("tapf"), f.get("tapc")]
                det.append([_n(x) for x in fila])
            pids = []
            cols_base = COLS.get(base, [])
            tabla = {}
            for i, (rec, _) in enumerate(val):
                for pid, s in (rec["jug"].get(tid) or {}).items():
                    t = tabla.setdefault(pid, {"n": s.get("n"), "pos": None, "g": [None] * len(val)})
                    t["g"][i] = s
                    t["pos"] = t["pos"] or s.get("pos")
            for pid, t in tabla.items():
                jugados = [s for s in t["g"] if s]
                if len(jugados) < 2:
                    continue
                cols = [c for c in cols_base if any(isinstance(s.get(c), (int, float, bool)) and s.get(c) for s in jugados)]
                if not cols or (base == "nfl" and not any((s.get("uso") or 0) + (s.get("patt") or 0) for s in jugados)):
                    continue
                if base == "futbol" and not any(c in cols for c in CLAVE_FUT):
                    continue  # jugó pero ni tiró ni anotó ni lo amonestaron: nada que apostarle
                if base == "nhl" and any(s.get("portero") for s in jugados):
                    cols = [c for c in ("min", "sv", "ga") if c in cols] or cols
                kj = clave(tipo, pid)
                x = {"n": t["n"], "eq": k, "cols": cols,
                     "g": [[(int(s[c]) if isinstance(s.get(c), bool) else _n(s.get(c))) for c in cols] if s else None
                           for s in t["g"]]}
                if t["pos"]:
                    x["pos"] = t["pos"]
                a = _app_txt(app.get((tipo, "jug", pid)))
                if a:
                    x["app"] = a
                jugadores[kj] = x
                pids.append(kj)
            # los que más juegan primero; tope por equipo
            pids.sort(key=lambda kj: (-sum(1 for q in jugadores[kj]["g"] if q),
                                      -sum((q[0] or 0) for q in jugadores[kj]["g"] if q and jugadores[kj]["cols"][0] == "min")))
            for kj in pids[MAX_JUG.get(base, 18):]:
                jugadores.pop(kj, None)
            pids = pids[:MAX_JUG.get(base, 18)]
            les = [{"n": l.get("nombre"), "estado": l.get("estado"), "nota": l.get("nota"), "fuera": l.get("fuera")}
                   for l in lesiones.get(tid, [])][:12]
            equipos[k] = {
                "k": k, "id": tid, "tipo": tipo, "base": base, "nombre": e.get("nombre"), "corto": e.get("corto"),
                "abbr": e.get("abbr"), "logo": e.get("logo"), "color": e.get("color"),
                "liga": lh if lh and lh != "all" else g["liga"], "ligas": [g["liga"]],
                "liga_nombre": nombre_liga(lh, info.get("standingSummary"), g["liga_nombre"]),
                "lugar": lugar_es(info.get("standingSummary"), LIGAS[lh][1] if base == "futbol" and lh in LIGAS else None), "record": info.get("recordSummary") or "",
                "res": _resultados(eventos, tid, tipo, rivales), "det": det, "jug": pids, "les": les, "prox": [g["id"]],
                "app": _app_txt(app.get((tipo, "eq", tid))),
            }
    for q in equipos.values():
        if not q["app"]:
            q.pop("app")
        if not q["les"]:
            q.pop("les")
    return equipos, jugadores, rivales
