import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

from capdecode import CapDecode, CapDecodeError

if len(sys.argv) not in (3, 4):
    raise SystemExit(f"usage: {sys.argv[0]} <page-url> <sitekey> [workers]")

page_url, sitekey = sys.argv[1], sys.argv[2]
workers = int(sys.argv[3]) if len(sys.argv) == 4 else 3
client = CapDecode()


def solve_once(index: int) -> tuple:
    token = client.solve_turnstile(page_url, sitekey, idempotency_key=f"batch-{index}")
    return index, token


with ThreadPoolExecutor(max_workers=workers) as pool:
    futures = {pool.submit(solve_once, i): i for i in range(workers)}
    for future in as_completed(futures):
        index = futures[future]
        try:
            _, token = future.result()
            print(f"[{index}] {token}")
        except CapDecodeError as exc:
            print(f"[{index}] error: {exc}", file=sys.stderr)
