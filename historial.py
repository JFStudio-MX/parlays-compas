# -*- coding: utf-8 -*-
"""Historial: guarda lo que recomendó la página, lo califica solo cuando terminan los partidos
y lleva tus apuestas (las que registras en la página o que me pasas por el chat)."""
import hashlib
import json
import math
from datetime import timedelta

import calibrar
from nucleo import (DATOS, PA_UMBRAL, a_mx, cargar_partido, casa_cubre, decimal, es_ganador, escribir_json, evaluar_regla,
                    leer_json, media, pago_anticipado)

HIST = DATOS / "historial.json"                # picks recomendados: clave -> registro
SUGERIDOS = DATOS / "parlays_sugeridos.json"   # parlays armados del día: clave -> registro
APUESTAS = DATOS / "apuestas.json"             # TUS apuestas (las escribe la página o Claude)
ESTADO_AP = DATOS / "apuestas_estado.json"     # calificación automática de tus apuestas
VISTOS = DATOS / "vistos.json"                 # TODO lo que salió en la página: partido -> {firma: regla}, por calificar
RESULTADOS = DATOS / "resultados.json"         # y cómo quedó: firma -> [g / p / a / P, día del partido]
VERSION_ARMADOR = 2   # 2 = "probabilidad primero" (2 dic 2026); lo anterior no trae versión
DIAS_RES = 8          # días de resultados que viajan en la página (un sábado alcanza a calificarse el domingo siguiente)


def clave(p):
    return f"{p['juego']}|{json.dumps(p['regla'], sort_keys=True)}"


def firma(k):
    """Firma corta y estable de una apuesta (su clave: partido + regla). Va en cada pick de la página (p.k) y en
    resultados(), para que cada quien pueda calificar en su cel lo que registró."""
    return hashlib.blake2s(k.encode("utf-8"), digest_size=6).hexdigest()


def nombre_partido(j):
    return f"{j['L']['corto']} vs {j['V']['corto']}" if j["base"] == "futbol" else f"{j['V']['corto']} @ {j['L']['corto']}"


def info_juego(j):
    return {"juego": j["id"], "liga": j["liga"], "sport": j["sport"], "tipo": j["tipo"], "base": j["base"],
            "fecha": j["fecha"], "partido": nombre_partido(j), "eqs": [j["L"]["id"], j["V"]["id"]]}


# --------------------------------------------------------------------------- guardar

