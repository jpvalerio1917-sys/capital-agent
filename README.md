# capital-agent

Agente personal de finanzas en Python. Te ayuda a llevar un plan de
inversión mensual: **70% a GBM (ETF SPYL N, S&P 500 acumulativo) y 30% a
Bitso (bitcoin)**. Habla español, consulta precios en vivo y registra
los aportes que le reportas.

> **Aviso de privacidad:** este repositorio no contiene datos financieros
> reales. Los aportes se guardan en `data/aportes.json`, un archivo local
> que está en `.gitignore` y nunca se sube a GitHub. El archivo
> `data/aportes.json.example` trae solo **números de ejemplo inventados**.

## Qué hace el agente

El agente (Gemini) decide qué herramienta usar según tu pregunta:

| Herramienta | Qué hace |
|---|---|
| `precio_bitcoin()` | Precio actual de 1 BTC en MXN (API pública de Bitso). |
| `precio_spyl()` | Precio actual de 1 título de SPYL N en MXN (Yahoo Finance). |
| `registrar_aporte(monto, plataforma)` | Anota un aporte en GBM o Bitso y calcula cuántos BTC o títulos compraste al precio del momento. |
| `resumen()` | Total aportado, reparto real vs el objetivo 70/30, valor actual de tus posiciones y avance de la meta mensual ($1,000–$1,500 MXN). |

El agente **nunca mueve dinero**: solo registra los aportes que tú le
dices que hiciste.

## Requisitos

- Python 3.10 o más.
- Una clave gratis de la API de Gemini (Google AI Studio).

## Instalación

```bash
git clone https://github.com/jpvalerio1917-sys/capital-agent.git
cd capital-agent
python -m venv .venv
source .venv/bin/activate   # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Conseguir la clave de Gemini (gratis)

1. Entra a https://aistudio.google.com/apikey con tu cuenta de Google.
2. Crea una API key.
3. Expórtala en tu terminal:

```bash
export GEMINI_API_KEY="tu-clave"
```

## Cómo se usa

Chat interactivo:

```bash
python -m capital_agent
```

Una sola pregunta:

```bash
python -m capital_agent "¿cuánto vale 1 bitcoin hoy?"
```

Comandos directos (funcionan **sin clave**, solo usan fuentes públicas):

```bash
python -m capital_agent --precio-btc
python -m capital_agent --precio-spyl
python -m capital_agent --resumen
```

## Preguntas de ejemplo

- "¿Cuánto vale el bitcoin ahorita?"
- "¿Cuánto cuesta un título de SPYL N?"
- "Aporté $1,050 a GBM y $450 a Bitso este mes"
- "¿Cómo va mi plan este mes?"
- "¿Cuánto valen mis bitcoins hoy?"

## Dónde se guardan los aportes

En `data/aportes.json` (local, ignorado por git). Cada registro guarda
fecha, monto, plataforma y cuántos BTC o títulos de SPYL N se compraron
al precio del momento. Para empezar desde cero, solo borra ese archivo.

## Pruebas

```bash
pip install pytest
pytest tests/ -v
```

Las pruebas consultan los precios reales de Bitso y Yahoo Finance y
usan un archivo temporal de aportes; no tocan tus datos ni llaman a
Gemini.

## Estructura

```
capital-agent/
├── capital_agent/
│   ├── __init__.py      # versión del paquete
│   ├── __main__.py      # CLI: chat, pregunta única y comandos directos
│   ├── agent.py         # bucle de Gemini con llamada a herramientas
│   └── tools.py         # precios en vivo, registro de aportes, resumen
├── data/
│   └── aportes.json.example  # ejemplo de formato (números inventados)
├── tests/
│   └── test_smoke.py    # pruebas de humo
├── requirements.txt
├── LICENSE              # MIT
└── README.md
```

## Notas

- El precio de SPYL N se consulta en Yahoo Finance (`SPYLN.MX`). Primero
  se intentó Stooq, pero Stooq bloquea las peticiones automáticas con una
  verificación de JavaScript, así que no es usable sin navegador.
- Precios de referencia verificados el 2026-12-07: 1 BTC ≈ $947,790 MXN
  (Bitso) y 1 título de SPYL N ≈ $355.62 MXN (Yahoo Finance).

## Licencia

MIT. Ver `LICENSE`.
