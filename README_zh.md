# FundingRadar Lite

[简体中文](README_zh.md) · [English](README.md)

用一个 Python 3.10+ 文件监控 Hyperliquid 或 OKX 永续合约资金费率。仅只读访问公开行情，无第三方依赖，不交易，无需交易所 API 密钥或私钥。

## 60 秒上手

```sh
python3 fundingradar_lite.py --demo
python3 fundingradar_lite.py --check-config config.example.json
python3 fundingradar_lite.py --once --dry-run --exchange okx --symbols BTC,ETH --threshold-apr 30
```

演示完全离线。试运行读取实时行情，仅预览符合条件的消息。向 @BotFather 发送 /newbot 创建机器人，打开与机器人的对话并发送一条消息，从机器人的 getUpdates 响应中读取 message.chat.id。将 .env.example 复制为 .env，在本地填写两项，只加载可信文件。

```sh
chmod 600 .env
set -a
. ./.env
set +a
python3 fundingradar_lite.py --config config.example.json --no-promo
```

TELEGRAM_BOT_TOKEN 和 TELEGRAM_CHAT_ID 仅通过环境变量提供。不要提交 .env。按 Ctrl+C 停止。用 --once --json 输出机器可读数据，另加 --dry-run 可禁止发送。--no-promo 隐藏启动推广行，Telegram 告警始终无广告。

## 可选 JSON 配置，命令行参数优先

| 配置项 | 默认值 | 含义 |
|---|---|---|
| exchange | hyperliquid | 仅读取 HlPerp，或设为 okx 监控 USDT 永续 |
| symbols | BTC, ETH, SOL | 基础币种 JSON 数组 |
| threshold_apr_pct | 50 | APR 绝对值达到此百分比时告警 |
| cooldown_minutes | 120 | 按币种和交易所分别计算，成功发送后生效 |
| poll_interval_seconds | 300 | 至少 30 秒 |
| state_file | .fundingradar_lite_state.json | 本地冷却时间戳 |

周期为 h 小时，费率小数为 r，则 8 小时等效费率 = r × 8 / h，APR% = r × 8760 / h × 100。例如每 8 小时 0.01% 对应 10.95%。正值为多头付给空头，负值相反。OKX 按两次结算时间差计算周期，缺失时按 8 小时。

轮询可能漏掉变化，费率可能反转，无法获取的市场会跳过。简单年化不计费用和复利。Lite 不提供跨所价差、持仓量、基差或历史数据库。

## Lite、Pro 与 Team 对比

| 版本 | 价格 | 功能 |
|---|---|---|
| Lite | 免费 · MIT | 单交易所、APR 阈值、仅 Telegram |
| Pro | $49 买断 | Hyperliquid、Binance、Bybit、OKX 跨所费率差、扣费净 APR、持仓量异动、标记价与预言机基差、Telegram 和 Discord、SQLite 去重与冷却、Docker |
| Team | $119 买断 | 包含 Pro，另有 HMAC 签名 Webhook、SQLite 费率历史与 CSV 导出、多渠道路由，最多 10 名实名成员 |

[FundingRadar Pro & Team](https://wj77778design.github.io/fundingradar/)

Lite 使用 [MIT 许可证](LICENSE)。仅供监控，不构成投资建议（not financial advice）。
