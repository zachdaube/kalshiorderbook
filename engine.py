"""Market making engine using Kalshi Python SDK."""

import time
import uuid
import logging
from datetime import datetime, timezone
from typing import Optional

from kalshi_python_sync import Configuration, KalshiClient
from kalshi_python_sync.models import CreateOrderRequest

import config
from orderbook import process_orderbook, Book
from quoting import compute_quotes, needs_update, Quote
from flow import FlowDetector, FlowSignal

logging.basicConfig(level=logging.INFO, format='%(asctime)s | %(levelname)s | %(message)s')
log = logging.getLogger(__name__)


class MarketMaker:
    """
    Simple market making bot for Kalshi.
    
    Strategy: Post two-sided quotes around mid, skew based on position,
    pull quotes when detecting momentum flow.
    """
    
    def __init__(self, api_key: str, key_path: str, ticker: str, use_demo: bool = True):
        # Initialize SDK client
        cfg = Configuration(host=config.DEMO_URL if use_demo else config.PROD_URL)
        with open(key_path, 'r') as f:
            cfg.private_key_pem = f.read()
        cfg.api_key_id = api_key
        
        self.client = KalshiClient(cfg)
        self.ticker = ticker
        self.flow = FlowDetector()
        
        # Order tracking
        self.bid_id: Optional[str] = None
        self.ask_id: Optional[str] = None
        self.bid_price: Optional[int] = None
        self.ask_price: Optional[int] = None
        
        # State
        self.position = 0
        self.running = False
    
    def _get_position(self) -> int:
        """Get current position from API."""
        try:
            resp = self.client.get_positions(ticker=self.ticker)
            for p in resp.market_positions or []:
                if p.ticker == self.ticker:
                    return p.position or 0
        except Exception as e:
            log.warning(f"Failed to get position: {e}")
        return 0
    
    def _sync_orders(self):
        """Sync existing orders from API."""
        try:
            resp = self.client.get_orders(ticker=self.ticker, status="resting")
            self.bid_id = self.ask_id = None
            self.bid_price = self.ask_price = None
            
            for o in resp.orders or []:
                if o.ticker != self.ticker:
                    continue
                if o.side == "yes" and o.action == "buy":
                    self.bid_id, self.bid_price = o.order_id, o.yes_price
                elif o.side == "yes" and o.action == "sell":
                    self.ask_id, self.ask_price = o.order_id, o.yes_price
        except Exception as e:
            log.warning(f"Failed to sync orders: {e}")
    
    def _cancel(self, order_id: str, side: str) -> bool:
        """Cancel an order."""
        try:
            self.client.cancel_order(order_id)
            log.info(f"Cancelled {side}: {order_id[:8]}...")
            return True
        except Exception as e:
            log.warning(f"Cancel {side} failed: {e}")
            return False
    
    def _place(self, side: str, action: str, price: int, size: int) -> Optional[str]:
        """Place an order."""
        try:
            req = CreateOrderRequest(
                ticker=self.ticker,
                side=side,
                action=action,
                count=size,
                type="limit",
                yes_price=price,
                client_order_id=str(uuid.uuid4()),
                post_only=config.POST_ONLY
            )
            resp = self.client.create_order(req)
            oid = resp.order.order_id
            log.info(f"Placed {action} {side} {size}@{price}c: {oid[:8]}...")
            return oid
        except Exception as e:
            log.warning(f"Place order failed: {e}")
            return None
    
    def _execute(self, quote: Quote, flow: FlowSignal):
        """Execute quote decision."""
        # Apply flow overrides
        bid_price = None if flow.pull_bids else quote.bid_price
        ask_price = None if flow.pull_asks else quote.ask_price
        
        # Check what needs updating
        upd_bid, upd_ask = needs_update(
            Quote(bid_price, quote.bid_size, ask_price, quote.ask_size, ""),
            self.bid_price, self.ask_price
        )
        
        # Cancel stale orders
        if upd_bid and self.bid_id:
            self._cancel(self.bid_id, "bid")
            self.bid_id = self.bid_price = None
        
        if upd_ask and self.ask_id:
            self._cancel(self.ask_id, "ask")
            self.ask_id = self.ask_price = None
        
        # Place new orders
        if upd_bid and bid_price and quote.bid_size > 0:
            self.bid_id = self._place("yes", "buy", bid_price, quote.bid_size)
            self.bid_price = bid_price if self.bid_id else None
        
        if upd_ask and ask_price and quote.ask_size > 0:
            self.ask_id = self._place("yes", "sell", ask_price, quote.ask_size)
            self.ask_price = ask_price if self.ask_id else None
    
    def _tick(self):
        """Single iteration of main loop."""
        try:
            # Get orderbook
            ob_resp = self.client.get_market_orderbook(self.ticker)
            book = process_orderbook(ob_resp)
            
            # Get trades for flow detection
            trades_resp = self.client.get_trades(ticker=self.ticker, limit=20)
            flow = self.flow.update(trades_resp)
            
            # Get position
            self.position = self._get_position()
            
            # Compute quotes
            quote = compute_quotes(book, self.position)
            
            # Execute
            self._execute(quote, flow)
            
            # Log
            log.debug(f"mid={book.mid} spread={book.spread} pos={self.position} "
                     f"bid={self.bid_price} ask={self.ask_price} | {quote.reason} | {flow.reason}")
            
        except Exception as e:
            log.error(f"Tick error: {e}")
    
    def run(self):
        """Main loop."""
        log.info(f"Starting market maker for {self.ticker}")
        
        # Initial sync
        self._sync_orders()
        self.position = self._get_position()
        log.info(f"Initial position: {self.position}")
        
        self.running = True
        try:
            while self.running:
                self._tick()
                time.sleep(config.POLL_INTERVAL_SEC)
        except KeyboardInterrupt:
            log.info("Shutting down...")
        finally:
            self.stop()
    
    def stop(self):
        """Clean shutdown."""
        self.running = False
        if self.bid_id:
            self._cancel(self.bid_id, "bid")
        if self.ask_id:
            self._cancel(self.ask_id, "ask")
        log.info("Stopped")
