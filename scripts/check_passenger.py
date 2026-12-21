"""Browser smoke test. Only uses sample data, a historical query and simulated GPS."""

import argparse
import os

from playwright.sync_api import expect, sync_playwright


def verify(base):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        for width in (390, 1280):
            errors = []
            page = browser.new_page(viewport={"width": width, "height": 920})
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.add_init_script(
                """
                navigator.geolocation.watchPosition = (ok, fail) => {
                    window.testFix = ok;
                    window.testError = fail;
                    return 42;
                };
                navigator.geolocation.clearWatch = () => window.testStopped = true;
                """
            )
            page.goto(base, wait_until="domcontentloaded")
            start = page.locator("#ride-start")
            start.click()
            page.evaluate("testError({code:1})")
            expect(page.get_by_text("Location permission denied", exact=False)).to_be_visible()
            start.click()
            page.evaluate(
                """testFix({coords: {latitude:25.1, longitude:78.1, accuracy:5,
                  speed:20}, timestamp:Date.now()})"""
            )
            expect(page.locator("#ride-speed")).to_have_text("72")
            page.locator("#ride-stop").click()
            assert page.evaluate("testStopped")
            page.fill("#pastNo", "12002")
            page.locator("#showHistory").click()
            page.select_option("#stationChoice", "LAR")
            expect(page.locator("#historyBody")).to_contain_text("Median delay")
            assert page.evaluate("document.body.scrollWidth") <= width
            page.wait_for_function("navigator.serviceWorker.controller !== null", timeout=30000)
            page.context.set_offline(True)
            page.reload(wait_until="domcontentloaded")
            expect(start).to_be_visible()
            expect(page.locator("#offline")).to_be_visible()
            assert not errors, errors
            page.context.close()
            print(f"Passed at {width}px")
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base", nargs="?", default="http://127.0.0.1:8000")
    verify(parser.parse_args().base)
