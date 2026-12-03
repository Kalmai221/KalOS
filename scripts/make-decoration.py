"""Regenerates the KalOS window title bar theme (Aurorae). Run after changing a colour or size."""
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "overlay/airootfs/usr/share/aurorae/themes/KalOS"

PAD = 24      # room around the window for the shadow
R = 12        # corner radius
S = PAD + R   # size of a corner tile
BAR = 38      # title bar height
SIDE = 5      # space above and below the buttons

SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}">\n{body}\n</svg>\n'


def stops(shadow, start):
    """Shadow fading out from `start` (0..1 of the gradient) to nothing."""
    middle = start + (1 - start) * 0.35
    return (f'<stop offset="{start:.3f}" stop-color="#000" stop-opacity="{shadow}"/>'
            f'<stop offset="{middle:.3f}" stop-color="#000" stop-opacity="{shadow * 0.4:.3f}"/>'
            f'<stop offset="1" stop-color="#000" stop-opacity="0"/>')


def frame(prefix, y, fill, shadow, line):
    """The nine tiles of one window frame, drawn at height `y` of the canvas."""
    defs, out = [], []
    mid = 40  # stretchable part

    def tile(name, x, ty, w, h, body):
        out.append(f'<g id="{prefix}-{name}" transform="translate({x},{y + ty})">'
                   f'<rect width="{w}" height="{h}" fill="none"/>{body}</g>')

    corners = {  # name: (x, y, centre of the curve inside the tile)
        "topleft": (0, 0, S, S),
        "topright": (S + mid, 0, 0, S),
        "bottomleft": (0, S + mid, S, 0),
        "bottomright": (S + mid, S + mid, 0, 0),
    }
    for name, (x, ty, cx, cy) in corners.items():
        gid = f"{prefix}-g-{name}"
        defs.append(f'<radialGradient id="{gid}" gradientUnits="userSpaceOnUse" cx="{cx}" cy="{cy}" r="{S}">'
                    f'{stops(shadow, R / S)}</radialGradient>')
        # sweep towards the outer corner of the tile
        sx, sy = (-1 if cx else 1), (-1 if cy else 1)
        sweep = 1 if sx * sy > 0 else 0
        ax, ay = cx + sx * R, cy          # end of the arc on the horizontal axis
        bx, by = cx, cy + sy * R          # end of the arc on the vertical axis
        ox, oy = cx + sx * S, cy + sy * S
        shade = (f'<path d="M{ax},{ay} A{R},{R} 0 0 {sweep} {bx},{by} L{bx},{oy} L{ox},{oy} L{ox},{ay} Z" '
                 f'fill="url(#{gid})"/>')
        card = f'<path d="M{cx},{cy} L{ax},{ay} A{R},{R} 0 0 {sweep} {bx},{by} Z" fill="{fill}"/>'
        # a filled ring, not a stroke: Qt pads a stroked path's size and the corner shows as a patch
        edge = (f'<path d="M{ax},{ay} A{R},{R} 0 0 {sweep} {bx},{by} L{cx},{cy + sy * (R - 1)} '
                f'A{R - 1},{R - 1} 0 0 {1 - sweep} {cx + sx * (R - 1)},{cy} Z" fill="#fff" fill-opacity="{line}"/>')
        tile(name, x, ty, S, S, shade + card + edge)

    def linear(name, x1, y1, x2, y2):
        gid = f"{prefix}-g-{name}"
        defs.append(f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">'
                    f'{stops(shadow, 0)}</linearGradient>')
        return f"url(#{gid})"

    def rect(x, ty, w, h, paint, opacity=1):
        return f'<rect x="{x}" y="{ty}" width="{w}" height="{h}" fill="{paint}" fill-opacity="{opacity}"/>'

    tile("top", S, 0, mid, S,
         rect(0, 0, mid, PAD, linear("top", 0, PAD, 0, 0)) + rect(0, PAD, mid, R, fill) + rect(0, PAD, mid, 1, "#fff", line))
    tile("bottom", S, S + mid, mid, S,
         rect(0, R, mid, PAD, linear("bottom", 0, R, 0, S)) + rect(0, 0, mid, R, fill))
    tile("left", 0, S, S, mid,
         rect(0, 0, PAD, mid, linear("left", PAD, 0, 0, 0)) + rect(PAD, 0, R, mid, fill))
    tile("right", S + mid, S, S, mid,
         rect(R, 0, PAD, mid, linear("right", R, 0, S, 0)) + rect(0, 0, R, mid, fill))
    tile("center", S, S, mid, mid, rect(0, 0, mid, mid, fill))
    return defs, out


