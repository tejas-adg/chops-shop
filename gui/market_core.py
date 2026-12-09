"""Chop's Shop USD panel. Call refresh() on a worker; rows() never does I/O."""
from __future__ import annotations
import calendar
import json
import math
import os
import re
import tempfile
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode, quote
from urllib.error import HTTPError
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen

UTC = timezone.utc
DAY = timedelta(days=1)
CRYPTO = ("BTC-USD", "SOL-USD", "ETH-USD")
# Equity adapter must offer label, ticker(symbol) and history(symbol, start, end).
# Supply only the requested symbols and a real USD equities data provider.
STOCK_SYMBOLS: tuple[str, ...] = tuple(dict.fromkeys(
    symbol for raw in os.environ.get("CHOP_STOCK_SYMBOLS","").split(",")
    if re.fullmatch(r"[A-Z0-9.^=+-]{1,16}", symbol := raw.strip().upper())
))[:36]
STOCK_PROVIDER = None
RANGES = ("1M", "YTD", "6M")
CYCLE_SECONDS = 12
QUOTE_EVERY = 75
QUOTE_STALE = 240
HISTORY_EVERY = 1800
WIDTH = 46
PLOT_WIDTH = 41
PLOT_HEIGHT = 3
HEAD = "#FFE09B"
LABELS = ("#FFE49D", "#FFC0B1", "#C8AAFF")
MUTED = "#ADA2CC"
PLOT = ("#F6BE71", "#F290AA", "#B592F6")
BASE = "https://api.exchange.coinbase.com/products/"
CACHE_FILE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "chop-shop-gui" / "markets-usd-v2.json"
_LOCK = threading.Lock()
_REFRESHING = threading.Lock()
_due_quote = 0.0
_due_history = 0.0


def _as_utc(now=None):
    if now is None:
        return datetime.now(UTC)
    if isinstance(now, datetime):
        return now.astimezone(UTC) if now.tzinfo else now.replace(tzinfo=UTC)
    if isinstance(now, date):
        return datetime.combine(now, datetime.min.time(), UTC)
    return datetime.fromtimestamp(float(now), UTC)


def _ranges(today):
    year, month = divmod(today.year * 12 + today.month - 1 - 6, 12)
    month += 1
    half = today.replace(year=year, month=month, day=min(today.day, calendar.monthrange(year, month)[1]))
    return {"1M": today - timedelta(days=30), "YTD": today.replace(month=1, day=1), "6M": half}


def _price(value):
    val = float(value)
    if not math.isfinite(val) or val <= 0:
        raise ValueError("invalid market price")
    return val


def display_name(value):
    """Normalize optional provider metadata without assuming a field is present."""
    if not isinstance(value, str):
        return ""
    clean = "".join(c if c.isprintable() else " " for c in value[:256])
    return " ".join(clean.split())[:80].rstrip()


def _stamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def _request(symbol, endpoint, query=None):
    if symbol not in CRYPTO:
        raise ValueError("unexpected Coinbase product")
    url = BASE + symbol + "/" + endpoint
    if query:
        url += "?" + urlencode(query)
    req = Request(url, headers={"Accept": "application/json", "Cache-Control": "no-cache", "User-Agent": "ChopsShop/1.0 market-display"})
    with urlopen(req, timeout=7) as response:
        raw = response.read(256_001)
    if len(raw) > 256_000:
        raise ValueError("unexpected market response size")
    return json.loads(raw)


class CoinbaseExchange:
    """https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles"""
    label = "Coinbase Exchange"

    @staticmethod
    def ticker(symbol):
        body = _request(symbol, "ticker")
        return {"price": _price(body["price"]), "time": _stamp(body["time"]).isoformat()}

    @staticmethod
    def history(symbol, start, end):
        result = {}
        left = start
        while left < end:
            right = min(end, left + timedelta(days=240))
            raw = _request(symbol, "candles", {
                "granularity": 86400,
                "start": left.isoformat() + "T00:00:00Z",
                "end": right.isoformat() + "T00:00:00Z",
            })
            if not isinstance(raw, list):
                raise ValueError("unexpected Coinbase candle shape")
            for row in raw:
                if not isinstance(row, list) or len(row) < 5:
                    continue
                bucket = datetime.fromtimestamp(int(row[0]), UTC).date()
                if left <= bucket < right:
                    result[bucket.isoformat()] = _price(row[4])
            left = right
        return result