def guardar(picks_cats, juegos, parlays_hoy, ahora):
    """picks_cats: [(pick, {categorías})]. Solo se guardan antes de que empiece su partido."""
    h = leer_json(HIST, {})
    for p, cats in picks_cats:
        j = juegos[p["juego"]]
        if a_mx(j["fecha"]) <= ahora:
            continue
        k = clave(p)
        viejo = h.get(k)
        if viejo and viejo["estado"] != "pendiente":
            continue
        # m0: el primer momio real con el que se mostró. "momio" se va actualizando hasta que empieza el partido
        # (queda el de cierre), así que con los dos se puede medir si la app le gana al precio de cierre.
        m0 = (viejo or {}).get("m0")
        if m0 is None and p.get("real"):
            m0 = p.get("momio")
        # Si ya estaba guardada con precio real y en esta corrida llega sin él (la casa quitó ese mercado antes
        # del partido), se conserva el último precio real: ese es el de cierre. Antes se borraba.
        cierre = bool(viejo and viejo.get("real") and not p.get("real"))
        fp = viejo if cierre else p
        h[k] = {**info_juego(j), "clave": k, "texto": p["texto"], "deporte": p["deporte"], "clase": p["clase"],
                "est": p["est"], "est0": p.get("est0", p["est"]), "est_pa": (p.get("pa") or {}).get("est"),
                "momio": fp.get("momio"), "m0": m0, "m_est": p.get("m_est"), "p_mkt": fp.get("p_mkt"),
                "real": fp.get("real"), "regla": p["regla"], "estado": "pendiente",
                # para que la corrección pueda aprender de más cosas cuando haya suficientes
                # (est_h: lo que decía la historia sola en las apuestas de jugador con momio real;
                #  pa_extra0: lo que sumaba el Pago Anticipado antes de aplicarle factor_pa;
                #  tope: el freno de la línea de la casa cuando viene sin precio, para que el examen lo respete)
                "ras": {"n": p.get("n"), "hits": p.get("hits"), "h5": p.get("h5"), "n5": p.get("n5"),
                        "lado": p.get("lado"), "exig": p.get("exig"), "alerta": bool(p.get("alerta")),
                        "pa_extra": (p.get("pa") or {}).get("extra"), "pa_extra0": (p.get("pa") or {}).get("extra0"),
                        "est_h": p.get("est_h") or (((viejo or {}).get("ras") or {}).get("est_h") if cierre else None),
                        "tope": p.get("tope")},
                "cats": sorted(set(cats) | set((viejo or {}).get("cats", []))),
                "creado": (viejo or {}).get("creado") or ahora.isoformat()}
    escribir_json(HIST, h)

    s = leer_json(SUGERIDOS, {})
    hoy = ahora.date().isoformat()
    for pl in parlays_hoy:
        k = f"{hoy}|{pl['nombre']}"
        # se congela en cuanto empieza el primer partido del que YA estaba guardado (antes se miraba el nuevo,
        # que nunca trae partidos empezados, y se reescribía cada 15 min hasta quedar con 2 patas a medianoche)
        if k in s:
            previas = [h.get(c) for c in s[k]["legs"]]
            inicio = min((a_mx(r["fecha"]) for r in previas if r), default=None)
            if inicio and inicio <= ahora:
                continue
        legs = pl["legs_picks"]
        # decs: el pago de cada pata, para pagar bien el parlay si una se anula (la casa lo paga sin esa pata)
        s[k] = {"clave": k, "fecha": hoy, "nombre": pl["nombre"], "legs": [clave(q) for q in legs],
                "textos": [q["texto"] for q in legs], "dec": pl["dec"], "decs": pl.get("decs"), "prob": pl["prob"],
                "creado": ahora.isoformat(), "v": VERSION_ARMADOR}
    escribir_json(SUGERIDOS, s)


# --------------------------------------------------------------------------- calificar

def _empate_en_linea(regla, v, base):
    """Cayó exacto en una línea entera (hándicap -3 y gana por 3; total 220 y quedan 220): la casa devuelve la
    apuesta, no la cobra. El ganador en fútbol no entra: ahí el empate es otro resultado y sí se pierde."""
    if regla.get("k") != "eq" or regla.get("op") not in (">", "<") or v is None:
        return False
    x = regla.get("x")
    if x is None or float(x) != int(x) or v != x:
        return False
    return x != 0 or (regla.get("m") == "margen" and base != "futbol")


def _calificar_regla(r, ahora, recs):
    """Estado de una apuesta: pendiente / gano / perdio / anulada / sin_dato (+ si pegó el Pago Anticipado)."""
    if a_mx(r["fecha"]) > ahora - timedelta(hours=2, minutes=30):
        return "pendiente", None, False
    if r["regla"].get("k") == "mma":  # UFC: el resultado sale del perfil del peleador
        import ufc
        ok, v = ufc.evaluar(r["regla"])
        if ok == "pendiente":
            return ("sin_dato" if a_mx(r["fecha"]) < ahora - timedelta(days=4) else "pendiente"), None, False
        return ("anulada" if ok is None else ("gano" if ok else "perdio")), v, False
    k = (r["liga"], r["juego"])
    if k not in recs:
        recs[k] = cargar_partido(r["liga"], r["sport"], r["base"], r["juego"])
    rec = recs[k]
    if not rec:
        return ("sin_dato" if a_mx(r["fecha"]) < ahora - timedelta(days=4) else "pendiente"), None, False
    ok, v = evaluar_regla(r["regla"], rec, r["base"])
    if ok is False and _empate_en_linea(r["regla"], v, r["base"]):
        return "anulada", v, False  # antes contaba como perdida
    pa = es_ganador(r["regla"]) and r["tipo"] in PA_UMBRAL and pago_anticipado(r["regla"], rec, r["base"], r["tipo"])
    return ("anulada" if ok is None else ("gano" if ok else "perdio")), v, pa


