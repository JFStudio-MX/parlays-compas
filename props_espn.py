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
import math
import statistics
import time
from datetime import timedelta

from nucleo import BLOQUEO, DATOS, a_mx, americano, get_json, leer_json, momio_prob, num, prob_momio, sin_vig_pot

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
MAX_PAGINAS = 4      # páginas de 1,000 mercados por partido (un partido de NBA trae ~1,500)
MAX_ALT = 7          # escalones de la escalera que se mandan a la página
MOVIO = 0.04         # cuánto tiene que cambiar el precio desde que abrió para avisarlo
# Sin precio (NFL): una línea principal se paga cerca de parejo (de -140 a +115, o sea 44–58 % ya sin comisión).
# Se toma como pareja (50 %) y, igual que cuando sí hay precio (MAX_DESVIO), la app no se aleja de eso más de
# MARGEN_LINEA. Hasta el 20 dic el tope era 58 % justo en la línea y 50 % parejo para todo lo de arriba, y lo
# que quedaba un escalón abajo de la línea («60+» con la línea en 60.5) no tenía ningún freno.
MARGEN_LINEA = 0.04
TOPE_LIBRE = 0.90    # muy por debajo de la línea el freno ya no dice nada: mandan los techos de siempre
# Cuánto se abre el resultado de un partido a otro alrededor de la línea: (fracción de la línea, mínimo en yardas)
ABANICO_YARDAS = {"pyd": (0.27, 45.0), "ruy": (0.47, 14.0), "rey": (0.55, 14.0)}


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
    """(línea como número, cómo la escribe la casa). Si ESPN la manda como texto se convierte; si no se puede
    leer queda en None y ese mercado se salta, en vez de tronar la lectura de todo el partido."""
    t = (it.get("open" if abrio else "current") or {}).get("target") or {}
    v = t.get("value")
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        v = num(v) if isinstance(v, str) else None
    if v is not None and not math.isfinite(v):
        v = None
    return v, str(t.get("displayValue") or "")


def _volteado(qa, qb, x, hs):
    """¿El par de un «total» viene al revés (primero «menos de»)? El feed no dice cuál lado es cuál. ESPN manda
    primero «más de»: medido el 20 dic 2026 en 19 partidos de NBA y NHL, de 677 pares que se podían comprobar
    ninguno vino al revés. Esto es la red por si un día cambia: «x o más» tiene que costar lo mismo que su hito
    (que sí es de un solo lado) o, si no hay hito en esa línea, caer entre el hito de abajo y el de arriba.
    qa, qb: probabilidad implícita del primero y del segundo; hs: {x: probabilidad implícita del hito}."""
    if abs(qa - qb) < 0.04:
        return False  # casi parejo: no se puede decidir, y voltearlo casi no cambia nada
    h = hs.get(x)
    if h is not None:
        return abs(qb - h) + 0.03 < abs(qa - h)
    arriba = [q for xx, q in hs.items() if xx > x]  # líneas más difíciles: menos probables
    abajo = [q for xx, q in hs.items() if xx < x]   # líneas más fáciles: más probables
    piso = max(arriba) - 0.03 if arriba else 0.0
    techo = min(abajo) + 0.03 if abajo else 1.0
    cabe = lambda q: piso <= q <= techo
    return cabe(qb) and not cabe(qa)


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
    hitos = {}  # (jugador, estadística) -> {x: probabilidad implícita de «x o más»}, de los mercados de un lado
    for (pid, stat, x), (m, _, _) in sueltos.items():
        hitos.setdefault((pid, stat), {})[x] = prob_momio(m)
    filas, ks = {}, []
    for (pid, stat, x), ps in pares.items():
        if len(ps) != 2:
            continue  # un solo lado de un «total» (no se sabe cuál es) o repetidos: mejor sin par que con uno chueco
        (mas, ab), (menos, ab2) = ps
        if _volteado(prob_momio(mas), prob_momio(menos), x, hitos.get((pid, stat)) or {}):
            mas, menos, ab = menos, mas, ab2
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


def _vigencia(horas, reg, base=None):
    """Segundos que sirve lo guardado de un partido, según cuánto falta para que empiece."""
    if reg.get("jug"):  # ya trae precios de jugador: se refrescan más seguido conforme se acerca el partido
        return 1500 if horas < 2 else 3000 if horas < 8 else 3 * 3600
    if reg.get("lin") or (base == "nfl" and reg.get("n")):  # NFL: solo la línea, sin precio, y se mueve poco
        return 3600 if horas < 3 else 2 * 3600 if horas < 6 else 6 * 3600
    # Todavía sin precios de jugador (ESPN no publica el partido, o la casa aún no abre esos mercados): se vuelve
    # a preguntar pronto. Antes, si el partido ya traía ganador y total pero no jugadores, esperaba de 2 a 6 horas
    # y los precios de jugador podían tardar eso en aparecer en la app.
    return 1500 if horas < 3 else 3600 if horas < 12 else 3 * 3600


