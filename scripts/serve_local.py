#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Máy chủ tĩnh chạy thử cục bộ cho Japan News 24h (mô phỏng giống môi trường Vercel Static).
Mặc định phục vụ thư mục `public/` tại http://localhost:8095 kèm header CORS cho `/data/news.json`.
"""

import os
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLIC_DIR = os.path.join(PROJECT_ROOT, "public")


class JapanNewsHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=PUBLIC_DIR, **kwargs)

    def end_headers(self):
        if self.path.startswith("/data/news.json"):
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8095
    srv = ThreadingHTTPServer(("0.0.0.0", port), JapanNewsHandler)
    print(f"[Japan News 24h] Local preview running at: http://localhost:{port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