def decoration():
    height = 2 * S + 40
    defs, body = [], []
    for index, (prefix, fill, shadow, line) in enumerate((
            ("decoration", "#202329", 0.42, 0.13),
            ("decoration-inactive", "#1a1c20", 0.24, 0.07))):
        d, b = frame(prefix, index * (height + 10), fill, shadow, line)
        defs += d
        body += b
    y = 2 * (height + 10)
    for index, (name, fill) in enumerate((("decoration-maximized", "#202329"),
                                          ("decoration-maximized-inactive", "#1a1c20"))):
        body.append(f'<rect id="{name}-center" x="{index * 50}" y="{y}" width="40" height="40" fill="{fill}"/>')
    return SVG.format(w=2 * S + 40, h=y + 40, body="<defs>" + "".join(defs) + "</defs>\n" + "\n".join(body))


GLYPHS = {  # drawn in a 28x28 box
    "minimize": "M9.5,14 H18.5",
    "maximize": "M11,9.5 H17 Q18.5,9.5 18.5,11 V17 Q18.5,18.5 17,18.5 H11 Q9.5,18.5 9.5,17 V11 Q9.5,9.5 11,9.5 Z",
    "restore": "M9.5,12.5 H15.5 V18.5 H9.5 Z M12.5,12.5 V9.5 H18.5 V15.5 H15.5",
    "close": "M10,10 L18,18 M18,10 L10,18",
}


def button(name):
    states = {  # state: (background, background opacity, glyph opacity)
        "active": ("#fff", 0, 0.85),
        "hover": ("#e5484d", 1, 1) if name == "close" else ("#7c6cff", 0.45, 1),
        "pressed": ("#b9373b", 1, 1) if name == "close" else ("#7c6cff", 0.75, 1),
        "inactive": ("#fff", 0, 0.4),
        "deactivated": ("#fff", 0, 0.2),
    }
    body = []
    for index, (state, (back, alpha, ink)) in enumerate(states.items()):
        body.append(f'<g id="{state}-center" transform="translate({index * 34},0)">'
                    f'<rect width="28" height="28" rx="9" fill="{back}" fill-opacity="{alpha}"/>'
                    f'<path d="{GLYPHS[name]}" fill="none" stroke="#fff" stroke-opacity="{ink}" stroke-width="1.5" '
                    f'stroke-linecap="round" stroke-linejoin="round"/></g>')
    return SVG.format(w=len(states) * 34, h=28, body="\n".join(body))


RC = f"""[General]
TitleAlignment=Center
TitleVerticalAlignment=Center
Animation=120
ActiveTextColor=236,238,248,255
InactiveTextColor=236,238,248,110
UseTextShadow=false
Shadow=true

[Layout]
BorderLeft=0
BorderRight=0
BorderBottom=0
TitleEdgeTop={SIDE}
TitleEdgeBottom={SIDE}
TitleEdgeLeft=10
TitleEdgeRight=6
TitleEdgeTopMaximized={SIDE}
TitleEdgeBottomMaximized={SIDE}
TitleEdgeLeftMaximized=10
TitleEdgeRightMaximized=6
TitleBorderLeft=8
TitleBorderRight=8
TitleHeight={BAR - 2 * SIDE}
ButtonWidth=28
ButtonHeight=28
ButtonSpacing=4
ButtonMarginTop=0
ExplicitButtonSpacer=10
PaddingTop={PAD}
PaddingBottom={PAD}
PaddingLeft={PAD}
PaddingRight={PAD}
"""


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    files = {"decoration.svg": decoration(), "KalOSrc": RC,
             "metadata.desktop": "[Desktop Entry]\nName=KalOS\nX-KDE-PluginInfo-Name=KalOS\n"
                                 "X-KDE-PluginInfo-Version=1.0\n"}
    files.update({f"{name}.svg": button(name) for name in GLYPHS})
    for name, text in files.items():
        (OUT / name).write_text(text, encoding="utf-8", newline="\n")
    print("Wrote", len(files), "files to", OUT)


if __name__ == "__main__":
    main()
