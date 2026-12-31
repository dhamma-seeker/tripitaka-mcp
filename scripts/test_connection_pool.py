"""Regression test — คำขอแรกที่เข้ามาพร้อมกันต้องได้ connection pool ตัวเดียวกัน.

`get_pool()` สร้าง pool ตอนถูกเรียกครั้งแรก. ถ้าสอง thread เข้ามาพร้อมกันและต่างคน
ต่างสร้าง connection ที่ยืมจาก pool แรกจะถูกคืนเข้า pool ที่สอง แล้ว psycopg2 โยน
"trying to put unkeyed connection" ใส่ผู้ใช้. เทสนี้ถ่วงเวลาตอนสร้าง pool ให้จังหวะ
นั้นเกิดทุกครั้ง ไม่ต้องมีฐานข้อมูล.

ใช้:
    .venv/bin/python scripts/test_connection_pool.py

Exit code 0 ถ้าผ่าน, 1 ถ้า fail
"""

import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

THREADS = 8


def main() -> int:
    from db import connection

    created = []

    def slow_pool(**kwargs):
        time.sleep(0.05)
        created.append(object())
        return created[-1]

    barrier = Barrier(THREADS)

    def first_request(_):
        barrier.wait()
        return connection.get_pool()

    with (
        mock.patch("psycopg2.pool.ThreadedConnectionPool", slow_pool),
        mock.patch.dict(os.environ, {"DATABASE_URL": "postgresql://unused"}),
        mock.patch.object(connection, "_connection_pool", None),
        ThreadPoolExecutor(THREADS) as executor,
    ):
        pools = list(executor.map(first_request, range(THREADS)))

    if len(created) != 1 or len(set(map(id, pools))) != 1:
        print(f"❌ {THREADS} concurrent first requests created {len(created)} pools")
        return 1
    print(f"✅ {THREADS} concurrent first requests shared one pool")
    return 0


if __name__ == "__main__":
    sys.exit(main())
