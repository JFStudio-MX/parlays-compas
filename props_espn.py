# -*- coding: utf-8 -*-
"""Momios reales de DraftKings para las apuestas de jugador: gratis, sin clave y sin The Odds API.

La API central de ESPN publica TODOS los mercados de DraftKings de cada partido (propBets). De ahí sale, para
cada jugador y estadística, cada línea con su precio:
  - «Total X» (más de / menos de una línea .5): vienen los dos lados -> la comisión se quita con los dos.
  - «X Milestones» (5+, 10+…): un solo lado -> «x o más», igual que las reglas de la app.
  - sin línea (anota gol, anota touchdown, le sacan tarjeta): un solo lado, x = 1.

Con eso, cada apuesta de jugador que la casa SÍ ofrece trae su momio real, la probabilidad de la casa ya sin
comisión (p_mkt), el otro lado, las líneas alternas y cómo abrió. Y la probabilidad de la app deja de salir
solo de 10 partidos: parte de la casa, y la historia la mueve poco (PESO_CASA). Medido el 20 dic 2026 con 63
apuestas de 3 partidos: la app decía 68.4 % y DraftKings 73.4 %, con diferencias de 10 a 26 puntos para los
dos lados (un «candado» de asistencias en 75 % que la casa pagaba -131, o sea 53 %).

DraftKings es el precio de REFERENCIA: en tu casa puede variar un poco. Cobertura medida: NBA y NHL el día
del partido; Premier, LaLiga y Serie A varios días antes. La NFL trae la línea principal de cada jugador pero
SIN precio (medido el 20 dic 2026, a 36 minutos del partido): ahí la línea sirve de freno (_frenar_con_linea).
Solo stdlib."""
import json
import statistics
import time
from datetime import timedelta

from nucleo import BLOQUEO, DATOS, a_mx, americano, get_json, leer_json, momio_prob, prob_momio, sin_vig_pot

CASA = "DraftKings"
GUARDADO = DATOS / "props_dk.json"
VERSION = 1
URL = ("https://sports.core.api.espn.com/v2/sports/{sport}/leagues/{liga}/events/{id}/competitions/{id}"
       "/odds/100/propBets?lang=en&region=us&limit=1000")

# Nombre del mercado en ESPN -> estadística de la app, por deporte
TOTALES = {  # dos lados: más de / menos de
    "nba": {"Total Points": "pts", "Total Rebounds": "reb", "Total Assists": "ast",
            "Total 3-Point Field Goals": "tpm", "Total Points, Rebounds, and Assists": "pra"},
    "nhl": {"Total Shots on Goal": "sog", "Total Points": "pto", "Total Saves": "sv", "Total Goals": "gol"},
    "nfl": {"Total Passing Yards (incl. overtime)": "pyd", "Total Passing Touchdowns (incl. overtime)": "ptd",
            "Total Rushing Yards (incl. overtime)": "ruy", "Total Receptions (incl. overtime)": "recs",
            "Total Receiving Yards (incl. overtime)": "rey"},
    "futbol": {},
}
HITOS = {  # un lado: «5+» = 5 o más
    "nba": {"Points Milestones": "pts", "Rebounds Milestones": "reb", "Assists Milestones": "ast",
            "3-Point Field Goals Milestones": "tpm", "Points + Assists + Rebounds Milestones": "pra"},
    "nhl": {"Shots on Goal Milestones": "sog", "Points Milestones": "pto", "Goalkeeper Saves Milestones": "sv",
            "Goals Milestones": "gol"},
    "nfl": {"Passing Yards Milestones": "pyd", "Passing Touchdown Milestones": "ptd",
            "Rushing Yards Milestones": "ruy", "Receiving Yards Milestones": "rey", "Receptions Milestones": "recs"},
    "futbol": {"Shots Milestones": "tir", "Shots on Target Milestones": "tap"},
}
BINARIOS = {  # un lado y sin línea: pasa o no pasa (x = 1)
    "nba": {},
    "nhl": {"Anytime Goalscorer": "gol"},
    "nfl": {"Anytime Touchdown Scorer": "td"},
    "futbol": {"Anytime Goalscorer": "gol", "To Receive a Card": "tar"},
}