class YahooCharts:
    """Private display; query periodically, respect HTTP backoff, never trade."""
    label = "Yahoo Finance"
    results = {}
    next_request = {}
    global_retry = 0.0

    @classmethod
    def chart(cls, symbol):
        if symbol not in STOCK_SYMBOLS:
            raise ValueError("unexpected stock symbol")
        tick = time.monotonic()
        if tick >= cls.next_request.get(symbol, 0.0) and tick >= cls.global_retry:
            url = "https://query1.finance.yahoo.com/v8/finance/chart/" + quote(symbol,safe="") + "?range=1y&interval=1d"
            request = Request(url, headers={"User-Agent":"Mozilla/5.0", "Accept":"application/json"})
            try:
                with urlopen(request,timeout=7) as response:
                    raw=response.read(262145)
                if len(raw)>262144: raise ValueError("unexpected equity chart size")
                packet=json.loads(raw)["chart"]["result"][0]
                meta=packet["meta"]
                if meta.get("currency")!="USD" or meta.get("symbol")!=symbol:
                    raise ValueError("wrong product or currency")
                cls.results[symbol]=(tick,datetime.now(UTC),packet)
                cls.next_request[symbol]=tick+900
            except HTTPError as e:
                if e.code in (429,503):
                    retry=e.headers.get("Retry-After","")
                    pause=int(retry) if retry.isdigit() else 900
                    cls.global_retry=tick+max(300,pause)
                else:
                    cls.next_request[symbol]=tick+900
                if symbol not in cls.results: raise
            except (OSError,TypeError,ValueError,KeyError,IndexError):
                cls.next_request[symbol]=tick+300
                if symbol not in cls.results: raise
        if symbol not in cls.results:
            raise OSError("source cooling down")
        return cls.results[symbol]

    @classmethod
    def ticker(cls, symbol):
        _,fetched,packet=cls.chart(symbol)
        m=packet["meta"]
        when=datetime.fromtimestamp(int(m["regularMarketTime"]),UTC)
        result = {"price":_price(m["regularMarketPrice"]),"time":when.isoformat(),"fetched":fetched.isoformat()}
        label = display_name(m.get("shortName")) or display_name(m.get("longName"))
        if label:
            result["name"] = label
        return result

    @classmethod
    def history(cls, symbol, start, end):
        _,_,packet=cls.chart(symbol)
        tz=ZoneInfo("America/New_York")
        out={}
        closes=packet["indicators"]["quote"][0]["close"]
        for stamp,price in zip(packet["timestamp"],closes):
            d=datetime.fromtimestamp(int(stamp),tz).date()
            if price is not None and start <= d < end:
                out[d.isoformat()]=_price(price)
        if not out: raise ValueError("empty history")
        return out

STOCK_PROVIDER = YahooCharts




def _registry():
    pairs = [(symbol, CoinbaseExchange) for symbol in CRYPTO]
    if STOCK_PROVIDER:
        pairs.extend((symbol, STOCK_PROVIDER) for symbol in STOCK_SYMBOLS)
    return pairs


def _load():
    try:
        data = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        if data.get("version") != 1:
            return {}
        today = _as_utc().date()
        start = min(_ranges(today).values())
        result = {}
        for symbol, source in _registry():
            entry = data.get("symbols", {}).get(symbol)
            if not entry or entry.get("source") != source.label:
                continue
            cleaned = {"source": source.label, "closes": {}, "quote": None}
            for key, price in entry.get("closes", {}).items():
                day = date.fromisoformat(key)
                if start <= day < today:
                    cleaned["closes"][key] = _price(price)
            if entry.get("quote"):
                q = entry["quote"]
                cleaned["quote"] = {"price": _price(q["price"]), "time": _stamp(q["time"]).isoformat()}
                if q.get("fetched"):
                    cleaned["quote"]["fetched"]=_stamp(q["fetched"]).isoformat()
                if label := display_name(q.get("name")):
                    cleaned["quote"]["name"] = label
            result[symbol] = cleaned
        return result
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        return {}


