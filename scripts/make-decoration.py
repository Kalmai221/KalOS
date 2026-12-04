"""Draws the pictures of the KalOS window title bars: the shadow and the buttons.

The title bar itself is QML: overlay/airootfs/usr/share/kwin/decorations/org.kalos.decoration/.
Run this after changing a colour or size here; PAD and R must match main.qml.
"""
from pathlib import Path

SHARE = Path(__file__).resolve().parent.parent / "overlay/airootfs/usr/share"
BUTTONS = SHARE / "aurorae/themes/KalOS"  # also used by KalOS Files and the notification popups
SHADOW = SHARE / "kwin/decorations/org.kalos.decoration/contents/ui/shadow.svg"

PAD = 24      # room around the window for the shadow
R = 12        # corner radius
S = PAD + R   # size of a corner tile
MID = 40      # stretchable part

SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}">\n{body}\n</svg>\n'


def stops(shadow, start):
    """Shadow fading out from `start` (0..1 of the gradient) to nothing."""
    middle = start + (1 - start) * 0.35
    return (f'<stop offset="{start:.3f}" stop-color="#000" stop-opacity="{shadow}"/>'
            f'<stop offset="{middle:.3f}" stop-color="#000" stop-opacity="{shadow * 0.4:.3f}"/>'
            f'<stop offset="1" stop-color="#000" stop-opacity="0"/>')


def shadow_picture(strength=0.45):
    """A nine-slice picture (border S) of the shadow round a window with rounded top corners."""
    defs, out = [], []

    def radial(name, cx, cy):
        defs.append(f'<radialGradient id="{name}" gradientUnits="userSpaceOnUse" cx="{cx}" cy="{cy}" r="{S}">'
                    f'{stops(strength, R / S)}</radialGradient>')
        return f"url(#{name})"

    def linear(name, x1, y1, x2, y2):
        defs.append(f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">'
                    f'{stops(strength, 0)}</linearGradient>')
        return f"url(#{name})"

    def at(x, y, body):
        out.append(f'<g transform="translate({x},{y})">{body}</g>')

    far = S + MID
    # corners: the tile minus the quarter circle the window itself covers
    for name, x, y, cx, cy in (("tl", 0, 0, S, S), ("tr", far, 0, 0, S), ("bl", 0, far, S, 0), ("br", far, far, 0, 0)):
        sx, sy = (-1 if cx else 1), (-1 if cy else 1)
        sweep = 1 if sx * sy > 0 else 0
        ax, by, ox, oy = cx + sx * R, cy + sy * R, cx + sx * S, cy + sy * S
        at(x, y, f'<path d="M{ax},{cy} A{R},{R} 0 0 {sweep} {cx},{by} L{cx},{oy} L{ox},{oy} L{ox},{cy} Z" '
                 f'fill="{radial(name, cx, cy)}"/>')
    at(S, 0, f'<rect width="{MID}" height="{PAD}" fill="{linear("t", 0, PAD, 0, 0)}"/>')
    at(S, far, f'<rect y="{R}" width="{MID}" height="{PAD}" fill="{linear("b", 0, R, 0, S)}"/>')
    at(0, S, f'<rect width="{PAD}" height="{MID}" fill="{linear("l", PAD, 0, 0, 0)}"/>')
    at(far, S, f'<rect x="{R}" width="{PAD}" height="{MID}" fill="{linear("r", R, 0, S, 0)}"/>')
    return SVG.format(w=2 * S + MID, h=2 * S + MID, body="<defs>" + "".join(defs) + "</defs>\n" + "\n".join(out))


GLYPHS = {  # drawn in a 28x28 box
    "minimize": "M9.5,14 H18.5",
    "maximize": "M11,9.5 H17 Q18.5,9.5 18.5,11 V17 Q18.5,18.5 17,18.5 H11 Q9.5,18.5 9.5,17 V11 Q9.5,9.5 11,9.5 Z",
    "restore": "M9.5,12.5 H15.5 V18.5 H9.5 Z M12.5,12.5 V9.5 H18.5 V15.5 H15.5",
    "close": "M10,10 L18,18 M18,10 L10,18",
}


def button(name):
    states = {  # state: (background, background opacity, glyph opacity); round, like the panel's buttons
        "active": ("#fff", 0.07, 0.9),
        "hover": ("#e5484d", 1, 1) if name == "close" else ("#7c6cff", 1, 1),
        "pressed": ("#b9373b", 1, 1) if name == "close" else ("#5f50d6", 1, 1),
        "inactive": ("#fff", 0.04, 0.4),
        "deactivated": ("#fff", 0.02, 0.2),
    }
    body = []
    for index, (state, (back, alpha, ink)) in enumerate(states.items()):
        body.append(f'<g id="{state}-center" transform="translate({index * 34},0)">'
                    f'<rect width="28" height="28" rx="14" fill="{back}" fill-opacity="{alpha}"/>'
                    f'<path d="{GLYPHS[name]}" fill="none" stroke="#fff" stroke-opacity="{ink}" stroke-width="1.5" '
                    f'stroke-linecap="round" stroke-linejoin="round"/></g>')
    return SVG.format(w=len(states) * 34, h=28, body="\n".join(body))


def main():
    files = {BUTTONS / f"{name}.svg": button(name) for name in GLYPHS}
    files[SHADOW] = shadow_picture()
    for path, text in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    print("Wrote", len(files), "files")


if __name__ == "__main__":
    main()
