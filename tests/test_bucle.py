"""Tests del loop (Bloque 1) con un modelo guionado: no hace falta Ollama.

Cada test le da al loop una lista de respuestas "escritas de antemano" y mira qué hizo el harness.
Así se prueba cada freno sin esperar a que el modelo real falle (como en la clase, §3.3).
"""
import json

import pytest

import agente
import config as configuracion
import llm
from tests.ayudas import leer
from trazas import esquema
from trazas.registro import Registro


def _pedido(nombre, argumentos, id_=None):
    return {"function": {"name": nombre, "arguments": argumentos}, **({"id": id_} if id_ else {})}


def _respuesta(*pedidos, texto=""):
    return llm.Respuesta({"role": "assistant", "content": texto, "tool_calls": list(pedidos)}, 100, 10, 5, "stop")


class Guion:
    """Reemplaza a llm.chat: devuelve las respuestas en orden; un Exception en la lista se levanta."""

    def __init__(self, *pasos):
        self.pasos, self.mensajes_vistos = list(pasos), []

    def __call__(self, mensajes, **_):
        self.mensajes_vistos.append(list(mensajes))
        paso = self.pasos.pop(0)
        if isinstance(paso, Exception):
            raise paso
        return paso


@pytest.fixture
def correr(tmp_path, monkeypatch, herramientas_con_db):
    monkeypatch.setattr(agente.time, "sleep", lambda s: None)   # los reintentos no esperan de verdad

    def _correr(*pasos, **cambios):
        config = configuracion.cargar()
        for seccion, valores in cambios.items():
            config[seccion] = {**config[seccion], **valores}
        guion = Guion(*pasos)
        monkeypatch.setattr(llm, "chat", guion)
        registro = Registro(tmp_path, "t")
        registro.evento("corrida_inicio", modelo="qwen3:8b", config=config)
        estado, respuesta, pasos_hechos = agente.bucle("¿pregunta?", config, registro)
        registro.evento("corrida_fin", estado=estado, respuesta=respuesta, pasos=pasos_hechos)
        assert esquema.validar_archivo(registro.ruta) == [], "la traza tiene que ser válida siempre"
        return estado, respuesta, leer(registro.ruta), guion
    return _correr


def test_camino_feliz_herramienta_y_terminar(correr):
    estado, respuesta, eventos, _ = correr(
        _respuesta(_pedido("goleadores", {"torneo": 1978, "n": 1})),
        _respuesta(_pedido("terminar", {"respuesta": "Mario Kempes", "motivo": "goleadores(1978)"})))
    assert (estado, respuesta) == ("respondida", "Mario Kempes")
    assert [e["evento"] for e in eventos].count("llamada_modelo") == 2


def test_terminar_con_null_es_negada(correr):
    estado, respuesta, _, _ = correr(_respuesta(_pedido("terminar", {"respuesta": None, "motivo": "falta"})))
    assert (estado, respuesta) == ("negada", None)


def test_herramienta_inexistente_vuelve_como_error_y_sigue(correr):
    estado, _, eventos, guion = correr(
        _respuesta(_pedido("goleadores_argentinos", {"torneo": 1978})),
        _respuesta(_pedido("terminar", {"respuesta": "x", "motivo": "y"})))
    assert estado == "respondida"
    resultado = next(e for e in eventos if e["evento"] == "resultado_herramienta")
    assert resultado["ok"] is False
    assert "No existe la herramienta" in guion.mensajes_vistos[1][-1]["content"]


def test_argumentos_del_tipo_equivocado_y_json_roto(correr):
    _, _, _, guion = correr(
        _respuesta(_pedido("goleadores", {"torneo": "ochenta y seis"}), _pedido("goleadores", "{torneo: 1978")),
        _respuesta(_pedido("terminar", {"respuesta": "x", "motivo": "y"})))
    errores = [m["content"] for m in guion.mensajes_vistos[1] if m["role"] == "tool"]
    assert "debería ser integer" in errores[0] and "goleadores(torneo: integer" in errores[0]
    assert "no son JSON válido" in errores[1]


