"""Mediciones oficiales del Bloque 2, en orden y retomables. Pensado para correr en Colab (T4).

    python medir_bloque2.py              # corre todo lo que falte (si se corta, volver a correrlo retoma)
    python medir_bloque2.py --resumen    # solo arma la tabla resumen con lo que ya hay
    python medir_bloque2.py --plan       # muestra qué va a correr, sin correr nada

Qué corre (decisión del grupo sobre el ruido, opción A; ver decision_log.md del 24/11):
  - 3 versiones del agente: base, verificador (texto + juez), planificador;
  - cada una 4 veces: t0 (temperatura 0, la de referencia) y r1, r2, r3 (temperatura 0,5, semillas 1, 2, 3);
  - sobre 2 conjuntos: las preguntas propias (29) y las del kit (30);
  - líneas de base a temperatura 0: libro cerrado y camino fijo, sobre los dos conjuntos;
  - si existe tareas/mundial_ciegas.json (las preguntas nuevas, prueba ciega): las 3 versiones a t0.
Primero todas las t0 (así, si se corta, ya están los resultados principales) y después las repeticiones.

Trazas en trazas/b2_t4/<conjunto>/<corrida>/ y resultados en resultados/b2_t4/. Al final escribe
resultados/b2_t4/resumen.md con la tabla de todo.
"""
import argparse
import csv
import re
import subprocess
import sys
from pathlib import Path
from statistics import mean

RAIZ = Path(__file__).resolve().parent
TRAZAS = RAIZ / "trazas" / "b2_t4"
RESULTADOS = RAIZ / "resultados" / "b2_t4"
GENERADAS = RAIZ / "configs" / "generadas"

CONJUNTOS = {"propias": RAIZ / "tareas" / "mundial_propias.json", "kit": RAIZ / "tareas" / "mundial_publicas.json"}
CIEGAS = RAIZ / "tareas" / "mundial_ciegas.json"
VERSIONES = {"base": "bloque2_base.toml", "verificador": "b2_verificador.toml", "planificador": "b2_planificador.toml"}
REPETICIONES = {"t0": (0, 1337), "r1": (0.5, 1), "r2": (0.5, 2), "r3": (0.5, 3)}


def config_para(version: str, rep: str) -> Path:
    """La config de la versión, con la temperatura y la semilla de esa repetición."""
    temperatura, semilla = REPETICIONES[rep]
    texto = (RAIZ / "configs" / VERSIONES[version]).read_text(encoding="utf-8")
    texto = re.sub(r"(?m)^temperatura = .*$", f"temperatura = {temperatura}", texto)
    texto = re.sub(r"(?m)^semilla = .*$", f"semilla = {semilla}", texto)
    GENERADAS.mkdir(parents=True, exist_ok=True)
    ruta = GENERADAS / f"{version}_{rep}.toml"
    ruta.write_text(texto, encoding="utf-8")
    return ruta


def corridas() -> list[dict]:
    """La lista completa, en el orden en que se corre."""
    lista = []
    conjuntos = dict(CONJUNTOS, **({"ciegas": CIEGAS} if CIEGAS.exists() else {}))
    for conjunto, tareas in conjuntos.items():          # 1 · todo a temperatura 0
        for version in VERSIONES:
            lista.append({"conjunto": conjunto, "nombre": f"{version}_t0", "tareas": tareas, "tipo": "agente",
                          "version": version, "rep": "t0"})
        if conjunto != "ciegas":
            lista.append({"conjunto": conjunto, "nombre": "camino_fijo", "tareas": tareas, "tipo": "camino_fijo"})
            lista.append({"conjunto": conjunto, "nombre": "libro_cerrado", "tareas": tareas, "tipo": "libro_cerrado"})
    for rep in ("r1", "r2", "r3"):                       # 2 · las repeticiones, para el ruido
        for conjunto, tareas in CONJUNTOS.items():
            for version in VERSIONES:
                lista.append({"conjunto": conjunto, "nombre": f"{version}_{rep}", "tareas": tareas, "tipo": "agente",
                              "version": version, "rep": rep})
    return lista


def correr(c: dict) -> None:
    carpeta = TRAZAS / c["conjunto"] / c["nombre"]
    csv_salida = RESULTADOS / f"{c['conjunto']}_{c['nombre']}.csv"
    py = sys.executable
    if c["tipo"] == "libro_cerrado":
        orden = [py, "libro_cerrado.py", "--corrida", str(carpeta), "--tareas", str(c["tareas"])]
    else:
        config = config_para(c["version"], c["rep"]) if c["tipo"] == "agente" else RAIZ / "configs" / "bloque2_base.toml"
        orden = [py, "correr_todas.py", "--corrida", str(carpeta), "--tareas", str(c["tareas"]),
                 "--config", str(config), "--reanudar"]
        if c["tipo"] == "camino_fijo":
            orden += ["--agente", "camino_fijo.py"]
    print(f"\n=== {c['conjunto']} · {c['nombre']}", flush=True)
    subprocess.run(orden, cwd=RAIZ, check=False)
    RESULTADOS.mkdir(parents=True, exist_ok=True)
    subprocess.run([py, "evaluar.py", "--corrida", str(carpeta), "--tareas", str(c["tareas"]), "--csv", str(csv_salida)],
                   cwd=RAIZ, check=False, stdout=subprocess.DEVNULL)


