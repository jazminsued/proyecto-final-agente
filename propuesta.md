# Propuesta de trabajo — agente sobre datos de los Mundiales

**Grupo:** Moreira Lourdes, Silva Isaac y Sued Jazmin.

No llegamos a presentar una propuesta de dominio propio dentro del plazo del punto de control. Por
eso elegimos la alternativa ofrecida por el profesor: continuar sobre el dominio de los Mundiales y
construir un conjunto de evaluación, herramientas y decisiones de agente propias. Este documento
deja asentado el alcance adoptado por el grupo; no pretende presentar como aprobada una propuesta de
dominio enviada fuera de término.

## Problema y necesidad

Una persona que analiza la historia de los Mundiales puede necesitar respuestas que no aparecen como
un único dato: por ejemplo, identificar un ganador de un premio, buscar su plantel y calcular una
edad; o comparar partidos de varios torneos. Un modelo a libro cerrado puede recordar datos famosos,
pero no ofrece evidencia y tiende a inventar cuando la base no contiene la respuesta.

Nuestro objetivo es construir un agente que decida qué consultas hacer sobre una fuente estructurada,
encadene resultados y se niegue explícitamente cuando falta información. Los usuarios potenciales
son estudiantes, periodistas o analistas que necesitan respuestas breves pero auditables.

## Datos

Usamos la **Fjelstul World Cup Database**, repositorio `jfjelstul/worldcup`, commit fijado
`35a8667f518b07469182ae16d35574dd0e7a00fb`. Los ocho CSV utilizados suman información de 30 torneos,
1.248 partidos, 3.637 goles, 10.401 jugadores, 13.843 convocatorias, 88 selecciones, 240 estadios y
200 premios. `datos/descargar.py` los convierte a SQLite sin alterar sus valores. Los hashes y tamaños
están en `datos/MANIFEST.json`.

La base es pública y usa licencia CC BY-SA 4.0; las tareas derivadas mantienen esa licencia. No hay
datos privados ni personales fuera del conjunto histórico público.

## Herramientas

Partimos del loop del Bloque 1 y diseñamos diez herramientas, evitando funciones distintas que
resolvieran esencialmente la misma consulta:

| Herramienta | Función |
|---|---|
| `buscar_torneos` | Torneos, campeones, sedes y cobertura disponible |
| `partidos` | Filtra, ordena y agrega partidos, etapas, rivales, goles y alargues |
| `buscar_goles` | Eventos de gol con minuto, período, tipo y autor |
| `goleadores` | Tabla de goleadores por torneo |
| `buscar_jugador` | Identidad, fecha de nacimiento, selección y posición |
| `plantel` | Convocados, dorsales, posiciones y extremos de edad o dorsal |
| `premios` | Ganadores de premios por torneo |
| `estadios` | Sedes, ciudades, capacidades y torneos utilizados |
| `calcular` | Operaciones numéricas y diferencias de fechas |
| `terminar` | Respuesta final o negativa con motivo |

Al menos un tercio de las tareas exige encadenar consultas; las difíciles requieren tres llamadas o
más. Las herramientas devuelven datos generales y no respuestas codificadas para una pregunta.

## Conjunto de evaluación

El grupo escribió 29 tareas: 8 fáciles, 12 medias y 9 difíciles; dentro de esas 29, 6 son
imposibles pero verosímiles. La dificultad y la respondibilidad son categorías independientes.
Las respuestas se recalculan directamente con SQL mediante `tareas/verificadores_propias.py`, sin
usar un modelo como juez. El conjunto quedó congelado antes de las mediciones oficiales.

La exploración inicial confirmó la factibilidad y mostró distintas fallas: preguntas simples como el
campeón de 2018 o el Golden Ball de 2002 se resolvían; una pregunta sobre el jugador más joven elegía
la herramienta de premios equivocada; una pregunta sobre goles de Stábile seguía un camino incorrecto;
y una pregunta sobre clima se negaba con formato incorrecto. Estas trazas motivaron las decisiones
sin modificar las preguntas congeladas.

## Decisiones de agente

1. **Verificador de respuesta.** Antes de aceptar `terminar`, comprueba que los elementos de la
   respuesta aparezcan en observaciones de herramientas. Una segunda etapa usa el mismo modelo en una
   conversación corta y con salida restringida para juzgar si la evidencia responde exactamente la
   pregunta. Ataca las invenciones, especialmente en tareas imposibles.
2. **Planificación.** Antes del loop, una llamada sin herramientas produce un plan estructurado con
   pasos y el dato final buscado. Ataca recorridos válidos pero dirigidos a la entidad equivocada.

Cada decisión se compara por separado contra el mismo agente base. La métrica principal del
verificador es la cantidad de invenciones en imposibles, con la condición de no perder aciertos en
posibles. La del planificador es el número de aciertos difíciles, con la condición de no empeorar las
fáciles.

## Líneas de base, ruido y presupuesto

Usamos dos líneas de base: **libro cerrado**, donde el modelo responde sin herramientas, y **camino
fijo**, donde el modelo elige una sola herramienta y luego responde sin loop. También medimos el
agente base sin las dos decisiones.

La medición prevista comprende 28 corridas oficiales sobre las tareas propias y públicas: base,
verificador y planificador a temperatura 0; tres repeticiones de cada uno con temperatura 0,5 y
semillas 1, 2 y 3; y las dos líneas de base. El hardware de referencia es una Colab T4 con Ollama
0.40.10 y `qwen3:8b`. Si fuera necesario recortar, eliminaríamos primero pruebas exploratorias o una
prueba ciega adicional, pero conservaríamos las líneas de base, las comparaciones controladas y las
repeticiones que estiman el ruido.

## Afirmaciones tentativas

- El verificador reducirá las invenciones de 6 a 2 o menos sobre las 10 tareas imposibles, sin perder
  aciertos en las posibles.
- El planificador aumentará al menos en 3 los aciertos sobre las 16 tareas difíciles, sin empeorar las
  fáciles.

Estas afirmaciones se fijan como hipótesis refutables: si los rangos de las repeticiones se superponen
o una condición secundaria no se cumple, el resultado se informa como parcial o negativo.

## Nota de cierre (03/12)

Las hipótesis anteriores se mantienen tal como se definieron antes de medir. La evaluación oficial
se completó en la T4. La prueba ciega prevista se redujo a cinco preguntas y se realizó localmente
en una MacBook M2 con Ollama 0.40.13. Se congeló antes de correrla y se reporta por separado en
el informe final y el registro de decisiones, sin ajustar el agente a sus resultados.
