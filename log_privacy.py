"""ตัดข้อมูลของผู้เรียกออกจาก log ของ uvicorn.

หน้า /privacy/ บอกผู้ใช้ว่าเราไม่บันทึก IP และคำค้นของคำขอปกติ แต่ access log
ของ uvicorn มีทั้ง IP และ query string (เช่น /read/search?q=...) จึงตัดสองอย่างนี้
ก่อนเขียน เหลือ method, path และ status ไว้หาปัญหา.

ตรวจด้วย scripts/test_log_privacy_app.py.
"""

from __future__ import annotations

import logging


class _NoClientDetails(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if record.name == "uvicorn.access":
            if not (isinstance(args, tuple) and len(args) == 5):
                return False  # รูปแบบเปลี่ยน: ไม่เขียนเลย ดีกว่าเขียน IP
            _, method, path, version, status = args
            record.args = ("-", method, str(path).partition("?")[0], version, status)
        elif "WebSocket %s" in str(record.msg) and isinstance(args, tuple):
            # uvicorn.error เขียน IP กับ path ของ WebSocket: (client, path, ...)
            record.args = ("-", str(args[1]).partition("?")[0], *args[2:])
        return True


_FILTER = _NoClientDetails()


def strip_client_details() -> None:
    """เรียกก่อนหรือหลัง uvicorn ตั้งค่า log ก็ได้ เพราะ dictConfig ไม่ลบ filter."""
    for name in ("uvicorn.access", "uvicorn.error"):
        logging.getLogger(name).addFilter(_FILTER)
