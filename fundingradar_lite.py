"""Read-only, single-exchange funding alerts for Python 3.10+."""
import argparse
import html
import json
import logging
import math
import os
import re
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

VERSION = "1.0.0"
PRO_URL = "https://wj77778design.github.io/fundingradar/"
DEFAULTS = dict(exchange="hyperliquid", symbols=["BTC", "ETH", "SOL"], threshold_apr_pct=50,
                cooldown_minutes=120, poll_interval_seconds=300,
                state_file=".fundingradar_lite_state.json")
INVALID = (ValueError, TypeError, KeyError, IndexError, OverflowError, AttributeError)


@dataclass
class Quote:
    symbol: str
    rate: float
    interval_hours: float

    @property
    def apr_pct(self):
        return self.rate * (8760 / self.interval_hours) * 100

    @property
    def rate_8h(self):
        return self.rate * 8 / self.interval_hours


def quote(symbol, row, hours):
    rate = row["fundingRate"]
    if isinstance(rate, bool) or isinstance(hours, bool):
        raise ValueError("Invalid number")
    q = Quote(symbol, float(rate), float(hours))
    if not 0 < q.interval_hours < math.inf or not math.isfinite(q.apr_pct):
        raise ValueError("Invalid quote")
    return q


def parse_hyperliquid(data, symbols):
    """Ignore other venues and malformed rows independently."""
    found = {}
    for item in data if isinstance(data, list) else []:
        if not isinstance(item, list) or len(item) != 2 or item[0] not in symbols:
            continue
        symbol, entries = item
        for entry in entries if isinstance(entries, list) else []:
            try:
                venue, row = entry
                if venue == "HlPerp":
                    found[symbol] = quote(symbol, row, row["fundingIntervalHours"])
            except INVALID:
                continue
    return [found[s] for s in symbols if s in found]


def parse_okx(data, symbol):
    try:
        if data["code"] != "0":
            return None
        row = data["data"][0]
        try:
            hours = (int(row["nextFundingTime"]) - int(row["fundingTime"])) / 3600000
        except INVALID:
            hours = 8
        return quote(symbol, row, hours if hours > 0 else 8)
    except INVALID:
        return None


def error_label(exc: Exception) -> str:
    return f"HTTP {exc.code}" if isinstance(exc, HTTPError) else type(exc).__name__


def request(url, payload=None):
    body = json.dumps(payload).encode() if payload is not None else None
    req = Request(url, data=body, headers={
        "Content-Type": "application/json", "Accept": "application/json",
        "User-Agent": "FundingRadar-Lite/1.0.0",
    })
    with urlopen(req, timeout=15) as response:
        return json.load(response)


def fetch(cfg):
    symbols = cfg["symbols"]
    if cfg["exchange"] == "hyperliquid":
        data = request("https://api.hyperliquid.xyz/info", {"type": "predictedFundings"})
        return parse_hyperliquid(data, symbols)
    rows = []
    for symbol in symbols:
        try:
            url = "https://www.okx.com/api/v5/public/funding-rate?instId="
            q = parse_okx(request(url + symbol + "-USDT-SWAP"), symbol)
            if q:
                rows.append(q)
        except Exception as exc:
            logging.warning("%s unavailable (%s)", symbol, error_label(exc))
    return rows


def message(q, exchange):
    note = "longs pay shorts" if q.rate > 0 else "shorts pay longs" if q.rate < 0 else "zero funding"
    return (f"<b>{html.escape(q.symbol)} · {html.escape(exchange)}</b>\n"
            f"Funding ({q.interval_hours:g}h) {q.rate*100:+.6f}%\n"
            f"8h equivalent {q.rate_8h*100:+.6f}%\nAPR {q.apr_pct:+.2f}% · {note}\n"
            "FundingRadar Lite · not financial advice")


def send(text):
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat:
        raise ValueError("Missing Telegram environment")
    result = request(f"https://api.telegram.org/bot{token}/sendMessage",
                     dict(chat_id=chat, text=text, parse_mode="HTML"))
    if result.get("ok") is not True:
        raise ValueError("Telegram rejected message")