# Quitar la comisión cuando solo hay un lado: p = q ** k (método de potencia, igual que con dos lados).
K_HITO = 1.12        # la k típica de un «más de / menos de» de jugador (medida: 1.11); se usa si el partido no trae pares
K_BINARIO = 1.20     # anota gol / TD / tarjeta: mercados con bastante más comisión
PESO_CASA = 100      # la casa pesa como 100 partidos del jugador: 10 partidos de historia mueven ~9 %
MAX_DESVIO = 0.04    # y aun así la app no se aleja de la casa más que esto
HORAS_ANTES = 36     # los props salen el día del partido o el anterior
MAX_PETICIONES = 30  # por corrida (cada partido son 1 o 2)
MAX_ALT = 7          # escalones de la escalera que se mandan a la página
MOVIO = 0.04         # cuánto tiene que cambiar el precio desde que abrió para avisarlo
# Sin precio (NFL): una línea principal se paga cerca de parejo (de -140 a +115, o sea 44–58 % ya sin comisión)
TOPE_EN_LINEA = 0.58     # apostar justo «más de la línea principal» no pasa de aquí
TOPE_SOBRE_LINEA = 0.50  # y pedir más que la línea principal es, cuando mucho, un volado


def _id(ref):
    """'.../athletes/3202?lang=en' -> '3202'"""
    return (ref or "").split("?")[0].rstrip("/").split("/")[-1]


def _precio(it, abrio=False):
    """Momio americano del item: NBA y NHL lo traen en odds.american; el fútbol en current.over."""
    v = ((it.get("odds") or {}).get("american") or {}).get("open" if abrio else "value")
    if v is None:
        v = (((it.get("open" if abrio else "current") or {}).get("over")) or {}).get("american")
    return americano(v)


def _linea(it, abrio=False):
    t = (it.get("open" if abrio else "current") or {}).get("target") or {}
    return t.get("value"), str(t.get("displayValue") or "")


def leer(items, base):
    """items de propBets -> ({"pid|stat": [[x, mas, menos, abrio, tipo], ...]}, k del partido, líneas sin precio).
    x = «x o más»; mas / menos = momios americanos (menos = None si el mercado es de un lado);
    abrio = el momio de «más» cuando abrió (None si la línea cambió); tipo: t = total, h = hito, b = binario.
    líneas sin precio (NFL): {"pid|stat": [línea principal, línea con la que abrió]}."""
    tot, hit, bina = TOTALES.get(base, {}), HITOS.get(base, {}), BINARIOS.get(base, {})
    pares, sueltos, lin = {}, {}, {}
    for it in items or []:
        pid = _id((it.get("athlete") or {}).get("$ref"))
        nombre = (it.get("type") or {}).get("name")
        m = _precio(it)
        if not pid or not nombre:
            continue
        val, disp = _linea(it)
        if m is None:
            if nombre in tot and val is not None and abs(val * 2 % 2 - 1) < 1e-6:
                lin.setdefault(f"{pid}|{tot[nombre]}", [val, _linea(it, True)[0]])
            continue
        if nombre in bina:
            sueltos.setdefault((pid, bina[nombre], 1), (m, _precio(it, True), "b"))
        elif val is None:
            continue
        elif nombre in hit and disp.endswith("+"):
            ab = _precio(it, True) if _linea(it, True)[0] == val else None
            sueltos.setdefault((pid, hit[nombre], int(round(val))), (m, ab, "h"))
        elif nombre in tot and abs(val * 2 % 2 - 1) < 1e-6:  # solo líneas .5 (sin empate posible)
            ab = _precio(it, True) if _linea(it, True)[0] == val else None
            pares.setdefault((pid, tot[nombre], int(val + 0.5)), []).append((m, ab))
    filas, ks = {}, []
    for (pid, stat, x), ps in pares.items():
        if len(ps) < 2:
            continue  # un solo lado de un «total»: no se sabe cuál es
        (mas, ab), (menos, _) = ps[0], ps[1]
        # el primero es «más de» (88 de 90 pares medidos). Si su hito dice claramente lo contrario, se voltea.
        h = sueltos.get((pid, stat, x))
        if h and abs(prob_momio(menos) - prob_momio(h[0])) + 0.02 < abs(prob_momio(mas) - prob_momio(h[0])):
            mas, menos, ab = menos, mas, ps[1][1]
        _, k = sin_vig_pot(mas, menos)
        if k and k > 1.0:
            ks.append(k)
        filas.setdefault(f"{pid}|{stat}", {})[x] = [x, mas, menos, ab, "t"]
    for (pid, stat, x), (m, ab, tipo) in sueltos.items():
        filas.setdefault(f"{pid}|{stat}", {}).setdefault(x, [x, m, None, ab, tipo])
    k_juego = min(1.20, max(1.05, statistics.median(ks))) if len(ks) >= 6 else K_HITO
    out = {}
    for clave, por_x in filas.items():
        fs, previo = [], None
        for f in sorted(por_x.values(), key=lambda f: f[0]):
            q = prob_momio(f[1])
            if previo is not None and q > previo + 0.03:
                continue  # una línea más alta no puede pagar menos: dato raro, fuera
            previo = q
            fs.append(f)
        out[clave] = fs
    return out, round(k_juego, 3), {c: v for c, v in lin.items() if c not in out}


