#!/usr/bin/env python3
"""Tiny traffic generator for demos (standard library only).

  python scripts/loadgen.py --duration 60      # browse + log usage -> Grafana graphs move
  python scripts/loadgen.py --leak             # log 40 L at 2:30 AM -> overnight leak alert
"""
import argparse
import random
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from http.cookiejar import CookieJar

p = argparse.ArgumentParser()
p.add_argument("--base", default="http://localhost:8080")
p.add_argument("--email", default="asha@demo.com")
p.add_argument("--password", default="Demo@123")
p.add_argument("--duration", type=int, default=60, help="seconds to run")
p.add_argument("--leak", action="store_true", help="log an overnight (2:30 AM) usage entry and exit")
a = p.parse_args()

opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))


def call(path, data=None):
    body = urllib.parse.urlencode(data).encode() if data else None
    try:
        with opener.open(a.base + path, body, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


print("login:", call("/login", {"email": a.email, "password": a.password}))

if a.leak:
    s = call("/usage", {"category": "Other", "litres": "45", "note": "Simulated leak (demo)",
                        "date": datetime.now().strftime("%Y-%m-%d"), "time": "02:30"})
    print("leak entry logged:", s, "-> open the dashboard to see the red overnight alert")
    raise SystemExit

pages = ["/dashboard", "/usage", "/challenges", "/harvest", "/quality", "/leaderboard", "/report", "/api/dashboard", "/ready"]
end, n = time.time() + a.duration, 0
while time.time() < end:
    r = random.random()
    if r < .15:
        call("/usage", {"category": random.choice(["Laundry", "Cooking", "Cleaning", "Gardening"]),
                        "litres": str(random.randint(10, 80)), "date": datetime.now().strftime("%Y-%m-%d"),
                        "time": datetime.now().strftime("%H:%M")})
    elif r < .20:
        call("/does-not-exist")       # a few 404s so the status panel shows variety
    else:
        call(random.choice(pages))
    n += 1
    time.sleep(random.uniform(.1, .4))
print(f"sent {n} requests in {a.duration}s")
