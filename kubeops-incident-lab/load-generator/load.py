import json
import os
import sys
import time
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor

ORDER_URL = os.getenv(
  'ORDER_URL',
  'http://order-service:8080/orders',
)

ORDER_BODY = json.dumps({
  'sku': 'SKU-1',
  'quantity': 1,
}).encode()

WORKER_COUNT = 8
REQUEST_TIMEOUT_SECONDS = 12
REQUEST_DELAY_SECONDS = 1


def once():
  """Submit one order and return its status, latency and timestamp."""
  start = time.monotonic()

  try:
    request = urllib.request.Request(
      ORDER_URL,
      data=ORDER_BODY,
      headers={'Content-Type': 'application/json'},
      method='POST',
    )

    with urllib.request.urlopen(
      request,
      timeout=REQUEST_TIMEOUT_SECONDS
    ) as response:
      status = response.status

  except urllib.error.HTTPError as error:
    status = error.code

  except OSError:
    status = 0

  return {
    'status': status,
    'elapsed_ms': round((time.monotonic() - start) * 1000),
    'time': time.time(),
  }


def worker():
  """Continuously submit orders with a delay between requests."""
  while True:
    result = once()
    print(json.dumps(result), flush=True)
    time.sleep(REQUEST_DELAY_SECONDS)


def main():
  if '--once' in sys.argv:
    print(json.dumps(once()))
    return

  with ThreadPoolExecutor(max_workers=WORKER_COUNT) as pool:
    futures = [
      pool.submit(worker)
      for _ in range(WORKER_COUNT)
    ]

    for future in futures:
      future.result()


if __name__ == '__main__':
  main()
