#!/usr/bin/env python3
"""Export an Archify HTML diagram to light and dark PNGs for Markdown embedding.

The delivered Archify HTML contains one inline SVG plus the styles that give it
its theme. This script extracts those, wraps the SVG in a minimal page, and asks
headless Chromium for a 2x screenshot. The result contains the diagram only:
no viewer header, toolbar, cards, or motion state.

Usage:
    python3 export_archify_png.py <diagram.html> [--out-dir DIR] [--slug SLUG]
        [--scale 2] [--pad 16] [--chromium PATH] [--keep-work]

Outputs:
    <out-dir>/<slug>-light.png
    <out-dir>/<slug>-dark.png

The default output directory is the HTML file's directory. The default slug is
the HTML file's stem.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

CHROMIUM_CANDIDATES = (
    "chromium",
    "chromium-browser",
    "google-chrome",
    "google-chrome-stable",
)


def find_chromium(explicit: str | None) -> str:
    candidates = []
    if explicit:
        candidates.append(explicit)
    if os.environ.get("CHROMIUM_BIN"):
        candidates.append(os.environ["CHROMIUM_BIN"])
    candidates.extend(CHROMIUM_CANDIDATES)
    for candidate in candidates:
        found = shutil.which(candidate)
        if found:
            return found
    sys.exit(
        "No Chromium binary found. Pass --chromium PATH or set CHROMIUM_BIN."
    )


def extract_diagram(html: str) -> tuple[str, str, float, float]:
    styles = "\n".join(re.findall(r"<style[^>]*>.*?</style>", html, re.S))
    svg_match = re.search(r"<svg\b.*?</svg>", html, re.S)
    if not svg_match:
        sys.exit("No inline <svg> found. Is this a delivered Archify HTML file?")
    svg = svg_match.group(0)
    view_box = re.search(r'viewBox="([^"]+)"', svg)
    if not view_box:
        sys.exit("The inline SVG has no viewBox, so its intrinsic size is unknown.")
    parts = view_box.group(1).replace(",", " ").split()
    if len(parts) != 4:
        sys.exit(f"Unsupported viewBox: {view_box.group(1)!r}")
    width, height = float(parts[2]), float(parts[3])
    if width <= 0 or height <= 0:
        sys.exit(f"Invalid viewBox size: {width}x{height}")
    return styles, svg, width, height


def build_wrapper(
    styles: str, svg: str, width: float, height: float, theme: str, pad: int
) -> str:
    background = "#f4f5f7" if theme == "light" else "#020617"
    canvas_w = width + 2 * pad
    canvas_h = height + 2 * pad
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="{theme}" data-preset="classic" data-motion="still">
<head>
<meta charset="utf-8">
{styles}
<style>
html, body {{
  margin: 0 !important;
  padding: 0 !important;
  overflow: hidden !important;
  background: var(--bg, {background}) !important;
}}
body {{ width: {canvas_w}px; height: {canvas_h}px; }}
svg {{
  display: block !important;
  width: {width}px !important;
  height: {height}px !important;
  margin: {pad}px !important;
}}
</style>
</head>
<body>{svg}</body>
</html>
"""


def png_size(path: Path) -> tuple[int, int]:
    with path.open("rb") as handle:
        header = handle.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        sys.exit(f"Not a PNG: {path}")
    return struct.unpack(">II", header[16:24])


def render(
    chromium: str,
    wrapper: Path,
    output: Path,
    css_width: int,
    css_height: int,
    scale: int,
) -> tuple[int, int]:
    command = [
        chromium,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--hide-scrollbars",
        f"--force-device-scale-factor={scale}",
        f"--window-size={css_width},{css_height}",
        "--virtual-time-budget=2500",
        f"--screenshot={output}",
        wrapper.as_uri(),
    ]
    completed = subprocess.run(
        command,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if completed.returncode != 0 or not output.exists():
        sys.exit(f"Chromium failed to render {output.name} (exit {completed.returncode}).")
    actual_w, actual_h = png_size(output)
    expected_w, expected_h = css_width * scale, css_height * scale
    if (actual_w, actual_h) != (expected_w, expected_h):
        sys.exit(
            f"Unexpected PNG size for {output.name}: "
            f"{actual_w}x{actual_h}, expected {expected_w}x{expected_h}."
        )
    return actual_w, actual_h


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export an Archify HTML diagram to light and dark PNGs for Markdown."
    )
    parser.add_argument("html", type=Path, help="Delivered Archify HTML file")
    parser.add_argument(
        "--out-dir",
        type=Path,
        help="Directory for the PNGs. Defaults to the HTML file's directory.",
    )
    parser.add_argument("--slug", help="Output stem. Defaults to the HTML file's stem.")
    parser.add_argument("--scale", type=int, default=2, help="Device scale factor.")
    parser.add_argument("--pad", type=int, default=16, help="Margin around the diagram.")
    parser.add_argument("--chromium", help="Chromium binary. Defaults to a PATH lookup.")
    parser.add_argument(
        "--keep-work",
        action="store_true",
        help="Keep the generated wrapper HTML for inspection.",
    )
    args = parser.parse_args()

    html_path = args.html.resolve()
    if not html_path.is_file():
        sys.exit(f"HTML file not found: {html_path}")
    html = html_path.read_text(encoding="utf-8")
    styles, svg, width, height = extract_diagram(html)

    out_dir = (args.out_dir or html_path.parent).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = args.slug or html_path.stem
    chromium = find_chromium(args.chromium)

    work_root = Path(tempfile.mkdtemp(prefix=f"archify-png-{slug}-"))
    try:
        results = []
        for theme in ("light", "dark"):
            wrapper = work_root / f"{slug}-{theme}.html"
            wrapper.write_text(
                build_wrapper(styles, svg, width, height, theme, args.pad),
                encoding="utf-8",
            )
            output = out_dir / f"{slug}-{theme}.png"
            pw, ph = render(
                chromium,
                wrapper,
                output,
                int(width + 2 * args.pad),
                int(height + 2 * args.pad),
                args.scale,
            )
            results.append((output, pw, ph))
        for output, pw, ph in results:
            print(f"{output} {pw}x{ph}")
    finally:
        if args.keep_work:
            print(f"work files kept at {work_root}")
        else:
            shutil.rmtree(work_root, ignore_errors=True)


if __name__ == "__main__":
    main()