def prob_casa(fila, k):
    """Probabilidad de la casa ya sin su comisión para una fila [x, mas, menos, abrio, tipo]."""
    _, mas, menos, _, tipo = fila
    if menos:
        return sin_vig_pot(mas, menos)[0][0]
    return prob_momio(mas) ** (K_BINARIO if tipo == "b" else (k or K_HITO))


def _vigencia(horas, reg):
    """Segundos que sirve lo guardado de un partido, según cuánto falta para que empiece."""
    if not reg.get("n"):    # ESPN todavía no publica ese partido
        return 1500 if horas < 3 else 3600 if horas < 12 else 3 * 3600
    if not reg.get("jug"):  # trae mercados, pero sin precio de jugador (NFL: solo la línea; ligas chicas: nada)
        return 2 * 3600 if horas < 6 else 6 * 3600
    return 1500 if horas < 2 else 3000 if horas < 8 else 3 * 3600


def _bajar_juego(j):
    """-> (cuántos mercados trae, items, peticiones usadas)."""
    url = URL.format(sport=j["sport"], liga=j["liga"], id=j["id"])
    d = get_json(url)
    if not d or not d.get("items"):
        return 0, [], 1
    items, usadas = list(d["items"]), 1
    for pag in range(2, min(int(d.get("pageCount") or 1), 4) + 1):
        d2 = get_json(f"{url}&page={pag}")
        usadas += 1
        items += (d2 or {}).get("items") or []
    return int(d.get("count") or len(items)), items, usadas


def bajar(juegos, ahora):
    """Trae (o reusa) los mercados de DraftKings de los partidos que empiezan en las próximas HORAS_ANTES horas.
    -> {id del partido: {"t", "n", "jug": {"pid|stat": filas}, "k", "lin": {"pid|stat": [línea, abrió]}}}.
    De los que ya empezaron se queda el último precio de antes del partido. Nunca truena: si ESPN falla, sigue
    con lo guardado."""
    g = leer_json(GUARDADO, {})
    guard = g.get("juegos", {}) if g.get("v") == VERSION else {}
    ts, cola = time.time(), []
    for j in juegos:
        if j.get("base") not in TOTALES or not j.get("sport"):
            continue
        horas = (a_mx(j["fecha"]) - ahora).total_seconds() / 3600
        if not 0 < horas <= HORAS_ANTES:
            continue
        reg = guard.get(j["id"])
        if reg and ts - reg["t"] < _vigencia(horas, reg):
            continue
        cola.append((horas, j))
    usadas = 0
    for horas, j in sorted(cola, key=lambda x: x[0]):  # primero lo que empieza antes
        if usadas >= MAX_PETICIONES or BLOQUEO["activo"]:
            break
        n, items, u = _bajar_juego(j)
        usadas += u
        viejo = guard.get(j["id"])
        if not n and viejo and (viejo.get("jug") or viejo.get("lin")):  # falló la red o ESPN frenó: lo de antes sirve un rato
            viejo["t"] = ts - _vigencia(horas, viejo) + 600
            continue
        jug, k, lin = leer(items, j["base"])
        guard[j["id"]] = {"t": ts, "n": n, "jug": jug, "k": k, "fecha": j["fecha"]}
        if lin:
            guard[j["id"]]["lin"] = lin
    limite = ahora - timedelta(days=2)
    guard = {i: r for i, r in guard.items() if r.get("fecha") and a_mx(r["fecha"]) > limite}
    try:  # compacto (son miles de números): no con escribir_json, que lo abre en una línea por número
        GUARDADO.parent.mkdir(parents=True, exist_ok=True)
        tmp = GUARDADO.with_suffix(".json.tmp")
        tmp.write_text(json.dumps({"v": VERSION, "juegos": guard}, separators=(",", ":")), "utf-8")
        tmp.replace(GUARDADO)
    except OSError as e:
        print(f"   (no pude guardar los momios de {CASA}: {e})")
    return guard


