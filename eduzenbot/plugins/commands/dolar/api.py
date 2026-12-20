from collections.abc import Callable
from json import JSONDecodeError

import httpx
import logfire
from bs4 import BeautifulSoup
from bs4.exceptions import ParserRejectedMarkup

GEEKLAB_API = "http://ws.geeklab.com.ar/dolar/get-dolar-json.php"
BNC = "https://www.bna.com.ar/Personas"
BLUELYTICS = "https://api.bluelytics.com.ar/v2/latest"
DOLARAPI = "https://dolarapi.com/v1/dolares"
DOLARAPI_EUR = "https://dolarapi.com/v1/cotizaciones/eur"

# Configure client with proper timeouts
client = httpx.AsyncClient(timeout=httpx.Timeout(10.0, read=15.0))

dolar = "🇺🇸"
euro = "🇪🇺"
real = "🇧🇷"
punch = "👊"


def _extract(data):
    if not data:
        return ""

    values = []
    for text in data.get_text().strip().split("\n"):
        text = text.replace("\n", "").strip()
        if not text:
            continue

        if "Dolar" in text:
            value = f"{dolar} {text.replace('U.S.A', '')}"
        elif "Euro" in text:
            value = f"{euro} {text}"
        elif "Real" in text:
            value = f"{real} {text}"
        elif "/" in text:
            value = text
        else:
            try:
                value = float(text.replace(",", "."))
                value = f"{value:,.2f}"
            except (TypeError, ValueError):
                value = text

        values.append(value)
    return values


def _process_bcn(data: str) -> str:
    soup = BeautifulSoup(data, "html.parser")
    tables = soup.find_all("table", {"class": "table cotizacion"})
    if not tables:
        return "Banco Nación cambió su HTML."

    values = _extract(tables[0])
    head = " ".join(values[:3]).strip()
    dolar = " ".join(values[3:6]).strip()
    euro = " ".join(values[6:9]).strip()
    real = " ".join(values[9:]).strip()

    result = f"{head}\n{dolar}\n{euro}\n{real}\n(*) cotización cada 100 unidades.\n👊 by bna.com.ar"
    return result


def _process_bluelytics(payload: dict) -> str:
    try:
        oficial = payload["oficial"]
        blue = payload["blue"]
        eur = payload["oficial_euro"]
        blue_eur = payload["blue_euro"]

        def fmt(x) -> str:
            try:
                return f"{float(x):,.2f}"
            except (TypeError, ValueError, OverflowError):
                return str(x)

        oficial_venta = float(oficial["value_sell"])  # for brecha
        blue_venta = float(blue["value_sell"])  # for brecha
        brecha = round(((blue_venta / oficial_venta) - 1) * 100, 2)

        text: str = (
            "🏦 Oficial:\n"
            f"💵 Dólar {fmt(oficial['value_buy'])} - {fmt(oficial['value_sell'])}\n"
            f"🇪🇺 Euro {fmt(eur['value_buy'])} - {fmt(eur['value_sell'])}\n"
            "\n🌳 Blue:\n"
            f"💵 Dólar {fmt(blue['value_buy'])} - {fmt(blue['value_sell'])}\n"
            f"🇪🇺 Euro {fmt(blue_eur['value_buy'])} - {fmt(blue_eur['value_sell'])}\n"
            f"📊 Brecha Dólar: {brecha}%"
        )
        return text
    except KeyError:
        logfire.warning("Bluelytics response missing expected keys")
        return ""


async def get_banco_nacion() -> str:
    try:
        response = await client.get(BNC)
        if response.status_code != 200:
            logfire.warning(f"BNC returned HTTP {response.status_code}")
            return "Banco nación no responde 🤷‍♀"

        data = response.text
        return _process_bcn(data)
    except httpx.TimeoutException:
        logfire.warning("BNC request timed out")
        return "Banco nación no responde (timeout) 🤷‍♀"
    except httpx.RequestError as e:
        logfire.exception(f"BNC network error: {e}")
        return "Banco nación no responde (network error) 🤷‍♀"
    except ParserRejectedMarkup:
        logfire.exception("Error getting BNC")

    return "Banco nación no responde 🤷‍♀"


async def get_bluelytics() -> str:
    try:
        response = await client.get(BLUELYTICS)
    except httpx.TimeoutException:
        logfire.warning("Bluelytics request timed out")
        return "Bluelytics no responde (timeout) 🤷‍♀️"
    except httpx.RequestError as e:
        logfire.exception(f"Bluelytics network error: {e}")
        return "Bluelytics no responde (network error) 🤷‍♀️"

    if response.status_code != 200:
        logfire.warning(f"Bluelytics returned HTTP {response.status_code}")
        return "Bluelytics no responde 🤷‍♀️"

    try:
        return _process_bluelytics(response.json())
    except (TypeError, ValueError, OverflowError, ZeroDivisionError):
        logfire.exception("Error parsing Bluelytics data")
        return "Bluelytics no responde 🤷‍♀️"


