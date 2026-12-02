"""Colours for the review pages, light and dark, with a WCAG 2.x contrast check (tests require every pair)."""
from __future__ import annotations

THEMES: dict[str, dict[str, str]] = {
    "light": {
        "bg": "#f1f5f9", "card": "#ffffff", "text": "#0f172a", "muted": "#334155", "border": "#cbd5e1",
        "code_bg": "#e2e8f0", "primary": "#1e3a8a",
        "canvas": "#f8fafc", "grid": "#d5dde8",
        "head": "#1e3a8a", "head_text": "#ffffff",
        "head_assumed": "#92400e", "head_unknown": "#b91c1c",
        "box_stroke": "#334155", "assumed_stroke": "#92400e", "unknown_stroke": "#b91c1c",
        "fill_assumed": "#fffbeb", "fill_unknown": "#fef2f2",
        "col_text": "#0f172a", "type_text": "#475569", "divider": "#94a3b8",
        "pk": "#7c2d12", "pk_bg": "#fde68a", "fk": "#1e3a8a", "fk_bg": "#bfdbfe", "bk": "#14532d", "bk_bg": "#bbf7d0",
        "line": "#475569", "hi": "#c2410c", "hi_bg": "#ffedd5",
        "label_bg": "#ffffff", "label_text": "#1e293b",
        "lane_a": "#eef2ff", "lane_b": "#f5f3ff", "lane_text": "#1e1b4b",
        "app_bg": "#1e3a8a", "app_text": "#ffffff",
        "bar": "#1e40af", "bar_bg": "#e2e8f0", "warn": "#9a3412", "ok": "#166534",
        "known_mark": "#166534", "assumed_mark": "#92400e", "unknown_mark": "#b91c1c",
    },
    "dark": {
        "bg": "#020617", "card": "#0f172a", "text": "#f1f5f9", "muted": "#cbd5e1", "border": "#475569",
        "code_bg": "#1e293b", "primary": "#bfdbfe",
        "canvas": "#0b1222", "grid": "#1e293b",
        "head": "#1d4ed8", "head_text": "#ffffff",
        "head_assumed": "#92400e", "head_unknown": "#b91c1c",
        "box_stroke": "#94a3b8", "assumed_stroke": "#fbbf24", "unknown_stroke": "#f87171",
        "fill_assumed": "#1c1407", "fill_unknown": "#1f0b0b",
        "col_text": "#f1f5f9", "type_text": "#cbd5e1", "divider": "#64748b",
        "pk": "#fde68a", "pk_bg": "#422006", "fk": "#bfdbfe", "fk_bg": "#172554", "bk": "#bbf7d0", "bk_bg": "#052e16",
        "line": "#94a3b8", "hi": "#fb923c", "hi_bg": "#431407",
        "label_bg": "#0f172a", "label_text": "#e2e8f0",
        "lane_a": "#111a33", "lane_b": "#1a1433", "lane_text": "#e0e7ff",
        "app_bg": "#1d4ed8", "app_text": "#ffffff",
        "bar": "#93c5fd", "bar_bg": "#1e293b", "warn": "#fdba74", "ok": "#86efac",
        "known_mark": "#86efac", "assumed_mark": "#fbbf24", "unknown_mark": "#fca5a5",
    },
}

NORMAL = 4.5
SMALL = 7.0        # the small key chips
UI = 3.0           # lines, borders (WCAG 1.4.11)


def _channel(c: int) -> float:
    s = c / 255.0
    return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4


def luminance(hex_colour: str) -> float:
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast(fg: str, bg: str) -> float:
    a, b = luminance(fg), luminance(bg)
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def pairs(theme: str) -> list[tuple[str, str, str, float]]:
    """(what, foreground, background, minimum) for everything the pages draw."""
    t = THEMES[theme]
    out = [
        ("page text", t["text"], t["bg"], NORMAL), ("muted text", t["muted"], t["bg"], NORMAL),
        ("card text", t["text"], t["card"], NORMAL), ("muted on card", t["muted"], t["card"], NORMAL),
        ("code", t["text"], t["code_bg"], NORMAL), ("title", t["primary"], t["bg"], NORMAL),
        ("table header", t["head_text"], t["head"], NORMAL),
        ("assumed header", t["head_text"], t["head_assumed"], NORMAL),
        ("unknown header", t["head_text"], t["head_unknown"], NORMAL),
        ("column name", t["col_text"], t["card"], NORMAL), ("column type", t["type_text"], t["card"], NORMAL),
        ("column on assumed", t["col_text"], t["fill_assumed"], NORMAL),
        ("column on unknown", t["col_text"], t["fill_unknown"], NORMAL),
        ("type on assumed", t["type_text"], t["fill_assumed"], NORMAL),
        ("type on unknown", t["type_text"], t["fill_unknown"], NORMAL),
        ("label", t["label_text"], t["label_bg"], NORMAL), ("lane title", t["lane_text"], t["lane_a"], NORMAL),
        ("lane title b", t["lane_text"], t["lane_b"], NORMAL), ("app box", t["app_text"], t["app_bg"], NORMAL),
        ("warning", t["warn"], t["card"], NORMAL), ("ok", t["ok"], t["card"], NORMAL),
        ("assumed mark", t["assumed_mark"], t["card"], NORMAL), ("unknown mark", t["unknown_mark"], t["card"], NORMAL),
        ("known mark", t["known_mark"], t["card"], NORMAL),
        ("line on canvas", t["line"], t["canvas"], UI), ("box border", t["box_stroke"], t["canvas"], UI),
        ("assumed border", t["assumed_stroke"], t["canvas"], UI),
        ("unknown border", t["unknown_stroke"], t["canvas"], UI), ("highlight", t["hi"], t["canvas"], UI),
        ("bar", t["bar"], t["bar_bg"], UI),
    ]
    for k in ("pk", "fk", "bk"):
        out.append((f"{k.upper()} chip", t[k], t[f"{k}_bg"], SMALL))
    return out


def css_variables(theme: str) -> str:
    return " ".join(f"--{k.replace('_', '-')}:{v};" for k, v in THEMES[theme].items())


def css_block() -> str:
    light, dark = css_variables("light"), css_variables("dark")
    return (f":root {{ {light} }}\n"
            f"@media (prefers-color-scheme: dark) {{ :root:not([data-theme=\"light\"]) {{ {dark} }} }}\n"
            f":root[data-theme=\"dark\"] {{ {dark} }}\n")
