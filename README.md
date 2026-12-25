# Cloudflare Turnstile Solver in Python

![Cloudflare Turnstile Solver in Python](assets/banner.svg)

[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/)
[![Zero dependencies](https://img.shields.io/badge/dependencies-0-brightgreen.svg)](#installation)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![API: capdecode.net](https://img.shields.io/badge/API-capdecode.net-red.svg)](https://capdecode.net)

A small, dependency-free **Python client for the [CapDecode](https://capdecode.net) CAPTCHA solving API**. It solves **Cloudflare Turnstile** — plus DataDome, AWS WAF, PerimeterX, Imperva, Akamai, Aliyun and image CAPTCHAs — through one JSON API and returns the token or cookies your script needs.

If you searched for a *Cloudflare Turnstile solver in Python*, a *Turnstile bypass script*, or a *CAPTCHA solving API for Python*: the code below is what you need. The challenge is solved on CapDecode's servers, so you only need Python 3.9+ — no browser, no patchright, no Playwright to install.

> **Get an API key** at **[capdecode.net/register](https://capdecode.net/register)**. Pay per completed solve; failed tasks are refunded automatically. Current prices are on **[capdecode.net/pricing](https://capdecode.net/pricing)**.

## Contents

- [Why this client](#why-this-client)
- [Installation](#installation)
- [Quick start: solve Cloudflare Turnstile in Python](#quick-start-solve-cloudflare-turnstile-in-python)
- [Command line](#command-line)
- [Supported CAPTCHA types](#supported-captcha-types)
- [Using the token with requests, Playwright or Selenium](#using-the-token-with-requests-playwright-or-selenium)
- [How it works](#how-it-works)
- [Error handling](#error-handling)
- [Get an API key](#get-an-api-key)
- [FAQ](#faq)
- [Examples](#examples)
- [Development](#development)
- [Links](#links)

## Why this client

- **Zero dependencies.** Only the Python standard library (`urllib`, `json`). Works in any venv, Docker image or Lambda.
- **One call for Turnstile.** `client.solve_turnstile(url, sitekey)` creates the task, polls it every 2 seconds and returns the token.
- **All CapDecode task types.** Pass any task dict to `client.solve()` — Turnstile, Interstitial, DataDome, AWS WAF, PerimeterX, Akamai, Imperva, Aliyun or OCR.
- **Safe retries.** Send an `Idempotency-Key` and a retried create call never charges you twice.
- **Clean errors.** API errors, failed tasks and timeouts have their own exception types.
- **Tiny codebase.** Two modules you can read in five minutes, plus a CLI and examples.

### API or local browser solver?

| | CapDecode API (this client) | Local browser solver |
|---|---|---|
| Setup | `pip install`, one API key | Browser + patchright/camoufox + proxies |
| Runs on | CapDecode servers | Your machine |
| Scaling | Thread plans up to 500 concurrent tasks | One browser instance per worker |
| Failed solves | Refunded automatically | You retry on your own hardware |
| Best for | Scripts, scrapers, production jobs | Experiments on a single machine |

## Installation

```bash
git clone https://github.com/Cavid09/cloudflare-turnstile-solver-python.git
cd cloudflare-turnstile-solver-python
pip install .
```

Or install straight from GitHub:

```bash
pip install "git+https://github.com/Cavid09/cloudflare-turnstile-solver-python.git"
```

You can also copy the `capdecode/` folder into your project — there are no other packages to install.

## Quick start: solve Cloudflare Turnstile in Python

```bash
export CAPDECODE_API_KEY=cd_live_xxx   # from https://capdecode.net/register
```

```python
from capdecode import CapDecode

client = CapDecode()  # reads CAPDECODE_API_KEY

token = client.solve_turnstile(
    "https://example.com/login",   # page that shows the widget
    "0x4AAAAAAABkMYinukE8nzY",     # data-sitekey from the widget
)
print(token)  # 0.Hjh5W5bX2sXoS3R1Yy...
```

Put the returned value into the page's `cf-turnstile-response` form field (or wherever the site sends it). A token is single-use and valid for about 5 minutes, so request it shortly before submitting. If the target checks the client IP, solve through the same proxy you submit from:

```python
token = client.solve_turnstile(
    "https://example.com/login",
    "0x4AAAAAAABkMYinukE8nzY",
    action="login",                                # optional data-action
    proxy="http://user:pass@203.0.113.10:8080",    # optional, or pass a dict
)
```

The full result (cost, solve time, user agent) is available through the lower-level API:

```python
task_id = client.create_task({
    "type": "turnstile",
    "websiteURL": "https://example.com/login",
    "websiteKey": "0x4AAAAAAABkMYinukE8nzY",
})
result = client.wait_result(task_id)
print(result["solution"]["value"], result["solve_ms"], result["cost"])
```

## Command line

```bash
# Solve a Turnstile widget and print the token
capdecode turnstile --url https://example.com/login --sitekey 0x4AAAAAAABkMYinukE8nzY

# Check your balance (USD)
capdecode balance

# Same without installing the package
python -m capdecode turnstile --url https://example.com/login --sitekey 0x4AAAAAAABkMYinukE8nzY
```

Useful flags: `--action`, `--cdata`, `--useragent`, `--proxy http://user:pass@host:port`, `--timeout 300`, `--poll 2`.

## Supported CAPTCHA types

Every task below is solved with `client.solve(task)`. Task docs live at **[capdecode.net/docs](https://capdecode.net/docs)**.

| CAPTCHA | `task.type` | Returns | Docs |
|---|---|---|---|
| Cloudflare Turnstile | `turnstile` | Token (`solution.value`) | [docs/turnstile](https://capdecode.net/docs/turnstile) |
| Cloudflare Interstitial | `interstitial` | Clearance cookies + user agent | [docs/interstitial](https://capdecode.net/docs/interstitial) |
| DataDome | `datadome` | `datadome` cookie + user agent | [docs/datadome](https://capdecode.net/docs/datadome) |
| AWS WAF | `awswaf` | Challenge token + `aws-waf-token` | [docs/awswaf](https://capdecode.net/docs/awswaf) |
| PerimeterX / HUMAN | `perimeterx` | `_px` cookies | [docs/perimeterx](https://capdecode.net/docs/perimeterx) |
| Akamai Bot Manager | `akamai` | Sensor data + `_abck` | [docs/akamai](https://capdecode.net/docs/akamai) |
| Imperva / Incapsula | `imperva` | `visid_incap` / `incap_ses` | [docs/imperva](https://capdecode.net/docs/imperva) |
| Aliyun CAPTCHA 2.0 | `aliyun` | Verification payload | [docs/aliyun](https://capdecode.net/docs/aliyun) |
| Image to Text (OCR) | `ocr` | Recognised text | [docs/ocr](https://capdecode.net/docs/ocr) |

Example for a non-Turnstile type:

```python
from capdecode import CapDecode

client = CapDecode()
result = client.solve({
    "type": "datadome",
    "websiteURL": "https://example.com/product",
    "proxyType": "http",
    "proxyAddress": "203.0.113.10",
    "proxyPort": "8080",
})
print(result["solution"]["cookies"])
```

## Using the token with requests, Playwright or Selenium

With `requests`, submit the token as the form field the page expects:

```python
import requests
from capdecode import CapDecode

token = CapDecode().solve_turnstile("https://example.com/login", "0x4AAAAAAA...")

session = requests.Session()
session.post(
    "https://example.com/login",
    data={"email": "user@example.com", "cf-turnstile-response": token},
)
```

With Playwright, solve first and inject the token into the page, then submit:

```python
from playwright.sync_api import sync_playwright
from capdecode import CapDecode

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.goto("https://example.com/login")

    token = CapDecode().solve_turnstile(page.url, "0x4AAAAAAA...")
    page.evaluate(
        """(token) => {
            document.querySelector('[name="cf-turnstile-response"]').value = token;
        }""",
        token,
    )
    page.click("button[type=submit]")
```

With Selenium, the same idea: `driver.execute_script` sets the hidden input's `value` to the token before clicking submit.

## How it works

CapDecode exposes a small JSON API:

| Endpoint | Purpose |
|---|---|
| `POST /createTask` | Reserve the price and queue a task. Returns `taskId`. |
| `POST /getTaskResult` | Poll a task. `status` is `processing`, `completed` or `failed`. |
| `POST /getBalance` | Balance available for new tasks, in USD. |

This client wraps those calls:

1. `create_task()` sends `{"clientKey": key, "task": {...}}` and returns the `taskId`.
2. `wait_result()` polls `getTaskResult` every 2 seconds until the task is `completed` or `failed`.
3. A completed task keeps its charge; a failed task is refunded automatically. Errors never charge.
4. A request that timed out on your side can be retried with the same `idempotency_key` — you get the original task back instead of a second charge.

Timeout is about 130 seconds for Turnstile and 120–180 seconds for the browser-based challenges. The client default is 300 seconds.

## Error handling

```python
from capdecode import CapDecode, CapDecodeAPIError, TaskFailedError, TaskTimeoutError

client = CapDecode()
try:
    token = client.solve_turnstile("https://example.com/login", "0x4AAAAAAA...")
except TaskFailedError as exc:
    print("Solver failed, charge refunded:", exc.error_code)
except CapDecodeAPIError as exc:
    print("API rejected the request:", exc.error_code, exc.error_description)
except TaskTimeoutError as exc:
    # The task still exists — keep polling instead of paying for a new one
    result = client.wait_result(exc.task_id)
```

| Exception | Raised when |
|---|---|
| `CapDecodeAPIError` | Missing/invalid API key, invalid task, rate limit, insufficient balance, unsupported task type |
| `TaskFailedError` | Task was accepted but the solver could not finish it (price refunded) |
| `TaskTimeoutError` | No completion within the client-side `timeout` |
| `CapDecodeError` | Network error, non-JSON response, missing API key |

Full error code list: [capdecode.net/docs/errors](https://capdecode.net/docs/errors).

## Get an API key

1. Create an account at **[capdecode.net/register](https://capdecode.net/register)**.
2. Create an API key in the dashboard.
3. Top up your balance and start solving.

Pricing, refunds and thread plans are described on the **[pricing page](https://capdecode.net/pricing)**. A failed solve is refunded automatically, and requests that error are never charged.

## FAQ

**How do I solve Cloudflare Turnstile in Python?**
Create a CapDecode account, export your key as `CAPDECODE_API_KEY`, then call `CapDecode().solve_turnstile(page_url, sitekey)`. Put the returned token into the page's `cf-turnstile-response` field.

**Is there a free local Turnstile solver?**
There are open-source browser-based solvers, but they need a real browser, a clean IP and ongoing maintenance. CapDecode runs the browser for you and bills only completed solves. For a few solves a local script can be enough; for anything at scale the API is usually cheaper than maintaining browsers and proxies.

**Why is my Turnstile token rejected?**
Tokens are single-use and expire after about 5 minutes. Submit it from the same IP and user agent that solved it, and request it right before you submit.

**Does it work with Selenium, Playwright or requests?**
Yes. Solve first, then inject `cf-turnstile-response` before submitting the form, or send the token with your request. The solver itself does not touch your browser.

**Can I migrate from 2Captcha or CapSolver?**
Yes. CapDecode accepts the standard `/createTask` + `/getTaskResult` JSON shape and legacy task names such as `TurnstileTaskProxyless`. A 2Captcha-compatible text API (`/in.php`, `/res.php`) is also available — see the [docs](https://capdecode.net/docs).

**How many solves can run in parallel?**
The default pay-per-solve limit is 10 concurrent tasks; thread plans raise it up to 500. See `examples/batch_turnstile.py`.

**Are there docs for other challenge types?**
Yes — [DataDome](https://capdecode.net/docs/datadome), [AWS WAF](https://capdecode.net/docs/awswaf), [PerimeterX](https://capdecode.net/docs/perimeterx), [Akamai](https://capdecode.net/docs/akamai), [Imperva](https://capdecode.net/docs/imperva), [Interstitial](https://capdecode.net/docs/interstitial), [Aliyun](https://capdecode.net/docs/aliyun) and [OCR](https://capdecode.net/docs/ocr).

## Examples

| File | What it shows |
|---|---|
| [`examples/solve_turnstile.py`](examples/solve_turnstile.py) | Solve one Turnstile widget with error handling |
| [`examples/batch_turnstile.py`](examples/batch_turnstile.py) | Concurrent solves with a thread pool and idempotency keys |
| [`examples/check_balance.py`](examples/check_balance.py) | Read the account balance |

## Development

```bash
python -m unittest discover -s tests -v
```

Tests run against a local mock HTTP server — no API key and no network needed. CI runs on Python 3.9–3.13.

## Links

- Website: **[capdecode.net](https://capdecode.net)**
- API reference: **[capdecode.net/docs](https://capdecode.net/docs)**
- Cloudflare Turnstile solver API: **[capdecode.net/solvers/turnstile](https://capdecode.net/solvers/turnstile)**
- Pricing: **[capdecode.net/pricing](https://capdecode.net/pricing)**
- Support: **support@capdecode.net**

## Disclaimer

This is an unofficial client for the CapDecode API. Cloudflare, Turnstile, DataDome and other product names are trademarks of their respective owners; this project is not affiliated with or endorsed by them. Use it only on sites you own or have permission to test, and follow the target site's terms and applicable law.

## License

[MIT](LICENSE)
