from __future__ import annotations

import argparse
from pathlib import Path
from .extractor import extract_text


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Extract text from PDF and normalize common glyph issues")
    p.add_argument("--pdf", required=True, help="Path to PDF file")
    p.add_argument("--pages", type=int, default=0, help="Number of pages to extract (0 => all)")
    p.add_argument("--out", help="Optional output text file path (if omitted, prints to stdout)")
    args = p.parse_args(argv)

    pdf_path = Path(args.pdf)
    if not pdf_path.exists():
        p.error(f"PDF not found: {pdf_path}")

    n_pages = args.pages if args.pages and args.pages > 0 else None
    text = extract_text(pdf_path, n_pages=n_pages)

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        print(f"Wrote extracted text to: {out_path}")
    else:
        print(text)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
