# -*- coding: utf-8 -*-
"""
fetch_data.py — 并发 + 断点续传下载
Citi Bike JC 2024 月度数据 + NOAA 中央公园气象(尾部区间)
用法: python -u scripts/fetch_data.py
"""
import os
import time
import socket
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "data-raw")
os.makedirs(RAW, exist_ok=True)

TRIP_URL = "https://s3.amazonaws.com/tripdata/JC-{m}-citibike-tripdata.csv.zip"
MONTHS = ["2024%02d" % m for m in range(1, 13)]
NOAA_URL = ("https://www.ncei.noaa.gov/data/global-historical-climatology-network-daily/"
            "access/USW00094728.csv")
NOAA_PATH = os.path.join(RAW, "ghcnd_2024_tail.csv")
NOAA_TOTAL = 17850677
NOAA_TAIL = 1500000

socket.setdefaulttimeout(90)


def fetch(url, path, total_hint=None, tries=10):
    """支持断点续传：.part 已存在则从断点继续"""
    if os.path.exists(path):
        print("[cached] %-40s %6.2f MB" % (os.path.basename(path), os.path.getsize(path) / 1e6), flush=True)
        return True
    for attempt in range(1, tries + 1):
        tmp = path + ".part"
        have = os.path.getsize(tmp) if os.path.exists(tmp) else 0
        if total_hint and have >= total_hint:
            os.replace(tmp, path)
            return True
        hdr = {"User-Agent": "Mozilla/5.0"}
        if have:
            hdr["Range"] = "bytes=%d-" % have
        try:
            t0 = time.time()
            req = urllib.request.Request(url, headers=hdr)
            with urllib.request.urlopen(req, timeout=90) as r, open(tmp, "ab" if have else "wb") as f:
                if have and r.status != 206:
                    # 服务器不支持续传，重头来
                    f.close()
                    os.remove(tmp)
                    have = 0
                    f = open(tmp, "wb")
                n = have
                last = time.time()
                while True:
                    chunk = r.read(32768)
                    if not chunk:
                        break
                    f.write(chunk)
                    n += len(chunk)
                    last = time.time()
                    if n - have > 2 * 1024 * 1024:
                        break
            size = os.path.getsize(tmp)
            if total_hint and size < total_hint:
                raise IOError("incomplete %d/%d" % (size, total_hint))
            if not total_hint and size < 2000:
                raise IOError("too small %d" % size)
            os.replace(tmp, path)
            print("[ok] %-40s %6.2f MB" % (os.path.basename(path), size / 1e6), flush=True)
            return True
        except Exception as e:
            print("[retry %d] %-30s %s" % (attempt, os.path.basename(path), type(e).__name__), flush=True)
            time.sleep(3)
    print("[FAIL] %s" % url, flush=True)
    return False


def get_noaa():
    """文件按日期升序，只取尾部 ~1.5MB 覆盖 2024 年"""
    if os.path.exists(NOAA_PATH):
        return True
    tmp = NOAA_PATH + ".part"
    for attempt in range(1, 12):
        try:
            req = urllib.request.Request(NOAA_URL, headers={
                "User-Agent": "Mozilla/5.0",
                "Range": "bytes=%d-%d" % (NOAA_TOTAL - NOAA_TAIL, NOAA_TOTAL - 1)
            })
            data = b""
            with urllib.request.urlopen(req, timeout=90) as r:
                while True:
                    b = r.read(32768)
                    if not b:
                        break
                    data += b
            if len(data) < 100000:
                raise IOError("small %d" % len(data))
            open(NOAA_PATH, "wb").write(data)
            print("[ok] NOAA tail %6.2f MB" % (len(data) / 1e6), flush=True)
            return True
        except Exception as e:
            print("[retry %d] NOAA %s %s" % (attempt, type(e).__name__, e), flush=True)
            time.sleep(3)
    return False


def main():
    t0 = time.time()
    jobs = []
    for m in MONTHS:
        jobs.append((TRIP_URL.format(m=m), os.path.join(RAW, "JC-%s-citibike-tripdata.csv.zip" % m)))
    with ThreadPoolExecutor(max_workers=12) as ex:
        res = list(ex.map(lambda j: fetch(j[0], j[1]), jobs))
    ok = get_noaa()
    print("DONE trips_ok=%d/%d noaa=%s elapsed=%.0fs" % (sum(res), len(res), ok, time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
