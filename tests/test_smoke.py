"""Pruebas de humo de capital-agent (sin llamar a Gemini, sin clave).

- Los precios se consultan de verdad contra Bitso y Yahoo Finance.
- registrar_aporte y resumen se prueban con un archivo temporal,
  nunca con los datos reales.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from capital_agent import tools  # noqa: E402


def test_precio_bitcoin_es_numero_en_vivo():
    precio = tools.precio_bitcoin()
    assert isinstance(precio, float)
    assert 100_000 < precio < 5_000_000  # rango razonable en MXN


def test_precio_spyl_es_numero_en_vivo():
    precio = tools.precio_spyl()
    assert isinstance(precio, float)
    assert 50 < precio < 2_000  # rango razonable en MXN por título


def test_registrar_y_resumen(tmp_path, monkeypatch):
    datos = tmp_path / "aportes.json"
    monkeypatch.setenv("CAPITAL_AGENT_DATA", str(datos))

    registro = tools.registrar_aporte(1050, "GBM")
    assert registro["plataforma"] == "GBM"
    assert registro["titulos_spyl"] > 0

    registro_btc = tools.registrar_aporte(450, "Bitso")
    assert registro_btc["plataforma"] == "Bitso"
    assert registro_btc["btc"] > 0

    guardado = json.loads(datos.read_text(encoding="utf-8"))
    assert len(guardado) == 2

    d = tools.resumen_datos()
    assert d["total_aportado"] == 1500.0
    assert d["pct_gbm"] == 70.0
    assert d["pct_bitso"] == 30.0
    assert d["aportado_este_mes"] == 1500.0
    assert d["falta_para_max"] == 0.0
    assert d["valor_actual_total"] > 0

    texto = tools.resumen()
    assert "1,500.00" in texto


def test_resumen_sin_aportes(tmp_path, monkeypatch):
    monkeypatch.setenv("CAPITAL_AGENT_DATA", str(tmp_path / "vacio.json"))
    assert "Aún no hay aportes" in tools.resumen()


def test_registrar_aporte_invalido(tmp_path, monkeypatch):
    monkeypatch.setenv("CAPITAL_AGENT_DATA", str(tmp_path / "aportes.json"))
    with pytest.raises(ValueError):
        tools.registrar_aporte(0, "GBM")
    with pytest.raises(ValueError):
        tools.registrar_aporte(100, "BancoX")


def test_cli_sin_clave_falla_con_mensaje_en_espanol(tmp_path):
    env = dict(os.environ)
    env.pop("GEMINI_API_KEY", None)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parent.parent)
    proc = subprocess.run(
        [sys.executable, "-m", "capital_agent", "¿cuánto vale el bitcoin?"],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
        cwd=str(Path(__file__).resolve().parent.parent),
    )
    assert proc.returncode == 2
    assert "GEMINI_API_KEY" in proc.stderr
    assert "aistudio.google.com" in proc.stderr
