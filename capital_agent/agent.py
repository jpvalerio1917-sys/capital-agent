"""Agente conversacional con Gemini (google-genai) y herramientas locales.

El modelo decide qué herramienta llamar; el bucle ejecuta la herramienta,
le devuelve el resultado y repite hasta que el modelo responde con texto.
La clave de Gemini se lee de la variable de entorno GEMINI_API_KEY.
El import de google.genai es perezoso para que el CLI pueda dar un error
claro en español si falta la librería o la clave, sin romperse al arrancar.
"""

from __future__ import annotations

import os

from . import tools

MODELO = "gemini-2.5-flash"
MAX_PASOS = 6

INSTRUCCION_SISTEMA = """Eres Capital, el agente personal de finanzas de Juan, un estudiante
de 18 años en México. Hablas español, con frases cortas y números claros.

Su plan: aportar $1,000-$1,500 MXN al mes, 70% a GBM (ETF SPYL N, S&P 500
acumulativo) y 30% a Bitso (bitcoin).

Reglas:
- Nunca inventes precios: siempre consulta precio_bitcoin o precio_spyl.
- Nunca muevas dinero ni compres nada: solo registras los aportes que Juan
  te reporta, con registrar_aporte.
- Si Juan te dice que aportó, registra el aporte y confírmalo con el monto,
  la plataforma y cuántos BTC o títulos de SPYL N compró.
- Si no sabes algo, dilo y pregunta. Responde siempre en español.
"""


def _importar_genai():
    """Importa google.genai o explica cómo instalarlo."""
    try:
        from google import genai  # noqa: PLC0415 - import perezoso a propósito
        from google.genai import types  # noqa: PLC0415

        return genai, types
    except ImportError as exc:
        raise RuntimeError(
            "falta la librería google-genai. Instálala con:\n"
            "  pip install -r requirements.txt"
        ) from exc


def crear_cliente():
    """Crea el cliente de Gemini. Falla en español si falta la clave."""
    genai, _ = _importar_genai()
    clave = os.environ.get("GEMINI_API_KEY")
    if not clave:
        raise RuntimeError(
            "falta la variable de entorno GEMINI_API_KEY.\n"
            "Consigue una clave gratis en Google AI Studio "
            "(https://aistudio.google.com/apikey) y luego ejecuta:\n"
            "  export GEMINI_API_KEY='tu-clave'"
        )
    return genai.Client(api_key=clave)


def _declaraciones(types):
    """Declaraciones de las 4 herramientas para Gemini."""
    return [
        types.FunctionDeclaration(
            name="precio_bitcoin",
            description="Precio actual de 1 BTC en MXN según Bitso.",
            parameters=types.Schema(type="OBJECT", properties={}),
        ),
        types.FunctionDeclaration(
            name="precio_spyl",
            description="Precio actual de un título de SPYL N en MXN.",
            parameters=types.Schema(type="OBJECT", properties={}),
        ),
        types.FunctionDeclaration(
            name="registrar_aporte",
            description=(
                "Registra un aporte que Juan reporta haber hecho. "
                "Nunca mueve dinero, solo lo anota."
            ),
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "monto": types.Schema(
                        type="NUMBER", description="Cantidad aportada en MXN."
                    ),
                    "plataforma": types.Schema(
                        type="STRING",
                        description='Plataforma del aporte: "GBM" o "Bitso".',
                        enum=["GBM", "Bitso"],
                    ),
                },
                required=["monto", "plataforma"],
            ),
        ),
        types.FunctionDeclaration(
            name="resumen",
            description=(
                "Resumen del plan: total aportado, reparto real vs el objetivo "
                "70/30, valor actual de las posiciones y avance de la meta mensual."
            ),
            parameters=types.Schema(type="OBJECT", properties={}),
        ),
    ]


def _ejecutar_herramienta(nombre: str, args: dict) -> str:
    """Ejecuta una herramienta local y devuelve su resultado como texto."""
    if nombre == "precio_bitcoin":
        return f"1 BTC cuesta ${tools.precio_bitcoin():,.2f} MXN."
    if nombre == "precio_spyl":
        return f"1 título de SPYL N cuesta ${tools.precio_spyl():,.2f} MXN."
    if nombre == "registrar_aporte":
        registro = tools.registrar_aporte(
            monto=float(args["monto"]), plataforma=str(args["plataforma"])
        )
        detalle = (
            f"{registro['btc']} BTC"
            if registro["plataforma"] == "Bitso"
            else f"{registro['titulos_spyl']} títulos de SPYL N"
        )
        return (
            f"Aporte registrado: ${registro['monto']:,.2f} MXN en "
            f"{registro['plataforma']} el {registro['fecha']} ({detalle})."
        )
    if nombre == "resumen":
        return tools.resumen()
    return f"Herramienta desconocida: {nombre}"


def responder(pregunta: str, cliente=None) -> str:
    """Una pregunta al agente. Devuelve la respuesta en español."""
    genai, types = _importar_genai()
    cliente = cliente or crear_cliente()

    config = types.GenerateContentConfig(
        system_instruction=INSTRUCCION_SISTEMA,
        tools=[types.Tool(function_declarations=_declaraciones(types))],
    )
    contenido = [
        types.Content(role="user", parts=[types.Part.from_text(text=pregunta)])
    ]

    for _ in range(MAX_PASOS):
        respuesta = cliente.models.generate_content(
            model=MODELO, contents=contenido, config=config
        )
        llamadas = list(respuesta.function_calls or [])
        if not llamadas:
            return respuesta.text or "No tengo respuesta para eso por ahora."

        contenido.append(respuesta.candidates[0].content)
        partes_respuesta = []
        for llamada in llamadas:
            try:
                resultado = _ejecutar_herramienta(
                    llamada.name, dict(llamada.args or {})
                )
            except Exception as exc:  # noqa: BLE001 - el error se reporta al modelo
                resultado = f"Error al ejecutar {llamada.name}: {exc}"
            partes_respuesta.append(
                types.Part.from_function_response(
                    name=llamada.name, response={"result": resultado}
                )
            )
        contenido.append(types.Content(role="function", parts=partes_respuesta))

    return "Me quedé dando vueltas con las herramientas; prueba con una pregunta más simple."
