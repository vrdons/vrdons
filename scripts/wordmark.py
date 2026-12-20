"""Geometric stroked-path wordmark for VRDONS.

GitHub strips webfonts from inline/embedded SVGs, so the hero title is drawn
directly as uniform-stroke vector paths on a 100x140 unit box (stroke=18,
capline y=0, baseline y=140, stroke centerlines at y=9/y=131 and x=9/x=91).
"""

STROKE = 18
GLYPH_W = 100
GLYPH_H = 140
TRACK = 24

GLYPHS = {
    # Flat 8-unit apex prevents miter spikes below baseline; top clips flush at y=0..140.
    "V": [
        "M10,2 L46,131 H54 L90,2",
    ],
    # Bowl + leg drawn before full-height stem (y=0..140) so outer corners are razor-square.
    "R": [
        "M9,9 H52 A31,31 0 0 1 52,71 H9",
        "M50,71 L89,138",
        "M9,0 V140",
    ],
    # Stadium bowl with full-height stem (y=0..140) for flush top-left and bottom-left corners.
    "D": [
        "M9,9 H49 A42,42 0 0 1 91,51 V89 A42,42 0 0 1 49,131 H9",
        "M9,0 V140",
    ],
    # Closed stadium loop matching D's curvature.
    "O": [
        "M50,9 A41,41 0 0 1 91,50 V90 A41,41 0 0 1 50,131 A41,41 0 0 1 9,90 V50 A41,41 0 0 1 50,9 Z",
    ],
    # Diagonal meets stem interiors; full-height outer stems cap cleanly at y=0..140.
    "N": [
        "M12,10 L88,130",
        "M9,0 V140",
        "M91,0 V140",
    ],
    # Geometric stadium S with symmetric 28-unit corner radii.
    "S": [
        "M89,37 A28,28 0 0 0 61,9 H37 A28,28 0 0 0 9,37 V39 A28,28 0 0 0 37,67 H63 A28,28 0 0 1 91,95 V103 A28,28 0 0 1 63,131 H37 A28,28 0 0 1 9,103",
    ],
}


def render_wordmark(text: str, x: float, y: float, scale: float, color: str, opacity: float = 1.0):
    """Return (svg_markup, pixel_width, pixel_height) anchored at top-left (x, y)."""
    out = [
        '<g transform="translate(%.2f,%.2f) scale(%.4f)" fill="none" stroke="%s" '
        'stroke-width="%d" stroke-linecap="butt" stroke-linejoin="miter" '
        'stroke-miterlimit="4" opacity="%.3f">'
        % (x, y, scale, color, STROKE, opacity)
    ]
    pen = 0
    for ch in text:
        paths = GLYPHS[ch]
        out.append('<g transform="translate(%d,0)">' % pen)
        for d in paths:
            out.append('<path d="%s"/>' % d)
        out.append("</g>")
        pen += GLYPH_W + TRACK
    out.append("</g>")
    width = (pen - TRACK) * scale
    height = GLYPH_H * scale
    return "".join(out), width, height
