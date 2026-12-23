# Asistente de parlays

Abre **Parlays** desde Inicio (o doble clic en `VER PARLAYS.bat`):
1. Baja los partidos que vienen:
   - fútbol: 8 días (la jornada completa con Champions y Europa League);
   - NFL: hasta el siguiente lunes;
   - NBA y NHL: hoy y mañana.

   Se cambia en `dias_por_deporte` de `datos/config.json`.
2. Califica lo del día anterior.
3. Abre la página.

**Deja abierta la ventanita negra mientras la uses**: así se guardan tus apuestas.

Deportes: **NBA, NFL, NHL y fútbol**, nada más (desde el 20 dic; ver "Solo cuatro deportes" abajo).
Fútbol: Liga MX, Premier, LaLiga, Serie A, Bundesliga, Ligue 1, Eredivisie, Liga Portugal, Turquía, Bélgica, Escocia, Championship, Brasileirão, Argentina, MLS, Arabia, J-League, Champions, Europa League, Conference, Libertadores, Sudamericana y las copas de España, Inglaterra, Italia y Alemania (para los días en que no hay nada).
Datos gratis de ESPN: momios de DraftKings, resultados, jugadas, lesiones, pronóstico de ESPN, clima y tarjetas por equipo. Árbitros de Premier, Championship y Escocia: football-data.co.uk (ESPN no publica el árbitro).

## Pestañas

- **Candados**: se cumplió 9 de 10 veces o más, no falló en los últimos 5 y paga -350 o mejor (más caros no salen: pagan muy poco y muchas veces esas líneas ni existen en Playdoit, como 0.5 tiros). Sale la línea más alta que se sigue cumpliendo.
  - Si un partido no tiene candado, sale su **casi candado** (8 de 10 o más, sin fallar más de 1 de los últimos 5): lo más seguro de ese partido.
- **Momio estimado de la casa** (`modelo.py`): ESPN solo trae ganador, spread y total. Con eso se calcula cuánto debería pagar la casa lo demás (+1.5, 1er tiempo, ambos anotan, goles de un equipo, líneas alternas): fútbol y NHL con goles tipo Poisson, NBA/NFL/NCAA con el spread y el total. Sale con ≈ y "lo que debería dar la casa": confírmalo en tu casa.
- **Joyitas** (lo que nadie ve):
  - *valor*: la casa da menos probabilidad de la que dice la historia.
  - *sin la estrella*: un jugador rinde más cuando falta el lesionado.
  - *rol nuevo*: más minutos o más balones.
  - *matchup*: el rival permite mucho más de lo normal en esa estadística o posición.
  - *árbitro*: en fútbol, si pita uno que saca muchas tarjetas (→ más de X) o muy pocas (→ menos de X) contra el promedio de la liga.
  - *línea típica*: en fútbol.
  - *vs mercado estimado*: la historia le gana por 7 puntos o más a lo que debería dar la casa.
  - *la mejor del partido*: si un partido no tiene joyita, sale la apuesta con más ventaja contra la casa (3 puntos o más). Ventaja chica: úsala como pata.
  - Abajo, **combinadas del mismo partido** que pegaron juntas y se refuerzan.
- **Parlays armados**: se arman al abrir la página con la hora del momento (lo que ya empezó no entra) y respetan los filtros. Desde el 2 dic con **"probabilidad primero"**: cada uno es el parlay más probable que todavía paga lo que promete (ver "Ajuste del 2 dic" abajo).
  - **Seguro**: las 2 o 3 patas más probables que juntas pagan +100 o más (cada pata 72%+). Pega ~4 de cada 10.
  - **Corto**: busca +200 con patas de 68%+. Pega ~3 de cada 10.
  - **Mediano**: busca +500 con patas de 64%+. Pega ~1 de cada 7.
  - **Bombazo**: busca +2000 con patas de 58%+. Pega ~1 de cada 25.
  - **Joyitas**: puras joyitas, las más probables que juntas pagan +250 o más. No entran los tipos de joyita que han pegado menos de 55% (con 20+ calificadas).
  - **Escalera de candados**: puros candados de -180 a -350, buscando +1000.
  - **Lotería**: 18 patas de varias ligas y días; $10 que hagan $20,000 o más.
  - Cada pata paga -350 o mejor, va un partido por pata, máximo 2 por liga, y a igualdad de probabilidad se mezclan deportes.
  - Cada pata dice **por qué** entró (promedio contra la línea, cuántas veces pegó, lo que da la casa, PA, rival, alertas) y arriba un resumen con la pata más floja. Con **×** la quitas y el parlay se rearma.
  - Cada tarjeta dice cuántas veces pega ("4 de cada 10") y, cuando ya haya resultados, cuántos ha pegado ese parlay desde el ajuste.
  - **Derechas con valor** (abajo de los parlays): una sola apuesta al ganador, de -200 a +400. Contra la casa la historia de los equipos no ha encontrado valor, así que el valor sale del Pago Anticipado de tu casa y del precio: cada una dice la probabilidad con PA y "vale la pena si te pagan +X o más" (compáralo con el momio de tu casa).
  - **Qué ha pegado y qué no** (hasta abajo): los tipos de apuesta que más y menos han pegado, y los que quedaron fuera de los parlays por fríos.
