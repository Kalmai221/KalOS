"""Draws the tooltip background of the Plasma theme kalos-glass. Edit this, not the SVG.

usage: python scripts/make-tooltip.py
"""
from pathlib import Path

# Corner borders are filled 1px rings, never strokes: Qt pads a stroked path's size, which
# misaligns the corner piece and shows as a tinted square-and-curve in every corner.
RADIUS = 12          # corner radius
MIDDLE = 10          # size of the stretched part
FILL, FILL_OPACITY = "#222438", 0.97
EDGE, EDGE_OPACITY = "#8d80ff", 0.55   # a soft violet outline
MARGIN = 10          # space between the outline and the text

THEME = Path(__file__).resolve().parent.parent / "overlay/airootfs/usr/share/plasma/desktoptheme/kalos-glass"

r, m = RADIUS, MIDDLE
far = r + m          # where the right and bottom parts start
size = 2 * r + m
fill = f'fill="{FILL}" fill-opacity="{FILL_OPACITY}"'
edge = f'fill="{EDGE}" fill-opacity="{EDGE_OPACITY}"'


def pieces(prefix, offset, fill, outline):
    """The nine parts of a stretchable frame, drawn together at x = offset."""
    corner = {  # name: (shape, outline ring just inside it)
        "topleft": (f"M{r} 0V{r}H0A{r} {r} 0 0 1 {r} 0Z", f"M0 {r}A{r} {r} 0 0 1 {r} 0V1A{r - 1} {r - 1} 0 0 0 1 {r}Z"),
        "topright": (f"M{far} 0A{r} {r} 0 0 1 {size} {r}H{far}Z", f"M{far} 0A{r} {r} 0 0 1 {size} {r}H{size - 1}A{r - 1} {r - 1} 0 0 0 {far} 1Z"),
        "bottomright": (f"M{size} {far}A{r} {r} 0 0 1 {far} {size}V{far}Z", f"M{size} {far}A{r} {r} 0 0 1 {far} {size}V{size - 1}A{r - 1} {r - 1} 0 0 0 {size - 1} {far}Z"),
        "bottomleft": (f"M{r} {size}A{r} {r} 0 0 1 0 {far}H{r}Z", f"M{r} {size}A{r} {r} 0 0 1 0 {far}H1A{r - 1} {r - 1} 0 0 0 {r} {size - 1}Z"),
    }
    flat = {  # name: (x, y, width, height), (outline x, y, width, height)
        "top": ((r, 0, m, r), (r, 0, m, 1)),
        "bottom": ((r, far, m, r), (r, size - 1, m, 1)),
        "left": ((0, r, r, m), (0, r, 1, m)),
        "right": ((far, r, r, m), (size - 1, r, 1, m)),
        "center": ((r, r, m, m), None),
    }
    out = []
    for name, (shape, arc) in corner.items():
        border = f'<path d="{arc}" {edge}/>' if outline else ""
        out.append(f'<g id="{prefix}{name}" transform="translate({offset} 0)"><path d="{shape}" {fill}/>{border}</g>')
    for name, (box, strip) in flat.items():
        x, y, w, h = box
        border = ""
        if outline and strip:
            sx, sy, sw, sh = strip
            border = f'<rect x="{sx}" y="{sy}" width="{sw}" height="{sh}" {edge}/>'
        out.append(f'<g id="{prefix}{name}" transform="translate({offset} 0)"><rect x="{x}" y="{y}" width="{w}" height="{h}" {fill}/>{border}</g>')
    return out


body = pieces("", 0, fill, True) + pieces("mask-", 100, 'fill="#000"', False)
for side in ("top", "bottom", "left", "right"):
    width, height = (MARGIN, 1) if side in ("left", "right") else (1, MARGIN)
    body.append(f'<rect id="hint-{side}-margin" x="200" y="60" width="{width}" height="{height}" fill="none"/>')
body.append('<rect id="hint-stretch-borders" x="220" y="60" width="1" height="1" fill="none"/>')
svg = '<svg xmlns="http://www.w3.org/2000/svg" width="240" height="80">\n' + "\n".join(body) + "\n</svg>\n"

for target in (THEME / "widgets/tooltip.svg", THEME / "translucent/widgets/tooltip.svg"):
    target.write_text(svg, encoding="utf-8", newline="\n")
print("tooltip written")
