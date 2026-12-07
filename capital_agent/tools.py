"""Herramientas del agente: precios en vivo y registro de aportes.

Fuentes públicas, sin autenticación:
- Bitso: precio de 1 BTC en MXN (API pública v3).
- Yahoo Finance: precio de SPYL N (SPYLN.MX) en MXN.

Los aportes se guardan en un JSON local (data/aportes.json, ignorado por git).
Nunca se guardan datos personales ni claves en el repositorio.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

# Meta mensual en MXN (rango que Juan se propuso).
META_MIN_MENSUAL = 1_000.0
META_MAX_MENSUAL = 1_500.0
# Reparto objetivo: 70% GBM / 30% Bitso.
OBJETIVO_GBM = 0.70
OBJETIVO_BITSO = 0.30

BITSO_TICKER_URL = "https://api.bitso.com/v3/ticker/?book=btc_mxn"
YAHOO_CHART_URL = (
    "https://query1.finance.yahoo.com/v8/finance/chart/SPYLN.MX"
    "?range=1d&interval=1d"
)
YAHOO_CHART_URL_ALT = (
    "https://query2.finance.yahoo.com/v8/finance/chart/SPYLN.MX"
    "?range=1d&interval=1d"
)

_USER_AGENT = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120 Safari/537.36"
    )
}


def _leer_json_url(url: str) -> dict:
    """Hace GET a una URL y devuelve el JSON. Lanza RuntimeError claro si falla."""
    req = urllib.request.Request(url, headers=_USER_AGENT)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"la fuente devolvió HTTP {exc.code} ({url})") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"no se pudo conectar a {url}: {exc.reason}") from exc
    except (ValueError, KeyError) as exc:
        raise RuntimeError(f"la respuesta de {url} no trajo el dato esperado") from exc


def _ruta_datos() -> Path:
    """Ruta del archivo de aportes. Se puede sobreescribir con CAPITAL_AGENT_DATA."""
    if ruta := os.environ.get("CAPITAL_AGENT_DATA"):
        return Path(ruta)
    return Path(__file__).resolve().parent.parent / "data" / "aportes.json"


def precio_bitcoin() -> float:
    """Precio actual de 1 BTC en MXN, según el ticker público de Bitso."""
    datos = _leer_json_url(BITSO_TICKER_URL)
    try:
        return float(datos["payload"]["last"])
    except (KeyError, TypeError, ValueError) as exc:
        raise RuntimeError("Bitso no devolvió el precio (payload.last)") from exc


def precio_spyl() -> float:
    """Precio actual de SPYL N en MXN, según Yahoo Finance (SPYLN.MX).

    Nota: primero se intentó Stooq, pero Stooq bloquea las peticiones
    con una verificación de JavaScript, así que se usa Yahoo Finance,
    que es público y no pide clave.
    """
    ultimo_error: Exception | None = None
    for url in (YAHOO_CHART_URL, YAHOO_CHART_URL_ALT):
        try:
            datos = _leer_json_url(url)
            meta = datos["chart"]["result"][0]["meta"]
            precio = meta.get("regularMarketPrice")
            if precio is None:
                cierres = datos["chart"]["result"][0]["indicators"]["quote"][0]["close"]
                precio = next(c for c in reversed(cierres) if c is not None)
            return float(precio)
        except Exception as exc:  # noqa: BLE001 - se intenta el espejo y luego se reporta
            ultimo_error = exc
    raise RuntimeError(f"Yahoo Finance no devolvió el precio de SPYL N: {ultimo_error}")


def _cargar_aportes() -> list[dict]:
    ruta = _ruta_datos()
    if not ruta.exists():
        return []
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return []
    return datos if isinstance(datos, list) else []


def _guardar_aportes(aportes: list[dict]) -> None:
    ruta = _ruta_datos()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(
        json.dumps(aportes, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def registrar_aporte(monto: float, plataforma: str) -> dict:
    """Registra un aporte que Juan reporta (el agente nunca mueve dinero).

    - monto: cantidad en MXN (debe ser mayor que 0).
    - plataforma: "GBM" o "Bitso" (sin importar mayúsculas/minúsculas).
    - Para Bitso se guarda cuántos BTC se compraron al precio del momento.
    - Para GBM se guarda cuántos títulos de SPYL N se compraron al precio
      del momento.
    Devuelve el registro guardado.
    """
    if monto is None or float(monto) <= 0:
        raise ValueError("el monto debe ser mayor que 0")
    plataforma = str(plataforma).strip().upper()
    if plataforma not in ("GBM", "BITSO"):
        raise ValueError('la plataforma debe ser "GBM" o "Bitso"')
    plataforma = "Bitso" if plataforma == "BITSO" else "GBM"

    registro: dict = {
        "fecha": date.today().isoformat(),
        "monto": float(monto),
        "plataforma": plataforma,
    }
    if plataforma == "Bitso":
        registro["btc"] = round(float(monto) / precio_bitcoin(), 8)
    else:
        registro["titulos_spyl"] = round(float(monto) / precio_spyl(), 4)

    aportes = _cargar_aportes()
    aportes.append(registro)
    _guardar_aportes(aportes)
    return registro


def resumen_datos() -> dict:
    """Calcula el resumen del plan con precios en vivo. Devuelve un dict."""
    aportes = _cargar_aportes()
    hoy = date.today()
    del_mes = [
        a for a in aportes if str(a.get("fecha", "")).startswith(hoy.strftime("%Y-%m"))
    ]

    total = sum(float(a.get("monto", 0)) for a in aportes)
    total_gbm = sum(float(a.get("monto", 0)) for a in aportes if a.get("plataforma") == "GBM")
    total_bitso = sum(
        float(a.get("monto", 0)) for a in aportes if a.get("plataforma") == "Bitso"
    )
    total_mes = sum(float(a.get("monto", 0)) for a in del_mes)

    btc_total = sum(float(a.get("btc", 0)) for a in aportes)
    titulos_total = sum(float(a.get("titulos_spyl", 0)) for a in aportes)

    precio_btc = precio_bitcoin() if btc_total > 0 else None
    precio_spyl_actual = precio_spyl() if titulos_total > 0 else None
    valor_btc = btc_total * precio_btc if precio_btc else 0.0
    valor_gbm = titulos_total * precio_spyl_actual if precio_spyl_actual else 0.0

    return {
        "n_aportes": len(aportes),
        "total_aportado": round(total, 2),
        "total_gbm": round(total_gbm, 2),
        "total_bitso": round(total_bitso, 2),
        "pct_gbm": round(total_gbm / total * 100, 1) if total else 0.0,
        "pct_bitso": round(total_bitso / total * 100, 1) if total else 0.0,
        "objetivo_gbm_pct": int(OBJETIVO_GBM * 100),
        "objetivo_bitso_pct": int(OBJETIVO_BITSO * 100),
        "btc_total": round(btc_total, 8),
        "precio_btc_mxn": precio_btc,
        "valor_btc_mxn": round(valor_btc, 2),
        "titulos_spyl": round(titulos_total, 4),
        "precio_spyl_mxn": precio_spyl_actual,
        "valor_gbm_mxn": round(valor_gbm, 2),
        "valor_actual_total": round(valor_btc + valor_gbm, 2),
        "mes_actual": hoy.strftime("%Y-%m"),
        "aportado_este_mes": round(total_mes, 2),
        "meta_min_mensual": META_MIN_MENSUAL,
        "meta_max_mensual": META_MAX_MENSUAL,
        "falta_para_min": round(max(META_MIN_MENSUAL - total_mes, 0), 2),
        "falta_para_max": round(max(META_MAX_MENSUAL - total_mes, 0), 2),
    }


def resumen() -> str:
    """Resumen en español del plan: totales, reparto vs 70/30, valor actual
    de las posiciones y avance de la meta mensual."""
    d = resumen_datos()
    if d["n_aportes"] == 0:
        return (
            "Aún no hay aportes registrados. Tu meta es de $1,000 a $1,500 MXN "
            "al mes, 70% a GBM (SPYL N) y 30% a Bitso (bitcoin). "
            "Cuando hagas un aporte, dímelo y lo registro."
        )
    lineas = [
        f"Has aportado ${d['total_aportado']:,.2f} MXN en total "
        f"({d['n_aportes']} aportes).",
        f"Reparto real: {d['pct_gbm']}% GBM (${d['total_gbm']:,.2f}) y "
        f"{d['pct_bitso']}% Bitso (${d['total_bitso']:,.2f}). "
        f"El objetivo es {d['objetivo_gbm_pct']}% GBM / {d['objetivo_bitso_pct']}% Bitso.",
    ]
    if d["btc_total"] > 0:
        lineas.append(
            f"Tienes {d['btc_total']} BTC. Con 1 BTC a "
            f"${d['precio_btc_mxn']:,.2f} MXN, tu bitcoin vale hoy "
            f"${d['valor_btc_mxn']:,.2f} MXN."
        )
    if d["titulos_spyl"] > 0:
        lineas.append(
            f"Tienes {d['titulos_spyl']} títulos de SPYL N. Con cada título a "
            f"${d['precio_spyl_mxn']:,.2f} MXN, tu posición en GBM vale hoy "
            f"${d['valor_gbm_mxn']:,.2f} MXN."
        )
    if d["valor_actual_total"] > 0:
        diferencia = d["valor_actual_total"] - d["total_aportado"]
        signo = "+" if diferencia >= 0 else "−"
        lineas.append(
            f"Valor actual de tus posiciones: ${d['valor_actual_total']:,.2f} MXN "
            f"({signo}${abs(diferencia):,.2f} vs lo aportado)."
        )
    lineas.append(
        f"Este mes ({d['mes_actual']}) llevas ${d['aportado_este_mes']:,.2f} MXN. "
        f"Te faltan ${d['falta_para_min']:,.2f} para el mínimo de "
        f"${d['meta_min_mensual']:,.0f} y ${d['falta_para_max']:,.2f} para llegar a "
        f"${d['meta_max_mensual']:,.0f}."
    )
    return " ".join(lineas)
