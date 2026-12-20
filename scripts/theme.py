"""Color system, typography, and contrast helpers for vrdons profile SVGs.

Technical blueprint palette: deep cobalt drafting ink paired with oxidized rust
copper on clean architectural surfaces. Zero glow, zero drop shadows, zero text
gradients. Every figure is rendered in both light and dark modes.
"""

MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"
SANS = (
    "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', "
    "Helvetica, Arial, sans-serif"
)

THEMES = {
    "light": {
        "bg": "#fafbfd",
        "surface": "#f1f5fa",
        "surface2": "#e6edf6",
        "line": "#cfd9e6",
        "line2": "#e4eaf3",
        "grid": "#e8eef6",
        "ink": "#0f172a",
        "ink2": "#334155",
        "ink3": "#64748b",
        "accent": "#1d5fd6",
        "accent_soft": "#dbeafe",
        "rust": "#c2591a",
        "rust_soft": "#ffedd5",
        "teal": "#0f766e",
        "heat": ["#e8eef6", "#c2dafb", "#7eb0f7", "#3478e8", "#1746a2"],
        "lang": {
            "Rust": "#c2591a",
            "TypeScript": "#1d5fd6",
            "JavaScript": "#b78103",
            "Python": "#0f766e",
            "C": "#475569",
            "Shell": "#4f46e5",
            "Go": "#0284c7",
            "Kotlin": "#7c3aed",
            "Java": "#b45309",
            "Makefile": "#64748b",
        },
        "ramp": ["#c2591a", "#1d5fd6", "#0f766e", "#b78103", "#4f46e5", "#475569"],
        "tail": "#cbd5e1",
    },
    "dark": {
        "bg": "#0c1118",
        "surface": "#121a24",
        "surface2": "#182230",
        "line": "#253244",
        "line2": "#1a2433",
        "grid": "#151e2b",
        "ink": "#e6edf6",
        "ink2": "#a4b4c8",
        "ink3": "#6d8099",
        "accent": "#58a6ff",
        "accent_soft": "#162b46",
        "rust": "#e5894b",
        "rust_soft": "#342014",
        "teal": "#3fb9a8",
        "heat": ["#151e2b", "#183761", "#2058a1", "#3b8bfd", "#7bc3ff"],
        "lang": {
            "Rust": "#e5894b",
            "TypeScript": "#58a6ff",
            "JavaScript": "#e3b341",
            "Python": "#3fb9a8",
            "C": "#8b9bb0",
            "Shell": "#9685ff",
            "Go": "#56d4dd",
            "Kotlin": "#b388ff",
            "Java": "#f0a25a",
            "Makefile": "#76879c",
        },
        "ramp": ["#e5894b", "#58a6ff", "#3fb9a8", "#e3b341", "#9685ff", "#8b9bb0"],
        "tail": "#2f3d50",
    },
}


def rel_lum(hexstr: str) -> float:
    c = [int(hexstr[i : i + 2], 16) / 255.0 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a: str, b: str) -> float:
    la, lb = rel_lum(a), rel_lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def esc(value) -> str:
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def lang_color(name: str, theme: dict, idx: int) -> str:
    return theme["lang"].get(name, theme["ramp"][idx % len(theme["ramp"])])
