# -*- coding: utf-8 -*-
"""Corrección con el historial: la app aprende de lo que ya pasó.

La probabilidad que sale de la historia (est0) se pasaba ~10 puntos: elegir la línea que pegó 9 de 10
también elige la suerte, y eso no se repite. Con todo lo ya calificado se ajustan dos regresiones logísticas:

1. Apuestas SIN momio de la casa (props, córners, tarjetas, Súper PA):
       logit(real) = a + b·logit(est0) + b2·max(0, logit(est0) − logit(75%)) + deporte + mercado + fuente + categoría
   b2 es un "codo": deja que la curva se doble arriba de 75% (lo que la app marcaba en 80–90% pegó 78%, y lo de
   90%+ pegó 79%) sin aplastar todo en un mismo número. Encima va un techo medido (techos()).
2. Apuestas CON momio de la casa (real, o el que debería dar según ganador y total):
       logit(real) = logit(casa) + h_a + h_w·(logit(est0) − logit(casa)) + deporte + mercado + fuente + categoría
   Parte de lo que dice la casa (h_a = h_w = 0) y solo se aleja si el historial demuestra que la historia
   de los equipos le gana. La primera semana pasó lo contrario: las joyitas de valor (la historia le ganaba
   a la casa por 6+ puntos) pegaron 38%, por debajo hasta de lo que decía la casa.
   Las apuestas de jugador con momio real (DraftKings, desde el 20 dic) llevan su propia pendiente (h_wj) y su
   est0 es la historia sola del jugador (est_h, antes de mezclarla con la casa): cuánto le suma la historia de
   un jugador a lo que ya dice la casa se aprende aparte de cuánto le suma la historia de los equipos.

- mercado: el tipo de apuesta ("nhl:sog", "futbol:tap:05" = más de 0.5 tiros a puerta, "nba:ml"…).
- fuente: momio real de equipo, momio real de jugador, o sin momio real (de jugador o de equipo).
- categoría: candado, casi candado, cada joyita o "pool" (patas de parlay).
Los efectos de grupo se encogen hacia 0 (ridge): un grupo con pocas apuestas casi no mueve nada.
Se vuelve a ajustar en cada corrida con todo el historial; lo reciente pesa más.
Solo stdlib (en esta compu no hay pip)."""
import math
from datetime import datetime, timezone

MIN_CALIFICADAS = 300   # con menos, no se corrige nada
RIDGE = 8.0             # cuánto se encoge cada grupo hacia 0 (como ~40 apuestas de "prior")
RIDGE_CASA = 10.0       # qué tanto cuesta alejarse de la casa (h_w)
# Contra la casa todo se encoge MUCHO (dic 2): el historial solo trae apuestas que la app escogió porque la
# historia le ganaba a la casa, y con eso el ajuste le restaba ~5 puntos a CUALQUIER ganador (a uno de +200
# que la casa ve en 32% le ponía 26%). En la prueba hacia adelante la casa sola atina igual o mejor.
RIDGE_SESGO = 300.0     # sesgo general contra la casa (h_a)
RIDGE_H = 300.0         # grupos contra la casa: alejarse de ella por deporte o tipo pide muchísima evidencia
VIDA_MEDIA = 30         # días: lo de hace un mes pesa la mitad
VIG_REAL = 1.045        # lo que trae de más la probabilidad de un momio real de un solo lado
TOPE_EQUIPO = 0.87      # apuestas de equipo sin momio real: lo que salía en 90%+ pegó 82% (prueba hacia adelante)
TOPE = 0.95
CODO = 0.75             # arriba de aquí la regresión sin casa puede doblarse (b2)
TECHO_MIN_N = 50        # apuestas del examen en 80%+ para creerle a su tasa; con menos manda el punto de partida
TECHO_PRIOR = (20, 25)  # punto de partida del techo: 80% con el peso de 25 apuestas
TECHO_RANGO = {"jug": (0.76, 0.86), "eq": (0.78, TOPE_EQUIPO)}  # límites del techo de lo que no trae momio real
BINARIAS = {"gol", "td", "tar", "pto", "ptd"}
PRIORIDAD = ("candado", "casi_candado")


def _logit(p):
    p = min(max(p, 0.02), 0.98)
    return math.log(p / (1 - p))


