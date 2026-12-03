# Registros de desarrollo

Usamos **Claude Code** (modelo Claude Opus 5.5) como asistente de código durante todo el proyecto, en una
sola conversación larga. La conversación completa, exportada y pasada a texto, está en
[2026-11-17_a_2026-12-03_sesiones_claude.md](2026-11-17_a_2026-12-03_sesiones_claude.md): las preguntas del
grupo, las respuestas del asistente y, en citas, cada acción que ejecutó (comandos, archivos escritos, corridas).

## Resumen por jornada: qué se pidió, qué se aceptó y qué se descartó

### 17/11 — Arranque y Bloque 1
- Leer el enunciado, crear el repo privado desde la plantilla, instalar el kit. Aceptado.
- El asistente escribió el loop (`bucle`) tomando como base el `agente()` del Notebook A de la clase 11, adaptado al kit (validación sin librerías, `terminar`, trazas del kit). Aceptado.
- Primera medición (v0, 15/30) y lectura de las trazas: el modelo escribía `terminar` como texto. El asistente propuso tres opciones (A, B, C); **el grupo decidió comparar B y C** en lugar de elegir una. Se eligió B (19/30).

### 19/11 — Cierre del Bloque 1 y arranque del Bloque 2
- v2 (aviso corto) y v3 (id de ejemplo) propuestas por el asistente a partir de las trazas. Aceptadas.
- **El grupo escribió las preguntas propias**; el asistente las verificó con SQL y propuso reformulaciones donde eran ambiguas (el grupo decidió cada una; por ejemplo, mantuvo la de los arqueros con respuesta «ninguno» y descartó la versión del segundo tiempo).
- Diseño de herramientas a partir de las preguntas del grupo: el asistente propuso candidatas; el grupo pidió explorar el dataset en busca de más datos útiles; se descartaron `seleccion` y `enfrentamientos` como herramientas aparte.
- La corrida oficial del Bloque 1 en Colab la hizo el grupo.

### 24/11 — Las dos decisiones del Bloque 2
- **El grupo eligió cómo medir el ruido (opción A, tres repeticiones)** y fijó antes de medir qué tenía que mover cada decisión.
- **El grupo cuestionó un arreglo como «curita»** (`el_mas_joven` en `plantel`): se generalizó a los cuatro extremos. **El grupo planteó el riesgo de sobreajuste** y decidió escribir preguntas ciegas.
- Verificador y planificador: propuestos y escritos por el asistente. El grupo pidió probar el juez antes de descartarlo y decidió dejarlo.
- Las mediciones oficiales del Bloque 2 en Colab las corrió el grupo.

### 03/12 — Cierre del código
- **El grupo escribió las 5 preguntas ciegas.** El asistente las verificó con SQL: reformuló una ambigua (con el acuerdo del grupo) y corrigió el cálculo de otra, donde detectó un empate.
- README, `propuesta.md` y este registro: redactados por el asistente.

## Qué hizo el asistente y qué hizo el grupo (para la sección 8 del informe)
- **Asistente:** escribió el código (loop, herramientas propias, verificador, planificador, camino fijo, scripts de medición y verificadores SQL), los tests, los análisis de trazas y los borradores de documentación.
- **Grupo:** eligió el dominio y el alcance; escribió todas las preguntas propias y ciegas; tomó las decisiones de diseño a partir de las opciones y mediciones (B contra C, opción A del ruido, generalizar `plantel`, preguntas ciegas, mantener el juez); corrió las mediciones oficiales en Colab; revisó el informe.

### 03/12 — Revisión documental posterior a la integración
- Se utilizó ChatGPT para contrastar el informe con el enunciado, el código y los resultados guardados; identificar discrepancias; recuperar este resumen de jornadas y proponer correcciones de documentación. No se cambiaron las mediciones ni el código del agente. Los cambios quedan sujetos a revisión del grupo.
