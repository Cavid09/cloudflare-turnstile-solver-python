from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from .client import DEFAULT_POLL_INTERVAL, DEFAULT_SOLVE_TIMEOUT, CapDecode
from .errors import CapDecodeError


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="capdecode",
        description="Solve CAPTCHAs through the CapDecode API (https://capdecode.net).",
    )
    parser.add_argument("--api-key", help="API key (default: $CAPDECODE_API_KEY)")
    parser.add_argument("--base-url", help="API base URL (default: https://capdecode.net)")
    sub = parser.add_subparsers(dest="command", required=True)

    turnstile = sub.add_parser("turnstile", help="Solve a Cloudflare Turnstile widget and print the token")
    turnstile.add_argument("--url", required=True, help="Page URL that shows the widget")
    turnstile.add_argument("--sitekey", required=True, help="Turnstile sitekey (data-sitekey)")
    turnstile.add_argument("--action", help="Widget data-action value")
    turnstile.add_argument("--cdata", help="Widget data-cdata value")
    turnstile.add_argument("--useragent", help="User agent to solve with")
    turnstile.add_argument("--proxy", help="http://user:pass@host:port")
    turnstile.add_argument("--timeout", type=float, default=DEFAULT_SOLVE_TIMEOUT)
    turnstile.add_argument("--poll", type=float, default=DEFAULT_POLL_INTERVAL)
    turnstile.add_argument("--json", action="store_true", help="Print the token as JSON")

    sub.add_parser("balance", help="Print the account balance in USD")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        client = CapDecode(api_key=args.api_key, base_url=args.base_url)
        if args.command == "balance":
            print(f"{client.get_balance():.4f}")
            return 0
        token = client.solve_turnstile(
            args.url,
            args.sitekey,
            action=args.action,
            cdata=args.cdata,
            useragent=args.useragent,
            proxy=args.proxy,
            timeout=args.timeout,
            poll_interval=args.poll,
        )
        if args.json:
            print(json.dumps({"value": token}))
        else:
            print(token)
        return 0
    except (CapDecodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
