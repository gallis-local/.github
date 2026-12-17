#!/usr/bin/env python3
"""Make a lowlighter/metrics SVG resizable and restyle it in GitHub's Primer colours.

lowlighter renders a fixed 480px wide image with a width and height but no viewBox, so any page that shows it at
another size crops or pads it instead of scaling it. This adds the viewBox, then writes two themed copies:

  <out>.svg       light, for light pages and as the default (same file name as before, so existing links keep working)
  <out>-dark.svg  dark, with a transparent background for dark pages

Use them with <picture> on GitHub:
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="github-metrics-dark.svg">
    <img src="github-metrics.svg" alt="GitHub metrics">
  </picture>

Standard library only. Usage: style_metrics.py <input.svg> <output-stem>
"""

import re
import sys

# GitHub Primer colours: fg.muted, fg.subtle, accent.fg, and the contribution graph scale.
THEMES = {
    "light": {
        "text": "#59636e",
        "title": "#0969da",
        "icon": "#818b98",
        "footer": "#818b98",
        "day_outline": "rgba(31,35,40,.06)",
        "days": {},  # lowlighter already uses GitHub's light graph colours
    },
    "dark": {
        "text": "#9198a1",
        "title": "#4493f8",
        "icon": "#656c76",
        "footer": "#656c76",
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

STYLE = """<style id="primer-theme">
svg{{color:{text}}}
h1,h2{{color:{title}}}
.field svg{{fill:{icon}}}
footer{{color:{footer};font-style:normal}}
.calendar .day{{outline-color:{day_outline}}}
:root{{--color-calendar-graph-day-bg:{day0}}}
</style>"""

ROOT = re.compile(r"<svg\b([^>]*)>")


def size(attrs: str, name: str) -> float:
    found = re.search(rf'\b{name}="([\d.]+)(?:px)?"', attrs)
    if not found:
        raise SystemExit(f"svg has no numeric {name}; is this a lowlighter/metrics image?")
    return float(found.group(1))


def responsive(svg: str) -> str:
    root = ROOT.search(svg)
    if not root:
        raise SystemExit("no <svg> element found")
    attrs = root.group(1)
    if "viewBox=" in attrs:
        return svg
    width, height = size(attrs, "width"), size(attrs, "height")
    # width and height stay as the intrinsic size; the viewBox lets the image scale to any box with that ratio.
    new = f'<svg{attrs} viewBox="0 0 {width:g} {height:g}" preserveAspectRatio="xMidYMin meet">'
    return svg[: root.start()] + new + svg[root.end() :]


def themed(svg: str, theme: dict) -> str:
    svg = re.sub(r'<style id="primer-theme">.*?</style>', "", svg, flags=re.DOTALL)  # rerun safe
    for old, new in theme["days"].items():
        svg = re.sub(re.escape(old), new, svg, flags=re.IGNORECASE)
    style = STYLE.format(day0=theme["days"].get("#ebedf0", "#ebedf0"), **theme)
    # After lowlighter's own <style> so these rules win at equal specificity.
    last = svg.rfind("</style>")
    if last == -1:
        raise SystemExit("no <style> element found")
    at = last + len("</style>")
    return svg[:at] + style + svg[at:]


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    source, stem = sys.argv[1], sys.argv[2].removesuffix(".svg")
    with open(source, encoding="utf-8") as handle:
        svg = responsive(handle.read())
    for name, suffix in (("light", ""), ("dark", "-dark")):
        with open(f"{stem}{suffix}.svg", "w", encoding="utf-8") as handle:
            handle.write(themed(svg, THEMES[name]))


if __name__ == "__main__":
    main()