def calificar(ahora, recs=None):
    """recs: partidos ya cargados en esta corrida ({(liga, id): partido}), para no leerlos dos veces."""
    h = leer_json(HIST, {})
    recs, n = ({} if recs is None else recs), 0
    for r in h.values():
        if r["estado"] != "pendiente":
            continue
        e, v, pa = _calificar_regla(r, ahora, recs)
        if e != "pendiente":
            r.update(estado=e, valor=v, pa=pa)
            n += 1
    escribir_json(HIST, h)

    aps = leer_json(APUESTAS, [])
    estado = {}
    for a in aps:
        legs = []
        for lg in a.get("legs", []):
            if lg.get("resultado"):  # lo marcaste tú
                legs.append({"estado": lg["resultado"]})
                continue
            if not lg.get("regla") or not lg.get("juego"):
                legs.append({"estado": "pendiente"})
                continue
            e, v, pa = _calificar_regla(lg, ahora, recs)
            # el Pago Anticipado cuenta solo si la casa de esa apuesta lo tiene en ese deporte
            if e == "perdio" and pa and lg.get("pa", True) and casa_cubre(a.get("casa"), lg.get("tipo")):
                e = "gano_pa"
            legs.append({"estado": e, "valor": v, "pa": pa})
        es = [x["estado"] for x in legs]
        if a.get("resultado"):
            final = a["resultado"]
        elif "perdio" in es:
            final = "perdio"
        elif es and all(x in ("gano", "gano_pa", "anulada") for x in es):
            final = "gano"
        else:
            final = "pendiente"
        estado[a["id"]] = {"legs": legs, "estado": final}
    escribir_json(ESTADO_AP, estado)
    return n


# ----- todo lo que sale en la página (aunque no sea candado ni joyita): solo su regla y luego su resultado.
# El historial de arriba guarda ~1 de cada 10 apuestas de la página (las que la app recomienda); con esto, la
# pata que alguien registre en su cel se califica sola sea la que sea, sin engordar el historial ni la corrección.

def _escribir_compacto(ruta, datos):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), "utf-8")
    tmp.replace(ruta)


def _letra(estado, pa):
    return "g" if estado == "gano" else "a" if estado == "anulada" else ("P" if pa else "p")


def apuntar_vistos(picks, juegos, ahora):
    """Apunta la regla de cada apuesta que sale en la página, mientras su partido no haya empezado."""
    v = leer_json(VISTOS, {})
    for p in picks:
        j = juegos.get(p["juego"])
        if not j or not p.get("regla") or a_mx(j["fecha"]) <= ahora:
            continue
        g = v.setdefault(j["id"], {"r": {}})
        g.update(info_juego(j))  # por si le movieron la hora
        g["r"][firma(clave(p))] = p["regla"]
    _escribir_compacto(VISTOS, v)


