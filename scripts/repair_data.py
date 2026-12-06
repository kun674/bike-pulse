# -*- coding: utf-8 -*-
"""
repair_data.py — 校验压缩包完整性，按 Content-Length 断点续传补齐
用法: python -u scripts/repair_data.py
"""
import os
import time
import socket
import urllib.request
import zipfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, 'data-raw')
TRIP_URL = "https://s3.amazonaws.com/tripdata/JC-{m}-citibike-tripdata.csv.zip"
MONTHS = ["2024%02d" % m for m in range(1, 13)]
socket.setdefaulttimeout(60)


def remote_size(url):
    r = urllib.request.urlopen(urllib.request.Request(url, method='HEAD',
                              headers={'User-Agent': 'Mozilla/5.0'}), timeout=40)
    return int(r.headers['Content-Length'])


def zip_ok(path):
    try:
        with zipfile.ZipFile(path) as z:
            bad = z.testzip()
            return bad is None
    except Exception:
        return False


def fill(url, path, total, tries=30):
    for attempt in range(1, tries + 1):
        if os.path.exists(path) and os.path.getsize(path) == total and zip_ok(path):
            return True
        have = os.path.getsize(path) if os.path.exists(path) else 0
        if have > total:            # 脏文件，删掉重来
            os.remove(path); have = 0
        if have == total and not zip_ok(path):
            os.remove(path); have = 0
        hdr = {'User-Agent': 'Mozilla/5.0'}
        if have:
            hdr['Range'] = 'bytes=%d-' % have
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=90) as r, \
                    open(path, 'r+b' if have else 'wb') as f:
                if have:
                    f.seek(have)
                got = 0
                while True:
                    b = r.read(65536)
                    if not b:
                        break
                    f.write(b)
                    got += len(b)
        except Exception as e:
            print('    retry %d (%s), have=%d/%d' % (attempt, type(e).__name__,
                                                     os.path.getsize(path) if os.path.exists(path) else 0, total),
                  flush=True)
            time.sleep(2)
            continue
        sz = os.path.getsize(path)
        if sz == total and zip_ok(path):
            print('  [fixed] %-42s %.2f MB' % (os.path.basename(path), sz / 1e6), flush=True)
            return True
        print('    partial %d/%d, continue' % (sz, total), flush=True)
    print('  [STILL BAD] %s' % path, flush=True)
    return False


def main():
    bad = 0
    for m in MONTHS:
        url = TRIP_URL.format(m=m)
        path = os.path.join(RAW, 'JC-%s-citibike-tripdata.csv.zip' % m)
        total = remote_size(url)
        cur = os.path.getsize(path) if os.path.exists(path) else 0
        ok = zip_ok(path) and cur == total
        print('%-42s local=%.2f MB remote=%.2f MB %s' % (os.path.basename(path), cur / 1e6, total / 1e6,
                                                         'OK' if ok else 'REPAIR'), flush=True)
        if not ok:
            if not fill(url, path, total):
                bad += 1
    print('DONE bad=%d' % bad, flush=True)


if __name__ == '__main__':
    main()