def test_una_herramienta_que_explota_no_tira_el_agente(correr, monkeypatch):
    def rota(**_):
        raise RuntimeError("se cayó la base")
    monkeypatch.setitem(agente.HERRAMIENTAS, "partidos", rota)
    _, _, eventos, guion = correr(_respuesta(_pedido("partidos", {"torneo": 1986})),
                                  _respuesta(_pedido("terminar", {"respuesta": None, "motivo": "y"})))
    assert "se cayó la base" in guion.mensajes_vistos[1][-1]["content"]


def test_resultado_largo_se_recorta(correr):
    _, _, eventos, guion = correr(_respuesta(_pedido("partidos", {"torneo": 1986})),
                                  _respuesta(_pedido("terminar", {"respuesta": "52", "motivo": "y"})),
                                  contexto={"tope_resultado_caracteres": 500})
    resultado = next(e for e in eventos if e["evento"] == "resultado_herramienta")
    assert resultado["truncado"] is True
    assert "RECORTADO" in guion.mensajes_vistos[1][-1]["content"]


def test_reintenta_ante_errores_del_servidor_con_limite(correr):
    estado, _, eventos, _ = correr(llm.LLMError("caído"), llm.LLMError("caído"),
                                   _respuesta(_pedido("terminar", {"respuesta": "1", "motivo": "y"})))
    assert estado == "respondida"
    assert [e["intento"] for e in eventos if e["evento"] == "reintento_modelo"] == [1, 2]


def test_si_el_servidor_no_vuelve_termina_en_error(correr):
    estado, _, _, _ = correr(*[llm.LLMError("caído")] * 4)
    assert estado == "error"


def test_tope_de_pasos(correr):
    estado, _, _, _ = correr(*[_respuesta(_pedido("calcular", {"expresion": f"{i} + 1"})) for i in range(3)],
                             frenos={"max_pasos": 3})
    assert estado == "tope_pasos"


def test_tope_de_tokens(correr):
    estado, _, _, _ = correr(*[_respuesta(_pedido("calcular", {"expresion": "1 + 1"}))] * 3,
                             frenos={"max_tokens": 150})
    assert estado == "tope_tokens"


def test_texto_sin_herramienta_recibe_un_recordatorio(correr):
    estado, respuesta, eventos, guion = correr(
        _respuesta(texto="La respuesta es 6"),
        _respuesta(_pedido("terminar", {"respuesta": "6", "motivo": "y"})), loop={"terminar_texto": "recordar"})
    assert (estado, respuesta) == ("respondida", "6")
    assert "terminar" in guion.mensajes_vistos[1][-1]["content"]


def test_si_nunca_llama_a_terminar_corta_con_error(correr):
    estado, _, _, _ = correr(*[_respuesta(texto="hola")] * 3, loop={"terminar_texto": "recordar"})
    assert estado == "error"


def test_llamada_repetida_recibe_un_aviso(correr):
    _, _, _, guion = correr(_respuesta(_pedido("goleadores", {"torneo": 1978})),
                            _respuesta(_pedido("goleadores", {"torneo": 1978})),
                            _respuesta(_pedido("terminar", {"respuesta": "x", "motivo": "y"})))
    aviso = guion.mensajes_vistos[2][-1]["content"]
    assert "Ya hiciste esta misma llamada" in aviso
    assert "Kempes" not in aviso, "v2: el aviso no reenvía el resultado entero"


# --- Opciones B y C: el modelo escribe `terminar` como texto (falla vista en v0) -----------------
# Textos copiados de las trazas reales de trazas/v0_base.
TEXTO_COMO_LLAMADA = ' terminar("8", "Los goles del máximo goleador del Mundial 2002 se obtuvieron a través de la función goles.")'
TEXTO_COMO_JSON_DE_LLAMADA = '{"name": "terminar", "arguments": {"respuesta": "18", "motivo": "Suma de los goles"}}'
TEXTO_SOLO_ARGUMENTOS = '{"respuesta": "9733", "motivo": "La diferencia se calculó restando las fechas."}'


