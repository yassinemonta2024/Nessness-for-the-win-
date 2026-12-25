import sys
import unicodedata


def display_phrase(text, rtl="auto"):
    """Adaptation visuelle pour consoles sans rendu bidirectionnel, jamais pour les données."""
    if rtl == "native" or not sys.stdout.isatty():
        return text
    if rtl == "auto" and sys.platform != "win32":
        return text
    if not any(unicodedata.bidirectional(ch) in ("AL", "R") for ch in text):
        return text
    try:
        from arabic_reshaper import ArabicReshaper
        from bidi import get_display
    except ImportError:
        print("Arabic display support is unavailable. Install the packages in requirements.txt.", file=sys.stderr)
        return text
    shaper = ArabicReshaper(configuration={"delete_harakat": False, "shift_harakat_position": True})
    return get_display(shaper.reshape(text))


def show(report, rtl="auto"):
    status = report["status"]
    print(f"\nNessness for the win · P6 · {status}")
    if report.get("phrase"):
        print("Confirmed phrase  ", display_phrase(report["phrase"], rtl))
    elif report.get("preview"):
        print("Unconfirmed preview  ", display_phrase(report["preview"], rtl))
    if report.get("capture"):
        print("Capture", report["capture"])
    if report.get("round"):
        print("Round", report["round"], "· source", report["round_source"])
        print("Observed at", report["observed"])
    for c in report.get("candidates", []):
        print(f"  {c['source'] or '?':12} {c['version'] or '-':8} {c['reason']} {c.get('issue', '')}")
        if c.get("label"):
            print("    Label", c["label"])
        if c.get("start") and c.get("end"):
            print(f"    Validity period [{c['start']}, {c['end']})")
        if c.get("published"):
            print("    Published at", c["published"])
        elif c.get("effectivePublication"):
            print("    Publication inferred from validity start", c["effectivePublication"])
        if c["reason"] == "ELIGIBLE" and status != "FOUND":
            print("    Candidate", display_phrase(c["phrase"], rtl))
        if c.get("dateCheck"):
            dates = c["dateCheck"]
            print("    Detected validity dates", ", ".join(dates["interval"]) or "none")
            print("    Detected publication time", ", ".join(dates["publication"]) or "unknown")
    if any(c.get("issue") == "CONFLICTING_DATES" for c in report.get("candidates", [])):
        print("Conflicting dates. Check the publication time and validity period for this round.")
    elif any(c.get("issue") == "MISSING_PUBLICATION" for c in report.get("candidates", [])):
        print("Publication time missing. The validity period alone cannot confirm the phrase.")
    elif status.startswith("BULLETIN_") or status == "INSUFFICIENT_EVIDENCE":
        print("Check the blocks and expand Other publications before trying again.")
