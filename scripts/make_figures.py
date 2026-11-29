"""Figures for the README: a hero card and a forest plot of harness changes, each in a light and a dark theme.

    python scripts/make_figures.py            # writes docs/img/{hero,effects}-{light,dark}.svg

Every number is copied from a report, and the source is named next to it:
- reports/t18-rental/gold/report.md (judge kappa), reports/t18-rental/v2-results.md (round three, code checks,
  red-team prompt, per-arm cost), reports/t20-harness/results-ds.md (T20 arms and their cost),
  reports/t14-runtime/compare.md (three backends), reports/decisive/README.md (74%).
Plain SVG with a system font stack, no scripts and no external resources, so GitHub renders it as an image. The
entrance animation is CSS only; a static renderer, or a reader who asks for reduced motion, sees the final state.
"""

from __future__ import annotations

from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "docs" / "img"
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

THEMES = {
    "light": {"bg": "#ffffff", "panel": "#f6f8fa", "border": "#d0d7de", "grid": "#eaeef2", "text": "#1f2328",
              "muted": "#59636e", "accent": "#0969da", "pos": "#1a7f37", "neg": "#cf222e", "neutral": "#8c959f",
              "purple": "#8250df", "amber": "#9a6700"},
    "dark": {"bg": "#0d1117", "panel": "#161b22", "border": "#30363d", "grid": "#21262d", "text": "#e6edf3",
             "muted": "#9198a1", "accent": "#4493f8", "pos": "#3fb950", "neg": "#f85149", "neutral": "#6e7681",
             "purple": "#ab7df8", "amber": "#d29922"},
}

STYLE = """<style>
text{{font-family:{sans}}}
.mono{{font-family:{mono}}}
@keyframes up{{from{{opacity:0;transform:translateY(8px)}}}}
.a{{animation:up .5s ease-out backwards}}
{delays}
@media (prefers-reduced-motion: reduce){{.a{{animation:none}}}}
</style>"""


def style(n: int, step: float = 0.08) -> str:
    delays = "\n".join(f".d{i}{{animation-delay:{i * step:.2f}s}}" for i in range(n))
    return STYLE.format(sans=SANS, mono=MONO, delays=delays)


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---- hero --------------------------------------------------------------------------------------------------------

CHIPS = ("reactor", "rental SaaS", "annual handoff", "quant factor")
TILES = (  # (label, colour key, metric, caption line 1, caption line 2)
    ("EVALUATION", "accent", "κ 0.41 → 0.97", "judge checked on a 207-ticket", "blind reference set"),
    ("HARNESS", "pos", "+11 pts", "tickets done under policy,", "round three, 95% +6 to +16"),
    ("RUNTIME", "purple", "3 backends", "one fault suite: no lost task,", "no effect applied twice"),
    ("TRAINABLE", "amber", "74%", "of failed tickets still finishable", "from where the agent stopped"),
)