def calificar_vistos(ahora, dias=DIAS_RES, recs=None):
    """Califica lo apuntado de los partidos que ya terminaron y se queda solo con el resultado."""
    v, res = leer_json(VISTOS, {}), leer_json(RESULTADOS, {})
    recs, n = ({} if recs is None else recs), 0
    for juego, g in list(v.items()):
        if a_mx(g["fecha"]) > ahora - timedelta(hours=2, minutes=30):
            continue
        quedan = {}
        for f, regla in g["r"].items():
            e, _, pa = _calificar_regla({**g, "regla": regla}, ahora, recs)
            if e == "pendiente":
                quedan[f] = regla
            elif e != "sin_dato":
                res[f] = [_letra(e, pa), g["fecha"][:10]]
                n += 1
        if quedan:
            g["r"] = quedan
        else:
            del v[juego]
    limite = (ahora - timedelta(days=dias)).date().isoformat()
    res = {f: x for f, x in res.items() if x[1] >= limite}
    _escribir_compacto(VISTOS, v)
    _escribir_compacto(RESULTADOS, res)
    return n


def calificadas():
    """Lo ya calificado (ganó/perdió), para la corrección (calibrar.py)."""
    return [r for r in leer_json(HIST, {}).values() if r["estado"] in ("gano", "perdio")]


def tasa_cats():
    """Cuánto ha pegado cada categoría de lo que SÍ se mostró: {"joyita:rol": (calificadas, pegaron)}."""
    out = {}
    for r in calificadas():
        for c in r.get("cats", []):
            if not c.startswith(("sombra:", "parlay:")):
                n, g = out.get(c, (0, 0))
                out[c] = (n + 1, g + (r["estado"] == "gano"))
    return out


def factor_pa():
    """Cuánto del Pago Anticipado que suma la app de verdad se cobra: lo que salvó entre lo que decía que
    salvaría (con un 'prior' de 3 salvadas para no brincar con pocos datos)."""
    rs = [r for r in calificadas() if r.get("est_pa") and r["est_pa"] > r["est"]]
    # Lo que la app decía que salvaría ANTES de multiplicarlo por este mismo factor (pa_extra0, desde el 20 dic).
    # Con lo ya multiplicado (est_pa - est) el factor se corregía a sí mismo y se quedaba a medias.
    esperado = sum((r.get("ras") or {}).get("pa_extra0") or (r["est_pa"] - r["est"]) for r in rs)
    salvadas = sum(1 for r in rs if r["estado"] == "perdio" and r.get("pa"))
    return round(min(1.5, max(0.2, (salvadas + 3) / (esperado + 3))), 3)


# --------------------------------------------------------------------------- resumen para la página

def visible(r):
    """Se mostró en la página (las 'sombra:' son joyitas apagadas que solo se califican)."""
    return any(not c.startswith("sombra:") for c in r.get("cats", []))


def momio_casa(r):
    """Momio de la casa para medir ganancia: el real o el que debería dar según ganador y total (≈)."""
    return r.get("momio") or r.get("m_est")


def _grupo(rs, usar_pa=False):
    ok = lambda r: r["estado"] == "gano" or (usar_pa and r.get("pa"))
    n = len(rs)
    g = sum(1 for r in rs if ok(r))
    out = {"n": n, "g": g, "pct": round(g / n, 3) if n else None,
           "est": round(media([(r.get("est_pa") if usar_pa and r.get("est_pa") else r["est"]) for r in rs]) or 0, 3)}
    # ganancia con $100 a cada una, solo con momio de la casa (en props sin momio real no se puede saber)
    con = [r for r in rs if momio_casa(r)]
    if len(con) >= 10:
        out["m_n"] = len(con)
        out["neto"] = round(sum(100 * (decimal(momio_casa(r)) - 1) if ok(r) else -100 for r in con))
    return out


NOMBRES_CAT = {"candado": "Candados", "joyita:valor": "Joyitas · valor", "joyita:tipica": "Joyitas · línea típica",
               "joyita:sin_estrella": "Joyitas · sin la estrella", "joyita:rol": "Joyitas · rol nuevo",
               "joyita:matchup": "Joyitas · matchup", "combinada": "Combinadas",
               "casi_candado": "Casi candados", "joyita:mercado": "Joyitas · vs mercado estimado",
               "joyita:partido": "Joyitas · la mejor del partido", "joyita:arbitro": "Joyitas · árbitro",
               "pool": "Patas de parlay", "derecha": "Derechas (ganador con valor)"}