def cycle(cfg, dry=False, demo=False, machine=False):
    """Only successful live deliveries advance the per-market cooldown."""
    exchange = cfg["exchange"]
    if demo:
        hours = 1 if exchange == "hyperliquid" else 8
        rows = [Quote(s, apr * hours / 876000, hours)
                for s, apr in zip(cfg["symbols"], (72, 9, -12, 17))]
    else:
        try:
            rows = fetch(cfg)
        except Exception as exc:
            logging.warning("%s unavailable (%s)", exchange, error_label(exc))
            rows = []
    path = Path(cfg["state_file"])
    state = json.loads(path.read_text(encoding="utf-8")) if not demo and path.exists() else {}
    if not isinstance(state, dict):
        raise ValueError("Invalid state")
    now = time.time()
    results = []
    failed = False
    for q in rows:
        key = exchange + ":" + q.symbol
        row = dict(asdict(q), apr_pct=q.apr_pct, rate_8h=q.rate_8h, status="below threshold")
        if abs(q.apr_pct) >= cfg["threshold_apr_pct"]:
            if key in state and now - state[key] < cfg["cooldown_minutes"] * 60:
                row["status"] = "cooldown"
            elif dry or demo:
                row.update(status="preview", telegram=message(q, exchange))
            else:
                try:
                    send(message(q, exchange))
                except Exception as exc:
                    logging.error("Telegram failed for %s (%s). Check token and chat ID.",
                                  q.symbol, error_label(exc))
                    row["status"] = "failed"
                    failed = True
                else:
                    state[key] = now
                    path.parent.mkdir(parents=True, exist_ok=True)
                    tmp = path.with_name(path.name + ".tmp")
                    tmp.write_text(json.dumps(state), encoding="utf-8")
                    tmp.replace(path)
                    row["status"] = "sent"
        results.append(row)
    if machine:
        print(json.dumps(dict(exchange=exchange, demo=demo, quotes=results), allow_nan=False))
    else:
        if demo:
            print("DEMO DATA — offline, nothing is sent")
        for row in results:
            print(f"{exchange} {row['symbol']} APR {row['apr_pct']:+.2f}% · {row['status']}")
            if "telegram" in row:
                print("Telegram preview")
                print(row["telegram"])
    if not rows:
        logging.warning("No usable funding rates")
    return int(failed or not rows)


def config(args):
    path = args.check_config or args.config
    data = json.loads(Path(path).read_text(encoding="utf-8")) if path else {}
    if not isinstance(data, dict) or data.keys() - DEFAULTS.keys():
        raise ValueError("Expected an object with known config keys")
    cfg = DEFAULTS | data
    if args.exchange:
        cfg["exchange"] = args.exchange
    if args.symbols is not None:
        cfg["symbols"] = [s.strip().upper() for s in args.symbols.split(",")]
    if args.threshold_apr is not None:
        cfg["threshold_apr_pct"] = args.threshold_apr
    if cfg["exchange"] not in ("hyperliquid", "okx"):
        raise ValueError("Invalid exchange")
    symbols = cfg["symbols"]
    if (not isinstance(symbols, list) or not symbols
            or any(not isinstance(s, str) or not re.fullmatch("[A-Za-z0-9_-]+", s) for s in symbols)
            or len(set(symbols)) != len(symbols)):
        raise ValueError("Expected unique symbols")
    for key in ("threshold_apr_pct", "cooldown_minutes", "poll_interval_seconds"):
        minimum = 30 if key == "poll_interval_seconds" else 0
        if type(cfg[key]) not in (int, float) or not minimum <= cfg[key] < math.inf:
            raise ValueError(f"{key} must be at least {minimum}")
    if not isinstance(cfg["state_file"], str) or not cfg["state_file"].strip():
        raise ValueError("Invalid state_file")
    return cfg


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    for flag in ("demo", "once", "dry-run", "no-promo", "json", "verbose"):
        parser.add_argument("--" + flag, action="store_true")
    parser.add_argument("--config")
    parser.add_argument("--check-config", metavar="PATH")
    parser.add_argument("--exchange", choices=["hyperliquid", "okx"])
    parser.add_argument("--symbols")
    parser.add_argument("--threshold-apr", type=float)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING)
    if not args.no_promo and not args.json:
        print("FundingRadar Pro adds multi-exchange spread, net APR, OI spike & basis alerts → "
              + PRO_URL + "   (hide with --no-promo)")
    try:
        cfg = config(args)
    except (ValueError, OSError) as exc:
        print("Config error", exc, file=sys.stderr)
        return 2
    if args.check_config:
        print('{"valid":true}' if args.json else "Config OK")
        return 0
    try:
        while True:
            logging.info("Checking %s on %s", cfg["symbols"], cfg["exchange"])
            try:
                code = cycle(cfg, args.dry_run, args.demo, args.json)
            except Exception as exc:
                logging.error("Poll failed (%s)", error_label(exc))
                code = 1
            if args.once or args.demo:
                return code
            time.sleep(cfg["poll_interval_seconds"])
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