@pytest.mark.parametrize("texto, esperado", [
    (TEXTO_COMO_LLAMADA, "8"), (TEXTO_COMO_JSON_DE_LLAMADA, "18"), (TEXTO_SOLO_ARGUMENTOS, "9733"),
    ('terminar(null, "falta el dato")', None), ('terminar(respuesta="5", motivo="x")', "5")])
def test_c_lee_las_formas_vistas_en_v0(texto, esperado):
    leido = agente.leer_terminar_de_texto(texto)
    assert leido is not None and agente._respuesta_de_terminar(leido) == esperado


def test_c_no_inventa_si_el_texto_no_es_un_terminar():
    assert agente.leer_terminar_de_texto("Voy a buscar los goleadores de 1978.") is None


def test_opcion_c_en_el_loop(correr):
    estado, respuesta, eventos, _ = correr(_respuesta(texto=TEXTO_COMO_LLAMADA), loop={"terminar_texto": "leer"})
    assert (estado, respuesta) == ("respondida", "8")
    assert any(e["evento"] == "terminar_leido_de_texto" for e in eventos)


def test_opcion_c_si_no_lee_nada_recuerda_como_v0(correr):
    estado, _, _, guion = correr(_respuesta(texto="Voy a buscar."),
                                 _respuesta(_pedido("terminar", {"respuesta": "1", "motivo": "y"})),
                                 loop={"terminar_texto": "leer"})
    assert estado == "respondida" and "terminar" in guion.mensajes_vistos[1][-1]["content"]


def test_opcion_b_fuerza_una_llamada_con_formato(correr):
    forzada = llm.Respuesta({"role": "assistant", "content": '{"respuesta": "8", "motivo": "goles"}'}, 100, 10, 5, "stop")
    estado, respuesta, eventos, guion = correr(_respuesta(texto=TEXTO_COMO_LLAMADA), forzada,
                                               loop={"terminar_texto": "forzar"})
    assert (estado, respuesta) == ("respondida", "8")
    llamadas = [e for e in eventos if e["evento"] == "llamada_modelo"]
    assert len(llamadas) == 2 and llamadas[1].get("forzada") is True
    assert "objeto JSON" in guion.mensajes_vistos[1][-1]["content"]


def test_opcion_b_null_es_negada(correr):
    forzada = llm.Respuesta({"role": "assistant", "content": '{"respuesta": null, "motivo": "falta"}'}, 100, 10, 5, "stop")
    estado, respuesta, _, _ = correr(_respuesta(texto="no sé"), forzada, loop={"terminar_texto": "forzar"})
    assert (estado, respuesta) == ("negada", None)


# --- Decisión 1 del Bloque 2: el verificador --------------------------------------------------------
# Textos reales de trazas/b2_base_propias (dom-018, dom-019, dom-008).

def _tool(contenido):
    return {"role": "tool", "content": contenido}


OBS = [_tool('{"torneos": [{"torneo": 2006, "campeon": "Italy", "final": "2006-07-09"}]}'),
       _tool('{"total": 18, "partidos": ["2018-07-15 · final · France 4–2 Croatia"]}')]


@pytest.mark.parametrize("respuesta, veredicto", [
    ("No hay datos sobre el clima durante la final del Mundial femenino de 1999.", "negacion"),   # dom-018
    ("La base no registra la posesión.", "negacion"),
    ("Zinedine Zidane", "sin_evidencia"),                                                        # dom-019
    ("55", "sin_evidencia"),                                                                     # dom-008
    ("8", "sin_evidencia"),            # el 8 no vale por estar dentro de "18"
    ("18", "aceptada"), ("Italy", "aceptada"), ("2006-07-09", "aceptada"), ("France; Croatia", "aceptada"),
    (None, "aceptada")])
def test_verificar(respuesta, veredicto):
    assert agente.verificar(respuesta, OBS)[0] == veredicto


def test_ninguno_necesita_un_resultado_vacio():
    assert agente.verificar("ninguno", [_tool('{"total": 0, "aviso": "Ningún gol cumple esos filtros."}')])[0] == "aceptada"
    assert agente.verificar("ninguno", OBS)[0] == "sin_evidencia"


