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
# Compact: a row is the text plus 5px above and below. A frame's width in the settings must equal
# its radius here, or Qt squashes the corner pictures.
MENU = {"radius": 8, "fill": "#1a1c28", "edge": "#ffffff", "edge_opacity": 0.14}  # the apps' surface colour
ITEM = {"radius": 5, "fill": "#7c6cff", "edge": None, "edge_opacity": 0}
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


def mark(kind, state, x, y):
    """A 14px tick box or option dot for a menu row."""
    checked, tristate, focused = "checked" in state, "tristate" in state, "focused" in state
    round_ = 7 if kind == "radio" else 4
    if checked or tristate:  # a white edge on the highlighted row, where violet would vanish
        body = f'<rect width="14" height="14" rx="{round_}" fill="{"#ffffff" if focused else "#7c6cff"}"/>'
        ink = "#5f50d6" if focused else "#ffffff"
        if tristate:
            body += f'<rect x="3.5" y="6" width="7" height="2" rx="1" fill="{ink}"/>'
        elif kind == "radio":
            body += f'<circle cx="7" cy="7" r="2.8" fill="{ink}"/>'
        else:
            body += f'<path d="M3 7.4L4.4 6L6 7.6L9.6 4L11 5.4L6 10.4Z" fill="{ink}"/>'
    else:  # empty: a thin ring, filled rather than stroked
        inner = max(round_ - 1.5, 1)
        body = (f'<path fill-rule="evenodd" fill="#ffffff" fill-opacity="{0.8 if focused else 0.32}" '
                f'd="M{round_} 0H{14 - round_}A{round_} {round_} 0 0 1 14 {round_}V{14 - round_}A{round_} {round_} 0 0 1 {14 - round_} 14H{round_}'
                f'A{round_} {round_} 0 0 1 0 {14 - round_}V{round_}A{round_} {round_} 0 0 1 {round_} 0Z'
                f'M{1.5 + inner} 1.5A{inner} {inner} 0 0 0 1.5 {1.5 + inner}V{12.5 - inner}A{inner} {inner} 0 0 0 {1.5 + inner} 12.5H{12.5 - inner}'
                f'A{inner} {inner} 0 0 0 12.5 {12.5 - inner}V{1.5 + inner}A{inner} {inner} 0 0 0 {12.5 - inner} 1.5Z"/>')
    name = f"menu-{kind}-{state}"
    return name, (f'<g xmlns="http://www.w3.org/2000/svg" id="{name}" transform="translate({x} {y})">'
                  f'<rect width="14" height="14" fill="none"/>{body}</g>')


def main():
    document = minidom.parse(str(SVG))
    new = {}
    new.update(pieces("menu-normal", MENU, 2000, 0, 0.98))
    for number, (state, opacity) in enumerate((("focused", 0.92), ("pressed", 1.0), ("toggled", 0.92))):
        new.update(pieces(f"menuitem-{state}", ITEM, 2000, 60 + 40 * number, opacity))
    states = ("normal", "focused", "checked-normal", "checked-focused", "tristate-normal", "tristate-focused")
    for row, kind in enumerate(("checkbox", "radio")):
        for number, state in enumerate(states):
            name, markup = mark(kind, state, 2000 + 20 * number, 200 + 20 * row)
            new[name] = markup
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

    for key, value in (("menu_shadow_depth", 0), ("reduce_menu_opacity", 0), ("menu_separator_height", 5), ("popup_blurring", "false"),
                       ("submenu_overlap", 0)):
        put("%General", key, value)
    for side in ("top", "bottom", "left", "right"):
        put("Menu", f"frame.{side}", MENU["radius"])
        put("MenuItem", f"frame.{side}", ITEM["radius"])
    for key, value in (("text.margin.top", 0), ("text.margin.bottom", 0), ("text.margin.left", 3),
                       ("text.margin.right", 3), ("min_height", 0), ("min_width", 0), ("text.iconspacing", 8), ("text.normal.color", "#eef0f8"), ("text.focus.color", "white")):
        put("MenuItem", key, value)
    CONFIG.write_text(text, encoding="utf-8", newline="\n")
    print("menus written")


if __name__ == "__main__":
    main()
