"""Configuration for Kalshi Market Making Bot."""

# API URLs
DEMO_URL = "https://demo-api.kalshi.co/trade-api/v2"
PROD_URL = "https://api.elections.kalshi.com/trade-api/v2"

# Risk limits
MAX_POSITION = 100  # Max contracts
MAX_DOLLARS = 100   # Max dollars at risk

# Spread/pricing
TARGET_EDGE_CENTS = 5
MIN_SPREAD_CENTS = 7
BASE_OFFSET_CENTS = 3
PRICE_TRIM_PCT = 5

# Position skewing (quadratic: skew = 1 + SKEW_K * position_pct^2)
SKEW_K = 2.0

# Flow detection
FLOW_RUN_THRESHOLD = 4
FLOW_COOLDOWN_SEC = 10

# EOD flattening
EOD_FLATTEN_HOURS = 2

# Execution
POLL_INTERVAL_SEC = 1.0
ORDER_SIZE = 5
POST_ONLY = True

# Fees (Kalshi maker fee = 0.0175 * C * P * (1-P))
MAKER_FEE_RATE = 0.0175
