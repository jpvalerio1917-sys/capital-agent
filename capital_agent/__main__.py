"""CLI de capital-agent.

Uso:
    python -m capital_agent                  # chat interactivo en español
    python -m capital_agent "¿cuánto vale 1 BTC?"
    python -m capital_agent --precio-btc     # precio en vivo, sin usar Gemini
    python -m capital_agent --precio-spyl    # precio en vivo, sin usar Gemini
    python -m capital_agent --resumen        # resumen del plan, sin usar Gemini

Sin GEMINI_API_KEY, el chat explica en español cómo conseguir una clave
gratis y sale sin llamar a Gemini. Los comandos --precio-* y --resumen
funcionan sin clave porque solo usan fuentes públicas.
"""

from __future__ import annotations

import argparse
import sys

from . import __version__, tools


def _error_sin_clave(exc: Exception) -> int:
    print(f"\nNo puedo arrancar el chat: {exc}\n", file=sys.stderr)
    print(
        "Cómo conseguir una clave gratis:\n"
        "  1. Entra a https://aistudio.google.com/apikey\n"
        "  2. Crea una API key (cuenta de Google, plan gratuito).\n"
        "  3. Ejecuta: export GEMINI_API_KEY='tu-clave'\n"
        "  4. Vuelve a correr: python -m capital_agent\n",
        file=sys.stderr,
    )
    return 2


def _comando_directo(args: argparse.Namespace) -> int | None:
    """Comandos que no necesitan Gemini. Devuelve None si no se pidió ninguno."""
    try:
        if args.precio_btc:
            print(f"1 BTC = ${tools.precio_bitcoin():,.2f} MXN (Bitso, en vivo).")
            return 0
        if args.precio_spyl:
            print(f"1 título de SPYL N = ${tools.precio_spyl():,.2f} MXN (en vivo).")
            return 0
        if args.resumen:
            print(tools.resumen())
            return 0
    except RuntimeError as exc:
        print(f"No pude consultar el precio: {exc}", file=sys.stderr)
        return 1
    return None


def _chat_interactivo(responder) -> int:
    print("Capital, tu agente de finanzas. Escribe 'salir' para terminar.\n")
    while True:
        try:
            pregunta = input("Tú: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nHasta luego.")
            return 0
        if not pregunta:
            continue
        if pregunta.lower() in ("salir", "exit", "quit"):
            print("Hasta luego.")
            return 0
        try:
            print(f"\nCapital: {responder(pregunta)}\n")
        except Exception as exc:  # noqa: BLE001 - el chat no debe caerse
            print(f"\nAlgo falló: {exc}\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="capital-agent",
        description="Agente personal de finanzas: plan GBM 70% / Bitso 30%.",
    )
    parser.add_argument("pregunta", nargs="?", help="una pregunta para el agente")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--precio-btc", action="store_true", help="precio de 1 BTC en MXN")
    parser.add_argument("--precio-spyl", action="store_true", help="precio de SPYL N en MXN")
    parser.add_argument("--resumen", action="store_true", help="resumen del plan")
    args = parser.parse_args(argv)

    if (salida := _comando_directo(args)) is not None:
        return salida

    # El chat sí necesita Gemini: se importa aquí para que los comandos
    # directos y el mensaje de error funcionen sin la librería instalada.
    try:
        from .agent import responder  # noqa: PLC0415 - import perezoso a propósito
    except RuntimeError as exc:
        return _error_sin_clave(exc)

    try:
        if args.pregunta:
            print(responder(args.pregunta))
            return 0
        return _chat_interactivo(responder)
    except RuntimeError as exc:
        return _error_sin_clave(exc)


if __name__ == "__main__":
    raise SystemExit(main())
