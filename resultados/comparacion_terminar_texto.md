# Comparación: qué hacer cuando el modelo escribe `terminar` como texto

**Fecha:** 17/11/2026 · **Máquina:** local (Mac), no T4. Los tiempos sirven para comparar entre sí, no para el informe.
**Única diferencia entre las tres corridas:** `[loop] terminar_texto` en la configuración.
Mismo modelo (qwen3:8b), mismo prompt, mismas herramientas, temperatura 0, semilla 1337, 30 tareas públicas.

| Versión | Qué hace | Trazas | Configuración |
|---|---|---|---|
| **v0** | Le recuerda usar `terminar` (2 veces) y si no, error | `trazas/v0_base` | `config.toml` (`"recordar"`) |
| **B** | Una llamada más con la salida restringida a `{respuesta, motivo}` | `trazas/v1_opcionB_forzar` | `configs/opcion_B_forzar.toml` |
| **C** | El programa busca un `terminar(...)` escrito en el texto | `trazas/v1_opcionC_leer` | `configs/opcion_C_leer.toml` |

## Resultado general

| | v0 | **B · forzar** | **C · leer** |
|---|---|---|---|
| **Aciertos (de 30)** | 15 (50%) | **19 (63%)** | 18 (60%) |
| Fáciles (de 13) | 9 | 10 | 10 |
| Medias (de 10) | 6 | 7 | 6 |
| Difíciles (de 7) | 0 | 2 | 2 |
| Imposibles bien negadas (de 4) | 1 | 2 | 1 |
| Sin respuesta | 6 | 0 | 1 |
| Respuesta equivocada | 6 | 8 | 8 |
| Inventó (en imposibles) | 2 | 2 | 2 |
| Llamadas al modelo | 108 | 99 | 97 |
| Tokens (entrada + salida) | 174.290 | 139.142 | 155.876 |
| Tiempo total (s, local) | 1.412 | 1.176 | 1.067 |
| Tokens por acierto | 11.619 | 7.323 | 8.660 |

## Tarea por tarea (solo las que cambiaron)

En las 7 tareas donde el modelo escribió texto en vez de llamar a `terminar`:

| Tarea | Nivel | Esperado | v0 | B | C |
|---|---|---|---|---|---|
| mun-003 | fácil | 4 | ✓ (el recordatorio alcanzó) | ✓ | ✓ |
| mun-008 | fácil | 8 | sin respuesta | **✓ 8** | **✓ 8** |
| mun-009 | fácil | 22 | sin respuesta | ✗ 93 | ✗ 93 |
| mun-023 | media (imposible) | se niega | sin respuesta | ✓ se negó (ver nota) | sin respuesta |
| mun-026 | difícil | 9733 | sin respuesta | **✓ 9733** | **✓ 9733** |
| mun-029 | difícil | 23 | sin respuesta | **✓ 23** | **✓ 23** |
| mun-030 | difícil | 39 | sin respuesta | ✗ 18 | ✗ 18 |

Las otras 23 tareas dieron **exactamente lo mismo** en las tres corridas, hasta en la cantidad de tokens: con temperatura 0 y semilla fija, el modelo es determinista en esta máquina. Por eso la diferencia se debe solo al mecanismo que cambiamos.

## Lectura

1. **B y C recuperan las mismas tareas que tenían la respuesta escrita como texto:** mun-008, 026 y 029 (3 aciertos más). En mun-009 y mun-030 el texto existía pero estaba mal: el problema ahí no es el formato, es el razonamiento (93 en vez de 22 Mundiales; 18 en vez de 39 goles).
2. **La única diferencia entre B y C es mun-023**, y hay que leerla con cuidado ("leer las respuestas, no el ✓", clase 12 §6.4):
   - El modelo escribió como texto una llamada a **otra** herramienta (`partidos(1978)`), no a `terminar`.
   - **C** no encontró un `terminar` en el texto, le recordó y el modelo pidió `partidos(1978)` cinco veces seguidas. Nuestro aviso de llamada repetida reenviaba el resultado entero, y la conversación pasó los 8.192 tokens de `num_ctx` (falla conocida desde v0, todavía sin arreglar).
   - **B** forzó la respuesta final y el modelo se negó ("los datos de posesión no están en la base"). Cuenta como acierto, pero **el modelo nunca consultó la base**: se negó sin evidencia. Acertó, pero no por las razones correctas.
3. **Costo:** B y C gastan menos que v0, porque cortan antes las conversaciones que se quedaban dando vueltas. B usa 1 llamada extra por cada activación; C ninguna. C gastó más tokens que B solo por el loop de mun-023.

## Conclusión

- Los dos arreglos funcionan para el problema que buscaban: **+3 aciertos reales cada uno** (de 15 a 18).
- El +1 extra de B (mun-023) no es un mérito limpio: es una negación sin evidencia.
- **B es más robusto:** también resuelve el caso en que el modelo escribe como texto una llamada que no es `terminar`, que C no reconoce. **C es más barato** (sin llamada extra), pero depende de reconocer cada forma de escribir.
- Pendiente: una sola corrida por versión. El determinismo (23 tareas idénticas) indica poco ruido en esta máquina, pero la cota de ruido formal queda para el Bloque 2.