- **Parlays → Una por partido** (desde el 23 dic): eliges liga, día, cuánto metes y cuánto quieres cobrar, y sale el boleto con una pata de cada partido que llega a esa paga con la mayor probabilidad (ver "Una por partido" abajo).
- **En vivo** (desde el 2 dic): los partidos que ya empezaron, con marcador, reloj y momios en vivo de ganador, hándicap y total. Tocas un momio y entra a Mi parlay (se puede mezclar con lo que no ha empezado).
  - Los momios son de "DraftKings - Live Odds" vía ESPN (`envivo.py`). Cada corrida (cada 15 min en la versión de los compas) deja la foto del momento; con la pestaña abierta, el navegador le vuelve a preguntar a ESPN cada ~45 s, así que no hay que esperar la corrida.
  - En las demás pestañas solo se revisa el marcador cada 5 min (para la tira roja de arriba de Partidos y el contador). Con la página escondida no se pide nada.
  - Las patas en vivo de Mi parlay siguen al momio del momento hasta que lo cambias a mano. Si la casa cierra el mercado, la pata lo dice.
  - El porcentaje es el de la casa en ese momento (sin su comisión), no el de la historia. El Pago Anticipado no cuenta en vivo.
  - Solo trae ganador, hándicap y total: ESPN no publica jugadores ni córners en vivo. Lo que ya empezó no entra a Candados, Joyitas ni Parlays armados.
  - "cerrado" = la casa quitó ese momio un momento (jugada importante o final del partido).
- **⚡ Armar parlay de hoy**: los mismos parlays, solo con lo que queda de hoy.
- **⚙ Filtrar**: buscar equipo o jugador, tipo de apuesta (ganador, totales, puntos, yardas…), rango de momio, probabilidad mínima, solo momio real, solo con PA de tu casa, sin alertas, ligas y orden. Aplica a todas las pestañas y a los parlays armados.
- **🔄 Actualizar**: vuelve a bajar momios y lesiones sin cerrar la página.
- **Mi parlay → Completar / Armármelo**: pones cuánto quieres cobrar y le agrega las patas más probables que alcanzan (misma regla que los parlays armados).
- **Mi parlay → la que más te lo puede tirar**: si una pata va muy por debajo de las demás (menos de 50%, o 15 puntos abajo del resto), avisa cuánto pagaría y cuántas veces pegaría el parlay sin ella.
- **Stats e IA**:
  - *Stats de TeamRankings* (gratis): buscas una estadística en español ("yardas por tierra que permite") y sale la tabla de toda la liga con los equipos de la semana resaltados. TeamRankings pide 10 s entre consultas; lo que baja se guarda.
  - *Pregúntale a la IA*: preguntas libres; busca en TeamRankings y en el historial de ESPN y contesta con números. Necesita el paquete `anthropic` y una clave (ver Configuración). Cuesta unos centavos de dólar por pregunta y lo muestra en cada respuesta.
- **Por partido**:
  - Momios y cómo se movió la línea, forma de los últimos 5 y lesionados que sí estaban jugando.
  - Contexto: pronóstico de ESPN, enfrentamientos directos, descanso ("2 noches seguidas", "semana corta"), portero probable (NHL), clima (NFL al aire libre), tarjetas que recibe cada equipo y sus rivales (fútbol, con las esperadas en el partido) y árbitro con su promedio.
  - Combinadas del partido y todas las apuestas con 70% o más.
- **Equipos** (perfiles, desde el 30 nov):
  - **Mi perfil**: tu nombre y lo que sigues (★ Seguir en cualquier equipo o jugador). Se guarda en el cel de cada quien, así cada compa sigue a sus equipos. Arriba en Partidos sale la tira "Tus equipos" y sus fichas llevan ★.
  - **Perfil de equipo**: lugar en la tabla y récord, próximos partidos, enfrentamientos directos (en fútbol, también de temporadas pasadas), casa/visita, qué tanto se cumple cada línea (temporada y últimos 10), últimos 10 con 1er tiempo, córners, tarjetas, tiros a puerta y ventaja máxima, tabla de su liga, jugadores, lesionados, resultados de toda la temporada y cómo le ha ido a la app con ese equipo.
  - **Perfil de jugador**: promedios (últimos 10 y 5), sus apuestas en lo que viene, qué tanto pasa cada línea, partido por partido y cómo le ha ido a la app con él.
  - **Tablas** de cada liga (fútbol completa; NBA/NFL/NHL por división; NCAA por conferencia).
  - En el detalle de cada partido: los dos perfiles, entre ellos y la tabla con los dos resaltados. Los nombres de equipos y jugadores llevan a su perfil.
  - Sale de lo que ya se baja de ESPN (calendario, últimos 10 y resumen previo): no hace la corrida más lenta.