async def get_dolar_blue_geeklab() -> str:
    try:
        r = await client.get(GEEKLAB_API)
        if r.status_code != 200:
            logfire.error(f"Something went wrong when it gets dollar. Status code: {r.status_code}")
            return ""

        data = r.json()
        logfire.info(f"Geeklab API response: {data}")
        if data and not isinstance(data, dict):
            logfire.error("Geeklab API did not return an object.")
            return "Error obteniendo datos de Geeklab 🤷‍♂️"
        if not data or data.get("libre") is None or data.get("blue") is None:
            logfire.error("Geeklab API returned incomplete data.")
            # Skip user-facing noise; still log the incident.
            return ""

        return f"USD libre {data['libre']} - Blue {data['blue']}\n{punch} by http://ws.geeklab.com.ar"
    except httpx.TimeoutException:
        logfire.warning("Geeklab request timed out")
        return "Geeklab no responde (timeout) 🤷‍♂️"
    except httpx.RequestError as e:
        logfire.exception(f"Geeklab network error: {e}")
        return "Geeklab no responde (network error) 🤷‍♂️"
    except (JSONDecodeError, UnicodeDecodeError) as e:
        logfire.exception(f"Error getting Geeklab data: {e}")
        return "Error obteniendo datos de Geeklab 🤷‍♂️"


class _InvalidDolarRate(ValueError):
    pass


def _format_rate(value) -> str:
    try:
        return f"{float(value):,.2f}"
    except (TypeError, ValueError, OverflowError) as e:
        raise _InvalidDolarRate("Expected a numeric exchange rate") from e


def _process_dolarapi(data: list[dict]) -> str:
    """Process dolarapi.com response and format it nicely."""
    if not data:
        return ""
    if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
        raise _InvalidDolarRate("Expected a list of DolarAPI rate objects")

    # Emoji mapping for different dollar types
    emoji_map = {
        "Blue": "🌳",
        "Bolsa": "💰",
        "Contado con liquidación": "💸",
        "Tarjeta": "💳",
        "Cripto": "₿",
    }

    # Name replacements
    name_map = {
        "Contado con liquidación": "CCL",
    }

    # Grouping order
    group1 = ["Oficial", "Tarjeta", "Mayorista"]
    group2 = ["Bolsa", "Contado con liquidación", "Blue"]
    group3 = ["Cripto"]

    lines = ["💱 Cotizaciones del Dólar:"]

    # Process items by groups
    for group in [group1, group2, group3]:
        group_lines = []
        for item in data:
            nombre = item.get("nombre", "")
            if nombre not in group:
                continue

            compra = item.get("compra")
            venta = item.get("venta")

            if compra is not None and venta is not None:
                compra_fmt = _format_rate(compra)
                venta_fmt = _format_rate(venta)

                # Get custom emoji or default to dolar flag
                emoji = emoji_map.get(nombre, dolar)
                # Get custom name or use original
                display_name = name_map.get(nombre, nombre)

                group_lines.append(f"{emoji} {display_name}: ${compra_fmt} - ${venta_fmt}")

        if group_lines:
            lines.extend(group_lines)
            lines.append("")  # Empty line between groups

    # Remove trailing empty line before footer
    if lines and lines[-1] == "":
        lines.pop()

    lines.append(f"{punch} by dolarapi.com")
    return "\n".join(lines)


async def _fetch_dolarapi[T](url: str, process: Callable[[T], str], label: str) -> str:
    unavailable = f"{label} no responde 🤷‍♀️"
    try:
        response = await client.get(url)
    except httpx.TimeoutException:
        logfire.warning(f"{label} request timed out")
        return f"{label} no responde (timeout) 🤷‍♀️"
    except httpx.RequestError as e:
        logfire.exception(f"{label} network error: {e}")
        return f"{label} no responde (network error) 🤷‍♀️"

    if response.status_code != 200:
        logfire.warning(f"{label} returned HTTP {response.status_code}")
        return unavailable

    try:
        return process(response.json())
    except (JSONDecodeError, UnicodeDecodeError, _InvalidDolarRate):
        logfire.exception(f"Error parsing {label} data")
        return unavailable


async def get_dolarapi() -> str:
    """Fetch dollar rates from dolarapi.com API."""
    return await _fetch_dolarapi(DOLARAPI, _process_dolarapi, "DolarAPI")


def _process_euro_dolarapi(data: dict) -> str:
    """Process dolarapi.com EUR response and format it nicely."""
    if not data or not isinstance(data, dict):
        return ""

    nombre = data.get("nombre", "")
    compra = data.get("compra")
    venta = data.get("venta")

    if compra is None or venta is None:
        return ""

    compra_fmt = _format_rate(compra)
    venta_fmt = _format_rate(venta)

    return f"💱 {euro} {nombre}: ${compra_fmt} - ${venta_fmt}\n{punch} by dolarapi.com"


async def get_euro_dolarapi() -> str:
    """Fetch Euro rates from dolarapi.com API."""
    return await _fetch_dolarapi(DOLARAPI_EUR, _process_euro_dolarapi, "DolarAPI EUR")