_state = _load()


def _save():
    with _LOCK:
        snapshot = {"version": 1, "symbols": dict(_state)}
    tmp = None
    try:
        CACHE_FILE.parent.mkdir(exist_ok=True, parents=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=CACHE_FILE.parent, delete=False) as file:
            tmp = file.name
            json.dump(snapshot, file, separators=(",", ":"))
            file.flush()
            os.fsync(file.fileno())
        os.replace(tmp, CACHE_FILE)
        return True
    except OSError:
        return False
    finally:
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)


def _entry(symbol, provider):
    with _LOCK:
        entry = _state.get(symbol, {})
        return {
            "source": provider.label,
            "quote": entry.get("quote"),
            "closes": dict(entry.get("closes", {})),
        }


def _put(symbol, entry):
    with _LOCK:
        _state[symbol] = entry


def _needed_start(source, closes, start, today):
    # Refresh recent UTC dates and retry historical gaps, never make up closes.
    tail = max(start, today - 2 * DAY)
    if source is not CoinbaseExchange:
        return start  # chart response already contains the requested union of dates
    expected = start
    while expected < tail:
        if expected.isoformat() not in closes:
            return expected
        expected += DAY
    return tail


def refresh():
    """Update without disturbing rendering; reports per-feed status to caller."""
    global _due_quote, _due_history
    if not _REFRESHING.acquire(blocking=False):
        return {}
    try:
        since = time.monotonic()
        pull_quote = since >= _due_quote
        pull_history = since >= _due_history
        if not (pull_quote or pull_history):
            return {}
        today = _as_utc().date()
        start = min(_ranges(today).values())
        status = {}
        changed = False
        registry = _registry()
        if pull_quote:
            _due_quote = since + QUOTE_EVERY
            for symbol, source in registry:
                entry = _entry(symbol, source)
                try:
                    quote = source.ticker(symbol)
                    quote.setdefault("fetched",_as_utc().isoformat())
                    old = entry["quote"]
                    if old is None or _stamp(quote["time"]) >= _stamp(old["time"]):
                        if old and old.get("name") and not quote.get("name"):
                            quote["name"] = old["name"]
                        entry["quote"] = quote
                        _put(symbol, entry)
                        changed = True
                    status[symbol] = "quote ok"
                except (OSError, ValueError, TypeError, KeyError, OverflowError) as error:
                    status[symbol] = "quote " + type(error).__name__
        if pull_history:
            _due_history = since + HISTORY_EVERY
            for symbol, source in registry:
                entry = _entry(symbol, source)
                closes = {day: closed for day, closed in entry["closes"].items() if start.isoformat() <= day < today.isoformat()}
                try:
                    since_date = _needed_start(source, closes, start, today)
                    closes.update(source.history(symbol, since_date, today))
                    verdict = f"{len(closes)} daily closes"
                except (OSError, ValueError, TypeError, KeyError, OverflowError) as error:
                    verdict = "history " + type(error).__name__
                    _due_history = min(_due_history, since + 120)
                entry["closes"] = closes
                _put(symbol, entry)
                changed = True
                status[symbol] = "; ".join(filter(None, (status.get(symbol), verdict)))
        if changed and not _save():
            status["cache"] = "write failed"
        return status
    finally:
        _REFRESHING.release()