- **Mis apuestas**:
  - Lo que registras con **"Lo metí"** se califica solo cada vez que corres Parlays, incluido el Pago Anticipado.
  - Ganancia neta, cuántas pegaron, lo que tienes en juego y el tope del mes.
  - Calculadora de **cobertura** (cuánto apostar al otro lado de tu última pata para asegurar ganancia).
- **Historial**: si la página atina. Lo que recomendó cada día se califica solo; ves el porcentaje real contra lo que decía, por tipo, deporte y nivel de confianza, y cuánto habrías ganado con cada parlay armado.
  - **$100 c/u**: lo que habrías ganado o perdido con $100 en cada una, solo donde hay momio de la casa (real o el ≈ que debería dar por ganador y total). En props sin momio real no se puede saber.
  - **Corrección automática** y **Apagadas (en observación)**: ver abajo.
  - Los parlays armados se congelan cuando empieza su primer partido (antes se reescribían cada 15 min y se calificaba lo que quedaba a medianoche).

## Menú de arriba

- **Deportes**: fichas con el ícono de cada deporte y cuántos partidos tiene. En el cel solo va el ícono, y los de NCAA llevan "NCAA" chiquito. Si eliges un día, los deportes que no juegan ese día se ven apagados.
- **Días**: tipo calendario, con el día de la semana chiquito y el número grande. Solo salen los días con partidos del deporte que elegiste.
- **Casa** (botón amarillo con ficha): se despliega la lista de casas con el Pago Anticipado de cada una.
- En el cel el encabezado se esconde al bajar y regresa en cuanto subes tantito.

## Casa y Pago Anticipado (botón amarillo de arriba)