# --- resumen ------------------------------------------------------------------------------------

def metricas(ruta: Path) -> dict | None:
    if not ruta.exists():
        return None
    filas = list(csv.DictReader(open(ruta, encoding="utf-8")))
    imposibles = [f for f in filas if f["respondible"] in ("False", "false", "0")]
    dificiles = [f for f in filas if f["dificultad"] == "dificil"]
    posibles = [f for f in filas if f not in imposibles]
    numero = lambda x: float(x) if x not in ("", None) else 0.0
    return {"aciertos": sum(f["resultado"] == "acierto" for f in filas), "n": len(filas),
            "inventadas": sum(f["resultado"] == "invento" for f in imposibles), "n_imposibles": len(imposibles),
            "dificiles": sum(f["resultado"] == "acierto" for f in dificiles), "n_dificiles": len(dificiles),
            "posibles": sum(f["resultado"] == "acierto" for f in posibles), "n_posibles": len(posibles),
            "tokens": int(sum(numero(f["tokens_entrada"]) + numero(f["tokens_salida"]) for f in filas)),
            "tiempo": round(sum(numero(f["tiempo_s"]) for f in filas)),
            "llamadas": int(sum(numero(f["llamadas_modelo"]) for f in filas))}


def _rango(valores: list) -> str:
    return f"{mean(valores):.1f} ({min(valores)}–{max(valores)})" if valores else "—"


def resumen() -> str:
    lineas = ["# Bloque 2 — mediciones en la T4 (generado por medir_bloque2.py)", "",
              "t0 = temperatura 0 (referencia). r1–r3 = temperatura 0,5 con semillas 1, 2, 3: promedio (mínimo–máximo).",
              "Métricas fijadas antes de medir (decision_log.md, 24/11): verificador → invenciones en imposibles; "
              "planificador → aciertos en difíciles.", ""]
    for conjunto in list(CONJUNTOS) + (["ciegas"] if CIEGAS.exists() else []):
        lineas += [f"## Conjunto: {conjunto}", "",
                   "| Versión | Aciertos t0 | Aciertos r1–r3 | Inventadas t0 | Inventadas r1–r3 | Difíciles t0 | "
                   "Difíciles r1–r3 | Posibles t0 | Llamadas t0 | Tokens t0 | Tiempo t0 (s) |",
                   "|---|---|---|---|---|---|---|---|---|---|---|"]
        for nombre in ["libro_cerrado", "camino_fijo"] + list(VERSIONES):
            if nombre in VERSIONES:
                t0 = metricas(RESULTADOS / f"{conjunto}_{nombre}_t0.csv")
                reps = [m for r in ("r1", "r2", "r3") if (m := metricas(RESULTADOS / f"{conjunto}_{nombre}_{r}.csv"))]
            else:
                t0, reps = metricas(RESULTADOS / f"{conjunto}_{nombre}.csv"), []
            if t0 is None:
                continue
            lineas.append(
                f"| {nombre} | {t0['aciertos']}/{t0['n']} | {_rango([m['aciertos'] for m in reps])} | "
                f"{t0['inventadas']}/{t0['n_imposibles']} | {_rango([m['inventadas'] for m in reps])} | "
                f"{t0['dificiles']}/{t0['n_dificiles']} | {_rango([m['dificiles'] for m in reps])} | "
                f"{t0['posibles']}/{t0['n_posibles']} | {t0['llamadas']} | {t0['tokens']} | {t0['tiempo']} |")
        lineas.append("")
    texto = "\n".join(lineas)
    RESULTADOS.mkdir(parents=True, exist_ok=True)
    (RESULTADOS / "resumen.md").write_text(texto + "\n", encoding="utf-8")
    return texto


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--resumen", action="store_true")
    parser.add_argument("--plan", action="store_true")
    argumentos = parser.parse_args()
    if argumentos.plan:
        for i, c in enumerate(corridas(), start=1):
            print(f"{i:2}. {c['conjunto']:8} {c['nombre']}")
        return
    if not argumentos.resumen:
        lista = corridas()
        for i, c in enumerate(lista, start=1):
            print(f"\n##### {i} de {len(lista)}", flush=True)
            correr(c)
            resumen()                     # se actualiza después de cada corrida
    print(resumen())


if __name__ == "__main__":
    main()