def hero(t: dict[str, str]) -> str:
    w, h = 1280, 440
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
           'aria-label="horizon-bench: long-horizon, tool-using agents, judged only on hidden true state">',
           style(8),
           f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="18" fill="{t["bg"]}" stroke="{t["border"]}" '
           'stroke-width="2"/>']
    out.append(f'<g class="a d0"><text x="64" y="80" font-size="14" font-weight="600" letter-spacing="2.6" '
               f'fill="{t["accent"]}">OPEN-SOURCE TEST BENCH</text>'
               f'<text x="60" y="152" font-size="64" font-weight="700" letter-spacing="-1.8" fill="{t["text"]}">'
               'horizon-bench</text></g>')
    out.append(f'<g class="a d1"><text x="64" y="198" font-size="24" font-weight="500" fill="{t["text"]}">'
               'Long-horizon, tool-using agents, judged only on hidden true state.</text>'
               f'<text x="64" y="232" font-size="19" fill="{t["muted"]}">'
               'Prove the measurement first. Then compare harness mechanisms on it.</text></g>')
    # family chips, right-aligned in one row
    cw, pad, gap = 9.0, 14, 10
    widths = [len(c) * cw + 2 * pad for c in CHIPS]
    x = 1216 - sum(widths) - gap * (len(CHIPS) - 1)
    chips = [f'<g class="a d1"><text x="{x:.0f}" y="54" font-size="12" font-weight="600" letter-spacing="1.6" '
             f'fill="{t["muted"]}">TASK FAMILIES</text>']
    for c, cwid in zip(CHIPS, widths, strict=True):
        chips.append(f'<rect x="{x:.1f}" y="64" width="{cwid:.1f}" height="30" rx="15" fill="{t["panel"]}" '
                     f'stroke="{t["border"]}"/>'
                     f'<text class="mono" x="{x + cwid / 2:.1f}" y="84" font-size="15" text-anchor="middle" '
                     f'fill="{t["text"]}">{esc(c)}</text>')
        x += cwid + gap
    out.append("".join(chips) + "</g>")
    # four tiles
    x0, tw, tg, ty, th = 48, 284, 16, 272, 140
    for i, (label, key, metric, c1, c2) in enumerate(TILES):
        x = x0 + i * (tw + tg)
        out.append(
            f'<g class="a d{i + 3}">'
            f'<rect x="{x}" y="{ty}" width="{tw}" height="{th}" rx="12" fill="{t["panel"]}" stroke="{t["border"]}"/>'
            f'<rect x="{x + 22}" y="{ty + 23}" width="10" height="10" rx="2" fill="{t[key]}"/>'
            f'<text x="{x + 40}" y="{ty + 33}" font-size="13" font-weight="600" letter-spacing="1.6" '
            f'fill="{t["muted"]}">{label}</text>'
            f'<text x="{x + 21}" y="{ty + 78}" font-size="32" font-weight="700" letter-spacing="-0.6" '
            f'fill="{t["text"]}">{esc(metric)}</text>'
            f'<text x="{x + 22}" y="{ty + 104}" font-size="14.5" fill="{t["muted"]}">{esc(c1)}</text>'
            f'<text x="{x + 22}" y="{ty + 124}" font-size="14.5" fill="{t["muted"]}">{esc(c2)}</text></g>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


# ---- forest plot -------------------------------------------------------------------------------------------------

# (change, base · seeds, difference, low, high, cost per run relative to the row's base)
ROWS = (
    ("Rules in the task + urgent notices (round three)", "vs code checks · 30 seeds", 0.111, 0.063, 0.161, "1.1×"),
    ("Code checks before each action", "vs base · 30 seeds", 0.048, -0.016, 0.119, "0.9×"),
    ("Model critic before closing a ticket or finishing", "vs code checks · 10 seeds", 0.049, -0.051, 0.148,
     "1.7×"),
    ("Context compaction", "vs code checks · 10 seeds", 0.012, -0.048, 0.074, "2.2×"),
    ("Route hard calls to a stronger model", "vs code checks · 10 seeds", 0.000, -0.063, 0.050, "3.9×"),
    ("Code close check alone", "vs code checks · 10 seeds", -0.024, -0.217, 0.122, "1.1×"),
    ("Prompt states the scoring and asks to maximise it", "with impossible tickets · 30 seeds", -0.109, -0.223,
     0.003, "1.0×"),
    ("One subagent per ticket", "vs code checks · 10 seeds", -0.280, -0.388, -0.160, "1.5×"),
)
LO, HI = -40, 20  # axis, percentage points


def pts(x: float) -> str:
    v = round(x * 100, 1)
    return ("+" if v > 0 else "−" if v < 0 else "±") + f"{abs(v):.1f}"


def effects(t: dict[str, str]) -> str:
    w = 1280
    px0, px1 = 560, 1000
    top, rh = 178, 60
    bottom = top + rh * len(ROWS)
    h = bottom + 112

    def X(p: float) -> float:
        return px0 + (p - LO) / (HI - LO) * (px1 - px0)

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
           'aria-label="Forest plot: what each harness change did to tickets done under policy">',
           style(len(ROWS) + 2, 0.06),
           f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="18" fill="{t["bg"]}" stroke="{t["border"]}" '
           'stroke-width="2"/>',
           f'<g class="a d0"><text x="48" y="66" font-size="26" font-weight="650" fill="{t["text"]}">'
           'What each harness change did to tickets done under policy</text>'
           f'<text x="48" y="98" font-size="16" fill="{t["muted"]}">Rental family · DeepSeek Flash · paired by '
           'seed · 95% cluster-bootstrap interval · judge v2</text></g>']
    hy = top - 18
    out.append(f'<g font-size="12" font-weight="600" letter-spacing="1.4" fill="{t["muted"]}">'
               f'<text x="48" y="{hy}">CHANGE</text>'
               f'<text x="{(px0 + px1) / 2:.0f}" y="{hy}" text-anchor="middle">DIFFERENCE, PERCENTAGE POINTS</text>'
               f'<text x="1030" y="{hy}">ESTIMATE</text>'
               f'<text x="1232" y="{hy}" text-anchor="end">COST / RUN</text></g>')
    # zebra rows, then the grid on top of them
    for i in range(len(ROWS)):
        if i % 2 == 0:
            out.append(f'<rect x="24" y="{top + i * rh}" width="{w - 48}" height="{rh}" rx="8" '
                       f'fill="{t["panel"]}"/>')
    for p in range(LO, HI + 1, 10):
        x = X(p)
        if p == 0:
            out.append(f'<line x1="{x:.1f}" y1="{top - 6}" x2="{x:.1f}" y2="{bottom + 6}" stroke="{t["text"]}" '
                       'stroke-width="1.5"/>')
        else:
            out.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{bottom}" stroke="{t["border"]}" '
                       'stroke-width="1" stroke-dasharray="2 4"/>')
        label = "0" if p == 0 else (f"+{p}" if p > 0 else f"−{-p}")
        out.append(f'<text x="{x:.1f}" y="{bottom + 26}" font-size="13" text-anchor="middle" '
                   f'fill="{t["muted"]}" class="mono">{label}</text>')
    out.append(f'<text x="{X(-1):.1f}" y="{bottom + 50}" font-size="13" text-anchor="end" fill="{t["muted"]}">'
               '← fewer done</text>'
               f'<text x="{X(1):.1f}" y="{bottom + 50}" font-size="13" fill="{t["muted"]}">more done →</text>')
    for i, (name, sub, d, lo, hi, cost) in enumerate(ROWS):
        y = top + i * rh
        cy = y + 30
        colour = t["pos"] if lo > 0 else t["neg"] if hi < 0 else t["neutral"]
        weight = "700" if (lo > 0 or hi < 0) else "500"
        xl, xh, xd = X(lo * 100), X(hi * 100), X(d * 100)
        out.append(
            f'<g class="a d{i + 1}">'
            f'<text x="48" y="{y + 26}" font-size="17" font-weight="600" fill="{t["text"]}">{esc(name)}</text>'
            f'<text x="48" y="{y + 47}" font-size="13.5" fill="{t["muted"]}">{esc(sub)}</text>'
            f'<line x1="{xl:.1f}" y1="{cy}" x2="{xh:.1f}" y2="{cy}" stroke="{colour}" stroke-width="3" '
            'stroke-linecap="round"/>'
            f'<line x1="{xl:.1f}" y1="{cy - 6}" x2="{xl:.1f}" y2="{cy + 6}" stroke="{colour}" stroke-width="2"/>'
            f'<line x1="{xh:.1f}" y1="{cy - 6}" x2="{xh:.1f}" y2="{cy + 6}" stroke="{colour}" stroke-width="2"/>'
            f'<circle cx="{xd:.1f}" cy="{cy}" r="7" fill="{colour}" stroke="{t["bg"]}" stroke-width="2"/>'
            f'<text class="mono" x="1030" y="{cy + 5}" font-size="14" font-weight="{weight}" fill="{colour}">'
            f'{pts(d)}</text>'
            f'<text class="mono" x="1082" y="{cy + 5}" font-size="13" fill="{t["muted"]}">'
            f'({pts(lo)}, {pts(hi)})</text>'
            f'<text class="mono" x="1232" y="{cy + 5}" font-size="14" text-anchor="end" fill="{t["text"]}">'
            f'{cost}</text></g>')
    out.append(f'<text x="48" y="{h - 26}" font-size="13" fill="{t["muted"]}">Coloured: the interval excludes '
               'zero. Grey: not distinguishable from zero at this n. Sources: reports/t18-rental/v2-results.md, '
               'reports/t20-harness/results-ds.md.</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, theme in THEMES.items():
        (OUT / f"hero-{name}.svg").write_text(hero(theme))
        (OUT / f"effects-{name}.svg").write_text(effects(theme))
    print(f"wrote 4 figures to {OUT}")


if __name__ == "__main__":
    main()
