"""ML testing workbench: open a document or code file, then test, debug, repair and export tests in the browser.

    python web_app.py                  # http://127.0.0.1:8765 opens in your browser
    python web_app.py --port 9000 --no-browser

Languages: Python, Java, C and C++,
as source files or inside PDF / DOCX / Markdown / notebook / HTML / text documents.
"""
from __future__ import annotations

import argparse

from webapp.server import serve

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true", help="do not open a browser window")
    args = parser.parse_args()
    serve(args.port, open_browser=not args.no_browser)
