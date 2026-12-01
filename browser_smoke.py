"""Capture verified screenshots in a fresh browser context."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:8501")
parser.add_argument("--browser", help="Path to a Chromium-based browser executable")
args = parser.parse_args()

directory = Path("screenshots")
directory.mkdir(exist_ok=True)
with sync_playwright() as session:
    browser = session.chromium.launch(executable_path=args.browser)
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(args.url)
    for tab, heading, name in [
        ("Decision simulator", "Decision simulator", "decision"),
        ("Model validation", "Independent holdout", "validation"),
        ("Portfolio monitoring", "Portfolio monitoring", "portfolio"),
        ("Cash flow and stress", "Cash flow and stress", "cashflow"),
    ]:
        if name != "decision":
            page.get_by_text(tab, exact=True).first.click()
        page.get_by_role("heading", name=heading, exact=True).wait_for(timeout=60000)
        if name == "decision":
            initial = page.get_by_test_id("stMetricValue").first.inner_text()
            field = page.get_by_role("spinbutton", name="90-day observed inflows ($)")
            field.fill("10000")
            field.press("Enter")
            page.wait_for_function(
                "(prior) => document.querySelector('[data-testid=stMetricValue]').textContent !== prior",
                arg=initial)
            field.fill("58000")
            field.press("Enter")
            page.wait_for_function(
                "(prior) => document.querySelector('[data-testid=stMetricValue]').textContent === prior",
                arg=initial)
        final_text = {
            "decision": "XGBoost explanation",
            "validation": "Quarterly backtest",
            "portfolio": "Consecutive month-end transitions",
            "cashflow": "Stressed illustrative loss",
        }[name]
        target = page.get_by_text(final_text, exact=True)
        target.wait_for(timeout=30000)
        if name == "validation":
            page.get_by_test_id("stDataFrame").nth(2).wait_for(timeout=30000)
        if name == "portfolio":
            page.get_by_test_id("stDataFrame").nth(1).wait_for(timeout=30000)
        assert not page.get_by_test_id("stException").count()
        height = page.get_by_test_id("stMain").evaluate("(element) => element.scrollHeight")
        page.set_viewport_size({"width": 1440, "height": max(1000, height + 40)})
        page.get_by_test_id("stMain").evaluate("(element) => element.scrollTo(0, 0)")
        page.wait_for_timeout(1800)
        page.screenshot(path=directory / f"{name}.png", full_page=True)
        page.set_viewport_size({"width": 1440, "height": 1000})
        print(f"Verified {heading}")
    assert not errors, errors
    browser.close()
