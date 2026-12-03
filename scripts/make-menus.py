"""Draws KalOS right-click and drop-down menus into the Kvantum theme in /etc/skel.

Qt draws these menus (panel and app context menus), so they follow the widget theme. This replaces
the menu pieces of the theme's SVG and the matching settings. Safe to run again.

usage: python scripts/make-menus.py
"""
import re
from pathlib import Path
from xml.dom import minidom

THEME = Path(__file__).resolve().parent.parent / "overlay/airootfs/etc/skel/.config/Kvantum/KvArcDark#"
SVG, CONFIG = THEME / "KvArcDark#.svg", THEME / "KvArcDark#.kvconfig"

# Corner borders are filled 1px rings, never strokes: Qt pads a stroked path's size, which
# misaligns the corner piece and shows as a tinted square-and-curve in every corner.
MENU = {"radius": 10, "fill": "#222438", "edge": "#8d80ff", "edge_opacity": 0.45}
ITEM = {"radius": 8, "fill": "#7c6cff", "edge": None, "edge_opacity": 0}
PARTS = ("", "-topleft", "-top", "-topright", "-left", "-right", "-bottomleft", "-bottom", "-bottomright")


def pieces(name, style, x, y, opacity=1.0):
    """The nine parts of a rounded frame as {id: svg markup}."""
    r, m = style["radius"], 8
    far, size = r + m, 2 * r + m
    fill = f'fill="{style["fill"]}" fill-opacity="{opacity}"'
    corners = {
        "-topleft": (f"M{r} 0V{r}H0A{r} {r} 0 0 1 {r} 0Z", f"M0 {r}A{r} {r} 0 0 1 {r} 0V1A{r - 1} {r - 1} 0 0 0 1 {r}Z"),
        "-topright": (f"M{far} 0A{r} {r} 0 0 1 {size} {r}H{far}Z", f"M{far} 0A{r} {r} 0 0 1 {size} {r}H{size - 1}A{r - 1} {r - 1} 0 0 0 {far} 1Z"),
        "-bottomright": (f"M{size} {far}A{r} {r} 0 0 1 {far} {size}V{far}Z", f"M{size} {far}A{r} {r} 0 0 1 {far} {size}V{size - 1}A{r - 1} {r - 1} 0 0 0 {size - 1} {far}Z"),
        "-bottomleft": (f"M{r} {size}A{r} {r} 0 0 1 0 {far}H{r}Z", f"M{r} {size}A{r} {r} 0 0 1 0 {far}H1A{r - 1} {r - 1} 0 0 0 {r} {size - 1}Z"),
    }
    flats = {"": ((r, r, m, m), None), "-top": ((r, 0, m, r), (r, 0, m, 1)), "-bottom": ((r, far, m, r), (r, size - 1, m, 1)),
             "-left": ((0, r, r, m), (0, r, 1, m)), "-right": ((far, r, r, m), (size - 1, r, 1, m))}
    edge = f'fill="{style["edge"]}" fill-opacity="{style["edge_opacity"]}"'
    made = {}
    for part in PARTS:
        inner = ""
        if part in corners:
            shape, arc = corners[part]
            inner = f'<path d="{shape}" {fill}/>'
            if style["edge"]:
                inner += f'<path d="{arc}" fill="{style["edge"]}" fill-opacity="{style["edge_opacity"]}"/>'
        else:
            box, strip = flats[part]
            inner = '<rect x="{}" y="{}" width="{}" height="{}" {}/>'.format(*box, fill)
            if strip and style["edge"]:
                inner += '<rect x="{}" y="{}" width="{}" height="{}" {}/>'.format(*strip, edge)
        made[name + part] = f'<g xmlns="http://www.w3.org/2000/svg" id="{name + part}" transform="translate({x} {y})">{inner}</g>'
    return made


def main():
    document = minidom.parse(str(SVG))
    new = {}
    new.update(pieces("menu-normal", MENU, 2000, 0, 0.98))
    for number, (state, opacity) in enumerate((("focused", 0.92), ("pressed", 1.0), ("toggled", 0.92))):
        new.update(pieces(f"menuitem-{state}", ITEM, 2000, 60 + 40 * number, opacity))
    # out with the old pieces, and with the square shadow frame that would hide the round corners
    for element in list(document.getElementsByTagName("*")):
        ident = element.getAttribute("id")
        if (ident in new or ident.startswith("menu-shadow")) and element.parentNode is not None:
            element.parentNode.removeChild(element)
    for markup in new.values():
        piece = minidom.parseString(markup).documentElement
        piece.removeAttribute("xmlns")
        document.documentElement.appendChild(document.importNode(piece, True))
    SVG.write_text(document.toxml(), encoding="utf-8", newline="\n")

    text = CONFIG.read_text(encoding="utf-8")

    def put(section, key, value):
        nonlocal text
        start = text.index(f"[{section}]")
        end = text.find("\n[", start + 1)
        end = len(text) if end < 0 else end
        block = text[start:end].rstrip("\n")
        line = f"{key}={value}"
        block, changed = re.subn(rf"(?m)^{re.escape(key)}=.*$", line, block)
        if not changed:
            block += "\n" + line
        text = text[:start] + block + "\n" + text[end:]

    for key, value in (("menu_shadow_depth", 0), ("reduce_menu_opacity", 0), ("menu_separator_height", 9), ("popup_blurring", "false"),
                       ("submenu_overlap", 0)):
        put("%General", key, value)
    for side in ("top", "bottom", "left", "right"):
        put("Menu", f"frame.{side}", 10)
        put("MenuItem", f"frame.{side}", 7)
    for key, value in (("text.margin.top", 1), ("text.margin.bottom", 1), ("text.margin.left", 10),
                       ("text.margin.right", 10), ("text.normal.color", "#eef0f8"), ("text.focus.color", "white")):
        put("MenuItem", key, value)
    CONFIG.write_text(text, encoding="utf-8", newline="\n")
    print("menus written")


if __name__ == "__main__":
    main()
