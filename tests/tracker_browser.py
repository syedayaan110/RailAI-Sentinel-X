"""Exercise both layouts without contacting the live train provider."""

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

PUBLIC = Path(__file__).resolve().parents[1] / "public"


def exercise(browser, width, motion):
    page = browser.new_page(
        viewport={"width": width, "height": 820},
        service_workers="block",
        reduced_motion=motion,
    )
    page.set_default_timeout(7000)
    problems = []
    page.on("pageerror", lambda error: problems.append(str(error)))
    searches = []
    maps = []
    lookups = []
    reports = []

    def serve(route):
        url = urlsplit(route.request.url)
        if url.hostname == "unpkg.com":
            maps.append(url.path)
        if url.hostname != "tracker.test":
            return route.abort()
        if url.path == "/api/v7/live/config":
            return route.fulfill(json={"configured": True, "storage": "private-blob"})
        if url.path == "/api/v7/live/track":
            lookups.append(url.path)
            if reports:
                return route.fulfill(json=reports.pop(0))
            return route.fulfill(status=503, json={"detail": "Test outage."})
        if url.path == "/api/v7/search":
            searches.append(url.query)
            return route.fulfill(
                json={
                    "matches": [
                        {
                            "number": "12002",
                            "name": "Shatabdi",
                            "from_name": "Delhi",
                            "to_name": "Bhopal",
                            "segment": ["NDLS", "BPL"],
                        }
                    ]
                }
            )
        file = PUBLIC / (url.path.lstrip("/") or "index.html")
        if file.is_file() and file.resolve().is_relative_to(PUBLIC):
            return route.fulfill(path=file)
        return route.fulfill(status=404, json={})

    page.route("**/*", serve)
    page.goto("https://tracker.test/")
    page.wait_for_selector("#stations .stop.next")
    assert page.inner_text("#badge") == "12002"
    assert page.inner_text("#routeDetails") == "MRA · 275 / 709 km"
    page.select_option("#myStop", "7/LAR")
    assert "Expected 11:30 IST" in page.inner_text("#goalTime")
    assert "2 stops before yours" in page.inner_text("#goalState")
    page.click("#playDemo")
    assert page.inner_text("#playLabel") == "Pause"
    page.click("#playDemo")
    assert page.inner_text("#playLabel") == "Play demo"
    page.click("#stepForward")
    assert "Your stop is next" in page.inner_text("#goalState")
    page.click("#stepForward")
    assert "Reached your stop" in page.inner_text("#goalState")
    page.click("#stepBack")
    assert "Your stop is next" in page.inner_text("#goalState")
    page.click("#clearGoal")
    assert page.is_hidden("#destination")
    assert not lookups
    page.select_option("#findStop", "7")
    assert "Lalitpur" in page.inner_text("#stopName")
    page.click("#resetStop")
    assert not page.is_visible("#stopInfo")
    flag = page.get_by_role("img", name="Flag of India")
    assert flag.is_visible() and flag.evaluate("(img) => img.naturalWidth > 0")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.locator("#stations .stop.next").count() == 1
    cue = page.locator("#stations .stop.next").evaluate(
        "(e) => getComputedStyle(e,'::after').animationName"
    )
    assert cue == ("none" if motion == "reduce" else "next-stop")
    page.fill("#number", "NDLS → BPL")
    page.wait_for_selector("#matches .segment")
    assert "route_only=true" in searches[-1]
    page.press("#number", "ArrowDown")
    assert page.get_attribute("#number", "aria-activedescendant") == "result-0"
    page.press("#number", "Enter")
    assert page.input_value("#number") == "12002"
    assert not lookups
    searches.clear()
    page.fill("#number", "Delhi")
    page.press("#number", "Enter")
    page.wait_for_selector("#suggest button")
    page.wait_for_timeout(420)
    assert len(searches) == 1 and page.is_visible("#suggest")
    page.click("#suggest button")
    page.click("#track")
    page.wait_for_selector("#message")
    assert len(lookups) == 1 and "Test outage" in page.inner_text("#message")
    assert not page.get_attribute("#lookup", "aria-busy")
    assert page.is_enabled("#track") and page.inner_text("#badge") == "12002"
    if width < 760:
        assert not maps
        page.click("#mapTab")
    page.wait_for_selector("#map p")
    assert len(maps) == 2
    assert "unavailable" in page.inner_text("#map")
    assert page.locator("#map .route-sketch [role=button]").count() == 10
    page.locator("#map .route-sketch [role=button]").first.press("Enter")
    assert "New Delhi" in page.inner_text("#position")
    # Use synthetic responses to check real report transitions without provider traffic.
    ist = timezone(timedelta(hours=5, minutes=30))
    now = datetime.now(ist)
    for day_offset, fresh in [(0, True), (0, True), (0, False), (1, True)]:
        trip = json.loads((PUBLIC / "tracker/sample.json").read_text())["trip"]
        trip.update(
            trainNumber="12003",
            isLive=True,
            trackingMode="real-time",
            startDate=(now.date() + timedelta(days=day_offset)).isoformat(),
            lastUpdatedAt=(now - timedelta(minutes=1 if fresh else 20)).isoformat(),
        )
        station = trip["route"][6]
        station["scheduledArrival"] = (now + timedelta(hours=2)).isoformat()
        station["actualArrival"] = (now + timedelta(hours=2, minutes=9)).isoformat()
        reports.append({"trip": trip, "learning": {"fresh": fresh, "count": 0}})
    page.fill("#number", "12003")
    page.click("#track")
    page.wait_for_function("document.getElementById('badge').textContent === '12003'")
    assert page.is_hidden("#demo")
    page.select_option("#myStop", "7/LAR")
    assert "Expected" in page.inner_text("#goalTime")
    for _ in range(3):
        page.click("#refresh")
        page.wait_for_function("!document.getElementById('refresh').disabled")
        if len(reports) == 2:
            assert page.input_value("#myStop") == "7/LAR"
        elif len(reports) == 1:
            assert "Scheduled" in page.inner_text("#goalTime")
            assert "PF " not in page.inner_text("#goalState")
    assert not reports and page.is_hidden("#destination")
    assert not problems, problems
    print("PASS tracker, motion, suggestions and failed lookup recovery", width, motion)
    page.close()


if __name__ == "__main__":
    with sync_playwright() as driver:
        browser = driver.chromium.launch(executable_path=os.getenv("CHROME_BIN"))
        try:
            for layout in [(360, "reduce"), (390, "no-preference"), (1280, "no-preference")]:
                exercise(browser, *layout)
        finally:
            browser.close()