def _bajar_juego(j):
    """-> (cuántos mercados trae, items, peticiones usadas, si llegaron TODAS las páginas)."""
    url = URL.format(sport=j["sport"], liga=j["liga"], id=j["id"])
    d = get_json(url)
    if not d or not d.get("items"):
        return 0, [], 1, False
    items, usadas, completo = list(d["items"]), 1, True
    for pag in range(2, min(int(d.get("pageCount") or 1), MAX_PAGINAS) + 1):
        d2 = get_json(f"{url}&page={pag}")
        usadas += 1
        if not d2 or not d2.get("items"):
            completo = False  # falló una página: lo que hay está a medias
            continue
        items += d2["items"]
    return int(d.get("count") or len(items)), items, usadas, completo


def bajar(juegos, ahora):
    """Trae (o reusa) los mercados de DraftKings de los partidos que empiezan en las próximas HORAS_ANTES horas.
    -> {id del partido: {"t", "n", "jug": {"pid|stat": filas}, "k", "lin": {"pid|stat": [línea, abrió]},
                         "ret": ["pid|stat", ...]  (lo que la casa traía de un jugador y quitó)}}.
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
        if reg and ts - reg["t"] < _vigencia(horas, reg, j["base"]):
            continue
        cola.append((horas, j))
    usadas = 0
    for horas, j in sorted(cola, key=lambda x: x[0]):  # primero lo que empieza antes
        if usadas >= MAX_PETICIONES or BLOQUEO["activo"]:
            break
        viejo = guard.get(j["id"]) or {}
        n, u, completo, jug, k, lin = 0, 1, False, {}, K_HITO, {}
        try:
            n, items, u, completo = _bajar_juego(j)
            jug, k, lin = leer(items, j["base"])
        except Exception as e:  # un partido con datos raros no tumba los momios de los demás
            print(f"   (momios de {CASA} en el partido {j['id']}: {e})")
            n, completo, jug, k, lin = 0, False, {}, K_HITO, {}
        usadas += u
        # Lo guardado se queda (y se vuelve a preguntar en 10 minutos) cuando lo nuevo es peor por una falla y no
        # porque la casa haya cambiado algo: no llegó nada, llegó a medias (falló una página) o ya no trae NINGÚN
        # precio de jugador de los que traía. Eso último pasa cuando la casa cierra esos mercados un rato antes
        # de empezar: el último precio visto sigue siendo la mejor referencia, y sin él las apuestas volverían a
        # salir con la probabilidad de la pura historia justo antes del partido.
        if (viejo.get("jug") or viejo.get("lin")) and (not n or not completo or (viejo.get("jug") and not jug)):
            viejo["t"] = ts - _vigencia(horas, viejo, j["base"]) + 600
            continue
        reg = {"t": ts, "n": n, "jug": jug, "k": k, "fecha": j["fecha"]}
        if lin:
            reg["lin"] = lin
        pronto = 600 if n and not completo else 0  # llegó a medias y no había nada guardado: se completa en la siguiente
        # Apuestas de jugador que la casa traía y quitó (casi siempre porque el jugador quedó en duda o fuera).
        # Se quedan apuntadas mientras no regresen; recién quitadas se confirma pronto: si fue un tropiezo de
        # ESPN, en la siguiente corrida ya están de vuelta.
        antes = set(viejo.get("jug") or ())
        ret = (set(viejo.get("ret") or ()) | antes) - set(jug)
        if ret and jug:
            reg["ret"] = sorted(ret)
            if antes - set(jug):
                pronto = 900
        if pronto:
            reg["t"] = ts - _vigencia(horas, reg, j["base"]) + pronto
        guard[j["id"]] = reg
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
    no caigan en sus escalones fijos: {(partido, pid, stat): {x, ...}}. En la NFL la línea viene sin precio, pero
    igual se evalúa: es la apuesta que de verdad ofrece la casa (y ahí la frena _frenar_con_linea)."""
    out = {}
    for juego, reg in (guard or {}).items():
        for clave, filas in (reg.get("jug") or {}).items():
            xs = {f[0] for f in filas if f[4] == "t"}
            if xs:
                pid, stat = clave.split("|")
                out[(juego, pid, stat)] = xs
        for clave, ancla in (reg.get("lin") or {}).items():
            pid, stat = clave.split("|")
            out.setdefault((juego, pid, stat), set()).add(int(ancla[0] + 0.5))
    return out


