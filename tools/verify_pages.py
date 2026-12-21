"""Check the published files and optionally exercise the app offline in Chromium."""

import argparse
import csv
from pathlib import Path
import re
import time
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen


PUBLIC = Path(__file__).resolve().parents[1] / "public"
DECK_FILES = ("script", "words", "phrases")
READING_CASES = (
    ("word", "কেমন", ("kemon", "kaemon", "kaimon"), ("kimon", "khaimon")),
    ("word", "আপনি", ("apni", "aapni", "aapnee"), ("apna", "aani")),
    ("word", "কেন", ("keno", "kano"), ("kaino",)),
    ("word", "সৃজন", ("srijan", "shrijon"), ("siron",)),
    ("word", "জামা", ("jama", "jaamaa"), ("jamaa",)),
    ("word", "কি", ("ki", "kee"), ("ke",)),
    ("word", "কী", ("ki", "kee"), ("ke",)),
    ("script", "কা", ("ka", "kaa"), ("kha", "khaa")),
    ("script", "খা", ("kha", "khaa"), ("ka", "kaa")),
    ("script", "তা", ("ta",), ("ṭa",)),
    ("script", "টা", ("ta", "ṭa"), ("tha",)),
    ("phrase", "আপনি কেমন আছেন?", ("aapni kaimon achhen", "AAPNI kaimon achen?"),
     ("aapni kaimon", "kaimon aapni achen", "aapni kaimon ache", "aapni bhalo kaimon achen")),
    ("phrase", "আমি ভালো আছি।", ("aami valo achhi", "ami valo achi"), ("ami achhi bhalo",)),
    ("phrase", "ঊর্মিদি, একটু আস্তে বলবেন?", ("urmi di ektu aste bolben",), ("di urmi ektu aste bolben",)),
)
CHECK_READINGS = """async cases => {
    const {loadDeck, readingMatches} = await import(new URL("./core.js", document.baseURI));
    const deck = await loadDeck();
    const failures = [];
    for (const [kind, bangla, accepted, rejected] of cases) {
        const item = deck.find(row => row.kind === kind && row.bn === bangla);
        if (!item) {
            failures.push(`missing ${bangla}`);
            continue;
        }
        for (const value of accepted) {
            if (!readingMatches(value, item)) failures.push(`${bangla} rejected ${value}`);
        }
        for (const value of rejected) {
            if (readingMatches(value, item)) failures.push(`${bangla} accepted ${value}`);
        }
    }
    return failures;
}"""


def verify_files(base_url):
    worker = (PUBLIC / "sw.js").read_text(encoding="utf-8")
    assets = re.findall(r'"\./([^"]+)"', worker.split("const assetURLs")[0])
    if not assets or "index.html" not in assets:
        raise ValueError("Could not find the app's precached files in sw.js.")

    files = [("", "index.html"), ("sw.js", "sw.js"), *((path, path) for path in assets)]
    for remote, local in files:
        url = urljoin(base_url, remote)
        request = Request(url, headers={"Cache-Control": "no-cache"})
        with urlopen(request, timeout=10) as response:
            if response.geturl() != url:
                raise ValueError(f"{url} redirected to {response.geturl()}.")
            if response.read() != (PUBLIC / local).read_bytes():
                raise ValueError(f"{url} differs from the local release.")

    counts = {}
    for group in DECK_FILES:
        with (PUBLIC / "data" / f"{group}.csv").open(encoding="utf-8", newline="") as file:
            counts[group] = sum(1 for _ in csv.DictReader(file))
    summary = ", ".join(f"{count} {group}" for group, count in counts.items())
    print(f"Verified {base_url} and all {len(assets)} offline assets ({summary}).")
    return counts["phrases"]


def verify_browser(base_url, phrase_count):
    from playwright.sync_api import expect, sync_playwright

    with (PUBLIC / "data" / "script.csv").open(encoding="utf-8", newline="") as file:
        first_script = next(csv.DictReader(file))

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(**playwright.devices["Pixel 7"])
        try:
            page = context.new_page()
            page.goto(base_url)
            expect(page.get_by_text("Ready for offline use", exact=True)).to_be_visible(timeout=30_000)

            context.set_offline(True)
            page.close()
            page = context.new_page()
            response = page.goto(base_url)
            if response is None or not response.from_service_worker:
                raise ValueError("The offline page did not load from the service worker.")
            failures = page.evaluate(CHECK_READINGS, READING_CASES)
            if failures:
                raise ValueError(f"Offline reading checks failed: {', '.join(failures)}")
            page.get_by_role("link", name="Deck", exact=True).click()
            page.get_by_role("button", name="Phrases", exact=True).click()
            expect(page.locator("#deck-count")).to_have_text(f"{phrase_count} items")

            page.get_by_role("link", name="Practice", exact=True).click()
            page.get_by_role("button", name="Words", exact=True).click()
            expect(page.get_by_text(re.compile("waiting on script practice"))).to_be_visible()
            expect(page.get_by_role("button", name="Practice new items")).to_have_count(0)
            page.get_by_role("button", name="All items", exact=True).click()
            page.locator("#item-count").fill("1")
            page.get_by_role("button", name="Practice new items").click()
            expect(page.locator(".prompt-text")).to_have_text(first_script["bn"])
            page.locator("#roman").fill(first_script["roman"])
            page.get_by_role("button", name="Check reading").click()
            expect(page.locator(".reading-ipa")).to_have_text(f"IPA /{first_script['ipa']}/")
            page.get_by_role("button", name=re.compile(re.escape(first_script["answer"]))).click()
            expect(page.get_by_role("heading", name="Both answers correct")).to_be_visible()

            page.close()
            page = context.new_page()
            page.goto(urljoin(base_url, "#progress"))
            metric = page.locator(".metric").filter(has_text="Items started")
            expect(metric.locator(".metric-number")).to_have_text("1")
        finally:
            context.close()
            browser.close()
    print("Chromium reopened offline, checked reading variants, and saved a completed review.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", help="HTTPS address of the published app")
    parser.add_argument("--browser", action="store_true", help="also run Chromium with Playwright")
    parser.add_argument("--wait", type=int, default=0, help="seconds to allow for deployment propagation")
    args = parser.parse_args()
    address = urlsplit(args.site)
    if address.scheme != "https" or not address.netloc or address.query or address.fragment:
        parser.error("site must be an HTTPS address without a query or fragment")
    base_url = args.site.rstrip("/") + "/"
    deadline = time.monotonic() + args.wait
    while True:
        try:
            phrase_count = verify_files(base_url)
            break
        except (OSError, ValueError) as error:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                parser.exit(1, f"Verification failed: {error}\n")
            print(f"Waiting for Pages: {error}", flush=True)
            time.sleep(min(5, remaining))
    if args.browser:
        verify_browser(base_url, phrase_count)


if __name__ == "__main__":
    main()
