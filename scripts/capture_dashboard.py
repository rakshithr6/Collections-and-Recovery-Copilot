"""Capture a non-empty Phoenix UI dashboard screenshot -> reports/dashboard.png."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import settings

DASHBOARD_PNG_PATH = ROOT_DIR / "reports" / "dashboard.png"


def capture_phoenix_dashboard(port: int | None = None, out_path: Path | None = None) -> Path:
    """Open Phoenix UI at localhost:{port}/projects, select collections-copilot, and screenshot."""
    from playwright.sync_api import sync_playwright

    p_port = port or settings.phoenix_port
    dest = out_path or DASHBOARD_PNG_PATH
    dest.parent.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        page = context.new_page()
        page.goto(f"http://127.0.0.1:{p_port}/projects", wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(1500)

        # Click the collections-copilot project link/row
        proj_locator = page.get_by_text(settings.phoenix_project_name, exact=False).first
        proj_locator.click(timeout=15000)
        page.wait_for_load_state("networkidle", timeout=20000)
        page.wait_for_timeout(2000)

        # If a Metrics/Dashboards tab exists, click it to show latency/tokens/cost; otherwise stay on Traces
        for tab_name in ("Metrics", "Dashboards"):
            tab = page.get_by_role("tab", name=tab_name)
            if tab.count() > 0:
                tab.first.click()
                page.wait_for_timeout(2000)
                break

        body_text = page.inner_text("body")
        if "No traces uploaded yet" in body_text:
            browser.close()
            raise RuntimeError("Phoenix UI still shows 'No traces uploaded yet'!")

        page.screenshot(path=str(dest), full_page=True)
        browser.close()

    print(f"Captured non-empty Phoenix dashboard -> {dest}")
    return dest


if __name__ == "__main__":
    capture_phoenix_dashboard()
