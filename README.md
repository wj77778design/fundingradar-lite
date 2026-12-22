# FundingRadar Lite

[简体中文](README_zh.md) · [English](README.md)

Watch perpetual funding on Hyperliquid or OKX with one Python 3.10+ file. Read-only public data. No dependencies, trading, exchange API keys or private keys.

## 60-second quick start

```sh
python3 fundingradar_lite.py --demo
python3 fundingradar_lite.py --check-config config.example.json
python3 fundingradar_lite.py --once --dry-run --exchange okx --symbols BTC,ETH --threshold-apr 30
```

Demo is offline. Dry-run reads live data and previews eligible messages without sending. For Telegram, create a bot with @BotFather using /newbot, start a chat and send it a message. Get the chat ID from message.chat.id in the bot's getUpdates response. Copy .env.example to .env and fill both values locally. Load only a file you trust.

```sh
chmod 600 .env
set -a
. ./.env
set +a
python3 fundingradar_lite.py --config config.example.json --no-promo
```

Keep TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in the environment. Never commit .env. Stop with Ctrl+C. Use --once --json for machine output, adding --dry-run to suppress delivery. --no-promo hides the startup line. Telegram alerts contain no ads.

## Optional JSON settings · CLI flags take precedence

| Key | Default | Meaning |
|---|---|---|
| exchange | hyperliquid | HlPerp only, or choose okx for USDT swaps |
| symbols | BTC, ETH, SOL | JSON array of base symbols |
| threshold_apr_pct | 50 | Alert when absolute APR reaches this percentage |
| cooldown_minutes | 120 | Per symbol and exchange after successful delivery |
| poll_interval_seconds | 300 | Minimum 30 seconds |
| state_file | .fundingradar_lite_state.json | Local cooldown timestamps |

For decimal rate r over h hours, 8h equivalent = r × 8 / h and APR% = r × 8760 / h × 100. At 0.01% every 8 hours this gives 10.95%. Positive means longs pay shorts, negative reverses the payment. OKX uses the gap between funding times or 8 hours if unavailable.

Polling can miss changes. Rates can reverse, unavailable markets are skipped and annualization ignores fees and compounding. No spread, OI, basis or historical database in Lite.

## Lite vs Pro vs Team

| Edition | Price | Features |
|---|---|---|
| Lite | Free · MIT | One exchange, APR thresholds, Telegram only |
| Pro | $49 once | Hyperliquid + Binance + Bybit + OKX spreads, net APR after fees, OI spikes, mark vs oracle basis, Telegram + Discord, SQLite deduplication and cooldown, Docker |
| Team | $119 once | Pro plus HMAC-signed webhooks, SQLite funding history and CSV export, multi-channel routing, up to 10 named members |

[FundingRadar Pro & Team](https://wj77778design.github.io/fundingradar/)

Lite uses the [MIT license](LICENSE). Monitoring only, not financial advice.