def _chart(closes, start, today):
    """Map one USD close per horizontal bucket (last available per bucket)."""
    n_days = (today - start).days
    if n_days < 1 or not closes:
        return ("   [no daily closes in this range]", "", "")
    used = min(PLOT_WIDTH, n_days)
    buckets = {}
    for day, value in sorted(closes.items()):
        offset = (date.fromisoformat(day) - start).days
        if 0 <= offset < n_days:
            buckets[min(used - 1, offset * used // n_days)] = value
    if not buckets:
        return ("   [no daily closes in this range]", "", "")
    low, high = min(buckets.values()), max(buckets.values())
    plot = [[" " for _ in range(used)] for _ in range(PLOT_HEIGHT)]
    prev_x = prev_y = None
    last_x = max(buckets)
    for x, value in sorted(buckets.items()):
        y = PLOT_HEIGHT // 2 if high == low else round((high - value) / (high - low) * (PLOT_HEIGHT - 1))
        if prev_x == x - 1:
            if y != prev_y:
                for bridge in range(min(y, prev_y), max(y, prev_y) + 1):
                    plot[bridge][x] = "|"
            else:
                plot[y][prev_x] = "-"
        plot[y][x] = "*" if x == last_x else ("+" if prev_y != y or prev_x != x - 1 else "-")
        prev_x, prev_y = x, y
    return tuple(("   " + "".join(row)).rstrip() for row in plot)


def rows(now=None):
    stamp = _as_utc(now)
    today = stamp.date()
    tick = int(stamp.timestamp()) // CYCLE_SECONDS
    registry = _registry()
    # With no configured stocks, this is a single set of 3 charts.
    pages = [registry[index:index + 3] for index in range(0, len(registry), 3)]
    selected = RANGES[tick % len(RANGES)]
    start = _ranges(today)[selected]
    page = (tick // len(RANGES)) % len(pages)
    items = pages[page]
    with _LOCK:
        snapshot = {symbol: _state.get(symbol, {}) for symbol, _ in items}
    lines = [(f"USD   [{selected}]  " + " ".join(r for r in RANGES if r != selected) + f"   PAGE {page+1}/{len(pages)}", HEAD)]
    sources = []
    for index, (symbol, provider) in enumerate(items):
        entry = snapshot[symbol]
        sources.append(provider.label)
        closes = {day: value for day, value in entry.get("closes", {}).items() if start.isoformat() <= day < today.isoformat()}
        quote = entry.get("quote")
        if quote:
            qtime = _stamp(quote["time"])
            title_symbol={"^GSPC":"S&P 500","^DJI":"Dow Jones"}.get(symbol,symbol)
            if provider is YahooCharts:
                eastern=qtime.astimezone(ZoneInfo("America/New_York"))
                age=(stamp-_stamp(quote.get("fetched",quote["time"]))).total_seconds()
                flag="cached" if age>1800 else "last"
                when=eastern.strftime("%m/%d %H:%M")
                value=f'{quote["price"]:,.2f} pts' if symbol.startswith("^") else f'{chr(36)}{quote["price"]:,.2f}'
                title=f"{title_symbol:9} {value} {flag} {when} ET"
            else:
                stale=not (-15 <= (stamp - qtime).total_seconds() <= QUOTE_STALE)
                when=qtime.strftime("%H:%MZ" if qtime.date()==today else "%m/%d %H:%MZ")
                title=f"{title_symbol:9} {chr(36)}{quote['price']:,.2f}  {'stale ' if stale else ''}{when}"
        elif entry.get("closes"):
            disk_closes = entry["closes"]
            key = max(disk_closes)
            title = "{:9} {}{:,.2f}  close {}".format(symbol, chr(36), disk_closes[key], key[5:])
        else:
            title = f"{symbol:9} No quote yet"
        lines.append((title, LABELS[index]))
        lines.extend((line, PLOT[index]) for line in _chart(closes, start, today))
        health = ""
        if closes:
            n = len(closes)
            days = (today - start).days
            if provider is CoinbaseExchange and n < days:
                health = f"   {n}/{days} closes"
            elif max(closes) < (today - 3 * DAY).isoformat():
                health = f"   last close {max(closes)[5:]}"
        lines.append((health, MUTED))
    if sources==[YahooCharts.label]*len(sources):
        lines.append(("Yahoo Finance / quotes may be delayed",MUTED))
    else:
        lines.append(("/".join(dict.fromkeys(sources)) + " / daily closes", MUTED))
    if not STOCK_SYMBOLS:
        lines.append(("Stocks: awaiting your ticker list", MUTED))
    elif STOCK_PROVIDER is None:
        lines.append(("Stocks: feed not configured", MUTED))
    return [(line[:WIDTH], color) for line, color in lines]
