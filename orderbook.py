"""Order book processing and feature extraction."""

from dataclasses import dataclass
from typing import Optional, List
import config


@dataclass
class Book:
    """Processed order book with derived features."""
    best_bid: Optional[int]   # Best YES bid price
    best_ask: Optional[int]   # Best YES ask (derived from NO bids)
    mid: Optional[float]
    spread: Optional[int]
    bid_depth: int
    ask_depth: int
    imbalance: float  # -1 to +1, positive = buy pressure


def process_orderbook(raw: dict) -> Book:
    """
    Process raw Kalshi orderbook into features.
    
    Kalshi returns YES bids and NO bids. A NO bid at X = YES ask at (100-X).
    We trim the top/bottom 5% of prices to ignore outliers.
    """
    ob = raw.orderbook if hasattr(raw, 'orderbook') else raw.get('orderbook', {})
    
    # Parse and sort levels (price, qty)
    yes_bids = sorted([(l[0], l[1]) for l in (ob.yes or []) if len(l) >= 2], 
                      key=lambda x: -x[0])
    no_bids = sorted([(l[0], l[1]) for l in (ob.no or []) if len(l) >= 2], 
                     key=lambda x: -x[0])
    
    # Trim outlier prices (5% from each end of 1-99 range)
    trim = int(99 * config.PRICE_TRIM_PCT / 100)
    min_p, max_p = 1 + trim, 99 - trim
    
    yes_bids = [(p, q) for p, q in yes_bids if min_p <= p <= max_p]
    no_bids = [(p, q) for p, q in no_bids if min_p <= p <= max_p]
    
    # Derive prices
    best_bid = yes_bids[0][0] if yes_bids else None
    best_ask = (100 - no_bids[0][0]) if no_bids else None
    
    # Mid and spread
    if best_bid and best_ask and best_bid < best_ask:
        mid = (best_bid + best_ask) / 2
        spread = best_ask - best_bid
    else:
        mid = spread = None
    
    # Depth (volume within 3 cents of best)
    def depth(levels: List, cents=3) -> int:
        if not levels:
            return 0
        best = levels[0][0]
        return sum(q for p, q in levels if p >= best - cents)
    
    bid_depth = depth(yes_bids)
    ask_depth = depth(no_bids)
    total = bid_depth + ask_depth
    imbalance = (bid_depth - ask_depth) / total if total else 0
    
    return Book(best_bid, best_ask, mid, spread, bid_depth, ask_depth, imbalance)