def _sig(z):
    if z < -30:
        return 0.0
    if z > 30:
        return 1.0
    return 1 / (1 + math.exp(-z))


def _implicita(m):
    return 100 / (m + 100) if m > 0 else -m / (-m + 100)


def casa(p):
    """Probabilidad que le da la casa (sin su ganancia), o None si no hay momio de la casa."""
    if p.get("p_mkt"):
        return p["p_mkt"]
    if p.get("momio"):
        return _implicita(p["momio"]) / VIG_REAL
    return None


def mercado(regla, deporte):
    """Tipo de apuesta para agrupar: 'nba:pts', 'futbol:tir:05', 'nhl:ml', 'futbol:total_o'…"""
    k = regla.get("k")
    if k == "jug":
        st, x = regla.get("stat"), regla.get("x") or 0
        return f"{deporte}:{st}" + (":05" if x <= 1 and st not in BINARIAS else "")
    if k == "eq":
        m, op, x = regla.get("m"), regla.get("op"), regla.get("x")
        if m == "margen":
            tipo = ("ml" if op == ">" and x == 0 else "dc" if op == ">=" and x == 0
                    else "emp" if op == "==" else "hcp")
        elif m in ("total", "m1"):
            tipo = m + ("_o" if op == ">" else "_u")
        else:
            tipo = m  # m1mg, pf, btts, cor, corf, tar, mlf (Súper PA)
        return f"{deporte}:{tipo}"
    return f"{deporte}:{k}"


def fuente(real, clase):
    if real:
        return "real_jug" if clase == "jugador" else "real"
    return "jug" if clase == "jugador" else "eq"


def _est0(r):
    """Lo que decía la historia sola, de un pick o de un registro del historial. En las apuestas de jugador con
    momio real es est_h (la historia del jugador antes de mezclarla con la casa): el est0 que se guardó el
    20 dic ya traía la mezcla, y comparar esa mezcla contra la casa no decía nada."""
    if r.get("real") and r.get("clase") == "jugador":
        h = r.get("est_h") or (r.get("ras") or {}).get("est_h")
        if h:
            return h
    return r.get("est0", r.get("est"))


def categoria(cats):
    """La categoría principal de un registro del historial (las 'sombra:' cuentan como su joyita)."""
    cs = [c.replace("sombra:", "", 1) for c in cats or []]
    for c in PRIORIDAD:
        if c in cs:
            return c
    js = sorted(c for c in cs if c.startswith("joyita:"))
    return js[0] if js else "pool"


def _rasgos(est0, deporte, regla, real, clase, cat, pc):
    """(rasgos, offset). Con momio de la casa (pc) se parte de la casa; si no, de la historia."""
    fue = fuente(real, clase)
    grupos = {"dep:" + deporte: 1.0, "mer:" + mercado(regla, deporte): 1.0, "fue:" + fue: 1.0, "cat:" + cat: 1.0}
    if pc:
        x = {"h_a": 1.0, ("h_wj" if fue == "real_jug" else "h_w"): _logit(est0) - _logit(pc)}
        x.update({"h_" + k: v for k, v in grupos.items()})
        return x, _logit(pc)
    z = _logit(est0)
    return {"a": 1.0, "b": z, "b2": max(0.0, z - _logit(CODO)), **grupos}, 0.0


def _castigo(k):
    return {"a": 0.0, "b": 0.0, "h_a": RIDGE_SESGO, "h_w": RIDGE_CASA,
            "h_wj": RIDGE_CASA}.get(k, RIDGE_H if k.startswith("h_") else RIDGE)


def _resolver(H, g):
    """H·x = g por eliminación gaussiana con pivoteo (H simétrica, chica)."""
    n = len(g)
    M = [H[i][:] + [g[i]] for i in range(n)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(M[r][c]))
        M[c], M[piv] = M[piv], M[c]
        d = M[c][c]
        if abs(d) < 1e-12:
            continue
        for r in range(c + 1, n):
            f = M[r][c] / d
            if f:
                fila, base = M[r], M[c]
                for k in range(c, n + 1):
                    fila[k] -= f * base[k]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        s = M[i][n] - sum(M[i][k] * x[k] for k in range(i + 1, n))
        x[i] = s / M[i][i] if abs(M[i][i]) > 1e-12 else 0.0
    return x


