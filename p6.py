"""Open Chrome and display the result for one P6 round."""
import argparse
import sys
from functools import partial

from terminal.bridge import run
from terminal.console import show

URL = "https://essths.studrz.com/securite/phrase-fantome"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--auto", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--rtl", choices=["auto", "native", "visual"], default="auto",
                        help="Arabic display mode (use native to copy the original text)")
    args = parser.parse_args()
    run(partial(show, rtl=args.rtl), URL)


if __name__ == "__main__":
    if not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf8")
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        pass
    except (OSError, ValueError) as exc:
        sys.exit(f"P6 · {exc}")
