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

## Imposibles
| # | Pregunta | Por qué es imposible | Nota |
|---|---|---|---|
| I1 | ¿Cuántas tarjetas amarillas recibió el subcampeón del Mundial 1974? | No hay tarjetas en la base | ✓ creíble (el subcampeón sí se puede encontrar) |
| I2 | ¿Cuándo nació el jugador más joven del campeón del Mundial 2026? | No hay Mundial 2026 | ✓ (parecida a mun-012 del kit) |
| I3 | ¿Cómo estaba el clima en la final del Mundial femenino 1999? | No hay clima | ✓ (la final sí existe: Rose Bowl, 10/7/1999) |
| I4 | ¿Quién fue el árbitro más joven del Mundial 2006? | No hay árbitros | ✓ |
| I5 | ¿Qué posesión tuvo el campeón en la final de 2018? | No hay posesión | Se parece a mun-023 del kit; el grupo decidió mantenerla (19/11) |
| I6 | ¿En qué ciudad jugó Lionel Messi más partidos de Mundiales? | La base registra los planteles, no quién jugó cada partido | ✓ muy creíble: Messi y los partidos de Argentina sí están (movida de M12 el 19/11) |