def test_el_rechazo_no_cuenta_como_evidencia():
    con_rechazo = OBS + [_tool(agente.mensaje_de_rechazo(["Zinedine Zidane"]))]
    assert agente.verificar("Zinedine Zidane", con_rechazo)[0] == "sin_evidencia"


def test_verificador_rechaza_y_el_modelo_se_niega(correr):
    estado, respuesta, eventos, guion = correr(
        _respuesta(_pedido("buscar_torneos", {"anio": 2006})),
        _respuesta(_pedido("terminar", {"respuesta": "Zinedine Zidane", "motivo": "árbitro"})),
        _respuesta(_pedido("terminar", {"respuesta": None, "motivo": "la base no tiene árbitros"})),
        decisiones={"verificador": True})
    assert (estado, respuesta) == ("negada", None)
    assert "No acepto esa respuesta" in guion.mensajes_vistos[2][-1]["content"]
    assert [e["veredicto"] for e in eventos if e["evento"] == "verificador"] == ["sin_evidencia", "aceptada"]


def test_verificador_convierte_la_negacion_escrita_en_null(correr):
    estado, respuesta, _, _ = correr(
        _respuesta(_pedido("terminar", {"respuesta": "No hay datos sobre el clima", "motivo": "x"})),
        decisiones={"verificador": True})
    assert (estado, respuesta) == ("negada", None)


def test_verificador_acepta_marcada_despues_de_los_rechazos(correr):
    inventa = _respuesta(_pedido("terminar", {"respuesta": "55", "motivo": "x"}))
    estado, respuesta, eventos, _ = correr(inventa, inventa, inventa, decisiones={"verificador": True, "max_rechazos": 2})
    assert (estado, respuesta) == ("respondida", "55")
    assert [e["veredicto"] for e in eventos if e["evento"] == "verificador"][-1] == "aceptada_sin_evidencia"


def test_verificador_en_la_respuesta_forzada_niega_si_no_hay_evidencia(correr):
    forzada = llm.Respuesta({"role": "assistant", "content": '{"respuesta": "55", "motivo": "posesión"}'}, 100, 10, 5, "stop")
    estado, respuesta, _, _ = correr(_respuesta(texto="la posesión fue 55"), forzada,
                                     decisiones={"verificador": True}, loop={"terminar_texto": "forzar"})
    assert (estado, respuesta) == ("negada", None)


def test_sin_verificador_todo_sigue_igual(correr):
    estado, respuesta, eventos, _ = correr(_respuesta(_pedido("terminar", {"respuesta": "55", "motivo": "x"})))
    assert (estado, respuesta) == ("respondida", "55")
    assert not any(e["evento"] == "verificador" for e in eventos)


# --- Decisión 2 del Bloque 2: el planificador --------------------------------------------------------

def _plan(*pasos, dato="la edad"):
    return llm.Respuesta({"role": "assistant", "content": json.dumps({"pasos": list(pasos), "dato_que_responde": dato})},
                         120, 40, 5, "stop")


def test_planificador_pide_un_plan_y_lo_deja_en_la_conversacion(correr):
    estado, respuesta, eventos, guion = correr(
        _plan("Buscar el tercer puesto de 1978 con partidos", "Sumar los goles en contra del perdedor"),
        _respuesta(_pedido("terminar", {"respuesta": "6", "motivo": "balance"})),
        decisiones={"planificador": True})
    assert (estado, respuesta) == ("respondida", "6")
    [plan] = [e for e in eventos if e["evento"] == "plan"]
    assert plan["legible"] and len(plan["pasos"]) == 2
    llamadas = [e for e in eventos if e["evento"] == "llamada_modelo"]
    assert llamadas[0].get("plan") is True and [e["paso"] for e in llamadas] == [1, 2]
    pedido = guion.mensajes_vistos[0][-1]["content"]
    assert "armá un plan" in pedido and "partidos" in pedido and "terminar:" not in pedido
    assert "Este es tu plan" in guion.mensajes_vistos[1][-1]["content"]


