"""Lightweight toxic flow detection."""

from collections import deque
from dataclasses import dataclass
import time
import config


@dataclass
class FlowSignal:
    """Flow detection state."""
    pull_bids: bool = False
    pull_asks: bool = False
    in_cooldown: bool = False
    reason: str = ""


class FlowDetector:
    """
    Detects momentum in trade flow.
    
    When we see N consecutive trades in one direction, pull quotes on that side
    to avoid getting run over by informed flow.
    """
    
    def __init__(self):
        self.trades: deque = deque(maxlen=20)
        self.last_trade_id: str = ""
        self.cooldown_until: float = 0
    
    def update(self, trades_response) -> FlowSignal:
        """Update with new trades and return signal."""
        now = time.time()
        
        # Check cooldown
        if now < self.cooldown_until:
            return FlowSignal(True, True, True, f"Cooldown {self.cooldown_until - now:.0f}s")
        
        # Process new trades
        trades = trades_response.trades if hasattr(trades_response, 'trades') else []
        for t in trades:
            tid = t.trade_id if hasattr(t, 'trade_id') else t.get('trade_id')
            if tid == self.last_trade_id:
                break
            side = t.taker_side if hasattr(t, 'taker_side') else t.get('taker_side')
            self.trades.appendleft(side)
            if not self.last_trade_id:
                self.last_trade_id = tid
        
        if trades:
            first = trades[0]
            self.last_trade_id = first.trade_id if hasattr(first, 'trade_id') else first.get('trade_id')
        
        # Count consecutive run
        if not self.trades:
            return FlowSignal(reason="No trades")
        
        run_side = self.trades[0]
        run_len = 0
        for side in self.trades:
            if side == run_side:
                run_len += 1
            else:
                break
        
        # Check threshold
        if run_len >= config.FLOW_RUN_THRESHOLD:
            self.cooldown_until = now + config.FLOW_COOLDOWN_SEC
            if run_side == "yes":
                return FlowSignal(pull_asks=True, reason=f"Buy run ({run_len})")
            else:
                return FlowSignal(pull_bids=True, reason=f"Sell run ({run_len})")
        
        return FlowSignal(reason=f"Normal (run={run_len})")