def _ajustar(filas, iters=30):
    """Regresión logística con ridge (Newton). filas: [(rasgos, offset, y, peso)] -> {rasgo: coeficiente}.
    Arranca sin corregir nada: b = 1 (la historia tal cual) y h_w = h_wj = 0 (la casa tal cual)."""
    nombres = sorted({k for x, _, _, _ in filas for k in x} | {"a", "b", "h_a", "h_w", "h_wj"})
    idx = {k: i for i, k in enumerate(nombres)}
    d = len(nombres)
    pen = [_castigo(k) for k in nombres]
    beta = [0.0] * d
    beta[idx["b"]] = 1.0
    filas_i = [([(idx[k], v) for k, v in x.items()], o, y, w) for x, o, y, w in filas]
    for _ in range(iters):
        g = [-pen[i] * beta[i] for i in range(d)]
        H = [[0.0] * d for _ in range(d)]
        for i in range(d):
            H[i][i] = pen[i] + 1e-6
        for xs, o, y, w in filas_i:
            p = _sig(o + sum(beta[i] * v for i, v in xs))
            r, s = w * (y - p), w * p * (1 - p)
            for i, v in xs:
                g[i] += r * v
                Hi = H[i]
                for j, u in xs:
                    Hi[j] += s * v * u
        paso = _resolver(H, g)
        beta = [b + s for b, s in zip(beta, paso)]
        if max(abs(s) for s in paso) < 1e-5:
            break
    return {k: beta[i] for k, i in idx.items()}


def _fecha(iso):
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None


class Calibrador:
    def __init__(self, registros, ahora):
        filas = []
        self.n_casa = 0
        for r in registros:
            if r.get("estado") not in ("gano", "perdio"):
                continue
            est0 = _est0(r)
            f = _fecha(r.get("fecha"))
            if est0 is None or not r.get("regla") or not f:
                continue
            w = 0.5 ** (max(0.0, (ahora - f).total_seconds() / 86400) / VIDA_MEDIA)
            pc = casa(r)
            self.n_casa += bool(pc)
            x, o = _rasgos(est0, r["deporte"], r["regla"], r.get("real"), r.get("clase"), categoria(r.get("cats")), pc)
            filas.append((x, o, 1.0 if r["estado"] == "gano" else 0.0, w))
        self.n = len(filas)
        self.activo = self.n >= MIN_CALIFICADAS
        self.beta = _ajustar(filas) if self.activo else {}
        # el codo puede aplanar la curva arriba de 75%, nunca voltearla: más historia a favor no puede dar menos
        if self.beta.get("b2", 0.0) < -max(0.0, self.beta.get("b", 0.0)):
            self.beta["b2"] = -max(0.0, self.beta.get("b", 0.0))
        self.techo = {}  # techos(examen): lo pone parlays.py; en la prueba hacia adelante se queda vacío

    def prob(self, p, cat="pool"):
        """Probabilidad corregida de un pick (parte de lo que dice la historia sola: _est0)."""
        est0 = _est0(p)
        if not self.activo:
            return min(est0, p.get("tope") or 1.0)
        x, o = _rasgos(est0, p["deporte"], p["regla"], p.get("real"), p["clase"], cat, casa(p))
        z = o + sum(self.beta.get(k, 0.0) * v for k, v in x.items())
        tope = TOPE
        if not p.get("real"):  # con momio real manda la casa: un -900 sí pega 88%
            if p["clase"] == "equipo":
                tope = TOPE_EQUIPO
            if not casa(p):  # sin ninguna referencia de la casa (ni la estimada): el techo medido en el examen
                tope = min(tope, self.techo.get(fuente(False, p["clase"]), TOPE))
        if p.get("tope"):  # freno propio del pick: la línea principal de la casa cuando no publica precio (props_espn)
            tope = min(tope, p["tope"])
        return round(min(tope, max(0.03, _sig(z))), 3)

    def efectos(self, prefijo, minimo=0.15):
        """Los grupos que más mueven (en logit), para mostrarlos: el de la regresión sin casa si existe,
        si no el de la regresión con casa."""
        tot = {}
        for pre in ("h_" + prefijo, prefijo):
            for k, v in self.beta.items():
                if k.startswith(pre):
                    tot[k[len(pre):]] = v
        return sorted(((k, round(v, 2)) for k, v in tot.items() if abs(v) >= minimo), key=lambda kv: kv[1])