- "A ganar" se paga si tu equipo llega a ir arriba por la ventaja, aunque luego pierda:

  | Casa | Pago Anticipado |
  |---|---|
  | **Playdoit** | NBA 20, NFL 17, NHL 3 goles, fútbol 2 goles |
  | **Draftea** | NBA 20, NFL 17, NHL 3 goles, fútbol 2 goles |
  | **Caliente** | NBA 20, NFL 17, fútbol 2 goles (sin NHL) |
  | **Stake** | no se cuenta: sus reglas no están claras |

  Fuentes: [Playdoit NFL](https://www.playdoit.mx/promociones/modals/pago-anticipado-nfl), [legalbet (Playdoit NHL)](https://legalbet.mx/bonos/playdoit-pagos-anticipados-en-apuestas-deportivas/), [Draftea](https://help.draftea.com/support/solutions/articles/150000212088--c%C3%B3mo-funciona-el-pago-anticipado-pa-), [Caliente](https://www.caliente.mx/mas/promociones/pago-anticipado/).
- La probabilidad de esos "gana" lo toma en cuenta según la casa elegida. Tus apuestas se califican con el PA de la casa donde las metiste.
- **Súper PA (fútbol, 1 gol):** sale como "Gana X (Súper PA)". Su momio es aproximado: pon el de tu casa si lo ofrece en ese partido.

## Cómo leer los números

- Momios con **≈** son aproximados: cámbialos por los de tu casa en Mi parlay. Los que dicen **DraftKings** son reales (referencia: en tu casa pueden variar un poco).
- **Momio justo**: lo que debería pagar sin la comisión de la casa. Si tu casa paga más, conviene.
- La probabilidad mezcla la historia con lo que dice la casa (y en jugadores, con su promedio y lo que permite el rival), y luego se **corrige con lo que ha pegado la app** (abajo). No es garantía.

## Corrección con el historial (`calibrar.py`, desde el 30 nov)

- La primera semana (23–30 nov) la historia sola se pasaba ~10 puntos: decía 71% y pegaba 60%. Elegir la línea que pegó 9 de 10 también elige la suerte, y la suerte no se repite.
- Ahora, en cada corrida, la app aprende de todo lo ya calificado cuánto se pasa cada **deporte** (NHL y NCAA americano eran los peores), cada **tipo de apuesta** (p. ej. tiros a gol en NHL, más de 0.5 tiros a puerta) y cada **categoría** (candados, cada joyita), y corrige la probabilidad de todo lo que viene. Lo reciente pesa más; un grupo con pocas apuestas casi no mueve nada.
- Probado con los partidos del 28–30 nov sin que los viera: el error bajó y el promedio quedó a ~2 puntos de lo real (antes ~5).
- **Con momio de la casa** (real, o el ≈ que debería dar por ganador y total) se parte de lo que dice la casa y solo se aleja si el historial demuestra que la historia de los equipos le gana. La primera semana pasó lo contrario: cuando la historia le ganaba a la casa por 6+ puntos (joyitas de valor) pegó 38%, menos que lo que decía la casa. Por eso ya casi no salen joyitas de valor ni de mercado, y la Lotería dice su probabilidad de verdad.
- **Pago Anticipado**: lo que suma a cada "gana" también se ajusta con lo que de verdad ha salvado (en la nube salvó 1 de 39 la primera semana).
- **La mejor del partido** solo sale si la historia por lo menos coincide con la casa.
- En cada apuesta corregida 4 puntos o más, el "por qué" dice lo que decía la historia sola.
- Candados (66% o más), casi candados (62%) y joyitas de jugador (60%) se eligen con la probabilidad corregida. Las joyitas de valor y de mercado tienen que seguir ganándole a la casa ya corregidas.
- Las joyitas que la corrección apaga quedan **en observación**: no salen, pero se guardan y se califican; si mejoran, vuelven solas.
- Las líneas de 0.5 tiros en fútbol (Playdoit no las da) ya no salen en joyitas ni en parlays, solo en la ficha del partido.
- Arranca con 300 apuestas calificadas; con menos no corrige nada.

## Ajuste del 2 dic: parlays con "probabilidad primero"

Con 2,011 apuestas ya calificadas (23 nov–2 dic) se revisó por qué los parlays armados casi no pegaban.

- **El problema:** el armador elegía una por una "la pata que más paga por el riesgo que agrega". Con la comisión de la casa esa cuenta siempre prefiere los volados (una pata de 50% salía mejor que una de 85%), y encima escogía donde la historia más "le ganaba" a la casa, que es justo donde más se equivoca. Los parlays salían llenos de patas de 50–60% que pegaban menos de la mitad.
- **Ahora:** cada parlay es el más probable que todavía paga su objetivo, con un mínimo de probabilidad por pata (`mercados.mas_probable`, y lo mismo en la página). Al escoger, a la historia no se le cree más de 3 puntos por encima de la casa.
- **Qué ha pegado:** candados 82%, joyitas de matchup 76%, casi candados 70%; por tipo de apuesta: tarjetas (95%), córners de un equipo (94%), recepciones NFL (87%), puntos+rebotes+asistencias NBA (87%), más de X goles (80%).
- **Qué no:** joyitas de valor (47%), vs mercado estimado (51%), rol nuevo (41%); NCAA americano (50%), tiros a gol NHL (47%), tiros a puerta 0.5 (58%), ambos anotan (43%).
- **Fríos** (`calibrar.frios`): en cada corrida se hace un examen sin trampa (`calibrar.prueba_adelante`: para cada día se ajusta solo con lo de antes y se predice ese día). El deporte o tipo de apuesta que ahí pega 8+ puntos menos de lo que dice la página ya corregida (con 20+ apuestas y una diferencia que no es suerte) no entra a los parlays y su tarjeta lo avisa. Regresa solo cuando vuelva a pegar.
- **Tope:** las apuestas de equipo sin momio real ya no pasan de 87% (lo que salía en 90%+ pegó 82%).
- **Ganadores con momio real:** el ajuste le restaba ~5 puntos a cualquier ganador (a uno de +200 que la casa ve en 32% le ponía 26%), porque el historial solo trae apuestas que la app escogió. Ahora se queda prácticamente en lo que dice la casa.
- **Pago Anticipado:** lo que suma ya no sale solo de los ~20 partidos del equipo (a algunos les daba +12 puntos por pura racha). Parte de la tasa medida en 4,111 partidos guardados (llegar a la ventaja y no ganar: fútbol 2.4%, NHL 1.8%, NFL 0.8%, NBA 0.7%), la historia del equipo la mueve poco, y a un equipo muy abajo en los momios le toca menos.
- **Lo que no se movió:** se probaron 12 variantes del corrector de probabilidades con el examen sin trampa y ninguna le ganó al actual, salvo el tope. La probabilidad ya sale atinada (dice 70.9%, pega 70.6%); lo que estaba mal era cómo se escogían las patas.
- El historial ahora guarda también la racha, el tamaño de la muestra y la exigencia de cada línea, para que la corrección pueda aprender de eso cuando haya suficientes.

## Solo cuatro deportes (20 dic)

La app se especializa en NBA, NFL, NHL y fútbol. NCAA básquet, NCAA americano y UFC quedaron **apagados** (tenis nunca se metió).

- Ya no se bajan sus partidos ni salen en Candados, Joyitas, Parlays, En vivo ni Equipos.
- El Historial cuenta solo los cuatro deportes. Lo que ya se había recomendado de los apagados sigue guardado en `datos/historial.json` (lo pendiente se termina de calificar), pero no entra en los porcentajes. Los parlays armados de antes se quedan como fueron.
- La corrección (`calibrar.py`) sigue aprendiendo de todo lo guardado; lo viejo pesa cada vez menos.
- **Regresar uno:** agrégalo a `ACTIVOS` en `nucleo.py` (por ejemplo `"ufc"`) y sube el cambio. Para probarlo una vez sin cambiar nada: `python parlays.py --ligas ufc`.
- Por qué: desde el 3 dic NCAA básquet fue el más disparejo (58% una semana, 78% la otra) y perdía 7% con momio de la casa; NCAA americano ya terminó su temporada y de UFC solo hubo 7 apuestas.

## Momios reales de jugadores y registro en el cel (20 dic)

Revisión del 3 al 20 dic con lo que se mostró y ya se calificó (4,264 apuestas): pegó 68.9% y la página decía 68.0%. NBA 72.9%, NHL 69.3%, NFL 67.4%, fútbol 66.7%. Lo que falló fue arriba: lo que salía en 80–90% pegó 78% y lo de 90%+ pegó 79%; y los parlays armados largos (Mediano, Escalera, Bombazo, Lotería) pegaron 2 de 68. La causa: casi ninguna apuesta de jugador traía precio de la casa (1 de 141 candados), así que la probabilidad salía de 10 partidos.

- **Momio real de DraftKings, gratis** (`props_espn.py`): la API de ESPN publica todos los mercados de DraftKings de cada partido. De ahí sale, por jugador y estadística, cada línea con su precio (NBA y NHL el día del partido; Premier, LaLiga y otras ligas de fútbol desde antes). Ya no hace falta la clave de The Odds API.
- **La probabilidad parte de la casa.** Con precio real, la app arranca de lo que dice DraftKings ya sin su comisión, y la historia del jugador la mueve muy poco. Comparado el 20 dic con 496 apuestas: la historia sola se alejaba de la casa 6.7 puntos (la mediana) y hasta 43; en una muestra anterior, un candado de asistencias que la app daba en 75% la casa lo pagaba como 53%. Un candado con precio real ahora es: lo logró 9 de 10, la casa lo ve en 66% o más y paga -350 o mejor.
- **Comisión por el método de potencia** (`nucleo.sin_vig_pot`): el reparto parejo le quitaba de más al favorito (a un -300 lo dejaba en 70.6%; este, en 72.6%).
- **Líneas que la casa no da:** si DraftKings tiene al jugador en esa estadística pero no en esa línea, esa apuesta ya no se sugiere: en su lugar sale la línea más alta que sí se puede apostar. Y si traía una apuesta de un jugador y la quita (casi siempre porque quedó en duda o fuera), también deja de sugerirse hasta que regrese.
- **Tarjeta:** momio y casa, probabilidad de la app y de la casa, **momio justo** («si tu casa paga mejor, conviene»), el otro lado cuando existe y **líneas alternas** con su precio y cuántas veces se cumplió cada una. DraftKings es la referencia: en tu casa el precio puede variar un poco.
- **NFL:** ESPN trae la línea principal de cada jugador pero sin precio. Sirve de freno: la app toma esa línea como pareja (50%) y no se aleja de eso más de 4 puntos, de un lado y del otro (con la línea en 60.5 yardas: «61+» no pasa de 54%, «60+» de 55%, «75+» de 35%; muy abajo de la línea ya no frena). También evalúa la línea exacta de la casa, no solo sus escalones fijos. La tarjeta dice dónde está la línea y si se movió.
- **Sin precio real:** la corrección ahora puede doblarse arriba de 75% y tiene un techo que se mide en cada corrida con lo que de verdad pegó (`calibrar.techos`, entre 76% y 87%).
- **Empates en línea entera** (hándicap -3 y gana por 3) ya cuentan como anuladas, no como perdidas. El factor del Pago Anticipado ya no se corrige a sí mismo.
- **Mis apuestas en el cel:** en la versión de los compas cada quien registra lo que metió con «Lo metí». Se guarda en su navegador (nadie más lo ve), se califica solo al abrir la página, trae ROI, y se puede respaldar y restaurar. Para eso la app apunta la regla de todo lo que sale en la página y lo califica cuando termina el partido (`datos/vistos.json` y `datos/resultados.json`). En la versión abierta al público no sale.
- **Precio de apertura y de cierre:** el historial guarda el primer momio real con el que se mostró cada apuesta (`m0`) y el último antes del partido, para medir después si la app le gana al cierre.
- Lo que se dejó como está, a propósito: los parlays armados largos siguen saliendo (quitarlos o juntarlos es decisión tuya); no hay comparador de casas ni arbitraje (con una sola casa no sirve).

Hecho entre tres: Claude (motor, pruebas y revisión), GPT-6.3 Astra en Codex (interfaz) y Gemini 4 Neon (crítica del modelo de probabilidades).

## Rediseño y segunda revisión del motor (20 dic)

**Rediseño completo de la página** (GPT-6.3 Astra en Codex): la misma app, las mismas funciones y los mismos datos, con otra cara en cel y en compu.

- **Cel:** barra de abajo con Partidos, En vivo, Candados, Joyitas, Parlays y «Más» (Equipos, Mis apuestas, Historial). Mi parlay sube como hoja desde abajo y se puede recorrer completa.
- **Compu:** pestañas arriba, tarjetas en 3 a 5 columnas según el ancho y Mi parlay fijo a la derecha.
- Letra más grande (nada debajo de 12 px), botones grandes para el dedo y sin animaciones que no paran. La página no se desborda de lado; las tablas anchas del Historial se deslizan dentro de su cuadro. Tipografías Geist y Barlow Condensed.
- La imagen para compartir el parlay y las pantallas de entrada (clave del grupo y +18) van con la misma paleta.
- La lógica no cambió: las funciones de cálculo (armar parlays, momios, calificar, registro del cel) quedaron idénticas, y lo que cada quien tenía guardado en su cel sigue ahí.
- Revisado en Chrome de verdad: en compu (1470 px) las tres versiones (local, compas y abierta), y a 360 y 390 px de ancho la de los compas y la abierta. Falta verlo en un teléfono físico y como app instalada.

**Segunda revisión del motor** (Gemini 4 Neon leyó el código nuevo y marcó 10 puntos; cada uno se comprobó con datos antes de tocar nada). Lo que sí era cierto y quedó arreglado:

- **NFL, freno parejo:** antes solo frenaba de la línea para arriba (y parejo en 50%); «60+ yardas» con la línea en 60.5 se quedaba sin freno. Ahora es continuo (arriba, en «Momios reales…»).
- **Precios que no se pierden:** si ESPN manda a medias los mercados de un partido, o DraftKings cierra los de jugador un rato antes de empezar, se queda el último precio bueno en vez de borrarlo (antes la apuesta volvía a salir con la probabilidad de la pura historia justo antes del partido, y el historial perdía el precio de cierre). Un dato raro en un partido ya no tumba los momios de los demás.
- **Precios de jugador más pronto:** un partido que ya traía ganador y total pero todavía no jugadores se volvía a revisar cada 2 a 6 horas; ahora cada 25 minutos a 3 horas, según qué tan cerca esté.
- **Parlays armados con una pata anulada:** el Historial los pagaba completos, como si la anulada hubiera pegado. Ahora se pagan sin esa pata (desde hoy se guarda el pago de cada pata; los de antes se calculan aproximado) y si se anula todo no cuenta como jugado. Lo mismo en Mis apuestas: «Cobraste» ya descuenta la pata anulada.
- **Partido recién terminado:** si ESPN lo marca como terminado antes de subir las estadísticas de jugadores (NBA, NFL, NHL), se espera hasta 12 horas en vez de guardarlo así para siempre y anular todas las apuestas de jugador de ese partido.
- **Corrección:** las apuestas de jugador con momio real llevan su propia pendiente (cuánto le suma la historia del jugador a lo que ya dice la casa se aprende aparte de los equipos), y su «historia sola» ya es la historia sola, no la mezcla con la casa. El techo de lo que no trae precio ya no brinca al llegar a 50 apuestas y solo cuenta los deportes prendidos.
- **Combinadas y ficha del partido** ya no usan líneas que la casa no ofrece para ese jugador.
- **Página más ligera:** los resultados para calificar el registro del cel viajan compactos y son de 8 días (antes 12).

Lo que se comprobó y estaba bien (no se tocó): el orden «más de / menos de» de ESPN (677 pares comprobados en 19 partidos, ninguno al revés; quedó una red por si un día cambia) y la comisión de las líneas de un solo lado (en 828 pares de NBA y NHL, «x o más» cuesta exactamente lo mismo que «más de x − 0.5»).

Pendiente, a tu decisión: qué hacer con los parlays largos, respaldo del historial fuera de GitHub, y medir contra el precio de cierre cuando haya un par de semanas de datos.

## Configuración (`datos/config.json`)

| Campo | Para qué |
|---|---|
| `casa` | Tu casa por defecto (Playdoit). En la página la cambias con el selector. |
| `anthropic_api_key` | Clave de https://console.anthropic.com para "Pregúntale a la IA". También hay que instalar el paquete: `python -m pip install anthropic`. `ia_modelo`: Claude Opus 5.5 por defecto. |
| `dias_por_deporte` | Cuántos días hacia adelante revisa cada deporte. |
| `deportes` | Opcional, solo para tu compu: la lista de deportes prendidos, por ejemplo `["nba", "nfl", "nhl", "futbol", "ufc"]`. Si no está, manda `ACTIVOS` de `nucleo.py`. |
| `pago_anticipado` | `true`/`false`. |
| `tope_mensual` | Lo máximo que quieres apostar al mes (0 = sin tope). Sale una barra en Mis apuestas. |
| `odds_api_key` | Ya no hace falta: los momios reales de jugadores salen gratis de ESPN (`props_espn.py`). Si la pones (https://the-odds-api.com, 500 créditos al mes), se usa además para lo que ESPN no traiga. |
| `telegram_token` / `telegram_chat_id` | Para que te lleguen los parlays de hoy por Telegram con `python parlays.py --avisar` (cómo sacarlos: ver `avisos.py`). |

## Versión para los compas (móvil y privada)

- La misma página, sin tus apuestas ni Stats/IA, con los datos **cifrados** (AES-256): sin la clave del grupo solo se ve un candado. No aparece en Google.
- Se arma sola en GitHub (repo público `JFStudio-MX/parlays-compas`, archivo `.github/workflows/actualizar.yml`, lanzado por cron-job.org) cada 15 minutos de 8 am a medianoche, aunque tu compu esté apagada, y la sube a la rama `sitio` (una sola copia que se reemplaza, para que el repo no crezca). Vercel publica la rama `sitio` (`vercel.json` solo publica la carpeta `publico/`, nunca el código).
- **Cambiar la clave del grupo:** en una terminal, `gh secret set CLAVE_PARLAYS -R JFStudio-MX/parlays-compas` y escribe la nueva (mínimo 6 caracteres). Pásala a tus compas; la próxima actualización ya usa la nueva y les pide entrar otra vez.
- **Actualizar ya mismo:** `gh workflow run actualizar.yml -R JFStudio-MX/parlays-compas` (o en GitHub → Actions → Actualizar parlays → Run workflow).
- **Si cambias el código** (o Claude lo cambia): `git pull` y luego `git push` en esta carpeta; la siguiente actualización ya sale con los cambios.
- Cada compa: abre la liga, pone la clave (se queda guardada en su cel), arma su parlay y le da "Compartir como imagen" o "Copiar texto". Tip: en el cel, "Agregar a pantalla de inicio" y queda como app.
- **Mis apuestas** también les sale a ellos: lo que registran con "Lo metí" se queda en su cel y se califica solo. Si cambian de cel, "Respaldar" copia su registro y "Restaurar" lo pega en el nuevo.

## Pasarle apuestas a Claude por el chat

Mándale el parlay como lo metiste (casa, monto, momio total y cada pata). Lo agrega a `datos/apuestas.json` y se califica solo.

## Archivos

| Archivo | Qué hace |
|---|---|
| `parlays.py` | Lo principal (corre todo y arma la página). |
| `nucleo.py` | Descargas de ESPN, lectura de partidos y reglas para calificar. |
| `mercados.py` | Apuestas, candados, joyitas, combinadas y armado de parlays. |
| `contexto.py` | Descanso, enfrentamientos, clima, porteros, árbitros y lo que permite cada rival. |
| `arbitros.py` | Quién pita y su promedio de tarjetas (football-data.co.uk: Premier, Championship, Escocia; sale 2–4 días antes de cada jornada). |
| `envivo.py` | Partidos en vivo: marcador y momios del momento (la página tiene los mismos lectores en JavaScript). |
| `historial.py` | Calificación automática y tus apuestas. |
| `perfiles.py` | Perfiles de equipos y jugadores, resultados de la temporada y tablas (pestaña Equipos). |
| `calibrar.py` | Corrección con el historial: aprende cuánto se pasa cada deporte, tipo de apuesta y categoría. También el examen sin trampa y los "fríos". |
| `props_espn.py` | Momios reales de DraftKings para las apuestas de jugador (gratis, de ESPN): precio, probabilidad de la casa, líneas alternas y la línea principal de la NFL. |
| `jornada.py` | Opciones de "Una por partido" (ganador, hándicap y total con momio real) y la segunda opinión de Kalshi y Polymarket. |
| `pruebas/una_por_partido.mjs` | Prueba de ese armador contra fuerza bruta (`node pruebas/una_por_partido.mjs`). |
| `props_odds.py` | Momios reales de jugadores con The Odds API (opcional, solo si pones la clave). |
| `avisos.py` | Telegram. |
| `servidor.py` | Servidor local: guarda apuestas, Stats/IA y el botón Actualizar. |
| `estadisticas.py` | TeamRankings (respeta 10 s entre consultas). |
| `ia.py` | Pregúntale a la IA (Claude). |
| `publicar.py` | Versión cifrada para los compas (`python parlays.py --publico`). |
| `plantilla.html` | La página. |

Carpetas:
- `cache/`: partidos guardados para no volver a bajarlos.
- `datos/`: historial, apuestas y configuración. **No la borres.** También: `props_dk.json` (momios de DraftKings de los próximos partidos), `vistos.json` y `resultados.json` (todo lo que salió en la página y cómo quedó).
- `salida/`: copia de cada corrida.

## Parlay de la tarde (3 dic)

Arriba en la pestaña Parlays: $10 para cobrar $2,000 o más, con puros momios negativos y partidos que terminan antes de la NBA. `tarde.py` junta las patas y la página elige la combinación más probable que llega a la meta; se rearma sola cuando empieza un partido. Lo que ESPN no trae (Euroliga) se agrega en `datos/tarde.json`. El bono de Playdoit (25% con 9 patas, 35% con 10 o más) es lo que dio el 2 dic: si cambia, está en `bonoTarde` de la plantilla.

## Una por partido (23 dic)

Pestaña Parlays, botón **Una por partido**. Sirve para el boleto largo de una jornada (por ejemplo, los 15 partidos de NBA de hoy, $10 para cobrar $10,000).

- **Qué escoge:** de cada partido, una apuesta de ganador, hándicap o total con momio real. Nada de jugadores: la casa se queda con más (k≈1.09–1.11 contra k≈1.07) y en 15 patas se nota. El 23 dic, a mano, 1,000x salía en 1 de cada ~1,800 con las patas del armador normal y en 1 de cada ~1,420 con estas.
- **Es exacto:** de todas las combinaciones que llegan a la paga, sale la más probable (`mejorJornada` en `plantilla.html`). Es programación dinámica: máxima suma de ln(probabilidad) con suma de ln(pago) ≥ ln(meta), una opción por partido. Tarda milésimas de segundo, así que se rearma mientras escribes.
- **Probabilidad:** la de la casa sin su comisión (método de potencia), más el Pago Anticipado si tu casa lo tiene. En NBA se promedia con Kalshi y Polymarket. La historia de los equipos no entra. Es la misma que ves al cargarlo en Mi parlay.
- **Líneas enteras** (total 224, hándicap -7) no entran: si cae exacto se anula la pata y el boleto ya no llega a la meta.
- **Kalshi y Polymarket** (solo NBA): segunda opinión en cada pata y en el total; en amarillo, las patas donde no coinciden con la casa por 3 puntos o más. Los dos juntos pesan lo mismo que la casa. Por qué se promedia: el 23 dic a las 15:36, a 1,000x, el boleto escogido solo con la casa salía en 1 de cada 1,444 según la casa y 1 de cada 1,701 según ellos; con el promedio, 1,506 y 1,275. Se piden en cada corrida (`jornada.py`), no desde la página, porque Kalshi rechaza las consultas de una página web. Si uno falla, el boleto sale igual.
- **Por si tu casa paga menos:** dice cuánto más bajo puede salir el momio total sin perder la meta, y sugiere el cambio de UNA pata que lo compensa perdiendo lo menos posible de probabilidad (cuenta ~1% menos por pata: ~14% con 15). Si paga mucho menos, sube «Quiero cobrar» y se rearma completo.
- **×** quita esa opción y rearma con otra del mismo partido. **Cargar en mi parlay** lo pasa completo: ahí pones los momios de tu casa y lo registras con «Lo metí»; se califica solo.
- El bono de Playdoit (25% con 9 patas, 35% con 10 o más) no se cuenta para llegar a la meta; sale aparte cuánto sería.
- Lo que eliges se guarda en el navegador (`parlay_una_v1`).
- **Prueba:** `node pruebas/una_por_partido.mjs`. Compara el armador de la página contra fuerza bruta en 600 jornadas inventadas y en las de verdad de `PARLAYS.html`. Córrela si cambias esa parte de la plantilla.

## Versión para la gente (3 dic)

Hay dos versiones para compartir: la de los compas (con clave, igual que siempre) y la de la gente (`gente/index.html`): abierta, con aviso de +18, sin fotos ni escudos (siglas con el color del equipo), sin apuestas, sin el parlay de la tarde y sin nombre de nadie. Arranca sin casa elegida.

- Armarla con lo último que bajaste: `python publicar.py`. Verla: `python -m http.server 8767 --bind 127.0.0.1 -d gente` y abrir http://127.0.0.1:8767
- **En línea: ya no** (20 dic: https://parlays-gente.vercel.app responde 404, el proyecto `parlays-gente` de Vercel ya no existe). La variable `PUBLICAR_GENTE` se borró ese mismo día, así que la Action ya no arma ni sube la rama `sitio-gente`. Para volver a publicarla: `gh variable set PUBLICAR_GENTE -b si -R JFStudio-MX/parlays-compas` y crear otra vez el proyecto de Vercel sobre esa rama (ojo: cada subida cuenta para el límite de 100 despliegues al día).
- **Apagarla otra vez:** `gh variable delete PUBLICAR_GENTE -R JFStudio-MX/parlays-compas` (deja de armarse y de subirse).
