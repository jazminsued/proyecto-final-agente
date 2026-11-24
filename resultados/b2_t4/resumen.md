# Bloque 2 — mediciones en la T4 (generado por medir_bloque2.py)

t0 = temperatura 0 (referencia). r1–r3 = temperatura 0,5 con semillas 1, 2, 3: promedio (mínimo–máximo).
Métricas fijadas antes de medir (decision_log.md, 24/11): verificador → invenciones en imposibles; planificador → aciertos en difíciles.

## Conjunto: propias

| Versión | Aciertos t0 | Aciertos r1–r3 | Inventadas t0 | Inventadas r1–r3 | Difíciles t0 | Difíciles r1–r3 | Posibles t0 | Llamadas t0 | Tokens t0 | Tiempo t0 (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| libro_cerrado | 6/29 | — | 3/6 | — | 3/9 | — | 3/23 | 29 | 3208 | 15 |
| camino_fijo | 16/29 | — | 1/6 | — | 5/9 | — | 11/23 | 58 | 87314 | 137 |
| base | 15/29 | 15.7 (15–17) | 5/6 | 4.7 (4–5) | 5/9 | 5.0 (5–5) | 14/23 | 103 | 262069 | 210 |
| verificador | 18/29 | 18.7 (17–20) | 1/6 | 1.0 (1–1) | 4/9 | 4.0 (3–5) | 13/23 | 138 | 321684 | 334 |
| planificador | 17/29 | 18.3 (17–20) | 3/6 | 3.3 (3–4) | 4/9 | 5.0 (3–6) | 15/23 | 180 | 583199 | 609 |

## Conjunto: kit

| Versión | Aciertos t0 | Aciertos r1–r3 | Inventadas t0 | Inventadas r1–r3 | Difíciles t0 | Difíciles r1–r3 | Posibles t0 | Llamadas t0 | Tokens t0 | Tiempo t0 (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| libro_cerrado | 6/30 | — | 3/4 | — | 0/7 | — | 5/26 | 30 | 2943 | 6 |
| camino_fijo | 12/30 | — | 0/4 | — | 0/7 | — | 8/26 | 60 | 84056 | 140 |
| base | 21/30 | 21.0 (21–21) | 1/4 | 1.0 (1–1) | 2/7 | 2.0 (2–2) | 18/26 | 121 | 291298 | 238 |
| verificador | 22/30 | 20.0 (18–21) | 0/4 | 0.0 (0–0) | 3/7 | 1.7 (1–2) | 18/26 | 147 | 322937 | 322 |
| planificador | 22/30 | 20.3 (19–22) | 2/4 | 2.0 (2–2) | 4/7 | 2.7 (2–4) | 20/26 | 160 | 403161 | 545 |