def _escalera(filas, k, x0):
    """Hasta MAX_ALT líneas alrededor de la del pick: [[x, momio, probabilidad de la casa], ...]."""
    fs = [f for f in filas if -5000 <= f[1] <= 2500]
    i = next((n for n, f in enumerate(fs) if f[0] == x0), None)
    if i is None or len(fs) < 2:
        return None
    a = max(0, min(i - MAX_ALT // 2, len(fs) - MAX_ALT))
    return [[f[0], f[1], round(prob_casa(f, k), 3)] for f in fs[a:a + MAX_ALT]]


def _p_desde_linea(stat, linea, x):
    """Probabilidad de «x o más» si la línea principal de la casa está pareja (50 % de cada lado).
    Yardas: campana centrada en la línea con el abanico típico de un partido a otro (ABANICO_YARDAS).
    Conteos (recepciones, pases de touchdown): Poisson con la mediana en la línea."""
    x0 = int(linea + 0.5)  # «x0 o más» es lo mismo que «más de la línea»
    if x == x0:
        return 0.5
    if stat in ABANICO_YARDAS:
        frac, minimo = ABANICO_YARDAS[stat]
        return 0.5 * math.erfc((x - 0.5 - linea) / (max(minimo, frac * linea) * math.sqrt(2)))

    def cola(media, k):  # P(X >= k) con Poisson
        t, acum = math.exp(-media), 0.0
        for i in range(max(0, k)):
            acum += t
            t *= media / (i + 1)
        return min(1.0, max(0.0, 1.0 - acum))
    lo, hi = 0.0, x0 + 10.0  # la media con la que «x0 o más» sale justo en 50 %
    for _ in range(50):
        mid = (lo + hi) / 2
        if cola(mid, x0) < 0.5:
            lo = mid
        else:
            hi = mid
    return cola((lo + hi) / 2, x)


def _frenar_con_linea(p, stat, x, ancla):
    """NFL: ESPN trae la línea principal de DraftKings de cada jugador, pero no su precio. Una línea principal
    se paga cerca de parejo, y con eso basta para frenar lo que no puede ser: «80+ yardas» con la línea en 62.5
    no es un 75 %, aunque lo haya logrado 8 de sus últimos 10. El freno es continuo de un lado al otro de la
    línea (_p_desde_linea + MARGEN_LINEA); muy por debajo de ella ya no frena (TOPE_LIBRE) y solo se avisa
    dónde está. Lo respeta la corrección (calibrar.Calibrador.prob, p["tope"])."""
    linea, abrio = ancla[0], ancla[1]
    x0 = int(linea + 0.5)
    movio = f" (abrió en {abrio:g})" if abrio is not None and abrio != linea else ""
    p["linea_casa"] = linea
    tope = round(_p_desde_linea(stat, linea, x) + MARGEN_LINEA, 3)
    if tope < TOPE_LIBRE:
        p["tope"] = max(0.03, tope)
    if x > x0:
        p["tags"] = list(p.get("tags") or []) + [f"⚠ la línea de {CASA} es {linea:g}{movio}: aquí pides más"]
    else:
        p["tags"] = list(p.get("tags") or []) + [f"línea de {CASA}: {linea:g}{movio}"]


def aplicar(reg, picks):
    """Pone el precio real a las apuestas de jugador de UN partido (antes de la corrección con el historial).
    reg: lo que devolvió bajar() para ese partido. -> (con precio, líneas que la casa no ofrece)."""
    jug = (reg or {}).get("jug") or {}
    lin = (reg or {}).get("lin") or {}
    if not jug and not lin:
        return 0, 0
    ret = set(reg.get("ret") or ())
    k, n, fuera = reg.get("k") or K_HITO, 0, 0
    for p in picks:
        r = p.get("regla") or {}
        if p.get("clase") != "jugador" or r.get("k") != "jug":
            continue
        clave = f"{r['pid']}|{r['stat']}"
        filas = jug.get(clave)
        if not filas:
            # la casa no trae precio de ese jugador en esa estadística (o ESPN todavía no lo publica);
            # si por lo menos trae su línea principal (NFL), sirve de freno
            ancla = lin.get(clave)
            if ancla:
                _frenar_con_linea(p, r["stat"], r["x"], ancla)
            elif clave in ret:
                # la traía y la quitó: casi siempre es que el jugador quedó en duda o fuera. Ya no se sugiere.
                p["sin_linea"] = True
                p["tags"] = list(p.get("tags") or []) + [f"⚠ {CASA} quitó esta apuesta: revisa si juega"]
                fuera += 1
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
