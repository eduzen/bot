# eduzenbot/plugins/commands/btc/api.py
from collections.abc import Callable
from json import JSONDecodeError

import httpx
import logfire

COIN_BIN = "https://coinbin.org/btc"
COIN_DESK = "https://api.coindesk.com/v1/bpi/currentprice.json"
ETH = "https://min-api.cryptocompare.com/data/price?fsym=ETH&tsyms=USD,EUR"
DOGECOIN = "https://sochain.com//api/v2/get_price/DOGE/USD"

COINGECKO_URL = (
    "https://api.coingecko.com/api/v3/simple/price"
    "?ids=bitcoin,ethereum,solana,cardano,decentraland,kava,kusama&vs_currencies=usd"
)


client = httpx.AsyncClient()


async def fetch_and_process(url: str, process_func: Callable[[httpx.Response], str]) -> str:
    try:
        response = await client.get(url)
        if response.status_code == 200:
            return process_func(response)
        logfire.error(f"Status code: {response.status_code}")
    except httpx.HTTPError as exc:
        logfire.exception("HTTP Error fetching coin data", extra={"url": url, "error": str(exc)})

    return "Perdón! No hay ninguna api disponible!"


def process_coindesk(response: httpx.Response) -> str:
    data = response.json()
    if not data:
        logfire.error("Something went wrong when it gets dollar. No data!")
        return "Perdón! La api coindesk.com no está disponible!"

    usd_price = float(data["bpi"]["USD"]["rate"].replace(",", ""))
    eur_price = float(data["bpi"]["EUR"]["rate"].replace(",", ""))

    return f"₿ 1 btc == USD {usd_price:,.2f} 💵 | EUR {eur_price:,.2f} 🇪🇺 \n By coindesk.org"


def process_eth(response: httpx.Response) -> str:
    try:
        data = response.json()
        return f"⧫ 1 eth == USD {round(data['USD'], 2)} 💵 | EUR {round(data['EUR'], 2)} 🇪🇺"
    except (JSONDecodeError, UnicodeDecodeError, KeyError, TypeError, OverflowError):
        logfire.exception("No pudimos conseguir eth")
        return "Perdón! No hay ninguna api disponible!"


def process_dogecoin(response: httpx.Response) -> str:
    try:
        data = response.json()
        price = round(float(data["data"]["prices"][0]["price"]), 2)
        return f"🐶 1 dogecoin == USD {price} 💵"
    except (UnicodeDecodeError, KeyError, IndexError, TypeError, ValueError, OverflowError):
        logfire.exception("No pudimos conseguir dogecoin")
        return "Perdón! No hay ninguna api disponible!"


def process_all(response: httpx.Response) -> str:
    try:
        data = response.json()

        coins = (
            ("bitcoin", "btc", "₿"),
            ("ethereum", "eth", "⧫"),
            ("solana", "sol", "☀️"),
            ("cardano", "ada", "🧚‍♀️"),
        )
        lines = []
        for coin, ticker, symbol in coins:
            price = round(float(data[coin]["usd"]), 2)
            line = f"{symbol} 1 {ticker} == USD {price} 💵"
            logfire.debug(f"{ticker}: {line}")
            lines.append(line)

        return "\n".join(lines)
    except (UnicodeDecodeError, KeyError, TypeError, ValueError, OverflowError):
        logfire.exception("No pudimos conseguir coin prices")

    return "Perdón! No hay ninguna api disponible!"


async def get_eth() -> str:
    return await fetch_and_process(ETH, process_eth)


async def get_btc() -> str:
    return await fetch_and_process(COIN_DESK, process_coindesk)


async def get_dogecoin() -> str:
    return await fetch_and_process(DOGECOIN, process_dogecoin)


async def get_all() -> str:
    return await fetch_and_process(COINGECKO_URL, process_all)
