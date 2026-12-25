import sys

from capdecode import CapDecode, CapDecodeAPIError, CapDecodeError, TaskFailedError

if len(sys.argv) != 3:
    raise SystemExit(f"usage: {sys.argv[0]} <page-url> <sitekey>")

page_url, sitekey = sys.argv[1], sys.argv[2]

try:
    client = CapDecode()
    token = client.solve_turnstile(page_url, sitekey)
except TaskFailedError as exc:
    print(f"The solver failed this task (refunded): {exc}", file=sys.stderr)
    raise SystemExit(1)
except CapDecodeAPIError as exc:
    print(f"API error: {exc}", file=sys.stderr)
    raise SystemExit(1)
except CapDecodeError as exc:
    print(f"Error: {exc}", file=sys.stderr)
    raise SystemExit(1)

print(token)
