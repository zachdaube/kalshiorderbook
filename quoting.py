"""Quote calculation with position-based skewing."""

from dataclasses import dataclass
from typing import Optional, Tuple
import math
import config
from orderbook import Book


@dataclass
class Quote:
    """Quote decision."""
    bid_price: Optional[int]
    bid_size: int
    ask_price: Optional[int]
    ask_size: int
    reason: str


def min_profitable_spread(price: int) -> int:
    """Calculate minimum spread to be profitable after fees."""
    p = price / 100
    fee_per_side = math.ceil(config.MAKER_FEE_RATE * p * (1 - p) * 100)
    return 2 * fee_per_side + config.TARGET_EDGE_CENTS


def compute_quotes(book: Book, position: int, max_pos: int = config.MAX_POSITION) -> Quote:
    """
    Generate bid/ask prices with position-based skewing.
    
    Skew formula: offset_multiplier = 1 + K * (position_pct)^2
    When long: widen bid, tighten ask (want to sell)
    When short: tighten bid, widen ask (want to buy)
    """
    # Check valid book
    if book.mid is None or book.spread is None:
        return Quote(None, 0, None, 0, "No valid mid/spread")
    
    # Check profitability
    min_spread = min_profitable_spread(int(book.mid))
    if book.spread < min_spread:
        return Quote(None, 0, None, 0, f"Spread {book.spread}c < min {min_spread}c")
    
    # Position percentage and skew
    pos_pct = max(-1, min(1, position / max_pos)) if max_pos else 0
    skew = 1 + config.SKEW_K * pos_pct ** 2
    
    # Calculate offsets
    base = config.BASE_OFFSET_CENTS
    if pos_pct >= 0:  # Long: widen bid, tighten ask
        bid_off, ask_off = base * skew, base / skew
    else:  # Short: tighten bid, widen ask
        bid_off, ask_off = base / skew, base * skew
    
    bid = max(1, min(99, int(book.mid - bid_off)))
    ask = max(1, min(99, int(book.mid + ask_off)))
    
    # Ensure no self-cross
    if bid >= ask:
        bid, ask = int(book.mid) - 1, int(book.mid) + 1
    
    # Sizes based on position room
    bid_size = min(config.ORDER_SIZE, max(0, max_pos - position))
    ask_size = min(config.ORDER_SIZE, max(0, max_pos + position))
    
    # At limits, go one-sided
    if position >= max_pos:
        return Quote(None, 0, ask, ask_size, f"Max long ({position}), ask only")
    if position <= -max_pos:
        return Quote(bid, bid_size, None, 0, f"Max short ({position}), bid only")
    
    return Quote(bid, bid_size, ask, ask_size, f"pos={position}, skew={skew:.2f}")


def needs_update(quote: Quote, cur_bid: Optional[int], cur_ask: Optional[int], tol: int = 1) -> Tuple[bool, bool]:
    """Check if quotes need updating (with tolerance to avoid churn)."""
    def changed(new, old):
        if new is None:
            return old is not None
        if old is None:
            return True
        return abs(new - old) > tol
    
    return changed(quote.bid_price, cur_bid), changed(quote.ask_price, cur_ask)
