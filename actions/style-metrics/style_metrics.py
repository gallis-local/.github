#!/usr/bin/env python3
"""Make a lowlighter/metrics SVG resizable, render the same everywhere, and restyle it in GitHub's Primer colours.

lowlighter renders a fixed 480px wide image with a width and height but no viewBox, using whatever system font the
viewer has. Its height is measured with the runner's font, so on a machine whose font runs wider the footer wraps to
another line and is cut off. This:

  - embeds Inter (OFL, see OFL-Inter.txt) so every viewer gets the same text, matching sites set in Inter
  - re-measures the height in headless Chrome with that font, so nothing is clipped (falls back to extra room)
  - adds a viewBox so the image scales to any width
  - writes two themed copies:
      <out>.svg       light, the default (same file name as before, so existing links keep working)
      <out>-dark.svg  dark, transparent background, for dark pages

Use them with <picture> on GitHub:
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="github-metrics-dark.svg">
    <img src="github-metrics.svg" alt="GitHub metrics">
  </picture>

Standard library only (Chrome is optional). Usage: style_metrics.py <input.svg> <output-stem>
"""

import base64
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FONT = HERE / "inter-latin.woff2"
SLACK = 24  # extra room when Chrome is not available to measure
PAD = 8  # room below the footer after measuring

# GitHub Primer colours: fg.default for values, fg.muted for the footer, accent.fg for titles,
# and the contribution graph scale.
THEMES = {
    "light": {
        "text": "#1f2328",
        "title": "#0969da",
        "icon": "#59636e",
        "footer": "#59636e",
        "day_outline": "rgba(31,35,40,.06)",
        "days": {},  # lowlighter already uses GitHub's light graph colours
    },
    "dark": {
        "text": "#e6edf3",
        "title": "#4493f8",
        "icon": "#9198a1",
        "footer": "#9198a1",
        "day_outline": "rgba(240,246,252,.05)",
        "days": {
            "#ebedf0": "#151b23",
            "#9be9a8": "#033a16",
            "#40c463": "#196c2e",
            "#30a14e": "#2ea043",
            "#216e39": "#56d364",
        },
    },
}

FONT_FACE = (
    '@font-face{{font-family:"Inter";src:url(data:font/woff2;base64,{data}) format("woff2");'
    "font-weight:100 900;font-style:normal}}"
)
LAYOUT = (
    'svg{font-family:"Inter",-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;'
    "font-feature-settings:'tnum'}"
    "h1,h2{letter-spacing:-.01em}"
    "footer{font-style:normal;line-height:1.35}"
)
COLOURS = """svg{{color:{text}}}
h1,h2{{color:{title}}}
.field svg{{fill:{icon}}}
footer{{color:{footer}}}
.calendar .day{{outline-color:{day_outline}}}
:root{{--color-calendar-graph-day-bg:{day0}}}"""

ROOT = re.compile(r"<svg\b([^>]*)>")
OURS = re.compile(r'<style id="primer-(?:theme|layout)">.*?</style>', re.DOTALL)


def attr(attrs: str, name: str) -> float:
    found = re.search(rf'\b{name}="([\d.]+)(?:px)?"', attrs)
    if not found:
        raise SystemExit(
            f"svg has no numeric {name}; is this a lowlighter/metrics image?"
        )
    return float(found.group(1))


def set_size(svg: str, height: float) -> str:
    root = ROOT.search(svg)
    if not root:
        raise SystemExit("no <svg> element found")
    attrs = root.group(1)
    width = attr(attrs, "width")
    attrs = re.sub(r'\s*\b(?:viewBox|preserveAspectRatio)="[^"]*"', "", attrs)
    attrs = re.sub(r'\bheight="[^"]*"', f'height="{height:g}"', attrs)
    # width and height stay as the intrinsic size; the viewBox lets the image scale to any box with that ratio.
    new = f'<svg{attrs} viewBox="0 0 {width:g} {height:g}" preserveAspectRatio="xMidYMin meet">'
    return svg[: root.start()] + new + svg[root.end() :]


def insert_style(svg: str, style_id: str, css: str) -> str:
    # After lowlighter's own <style> so these rules win at equal specificity.
    last = svg.rfind("</style>")
    if last == -1:
        raise SystemExit("no <style> element found")
    at = last + len("</style>")
    return svg[:at] + f'<style id="{style_id}">{css}</style>' + svg[at:]


def with_font(svg: str) -> str:
    data = base64.b64encode(FONT.read_bytes()).decode("ascii")
    return insert_style(svg, "primer-layout", FONT_FACE.format(data=data) + LAYOUT)


def find_chrome() -> str | None:
    for name in (
        os.environ.get("CHROME"),
        "google-chrome",
        "google-chrome-stable",
        "chromium",
        "chromium-browser",
    ):
        if name and (
            path := shutil.which(name) or (name if os.path.isfile(name) else None)
        ):
            return path
    return None


def measure(svg: str, width: float) -> float | None:
    """Content height with the embedded font, from where lowlighter's #metrics-end marker lands."""
    chrome = find_chrome()
    if not chrome:
        return None
    script = (
        "<script>document.fonts.ready.then(()=>{const e=document.getElementById('metrics-end');"
        "const s=document.querySelector('svg');document.title='H='+(e.getBoundingClientRect().top-"
        "s.getBoundingClientRect().top)})</script>"
    )
    # Inline, the foreignObject must not clip, so the marker sits where the content really ends.
    page = (
        f"<!doctype html><html><head><style>body{{margin:0;width:{width:g}px}}foreignObject{{overflow:visible}}"
        f"svg{{overflow:visible}}</style></head><body>{svg}{script}</body></html>"
    )
    with tempfile.TemporaryDirectory() as tmp:
        html = Path(tmp) / "measure.html"
        html.write_text(page, encoding="utf-8")
        try:
            out = subprocess.run(
                [
                    chrome,
                    "--headless=new",
                    "--no-sandbox",
                    "--disable-gpu",
                    f"--user-data-dir={tmp}/profile",
                    "--virtual-time-budget=5000",
                    "--dump-dom",
                    html.as_uri(),
                ],
                capture_output=True,
                text=True,
                timeout=90,
                check=False,
            ).stdout
        except (OSError, subprocess.TimeoutExpired):
            return None
    found = re.search(r"<title>H=([\d.]+)</title>", out)
    return float(found.group(1)) if found else None


def themed(svg: str, theme: dict) -> str:
    for old, new in theme["days"].items():
        svg = re.sub(re.escape(old), new, svg, flags=re.IGNORECASE)
    css = COLOURS.format(day0=theme["days"].get("#ebedf0", "#ebedf0"), **theme)
    return insert_style(svg, "primer-theme", css)


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    source, stem = sys.argv[1], sys.argv[2].removesuffix(".svg")
    svg = OURS.sub("", Path(source).read_text(encoding="utf-8"))  # rerun safe
    svg = with_font(svg)
    root = ROOT.search(svg)
    if not root:
        raise SystemExit("no <svg> element found")
    width, height = attr(root.group(1), "width"), attr(root.group(1), "height")
    measured = measure(svg, width)
    if measured:
        height = math.ceil(measured + PAD)
        print(f"measured content height {measured:.1f}px, image height {height}px")
    else:
        height = math.ceil(height + SLACK)
        print(
            f"Chrome not found or measurement failed; added {SLACK}px, image height {height}px"
        )
    svg = set_size(svg, height)
    for name, suffix in (("light", ""), ("dark", "-dark")):
        Path(f"{stem}{suffix}.svg").write_text(
            themed(svg, THEMES[name]), encoding="utf-8"
        )


if __name__ == "__main__":
    main()
