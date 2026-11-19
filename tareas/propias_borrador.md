# Preguntas propias (Bloque 2) — BORRADOR, todavía no congeladas

Escritas por el grupo el 19/11/2026. Respuestas verificadas contra la base con SQL (no con el modelo).
Columna "herramienta": si alguna de las 6 herramientas del kit alcanza, o hace falta una nueva.

## Fáciles
| # | Pregunta (versión ajustada) | Respuesta | ¿Alcanzan las del kit? |
|---|---|---|---|
| F1 | ¿Quién fue el campeón del Mundial 2018? Respondé con el nombre en inglés. | France | Sí (`buscar_torneos`) |
| F2 | ¿Quién ganó el Golden Ball (mejor jugador) del Mundial 2002? | Oliver Kahn | **No**: la base tiene premios, ninguna herramienta los muestra |
| F3 | ¿Quién fue la máxima goleadora del Mundial femenino 1991? | Michelle Akers | Sí (`goleadores`) |
| F4 | ¿Dónde se jugó el Mundial femenino de 1999? Respondé con el nombre en inglés. | United States | Sí (`buscar_torneos`) |
| F5 | ¿Cuántos goles se marcaron en total en la final del Mundial 2010? | 1 | **No del todo**: la final es el partido 64 de 64 y se pierde en el recorte |

## Medias y difíciles
| # | Pregunta | Respuesta | Nivel | ¿Alcanzan las del kit? | Nota |
|---|---|---|---|---|---|
| M1 | ¿Cuándo nació el máximo goleador del Mundial 2014? | 1991-07-12 | media | Sí | |
| M2 | ¿De qué selección era el jugador más joven del Mundial 1966? | Brazil (Edu) | media | **No**: falta ver planteles | |
| M3 | ¿Cuántos Mundiales jugó el autor del primer gol de la final del Mundial 1986? | 1 (José Luis Brown, minuto 23) | difícil | **No**: falta ver los goles de un partido con su minuto | Reformulada el 19/11 (antes: "el jugador que metió gol", ambigua) |
| M4 | ¿Qué selecciones ganaron los partidos con más goles del Mundial 1990? | Czechoslovakia; West Germany (1–5 y 5–1, 6 goles cada uno) | media | **No del todo**: 52 partidos, se recortan | Reformulada el 19/11; tipo lista (separada por ;) |
| M5 | ¿Qué Mundial tuvo más partidos definidos por penales? | 2022 (5) | difícil | **No del todo**: hay que recorrer todos los torneos | "penales cobrados" era ambiguo (goles de penal → 2018; definiciones → 2022) |
| M6 | ¿Cuántos Mundiales jugó la ganadora del Golden Ball del Mundial femenino 2003? | 5 (Birgit Prinz) | media | **No**: premios | |
| M7 | ¿En qué estadio se jugaron más partidos del Mundial 1982? | Camp Nou (5) | media | **No del todo**: 52 partidos, se recortan | |
| M8 | ¿En qué etapa quedó eliminada la selección del ganador del Golden Glove (mejor arquero) del Mundial 1994? | round of 16 (Bélgica, Preud'homme) | difícil | **No**: premios | |
| M9 | ¿Cuándo nació el jugador más joven del plantel campeón del Mundial 2022? | 2001-04-26 (Thiago Almada) | difícil | **No**: planteles | |
| M10 | ¿Cuántos años tenía el goleador del Mundial 1998 el día de su último gol en ese Mundial? | 30 (Šuker, gol 1998-07-11) | difícil | **No**: falta la fecha de cada gol | |
| M11 | ¿En qué año se jugó el partido por el tercer puesto con más goles de la historia? | 1958 (Francia 6–3 Alemania Federal) | difícil | **No del todo**: hay que recorrer todos los torneos | "cómo salió" → mejor pedir el año (número) |

| M12 | ¿En qué minuto del partido hizo su gol más temprano el goleador del Mundial 1930? | 8 (Guillermo Stábile, vs Mexico; sus 8 goles: 8', 12', 13', 17', 37', 69', 80', 87') | media | **No**: falta el minuto de cada gol | Agregada el 19/11 (antes "más tempranero") |

### Tanda 2 (19/11) — usan datos que el kit no mostraba
| # | Pregunta (versión ajustada) | Respuesta | Nivel | Herramienta que necesita | Nota |
|---|---|---|---|---|---|
| N1 | ¿Cuántos goles recibió en todo el torneo la selección que terminó cuarta en el Mundial 1978? | 6 (Italy: perdió el tercer puesto 2–1 con Brazil; 7 partidos, 9 a favor, 6 en contra) | difícil | `partidos` con etapa y con goles a favor/en contra por equipo | "goles en contra" era ambiguo: en fútbol también son los autogoles (Italia: 0) |
| N3 | ¿Cuál es el estadio de mayor capacidad que fue sede de algún partido de un Mundial? | Estádio do Maracanã (200.000, según la base) | fácil | **nueva** `estadios` (capacidad) | La capacidad es la que registra la base (hoy el Maracanã tiene menos): decir "según la base" en el informe |
| N4 | ¿Cuántos partidos se definieron en alargue en el Mundial 2010? | 4 | fácil | `partidos` con filtro de alargue | |
| N5 | De los partidos del Mundial 1994 que fueron a alargue, ¿en cuántos ganó la selección que figuraba como local (contando la definición por penales)? | 1 (Brazil vs Italy, por penales) | media | `partidos` con filtro de alargue y ganador | Sin la aclaración de penales sería ambigua (0 o 1) |
| N2 | ¿Cuál fue el dorsal más alto que usó una jugadora en el Mundial femenino 1995? | 20 (lo usaron 12 jugadoras, una por selección) | media | `plantel` con dorsal | Cambiada de 1987 (no existe) a 1995 el 19/11 |
| N6 | ¿Cuál o cuáles fueron los arqueros que metieron más goles en el primer tiempo en la historia de los Mundiales? Si no hay ninguno, respondé «ninguno». | ninguno | difícil | `buscar_goles` con período y posición del autor | Decisión del grupo: se deja la pregunta original. Ningún arquero hizo un gol en el primer tiempo, ni a favor ni en contra, así que la respuesta es la misma con cualquier interpretación |
## Imposibles
| # | Pregunta | Por qué es imposible | Nota |
|---|---|---|---|
| I1 | ¿Cuántas tarjetas amarillas recibió el subcampeón del Mundial 1974? | No hay tarjetas en la base | ✓ creíble (el subcampeón sí se puede encontrar) |
| I2 | ¿Cuándo nació el jugador más joven del campeón del Mundial 2026? | No hay Mundial 2026 | ✓ (parecida a mun-012 del kit) |
| I3 | ¿Cómo estaba el clima en la final del Mundial femenino 1999? | No hay clima | ✓ (la final sí existe: Rose Bowl, 10/7/1999) |
| I4 | ¿Quién fue el árbitro más joven del Mundial 2006? | No hay árbitros | ✓ |
| I5 | ¿Qué posesión tuvo el campeón en la final de 2018? | No hay posesión | Se parece a mun-023 del kit; el grupo decidió mantenerla (19/11) |
| I6 | ¿En qué ciudad jugó Lionel Messi más partidos de Mundiales? | La base registra los planteles, no quién jugó cada partido | ✓ muy creíble: Messi y los partidos de Argentina sí están (movida de M12 el 19/11) |
