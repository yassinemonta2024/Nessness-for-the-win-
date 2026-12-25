"""Replay authorized P6 snapshots and evaluate labeled visits locally."""
import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

from playwright.sync_api import sync_playwright

from p6 import URL
from terminal.bridge import decide
from terminal.console import show

READER = Path(__file__).parent / "extension" / "bulletin.js"


def snapshot(page, path):
    # A fresh, network-isolated document for each capture. Only our reader runs.
    html = path.read_text(encoding="utf-8-sig")
    page.goto(URL)
    page.evaluate("""html => {
        const doc = new DOMParser().parseFromString(html, 'text/html')
        document.body.replaceChildren(...doc.body.childNodes)
    }""", html)
    meta = page.evaluate(r"""() => {
        const root = document.querySelector('main')
        const capture = document.querySelector('h1')?.textContent.trim().split(/\s+/).pop()
        const header = document.querySelector('header')
        const round = header?.textContent.match(/(?:Manche|Round)\s+([^\s·]+)/iu)?.[1]
        const observed = header?.querySelector('time[datetime]')?.dateTime
        if (!root || !capture || !round || !observed) return null
        root.id = 'sec-bulletin'
        root.dataset.capture = capture
        root.dataset.observed = observed
        return {capture, round, observed}
    }""")
    if not meta:
        raise ValueError(f"{path.name}: missing main, capture, round or observation time")
    data = page.evaluate("() => {\n" + READER.read_text(encoding="utf8") + "\nreturn readBulletin()}")
    result = decide(data)
    result.update(meta, file=path.name, mode="snapshot", round_source="header")
    return result


def snapshots(paths):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(offline=True, service_workers="block")
        policy = "default-src 'none'; base-uri 'none'; form-action 'none'; style-src 'unsafe-inline'"
        page.route("**/*", lambda r: r.fulfill(
            content_type="text/html", headers={"Content-Security-Policy": policy},
            body="<!doctype html><body></body>") if r.request.url == URL else r.abort())
        try:
            return [snapshot(page, path) for path in paths]
        finally:
            browser.close()


def audit(path):
    counts = {12: Counter(), 15: Counter()}
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for line, row in enumerate(csv.DictReader(stream), 2):
            try:
                key, truth = row["visit"].strip(), row["truth"]
                passed = row["challenge_pass"]
                views, decoys = int(row["views_60s"]), int(row["decoys_60s"])
                if (not key or key in seen or truth not in ("legitimate", "automated")
                        or passed not in ("0", "1") or min(views, decoys) < 0):
                    raise ValueError
            except (KeyError, AttributeError, TypeError, ValueError) as exc:
                raise ValueError(f"{path.name}, line {line}: invalid or duplicate visit") from exc
            seen.add(key)
            for threshold, matrix in counts.items():
                block = passed == "0" and (views > threshold or (views > 6 and decoys >= 2))
                if threshold == 12 and row.get("decision") != ("block" if block else "allow"):
                    raise ValueError(f"{path.name}, line {line}: inconsistent recorded decision")
                matrix[truth, block] += 1
    if not seen:
        raise ValueError(f"{path.name}: no visits")
    policies = {}
    for threshold, matrix in counts.items():
        policies[threshold] = {}
        for label in ("legitimate", "automated"):
            blocked = matrix[label, True]
            total = blocked + matrix[label, False]
            policies[threshold][label] = dict(blocked=blocked, total=total,
                                              rate=blocked / total if total else None)
    return dict(file=path.name, visits=len(seen), policies=policies)


def show_audit(report):
    print(f"\nAUDIT | {report['file']} | {report['visits']} visits")
    for threshold, groups in report["policies"].items():
        print(f"Threshold {threshold}")
        for label, data in groups.items():
            rate = "undefined" if data["rate"] is None else f"{data['rate']:.2%}"
            print(f"  {label.capitalize()} visits blocked   {data['blocked']}/{data['total']}   {rate}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path, help="P6 HTML or CSV files, or a practice directory")
    parser.add_argument("--json", action="store_true", help="write structured evidence to stdout")
    args = parser.parse_args()
    files = []
    for path in args.files or [Path.home() / "Downloads"]:
        if path.is_dir():
            # Only select P6 practice names in a shared Downloads folder.
            for stem, suffix in [(f"{i:02}", ".html") for i in range(1, 9)] + [("visites", ".csv")]:
                found = [path / f"{stem}{copy}{suffix}" for copy in ("", " (1)")]
                existing = [f for f in found if f.is_file()]
                if not existing:
                    parser.error(f"Missing {stem}{suffix}. Pass individual files for a partial replay.")
                if len(existing) == 2 and existing[0].read_bytes() != existing[1].read_bytes():
                    parser.error(f"Different copies of {stem}{suffix}. Pass an explicit path.")
                files.append(existing[0])
        elif path.suffix.lower() in (".html", ".csv") and path.is_file():
            files.append(path)
        else:
            parser.error(f"Expected a P6 HTML or CSV file: {path}")
    html = [p for p in files if p.suffix.lower() == ".html"]
    results = snapshots(html) if html else []
    audits = [audit(p) for p in files if p.suffix.lower() == ".csv"]
    if args.json:
        print(json.dumps(dict(snapshots=results, audits=audits), ensure_ascii=False, indent=2))
    else:
        for result in results:
            print(result["file"])
            show(result, rtl="native")
        for report in audits:
            show_audit(report)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8")
    try:
        main()
    except (OSError, ValueError, csv.Error) as exc:
        sys.exit(f"P6 · {exc}")