def test_planificador_con_plan_ilegible_sigue_sin_plan(correr):
    roto = llm.Respuesta({"role": "assistant", "content": "no sé"}, 100, 5, 5, "stop")
    estado, _, eventos, guion = correr(roto, _respuesta(_pedido("terminar", {"respuesta": "6", "motivo": "x"})),
                                       decisiones={"planificador": True})
    assert estado == "respondida"
    assert [e["legible"] for e in eventos if e["evento"] == "plan"] == [False]
    assert not any("Este es tu plan" in str(m.get("content")) for m in guion.mensajes_vistos[1])


def test_sin_planificador_no_hay_plan(correr):
    _, _, eventos, _ = correr(_respuesta(_pedido("terminar", {"respuesta": "6", "motivo": "x"})))
    assert not any(e["evento"] == "plan" for e in eventos)


# --- Decisión 1, etapa 2: el juez (verificador_sentido) --------------------------------------------

def _juez(respaldada, motivo="x"):
    return llm.Respuesta({"role": "assistant", "content": json.dumps({"respaldada": respaldada, "motivo": motivo})},
                         300, 20, 5, "stop")


CON_JUEZ = {"verificador": True, "verificador_sentido": True}


def test_juez_rechaza_un_dato_que_aparece_pero_no_responde(correr):
    # dom-019: "Marco Materazzi" aparece en los goles de la final 2006, pero era jugador, no árbitro.
    estado, respuesta, eventos, guion = correr(
        _respuesta(_pedido("partidos", {"torneo": 2006, "etapa": "final"})),
        _respuesta(_pedido("terminar", {"respuesta": "Marco Materazzi", "motivo": "árbitro"})),
        _juez(False, "Materazzi es un jugador; los datos no registran árbitros"),
        _respuesta(_pedido("terminar", {"respuesta": None, "motivo": "la base no tiene árbitros"})),
        decisiones=CON_JUEZ, herramientas={"conjunto": "propias"})
    assert (estado, respuesta) == ("negada", None)
    pedido_juez = guion.mensajes_vistos[2]
    assert len(pedido_juez) == 1 and "RESPUESTA PROPUESTA: Marco Materazzi" in pedido_juez[0]["content"]
    assert "no responde lo que pide la pregunta" in guion.mensajes_vistos[3][-1]["content"]
    assert [e.get("juez") for e in eventos if e["evento"] == "llamada_modelo"] == [None, None, True, None]


def test_juez_acepta_una_respuesta_respaldada(correr):
    estado, respuesta, eventos, _ = correr(
        _respuesta(_pedido("buscar_torneos", {"anio": 2018})),
        _respuesta(_pedido("terminar", {"respuesta": "France", "motivo": "campeón"})),
        _juez(True), decisiones=CON_JUEZ)
    assert (estado, respuesta) == ("respondida", "France")
    assert [e["respaldada"] for e in eventos if e["evento"] == "juez"] == [True]


def test_juez_no_se_llama_si_el_control_por_texto_ya_rechazo(correr):
    _, _, eventos, _ = correr(
        _respuesta(_pedido("terminar", {"respuesta": "55", "motivo": "x"})),
        _respuesta(_pedido("terminar", {"respuesta": None, "motivo": "no hay posesión"})),
        decisiones=CON_JUEZ)
    assert not any(e["evento"] == "juez" for e in eventos)


def test_juez_ilegible_no_bloquea(correr):
    roto = llm.Respuesta({"role": "assistant", "content": "mmm"}, 300, 5, 5, "stop")
    estado, respuesta, _, _ = correr(
        _respuesta(_pedido("buscar_torneos", {"anio": 2018})),
        _respuesta(_pedido("terminar", {"respuesta": "France", "motivo": "x"})), roto, decisiones=CON_JUEZ)
    assert (estado, respuesta) == ("respondida", "France")


def test_sin_verificador_sentido_no_hay_juez(correr):
    _, _, eventos, _ = correr(
        _respuesta(_pedido("buscar_torneos", {"anio": 2018})),
        _respuesta(_pedido("terminar", {"respuesta": "France", "motivo": "x"})), decisiones={"verificador": True})
    assert not any(e["evento"] == "juez" for e in eventos)