def lineas(guard):
    """Las líneas principales (más de / menos de) de cada jugador, para que la app también las evalúe aunque
    no caigan en sus escalones fijos: {(partido, pid, stat): {x, ...}}."""
    out = {}
    for juego, reg in (guard or {}).items():
        for clave, filas in (reg.get("jug") or {}).items():
            xs = {f[0] for f in filas if f[4] == "t"}
            if xs:
                pid, stat = clave.split("|")
                out[(juego, pid, stat)] = xs
    return out


def _escalera(filas, k, x0):
    """Hasta MAX_ALT líneas alrededor de la del pick: [[x, momio, probabilidad de la casa], ...]."""
    fs = [f for f in filas if -5000 <= f[1] <= 2500]
    i = next((n for n, f in enumerate(fs) if f[0] == x0), None)
    if i is None or len(fs) < 2:
        return None
    a = max(0, min(i - MAX_ALT // 2, len(fs) - MAX_ALT))
    return [[f[0], f[1], round(prob_casa(f, k), 3)] for f in fs[a:a + MAX_ALT]]


def _frenar_con_linea(p, x, ancla):
    """NFL: ESPN trae la línea principal de DraftKings de cada jugador, pero no su precio. Una línea principal
    se paga cerca de parejo, y con eso basta para frenar lo que no puede ser: «80+ yardas» con la línea en 62.5
    no es un 75 %, aunque lo haya logrado 8 de sus últimos 10. Lo que queda por debajo de la línea no se toca
    (solo se avisa dónde está). El freno lo respeta la corrección (calibrar.Calibrador.prob, p["tope"])."""
    linea, abrio = ancla[0], ancla[1]
    x0 = int(linea + 0.5)  # «x0 o más» es lo mismo que «más de la línea»
    movio = f" (abrió en {abrio:g})" if abrio is not None and abrio != linea else ""
    p["linea_casa"] = linea
    if x > x0:
        p["tope"] = TOPE_SOBRE_LINEA
        p["tags"] = list(p.get("tags") or []) + [f"⚠ la línea de {CASA} es {linea:g}{movio}: aquí pides más"]
    else:
        if x == x0:
            p["tope"] = TOPE_EN_LINEA
        p["tags"] = list(p.get("tags") or []) + [f"línea de {CASA}: {linea:g}{movio}"]


def aplicar(reg, picks):
    """Pone el precio real a las apuestas de jugador de UN partido (antes de la corrección con el historial).
    reg: lo que devolvió bajar() para ese partido. -> (con precio, líneas que la casa no ofrece)."""
    jug = (reg or {}).get("jug") or {}
    lin = (reg or {}).get("lin") or {}
    if not jug and not lin:
        return 0, 0
    k, n, fuera = reg.get("k") or K_HITO, 0, 0
    for p in picks:
        r = p.get("regla") or {}
        if p.get("clase") != "jugador" or r.get("k") != "jug":
            continue
        filas = jug.get(f"{r['pid']}|{r['stat']}")
        if not filas:
            # la casa no trae precio de ese jugador en esa estadística (o ESPN todavía no lo publica);
            # si por lo menos trae su línea principal (NFL), sirve de freno
            ancla = lin.get(f"{r['pid']}|{r['stat']}")
            if ancla:
                _frenar_con_linea(p, r["x"], ancla)
            continue
        fila = next((f for f in filas if f[0] == r["x"]), None)
        if not fila:
            # la casa sí tiene al jugador en esa estadística, pero no en esa línea: no se puede apostar así
            p["sin_linea"] = True
            fuera += 1
            continue
        _, mas, menos, abrio, _ = fila
        pm = prob_casa(fila, k)
        nh = max(1, p.get("n") or 1)
        est = (nh * p["est"] + PESO_CASA * pm) / (nh + PESO_CASA)
        est = min(pm + MAX_DESVIO, max(pm - MAX_DESVIO, est))
        p.update(momio=mas, real=True, casa_prop=CASA, p_mkt=round(pm, 3), est_h=p["est"],
                 est=round(min(0.99, max(0.02, est)), 3))
        p["justo"] = momio_prob(p["est"])
        if menos:
            p["m_contra"] = menos
        alt = _escalera(filas, k, r["x"])
        if alt:
            p["alt"] = alt
        if abrio and abs(prob_momio(mas) - prob_momio(abrio)) >= MOVIO:
            p["tags"] = list(p.get("tags") or []) + [f"abrió en {abrio:+d}, va en {mas:+d}"]
        n += 1
    return n, fuera