# --------------------------------------------------------------------------- examen sin trampa

def prueba_adelante(registros, dias=21):
    """Para cada uno de los últimos días: se ajusta SOLO con lo de antes de ese día y se predice ese día.
    Así se ve qué tan atinada sale la probabilidad corregida con apuestas que el ajuste no había visto.
    -> [(registro, probabilidad que habría dicho)]"""
    cal = []
    for r in registros:
        f = _fecha(r.get("fecha"))
        if f and r.get("estado") in ("gano", "perdio") and r.get("regla") and _est0(r) is not None:
            cal.append((r, f.astimezone(timezone.utc)))
    por_dia = {}
    for r, f in cal:
        por_dia.setdefault(f.date(), []).append(r)
    out = []
    for d in sorted(por_dia)[-dias:]:
        antes = [r for r, f in cal if f.date() < d]
        if len(antes) < MIN_CALIFICADAS:
            continue
        c = Calibrador(antes, datetime(d.year, d.month, d.day, tzinfo=timezone.utc))
        for r in por_dia[d]:
            p = dict(r)
            p.setdefault("est0", r["est"])
            t = (r.get("ras") or {}).get("tope")
            if t:
                p["tope"] = t  # el freno que traía ese día (línea de la casa sin precio, props_espn)
            out.append((r, c.prob(p, categoria(r.get("cats")))))
    return out


def techos(examen, deportes=None):
    """Techo de probabilidad para lo que NO trae ninguna referencia de la casa, medido en el examen: de lo que SÍ
    se mostró y la app habría marcado en 80% o más, cuánto pegó de verdad (más un error estándar de margen).
    deportes: los prendidos (lo de un deporte apagado ya no cuenta para el techo de lo que sí se muestra).
    Sin precio de la casa, escoger "lo más seguro de todo" también escoge la suerte: en la nube, del 3 al 20
    de dic, lo mostrado en 80–90% pegó 78% y lo de 90%+ pegó 79%. Se mide en cada corrida, así que si un día
    lo de arriba vuelve a pegar lo que dice, el techo sube solo.
    -> {"jug": 0.81, "eq": 0.84}"""
    out = {}
    g0, n0 = TECHO_PRIOR
    visible = lambda r: any(not c.startswith("sombra:") for c in r.get("cats") or [])
    for fue, (lo, hi) in TECHO_RANGO.items():
        ys = [r["estado"] == "gano" for r, p in examen
              if p >= 0.80 and visible(r) and not casa(r) and fuente(r.get("real"), r.get("clase")) == fue
              and (not deportes or r.get("deporte") in deportes)]
        n, g = len(ys), sum(ys)
        tasa = (g + g0) / (n + n0)
        # el margen entra poco a poco hasta TECHO_MIN_N apuestas (antes brincaba de golpe al llegar a 50, y el
        # techo podía moverse varios puntos de una corrida a la siguiente)
        se = math.sqrt(tasa * (1 - tasa) / (n + n0)) * min(1.0, n / TECHO_MIN_N)
        out[fue] = round(min(hi, max(lo, tasa + se)), 3)
    return out


def frios(examen, n_min=20, z_max=-2.0, dif_max=-0.08):
    """Deportes y tipos de apuesta donde la app se sigue pasando aun ya corregida (en el examen pegaron
    8+ puntos menos de lo que dijo, con una diferencia que ya no es pura suerte). No entran a los parlays.
    -> {"mer:futbol:cor": {n, g, pct, est}, "dep:ncaaf": {...}}"""
    g = {}
    for r, p in examen:
        y = 1.0 if r["estado"] == "gano" else 0.0
        for k in ("dep:" + r["deporte"], "mer:" + mercado(r["regla"], r["deporte"])):
            a = g.setdefault(k, [0, 0.0, 0.0, 0.0])
            a[0] += 1
            a[1] += y
            a[2] += p
            a[3] += p * (1 - p)
    out = {}
    for k, (n, y, e, v) in g.items():
        if n < n_min or v <= 0:
            continue
        if (y - e) / math.sqrt(v) <= z_max and (y - e) / n <= dif_max:
            out[k] = {"n": n, "g": int(y), "pct": round(y / n, 3), "est": round(e / n, 3)}
    return out
