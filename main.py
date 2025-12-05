#!/usr/bin/env python3
"""
Kalshi Market Making Bot

Usage:
    python main.py --key-id YOUR_KEY_ID --key-file path/to/key.pem --ticker MARKET-TICKER [--prod]
"""

import argparse
import sys
from engine import MarketMaker


def main():
    parser = argparse.ArgumentParser(description="Kalshi Market Making Bot")
    parser.add_argument("--key-id", required=True, help="API key ID")
    parser.add_argument("--key-file", required=True, help="Path to private key .pem file")
    parser.add_argument("--ticker", required=True, help="Market ticker")
    parser.add_argument("--prod", action="store_true", help="Use production (default: demo)")
    args = parser.parse_args()
    
    if args.prod:
        print("\n⚠️  PRODUCTION MODE - Real money! Type 'yes' to confirm: ", end="")
        if input().lower() != "yes":
            sys.exit("Aborted")
    
    mm = MarketMaker(args.key_id, args.key_file, args.ticker, use_demo=not args.prod)
    mm.run()


if __name__ == "__main__":
    main()
