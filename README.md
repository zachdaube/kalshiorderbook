# Kalshi Market Making Bot

Simple spread-capture market maker for Kalshi prediction markets.

## Strategy

- **Two-sided quoting** around orderbook mid price
- **Position skewing**: Quotes shift to reduce risk as position grows (quadratic skew)
- **Flow detection**: Pulls quotes when consecutive trades suggest momentum
- **Maker fees only**: Uses `post_only` orders

## Setup

```bash
pip install -r requirements.txt
```

## Usage

```bash
# Demo (recommended for testing)
python main.py --key-id YOUR_KEY_ID --key-file key.pem --ticker MARKET-TICKER

# Production
python main.py --key-id YOUR_KEY_ID --key-file key.pem --ticker MARKET-TICKER --prod
```

## Configuration

Edit `config.py`:

| Parameter | Default | Description |
|-----------|---------|-------------|
| `MAX_POSITION` | 100 | Max contracts |
| `MIN_SPREAD_CENTS` | 7 | Don't quote below this spread |
| `TARGET_EDGE_CENTS` | 5 | Desired profit per round trip |
| `SKEW_K` | 2.0 | Position skew aggressiveness |
| `FLOW_RUN_THRESHOLD` | 4 | Consecutive trades to trigger flow detection |
| `ORDER_SIZE` | 5 | Contracts per order |

## Files

```
config.py    - Parameters
orderbook.py - Book parsing, trimming, features
quoting.py   - Quote calculation with skewing
flow.py      - Momentum/flow detection
engine.py    - Main loop, order management
main.py      - CLI entry point
```

## Key Concepts

**Orderbook**: Kalshi returns YES bids and NO bids. A NO bid at X = YES ask at (100-X).

**Skewing**: `offset = base * (1 + K * position%²)`. At 50% position with K=2: 1.5x wider on the "wrong" side.

**Fees**: Maker fee = `ceil(0.0175 * contracts * price * (1-price))`. ~1¢ per contract at 50¢.

## License

MIT
