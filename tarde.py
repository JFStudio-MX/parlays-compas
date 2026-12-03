"""Parlay de la tarde: patas de momio negativo en partidos que terminan antes de la NBA.

Aquí solo se juntan las patas posibles; la página elige la combinación (así se rearma sola cuando un partido empieza).
Lo que ESPN no trae (Euroliga, etc.) se agrega a mano en datos/tarde.json:
  {"2026-12-03": {"fijo": true, "patas": [{"g": "...", "t": "...", "partido": "...", "buscar": "...", "liga": "...",
                                           "iso": "2026-12-03T14:00:00-06:00", "m": -139, "p": 0.55}]}}
Con "fijo" la página enseña esas patas tal cual mientras ninguna haya empezado.
"""
from datetime import timedelta

from nucleo import DATOS, a_mx, decimal, get_json, leer_json, leer_momios

DURA = {"futbol": 120, "ncaab": 135}          # minutos que tarda en acabar (sin tiempos extra: se cobra a 90')
EXTRA = {"ned.cup": "Copa de Holanda"}        # copas que no están en el resto de la app
RANGO = (-400, -100)


def sin_comision(momios):
    """Probabilidades sin la comisión de la casa (método de potencia: le quita más a los que pagan mucho)."""
    ds = [decimal(m) for m in momios]
    lo, hi = 0.5, 3
    for _ in range(50):
        k = (lo + hi) / 2
        if sum((1 / d) ** k for d in ds) > 1:
            lo = k
        else:
            hi = k
    return [(1 / d) ** k for d in ds]


def patas_partido(g, L, V, liga, iso, m):
    out = []

    def mercado(nombres, momios, buscar):
        if any(not x for x in momios):
            return
        for t, x, p, b in zip(nombres, momios, sin_comision(momios), buscar):
            if t and RANGO[0] <= x <= RANGO[1]:
                out.append({"g": g, "t": t, "partido": f"{L} vs {V}", "buscar": b, "liga": liga, "iso": iso, "m": x,
                            "p": round(p, 4)})

    if m.get("ml_E"):
        mercado([f"Gana {L}", None, f"Gana {V}"], [m.get("ml_L"), m["ml_E"], m.get("ml_V")], [L, L, V])
    else:
        mercado([f"Gana {L}", f"Gana {V}"], [m.get("ml_L"), m.get("ml_V")], [L, V])
    if m.get("total"):
        mercado([f"Más de {m['total']:g}", f"Menos de {m['total']:g}"], [m.get("over_m"), m.get("under_m")], [L, L])
    if m.get("sp_L") and abs(m["sp_L"]) > 1:  # el -0.5 es lo mismo que ganar
        mercado([f"{L} {m['sp_L']:+g}", f"{V} {-m['sp_L']:+g}"], [m.get("sp_L_m"), m.get("sp_V_m")], [L, V])
    return out


def armar(juegos, picks, ahora):
    hoy = ahora.date()
    nba = [a_mx(g["fecha"]) for g in juegos if g["tipo"] == "nba" and a_mx(g["fecha"]).date() == hoy]
    limite = min(nba) if nba else ahora.replace(hour=18, minute=0, second=0, microsecond=0)
    a_tiempo = lambda f, tipo: f.date() == hoy and f > ahora and f + timedelta(minutes=DURA[tipo]) <= limite
    patas = []
    for g in juegos:
        f = a_mx(g["fecha"])
        if g["tipo"] not in DURA or not g.get("momios") or not a_tiempo(f, g["tipo"]):
            continue
        L, V = g["L"]["corto"], g["V"]["corto"]
        patas += patas_partido(g["id"], L, V, g["liga_nombre"], f.isoformat(), g["momios"])
        for i in g["picks"]:  # hándicap +1.5 con momio estimado (lo que debería dar la casa)
            p = picks[i]
            if p["texto"].endswith(" +1.5") and RANGO[0] <= (p.get("m_est") or 0) <= RANGO[1] and p.get("p_mkt"):
                patas.append({"g": g["id"], "t": p["texto"], "partido": f"{L} vs {V}", "buscar": p["texto"][:-5],
                              "liga": g["liga_nombre"], "iso": f.isoformat(), "m": p["m_est"], "p": p["p_mkt"], "aprox": True})
    for liga, nombre in EXTRA.items():
        try:
            d = get_json(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{liga}/scoreboard?dates={hoy:%Y%m%d}", ttl=600)
            for e in (d or {}).get("events", []):
                c, f = e["competitions"][0], a_mx(e["date"])
                m = leer_momios(c)
                if not m or not a_tiempo(f, "futbol"):
                    continue
                n = {x["homeAway"]: x["team"].get("shortDisplayName") or x["team"]["displayName"] for x in c["competitors"]}
                patas += patas_partido(e["id"], n["home"], n["away"], nombre, f.isoformat(), m)
        except Exception as e:
            print(f"   (parlay de la tarde, {nombre}: {e})")
    mano = (leer_json(DATOS / "tarde.json", {}) or {}).get(hoy.isoformat()) or {}
    return {"limite": limite.isoformat(), "patas": patas, "mano": mano.get("patas", []), "fijo": bool(mano.get("fijo"))}