def resumen(usar_pa=True, deportes=None):
    """deportes: los prendidos. Lo de un deporte apagado (NCAA, UFC) se queda guardado en el historial,
    pero no cuenta en los números de la página (los parlays armados de antes sí se quedan como fueron)."""
    h = leer_json(HIST, {})
    cuenta = lambda r: not deportes or r["deporte"] in deportes
    todas = [r for r in h.values() if r["estado"] in ("gano", "perdio") and cuenta(r)]
    cal = [r for r in todas if visible(r)]
    # joyitas en sombra: la corrección las apagó; aquí se ve si la historia sola sí atinaba
    obs = {}
    for r in todas:
        if visible(r):
            continue
        for c in r.get("cats", []):
            obs.setdefault(c.replace("sombra:", "", 1), []).append(r)
    por_cat = {}
    for r in cal:
        for c in r.get("cats", []):
            if c.startswith("sombra:"):
                continue
            if c.startswith("parlay:"):
                c = "pata de parlay"
            por_cat.setdefault(c, []).append(r)
    por_dep = {}
    for r in cal:
        por_dep.setdefault(r["deporte"], []).append(r)
    cortes = [(0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 1.01)]
    calib = []
    for a, b in cortes:
        rs = [r for r in cal if a <= r["est"] < b]
        if rs:
            g = _grupo(rs)
            calib.append({"rango": f"{int(a * 100)}–{min(int(b * 100), 100)}%", **g})
    # Pago Anticipado: cuántas veces salvó un "gana" que se perdió
    ml = [r for r in cal if es_ganador(r["regla"]) and r["tipo"] in PA_UMBRAL]
    salvadas = sum(1 for r in ml if r["estado"] == "perdio" and r.get("pa"))
    # parlays sugeridos
    s = leer_json(SUGERIDOS, {})
    pls = []
    for x in sorted(s.values(), key=lambda x: x["creado"], reverse=True):
        es = []
        for k in x["legs"]:
            r = h.get(k)
            if not r:
                es.append("sin_dato")
                continue
            e = r["estado"]
            if e == "perdio" and usar_pa and r.get("pa"):
                e = "gano_pa"
            es.append(e)
        if "perdio" in es:
            fin = "perdio"
        elif es and all(e in ("gano", "gano_pa", "anulada") for e in es):
            fin = "gano"
        else:
            fin = "pendiente"
        # Una pata anulada (el jugador no jugó, cayó exacto en la línea) no paga: la casa paga el parlay sin ella.
        # Antes se pagaba completo, como si esa pata también hubiera pegado.
        dec, nulas = x["dec"], sum(e == "anulada" for e in es)
        if fin == "gano" and nulas:
            decs = x.get("decs")
            if nulas == len(es):
                fin, dec = "anulada", 1.0  # se anuló todo: la casa regresa la apuesta
            elif decs and len(decs) == len(es):
                dec = round(math.prod(d for d, e in zip(decs, es) if e != "anulada"), 2)
            else:  # los de antes del 20 dic no guardaron el pago de cada pata: se reparte parejo
                dec = round(x["dec"] ** ((len(es) - nulas) / len(es)), 2)
        pls.append({"fecha": x["fecha"], "nombre": x["nombre"], "dec": dec, "prob": x["prob"],
                    "textos": x["textos"], "legs": es, "estado": fin, "v": x.get("v", 1)})
    hechos = [p for p in pls if p["estado"] in ("gano", "perdio")]
    por_pl = {}
    for p in hechos:
        # los armados con la regla nueva se cuentan aparte de los de antes
        g = por_pl.setdefault((p["nombre"], p["v"]), {"n": 0, "g": 0, "neto": 0.0, "patas": 0, "patas_g": 0})
        g["n"] += 1
        g["patas"] += sum(e != "anulada" for e in p["legs"])
        g["patas_g"] += sum(e in ("gano", "gano_pa") for e in p["legs"])
        if p["estado"] == "gano":
            g["g"] += 1
            g["neto"] += 100 * (p["dec"] - 1)
        else:
            g["neto"] -= 100
    # por tipo de apuesta (deporte + mercado): qué ha pegado y qué no
    por_mer = {}
    for r in cal:
        por_mer.setdefault(calibrar.mercado(r["regla"], r["deporte"]), []).append(r)
    por_mercado = [{"k": k, **_grupo(rs)} for k, rs in sorted(por_mer.items(), key=lambda kv: -len(kv[1])) if len(rs) >= 15]
    recientes = sorted([r for r in h.values() if r["estado"] in ("gano", "perdio", "anulada") and visible(r) and cuenta(r)],
                       key=lambda r: r["fecha"], reverse=True)[:80]
    return {
        "observacion": [{"cat": NOMBRES_CAT.get(c, c), "n": len(rs), "g": sum(r["estado"] == "gano" for r in rs),
                         "pct": round(sum(r["estado"] == "gano" for r in rs) / len(rs), 3),
                         "est0": round(media([r.get("est0", r["est"]) for r in rs]), 3)}
                        for c, rs in sorted(obs.items(), key=lambda kv: -len(kv[1]))],
        "total": _grupo(cal),
        "por_cat": [{"cat": NOMBRES_CAT.get(c, c.capitalize()), **_grupo(rs)} for c, rs in
                    sorted(por_cat.items(), key=lambda kv: -len(kv[1]))],
        "por_dep": [{"dep": d, **_grupo(rs)} for d, rs in sorted(por_dep.items(), key=lambda kv: -len(kv[1]))],
        "calib": calib,
        "pa": {"ganadores": len(ml), "salvadas": salvadas},
        "parlays": pls[:40],
        "por_parlay": [{"nombre": k, "v": v_, **v} for (k, v_), v in sorted(por_pl.items(), key=lambda kv: -kv[0][1])],
        "por_mercado": por_mercado,
        "pendientes": sum(1 for r in h.values() if r["estado"] == "pendiente" and cuenta(r)),
        "recientes": [{"texto": r["texto"], "partido": r["partido"], "fecha": r["fecha"], "estado": r["estado"],
                       "valor": r.get("valor"), "est": r["est"], "momio": r.get("momio"), "pa": r.get("pa"),
                       "deporte": r["deporte"]} for r in recientes],
    }


