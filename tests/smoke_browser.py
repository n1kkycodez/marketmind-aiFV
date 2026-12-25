"""Starts the real app and clicks through it in a real browser (run by GitHub Actions)."""
import pathlib
import subprocess
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = "http://localhost:8501"

server = subprocess.Popen(
    [sys.executable, "-m", "streamlit", "run", "app.py", "--server.headless=true", "--server.port=8501"], cwd=ROOT
)
try:
    for _ in range(60):
        try:
            urllib.request.urlopen(f"{URL}/_stcore/health", timeout=2)
            break
        except OSError:
            time.sleep(1)
    with sync_playwright() as p:
        page = p.chromium.launch().new_page()
        page.goto(URL)
        page.get_by_role("button", name="Enter Learn").click(timeout=60_000)
        page.get_by_role("button", name="Start as a guest").click(timeout=60_000)
        page.get_by_text("I understand", exact=False).first.wait_for(timeout=60_000)
        print("Landing page and guest sign-in rendered in a real browser.")
finally:
    server.terminate()