def resultados(ahora, dias=DIAS_RES):
    """Lo ya calificado de los últimos días, para que cada quien califique en su cel las apuestas que registró.
    Junta lo del historial (lo recomendado) con todo lo demás que salió en la página (calificar_vistos).
    Va compacto, porque son miles y viajan en cada página: una cadena por resultado con las firmas pegadas
    (12 caracteres cada una): {"g": ganó · "p": perdió · "a": anulada · "P": perdió, pero llegó a la ventaja del
    Pago Anticipado}. La página lo abre en calificarLocales (plantilla.html)."""
    desde = ahora - timedelta(days=dias)
    limite = desde.date().isoformat()
    out = {f: x[0] for f, x in leer_json(RESULTADOS, {}).items() if x[1] >= limite}
    for r in leer_json(HIST, {}).values():
        e = r["estado"]
        if e in ("gano", "perdio", "anulada") and a_mx(r["fecha"]) >= desde:
            out[firma(r["clave"])] = _letra(e, r.get("pa"))
    grupos = {}
    for f, letra in sorted(out.items()):
        grupos.setdefault(letra, []).append(f)
    return {letra: "".join(fs) for letra, fs in sorted(grupos.items())}


def apuestas_y_estado():
    return leer_json(APUESTAS, []), leer_json(ESTADO_AP, {})
