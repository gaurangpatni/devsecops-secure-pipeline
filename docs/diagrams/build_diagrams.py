#!/usr/bin/env python3
"""Build the animated SVG diagrams used in the README.

Writes docs/images/<name>-dark.svg and docs/images/<name>-light.svg for:
current-state, solution, architecture, pipeline.

Animation uses SMIL (<animate>, <animateMotion>), which GitHub renders
inside <img>. Moving decorations carry class="motion" and are hidden when
the viewer asks for reduced motion. All content is readable with no
animation at all. Same visual language as the azure-terraform-landing-zone
diagrams (palette, fonts, helper class).

Usage:
    python3 docs/diagrams/build_diagrams.py
Standard library only.
"""

from __future__ import annotations

import pathlib
from xml.sax.saxutils import escape

OUT = pathlib.Path(__file__).resolve().parent.parent / "images"

SANS = '-apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif'
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

THEMES = {
    "dark": {
        "bg": "#0D1117", "card": "#161B22", "stroke": "#30363D", "text": "#E6EDF3",
        "muted": "#7D8590", "accent": "#2F81F7", "green": "#3FB950", "purple": "#A371F7",
        "red": "#F85149", "amber": "#D29922", "tint": 0.16,
    },
    "light": {
        "bg": "#FFFFFF", "card": "#F6F8FA", "stroke": "#D1D9E0", "text": "#1F2328",
        "muted": "#59636E", "accent": "#0969DA", "green": "#1A7F37", "purple": "#8250DF",
        "red": "#CF222E", "amber": "#9A6700", "tint": 0.10,
    },
}


def e(text: str) -> str:
    return escape(text, {'"': "&quot;"})


def kt(*times: float) -> str:
    """keyTimes string. Always starts at 0 and ends at 1."""
    values = [0.0, *times, 1.0]
    for a, b in zip(values, values[1:]):
        if b < a:
            raise ValueError(f"keyTimes not increasing: {values}")
    return ";".join(f"{v:.4f}".rstrip("0").rstrip(".") if v not in (0, 1) else str(int(v)) for v in values)


class Svg:
    def __init__(self, width: int, height: int, theme: str, title: str, desc: str):
        self.w, self.h = width, height
        self.c = THEMES[theme]
        self.title, self.desc = title, desc
        self.parts: list[str] = []
        self._markers: dict[str, str] = {}

    def add(self, s: str) -> None:
        self.parts.append(s)

    # ---- primitives -------------------------------------------------------

    def rect(self, x, y, w, h, fill=None, stroke=None, rx=10, dash=False, sw=1.2, opacity=None, cls=""):
        fill = fill or self.c["card"]
        stroke = stroke or self.c["stroke"]
        d = ' stroke-dasharray="6 5"' if dash else ""
        o = f' opacity="{opacity}"' if opacity is not None else ""
        c = f' class="{cls}"' if cls else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}{o}{c}/>')

    def text(self, x, y, s, size=13, color=None, weight=400, anchor="start", mono=False, italic=False):
        color = color or self.c["text"]
        fam = "m" if mono else "s"
        st = ' font-style="italic"' if italic else ""
        self.add(f'<text x="{x}" y="{y}" class="{fam}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}"{st}>{e(s)}</text>')

    def line(self, d, color=None, sw=1.6, dash=False, arrow=True, opacity=None):
        color = color or self.c["muted"]
        m = f' marker-end="url(#arrow-{self.marker(color)})"' if arrow else ""
        da = ' stroke-dasharray="5 5"' if dash else ""
        o = f' opacity="{opacity}"' if opacity is not None else ""
        self.add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}"{da}{m}{o} stroke-linecap="round" stroke-linejoin="round"/>')

    def marker(self, color: str) -> str:
        key = color.lstrip("#")
        self._markers[key] = color
        return key

    def tint(self, color: str) -> str:
        return f'{color}" fill-opacity="{self.c["tint"]}'

    def pill(self, x, y, w, h, label, color, mono=False, size=12, filled=True, weight=600):
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h/2}" fill="{color}" fill-opacity="{self.c["tint"] if filled else 0}" stroke="{color}" stroke-width="1.2"/>')
        self.text(x + w / 2, y + h / 2 + size * 0.36, label, size=size, color=color, weight=weight, anchor="middle", mono=mono)

    # ---- motion -----------------------------------------------------------

    def packet(self, path, color, dur, begin=0.0, r=4.5, key_points=None, key_times=None):
        """A dot that travels along a path, forever.

        `begin` is a phase offset. It is written as a negative begin time so
        the dot is already on its path at t=0 instead of waiting at (0,0).
        """
        begin = -begin if begin else 0
        extra = ""
        if key_points:
            extra = f' keyPoints="{key_points}" keyTimes="{key_times}" calcMode="linear"'
        self.add(
            f'<g class="motion"><circle r="{r}" fill="{color}">'
            f'<animateMotion dur="{dur}s" begin="{begin}s" repeatCount="indefinite" path="{path}"{extra}/>'
            f'</circle><circle r="{r*2.2}" fill="{color}" opacity="0.18">'
            f'<animateMotion dur="{dur}s" begin="{begin}s" repeatCount="indefinite" path="{path}"{extra}/>'
            f"</circle></g>"
        )

    def pulse(self, cx, cy, color, begin=0.0, dur=2.0, r0=5, r1=16):
        """Expanding ring that marks a problem or an active point."""
        begin = -begin if begin else 0
        self.add(
            f'<g class="motion"><circle cx="{cx}" cy="{cy}" r="{r0}" fill="none" stroke="{color}" stroke-width="2">'
            f'<animate attributeName="r" values="{r0};{r1}" keyTimes="0;1" dur="{dur}s" begin="{begin}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0.9;0" keyTimes="0;1" dur="{dur}s" begin="{begin}s" repeatCount="indefinite"/>'
            f"</circle></g>"
        )
        self.add(f'<circle cx="{cx}" cy="{cy}" r="{r0}" fill="{color}"/>')

    def glow(self, x, y, w, h, color, cycle, on, off, rx=10, sw=2.4):
        """Outline that lights up between fractions `on` and `off` of a cycle."""
        a, b = max(on, 0.0001), min(off, 0.9998)
        self.add(
            f'<rect class="motion" x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="none" stroke="{color}" stroke-width="{sw}" opacity="0">'
            f'<animate attributeName="opacity" values="0;0;1;1;0;0" keyTimes="{kt(max(a-0.0001,0.00005), a, b, min(b+0.03, 0.9999))}" dur="{cycle}s" repeatCount="indefinite"/>'
            f"</rect>"
        )

    def dash_flow(self, d, color, dur=1.2, sw=1.8, dash="4 8"):
        """Marching-ants overlay on top of a static line."""
        self.add(
            f'<path class="motion" d="{d}" fill="none" stroke="{color}" stroke-width="{sw}" stroke-dasharray="{dash}" stroke-linecap="round">'
            f'<animate attributeName="stroke-dashoffset" values="24;0" keyTimes="0;1" dur="{dur}s" repeatCount="indefinite"/>'
            f"</path>"
        )

    # ---- icons (simple original shapes) -----------------------------------

    def icon_person(self, x, y, color, s=1.0):
        self.add(f'<g transform="translate({x},{y}) scale({s})" fill="none" stroke="{color}" stroke-width="1.8">'
                 f'<circle cx="12" cy="8" r="5"/><path d="M2 26 C2 17 22 17 22 26"/></g>')

    def icon_browser(self, x, y, color, s=1.0):
        self.add(f'<g transform="translate({x},{y}) scale({s})" fill="none" stroke="{color}" stroke-width="1.8">'
                 f'<rect x="1" y="2" width="30" height="22" rx="3"/><path d="M1 8 H31"/>'
                 f'<circle cx="5" cy="5" r="0.8" fill="{color}"/><circle cx="8.5" cy="5" r="0.8" fill="{color}"/>'
                 f'<path d="M12 17 l3 3 l7 -8" stroke-width="1.6"/></g>')

    def icon_cursor(self, x, y, color):
        self.add(f'<path transform="translate({x},{y})" d="M0 0 L0 14 L4 10 L7 16 L9 15 L6 9 L11 9 Z" fill="{color}"/>')

    def icon_branch(self, x, y, color):
        self.add(f'<g transform="translate({x},{y})" fill="none" stroke="{color}" stroke-width="1.8">'
                 f'<circle cx="5" cy="4" r="3"/><circle cx="5" cy="22" r="3"/><circle cx="19" cy="9" r="3"/>'
                 f'<path d="M5 7 V19 M19 12 C19 17 5 15 5 19"/></g>')

    def icon_check(self, x, y, color, r=9):
        self.add(f'<g transform="translate({x},{y})"><circle r="{r}" fill="{color}" fill-opacity="0.15" stroke="{color}" stroke-width="1.6"/>'
                 f'<path d="M{-r*0.45} 0 l{r*0.3} {r*0.35} l{r*0.6} {-r*0.7}" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round"/></g>')

    def icon_cross(self, x, y, color, r=9):
        q = r * 0.38
        self.add(f'<g transform="translate({x},{y})"><circle r="{r}" fill="{color}" fill-opacity="0.15" stroke="{color}" stroke-width="1.6"/>'
                 f'<path d="M{-q} {-q} L{q} {q} M{q} {-q} L{-q} {q}" stroke="{color}" stroke-width="1.8" stroke-linecap="round"/></g>')

    def icon_shield(self, x, y, color, s=1.0):
        self.add(f'<g transform="translate({x},{y}) scale({s})" fill="none" stroke="{color}" stroke-width="1.8">'
                 f'<path d="M12 1 L22 5 V12 C22 19 17 23 12 25 C7 23 2 19 2 12 V5 Z"/><path d="M7 13 l3.5 3.5 l7 -7"/></g>')

    def icon_key(self, x, y, color, s=1.0):
        self.add(f'<g transform="translate({x},{y}) scale({s})" fill="none" stroke="{color}" stroke-width="1.8">'
                 f'<circle cx="7" cy="12" r="5.5"/><path d="M12.5 12 H25 M21 12 V17 M25 12 V16"/></g>')

    def icon_logs(self, x, y, color, s=1.0):
        self.add(f'<g transform="translate({x},{y}) scale({s})" fill="none" stroke="{color}" stroke-width="1.8">'
                 f'<rect x="1" y="1" width="24" height="24" rx="3"/><path d="M6 19 V13 M11 19 V8 M16 19 V11 M21 19 V6"/></g>')

    def icon_db(self, x, y, color, s=1.0):
        self.add(f'<g transform="translate({x},{y}) scale({s})" fill="none" stroke="{color}" stroke-width="1.8">'
                 f'<ellipse cx="12" cy="5" rx="10" ry="4"/><path d="M2 5 V21 C2 26 22 26 22 21 V5 M2 13 C2 18 22 18 22 13"/></g>')

    def icon_gear(self, x, y, color, s=1.0):
        self.add(f'<g transform="translate({x},{y}) scale({s})" fill="none" stroke="{color}" stroke-width="1.8">'
                 f'<circle cx="12" cy="12" r="4"/><path d="M12 1 V5 M12 19 V23 M1 12 H5 M19 12 H23 M4.2 4.2 L7 7 M17 17 L19.8 19.8 M4.2 19.8 L7 17 M17 7 L19.8 4.2"/></g>')

    def icon_id(self, x, y, color, s=1.0):
        self.add(f'<g transform="translate({x},{y}) scale({s})" fill="none" stroke="{color}" stroke-width="1.8">'
                 f'<rect x="1" y="3" width="26" height="20" rx="3"/><circle cx="9" cy="11" r="3"/><path d="M4 19 C4 15 14 15 14 19 M17 9 H24 M17 13 H24 M17 17 H22"/></g>')

    def icon_vnet(self, x, y, color, s=1.0):
        self.add(f'<g transform="translate({x},{y}) scale({s})" fill="none" stroke="{color}" stroke-width="1.8">'
                 f'<path d="M7 4 L1 12 L7 20 M21 4 L27 12 L21 20"/><circle cx="9" cy="12" r="1.6" fill="{color}"/>'
                 f'<circle cx="14" cy="12" r="1.6" fill="{color}"/><circle cx="19" cy="12" r="1.6" fill="{color}"/></g>')

    def icon_coin(self, x, y, color, s=1.0):
        self.add(f'<g transform="translate({x},{y}) scale({s})" fill="none" stroke="{color}" stroke-width="1.8">'
                 f'<circle cx="12" cy="12" r="11"/><path d="M15.5 8 C14 6.5 8.5 6.5 8.5 9.5 C8.5 12.5 15.5 11.5 15.5 14.5 C15.5 17.5 10 17.5 8.5 16 M12 4.5 V7 M12 17 V19.5"/></g>')

    def icon_lock(self, x, y, color, s=1.0):
        self.add(f'<g transform="translate({x},{y}) scale({s})" fill="none" stroke="{color}" stroke-width="1.8">'
                 f'<rect x="2" y="10" width="18" height="13" rx="2"/><path d="M6 10 V6 C6 1 16 1 16 6 V10"/><circle cx="11" cy="16.5" r="1.6" fill="{color}"/></g>')

    def icon_warn(self, x, y, color, s=1.0):
        self.add(f'<g transform="translate({x},{y}) scale({s})" fill="none" stroke="{color}" stroke-width="1.8">'
                 f'<path d="M12 2 L23 22 H1 Z" stroke-linejoin="round"/><path d="M12 9 V15"/><circle cx="12" cy="18.5" r="0.9" fill="{color}"/></g>')

    def icon_box(self, x, y, color, s=1.0):
        """Container image: a cube."""
        self.add(f'<g transform="translate({x},{y}) scale({s})" fill="none" stroke="{color}" stroke-width="1.8" stroke-linejoin="round">'
                 f'<path d="M13 1 L25 7 V19 L13 25 L1 19 V7 Z"/><path d="M1 7 L13 13 L25 7 M13 13 V25"/></g>')

    def icon_doc(self, x, y, color, s=1.0):
        """Document / report / SBOM."""
        self.add(f'<g transform="translate({x},{y}) scale({s})" fill="none" stroke="{color}" stroke-width="1.8" stroke-linejoin="round">'
                 f'<path d="M3 1 H15 L22 8 V25 H3 Z"/><path d="M15 1 V8 H22 M7 13 H18 M7 17 H18 M7 21 H14"/></g>')

    def icon_search(self, x, y, color, s=1.0):
        self.add(f'<g transform="translate({x},{y}) scale({s})" fill="none" stroke="{color}" stroke-width="1.8">'
                 f'<circle cx="10" cy="10" r="8"/><path d="M16 16 L24 24" stroke-linecap="round"/></g>')

    def icon_cloud(self, x, y, color, s=1.0):
        self.add(f'<g transform="translate({x},{y}) scale({s})" fill="none" stroke="{color}" stroke-width="1.8" stroke-linejoin="round">'
                 f'<path d="M7 21 H22 C26 21 28 18 28 15 C28 12 25.5 9.5 22.5 10 C21.5 5.5 17.5 3 13.5 4 C10 5 8 8 8 11 C4.5 11 2 13.5 2 16.5 C2 19 4 21 7 21 Z"/></g>')

    def icon_car(self, x, y, color, s=1.0):
        """Small vehicle outline for the mobility scenario."""
        self.add(f'<g transform="translate({x},{y}) scale({s})" fill="none" stroke="{color}" stroke-width="1.8" stroke-linejoin="round">'
                 f'<path d="M2 17 V12 L6 11 L9 5 H21 L25 11 L28 12 V17 Z"/><circle cx="8" cy="18" r="2.6" fill="{color}"/>'
                 f'<circle cx="22" cy="18" r="2.6" fill="{color}"/><path d="M11 6.5 V11 M19 6.5 V11 M15 1 V4"/></g>')

    # ---- output -----------------------------------------------------------

    def render(self) -> str:
        c = self.c
        markers = "".join(
            f'<marker id="arrow-{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M0 0 L10 5 L0 10 z" fill="{v}"/></marker>'
            for k, v in sorted(self._markers.items())
        )
        style = (
            f".s{{font-family:{SANS};}}"
            f".m{{font-family:{MONO};}}"
            "@media (prefers-reduced-motion: reduce){.motion{display:none;}}"
        )
        head = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}" '
            f'role="img" aria-labelledby="t d">'
            f'<title id="t">{e(self.title)}</title><desc id="d">{e(self.desc)}</desc>'
            f"<style>{style}</style><defs>{markers}</defs>"
            f'<rect width="{self.w}" height="{self.h}" rx="14" fill="{c["bg"]}" stroke="{c["stroke"]}"/>'
        )
        return head + "\n".join(self.parts) + "</svg>\n"


def header(s: Svg, kicker: str, title: str, sub: str) -> None:
    c = s.c
    s.text(40, 44, kicker.upper(), size=12, color=c["accent"], weight=700)
    s.text(40, 72, title, size=22, color=c["text"], weight=700)
    s.text(40, 96, sub, size=13.5, color=c["muted"])




def gate_diamond(s: Svg, x, y, label, color=None, size=12):
    color = color or s.c["amber"]
    s.add(f'<rect x="{x-size}" y="{y-size}" width="{size*2}" height="{size*2}" transform="rotate(45 {x} {y})" fill="{s.c["bg"]}" stroke="{color}" stroke-width="1.8"/>')
    s.icon_lock(x - 7, y - 9, color, 0.62)
    if label:
        s.text(x, y + size + 22, label, size=11.5, color=color, weight=600, anchor="middle")


# ---------------------------------------------------------------------------
# a) current state
# ---------------------------------------------------------------------------

def current_state(theme: str) -> str:
    s = Svg(1200, 650, theme, "Current state: security problems are found in an audit, not in review",
            "Scenario. Engineers on a robotaxi software team push changes; CI only builds and runs unit tests; "
            "the change is released to Azure. Months later an audit or penetration test finds a leaked key in git "
            "history, a library with a published vulnerability, insecure web app settings, missing security headers "
            "and no list of what is inside the image.")
    c = s.c
    header(s, "Scenario · today", "Security problems reach production and are found in an audit",
           "Fleet-operations software for a robotaxi service. CI proves the code builds; nothing checks whether it is safe to ship.")

    cycle = 10.0
    y, h = 130, 120
    cy = y + h / 2
    # Drawn first, so the cards hide the dot while it passes "through" a step.
    s.packet(f"M140 {cy} L420 {cy} L720 {cy} L1030 {cy}", c["amber"], dur=cycle, r=5,
             key_points="0;0.33;0.33;0.66;0.66;1", key_times=kt(0.18, 0.28, 0.46, 0.56, 0.9))
    nodes = [
        (40, 200, "Engineer", ["pushes a change", "to the fleet API"]),
        (300, 240, "CI today", ["build + unit tests", "green = ship it"]),
        (600, 240, "Release", ["image deployed to", "Azure App Service"]),
        (900, 260, "Audit, months later", ["penetration test or", "customer security review"]),
    ]
    for i, (x, w, title, lines) in enumerate(nodes):
        stroke = c["red"] if i == 3 else None
        s.rect(x, y, w, h, stroke=stroke)
        if i == 0:
            s.icon_person(x + w / 2 - 12, y + 16, c["accent"])
        elif i == 1:
            s.icon_gear(x + w / 2 - 12, y + 16, c["muted"])
        elif i == 2:
            s.icon_cloud(x + w / 2 - 15, y + 16, c["accent"])
        else:
            s.icon_search(x + w / 2 - 12, y + 16, c["red"])
        s.text(x + w / 2, y + 66, title, size=15, weight=600, anchor="middle")
        for j, l in enumerate(lines):
            s.text(x + w / 2, y + 88 + j * 18, l, size=12, color=c["muted"], anchor="middle")

    s.line(f"M240 {cy} H298", color=c["muted"])
    s.line(f"M540 {cy} H598", color=c["muted"])
    s.line(f"M840 {cy} H898", color=c["red"], dash=True)
    s.text(870, cy - 12, "weeks to", size=11, color=c["red"], anchor="middle", weight=600)
    s.text(870, cy + 22, "months", size=11, color=c["red"], anchor="middle", weight=600)

    # What CI checks today
    bx, by, bw, bh = 40, 290, 520, 200
    s.rect(bx, by, bw, bh)
    s.text(bx + 18, by + 28, "What the pipeline checks before release", size=14, weight=700)
    checks = [("Code compiles, image builds", True), ("Unit tests pass", True),
              ("Secrets in commits", False), ("Known-vulnerable libraries", False),
              ("Terraform and Dockerfile settings", False), ("Vulnerabilities in the image", False),
              ("Headers of the running app", False), ("List of components (SBOM)", False)]
    for i, (label, ok) in enumerate(checks):
        col, row = i % 2, i // 2
        x = bx + 30 + col * 250
        yy = by + 62 + row * 34
        (s.icon_check if ok else s.icon_cross)(x, yy - 4, c["green"] if ok else c["red"], r=8)
        s.text(x + 16, yy, label, size=12.5, color=c["text"] if ok else c["muted"])

    # Findings
    fx, fy, fw, fh = 600, 290, 560, 200
    s.rect(fx, fy, fw, fh, stroke=c["red"])
    s.text(fx + 18, fy + 28, "Found in the audit, not in code review", size=14, weight=700, color=c["red"])
    finds = ["Database password in a commit from months ago",
             "Library with a published CVE inside the image",
             "Web app accepts TLS 1.0 and FTP deployments",
             "API responses without security headers",
             "No list of what the image contains"]
    for i, f in enumerate(finds):
        yy = fy + 60 + i * 27
        s.icon_cross(fx + 30, yy - 4, c["red"], r=7)
        s.text(fx + 46, yy, f, size=12.5)
        s.pulse(fx + fw - 26, yy - 4, c["red"], begin=i * 0.4, dur=2.2, r0=3.5, r1=11)

    # Business impact
    s.text(40, 528, "What this costs the business", size=14, weight=700)
    impacts = [("Late, costly fixes", "fixed under deadline, after", "release, not before merge"),
               ("Audit findings", "partners and auditors ask for", "evidence that is not there"),
               ("Exposure window", "the leak or CVE is live from", "release until someone notices"),
               ("No component inventory", "nobody can answer 'are we", "affected?' when a CVE lands")]
    iw, gap = 272, 12
    for i, (t, l1, l2) in enumerate(impacts):
        x = 40 + i * (iw + gap)
        s.rect(x, 544, iw, 82, stroke=c["red"])
        s.add(f'<rect x="{x}" y="544" width="{iw}" height="82" rx="10" fill="{c["red"]}" fill-opacity="{c["tint"]*0.6}"/>')
        s.icon_warn(x + 14, 556, c["red"], 0.8)
        s.text(x + 42, 572, t, size=14, weight=700, color=c["red"])
        s.text(x + 14, 595, l1, size=12)
        s.text(x + 14, 613, l2, size=12)
        s.glow(x - 3, 541, iw + 6, 88, c["red"], 8.0, i * 0.25, i * 0.25 + 0.2, rx=12)
    return s.render()


# ---------------------------------------------------------------------------
# b) solution
# ---------------------------------------------------------------------------

def solution(theme: str) -> str:
    s = Svg(1200, 690, theme, "Solution: security checks as release gates on every pull request",
            "A change opens a pull request. Six gates run: Gitleaks, pip-audit, Checkov, Trivy, the OWASP ZAP baseline "
            "scan and an SBOM. A quality gate passes only if every gate passed; then main produces a release candidate. "
            "A change with a leaked secret is blocked at the gate and goes back to the engineer. A self-test proves each "
            "gate blocks a known-bad example.")
    c = s.c
    header(s, "Scenario · with this repository", "Every change passes the same security gates before it can be released",
           "Problems are found in the pull request, by the pipeline, minutes after the push.")

    cycle = 12.0
    ry, rh = 140, 150
    cy = ry + rh / 2

    # Good change: drawn first, so the cards hide the dot while it is inside a step.
    good = f"M115 {cy} L610 {cy} L1045 {cy}"
    s.packet(good, c["green"], dur=cycle, r=5, key_points="0;0.53;0.53;1", key_times=kt(0.15, 0.42))
    # Engineer, PR
    s.rect(40, ry, 150, rh)
    s.icon_person(103, ry + 22, c["accent"])
    s.text(115, ry + 78, "Engineer", size=15, weight=600, anchor="middle")
    s.text(115, ry + 100, "pushes a branch", size=12, color=c["muted"], anchor="middle")
    s.rect(220, ry, 150, rh)
    s.icon_branch(283, ry + 20, c["accent"])
    s.text(295, ry + 78, "Pull request", size=15, weight=600, anchor="middle")
    s.text(295, ry + 100, "ci.yml starts", size=12, color=c["muted"], anchor="middle")
    s.text(295, ry + 118, "automatically", size=12, color=c["muted"], anchor="middle")

    # Gates group
    gx, gy, gw, gh = 400, 112, 420, 206
    s.rect(gx, gy, gw, gh, fill=c["bg"], stroke=c["accent"], dash=True)
    s.text(gx + 16, gy + 24, "Security gates  ·  scripts/gate-*.sh", size=13, weight=700, color=c["accent"])
    chips = [("Gitleaks", "secrets, all commits"), ("pip-audit", "dependencies"), ("Checkov", "IaC, Dockerfile"),
             ("Trivy", "files + image"), ("ZAP baseline", "running container"), ("SBOM", "CycloneDX")]
    chip_pos = []
    for i, (name, sub) in enumerate(chips):
        col, row = i % 3, i // 3
        x = gx + 14 + col * 134
        yy = gy + 40 + row * 78
        chip_pos.append((x, yy))
        s.rect(x, yy, 124, 64, rx=8)
        s.text(x + 62, yy + 27, name, size=13.5, weight=700, anchor="middle", mono=True)
        s.text(x + 62, yy + 47, sub, size=11.5, color=c["muted"], anchor="middle")
    s.text(gx + gw / 2, gy + gh - 8, "thresholds in security/*, one file per tool", size=11.5, color=c["muted"], anchor="middle")

    # Quality gate + release
    qx = 875
    gate_diamond(s, qx, cy, "quality gate", size=14)
    s.rect(930, ry, 230, rh, stroke=c["green"])
    s.icon_box(948, ry + 18, c["green"])
    s.text(984, ry + 37, "Release candidate", size=15, weight=600)
    s.text(948, ry + 72, "main only, after every gate", size=12, color=c["muted"])
    s.text(948, ry + 92, "image + SBOM + checksums", size=12, color=c["muted"])
    s.text(948, ry + 112, "the exact image that was", size=12, color=c["muted"])
    s.text(948, ry + 130, "scanned; nothing is rebuilt", size=12, color=c["muted"])

    s.line(f"M190 {cy} H218", color=c["muted"])
    s.line(f"M370 {cy} H398", color=c["muted"])
    s.line(f"M820 {cy} H{qx-18}", color=c["muted"])
    s.line(f"M{qx+18} {cy} H928", color=c["muted"])

    # Good change: travels through to release
    for i, (x, yy) in enumerate(chip_pos):
        s.glow(x - 2, yy - 2, 128, 68, c["green"], cycle, 0.16 + i * 0.035, 0.45, rx=9)
    s.glow(928, ry - 2, 234, rh + 4, c["green"], cycle, 0.46, 0.62)

    # Blocked change lane
    by = 360
    s.rect(40, by, 1120, 110, fill=c["bg"], stroke=c["stroke"])
    s.text(56, by + 26, "A change with a leaked password", size=14, weight=700, color=c["red"])
    s.text(56, by + 46, "is stopped in the pull request", size=12.5, color=c["muted"])
    s.icon_key(70, by + 62, c["red"], 0.9)
    s.text(104, by + 80, "DB_PASSWORD=...", size=12, color=c["red"], mono=True)
    bad = f"M300 {by+70} L470 {by+70}"
    s.line(f"M300 {by+70} H470", color=c["red"], dash=True)
    s.packet(bad, c["red"], dur=cycle, r=5, key_points="0;0;1;1", key_times=kt(0.5, 0.65))
    s.rect(480, by + 40, 180, 60, stroke=c["red"])
    s.text(570, by + 64, "Gitleaks: 1 finding", size=12.5, weight=700, anchor="middle", color=c["red"])
    s.text(570, by + 84, "value redacted in logs", size=11.5, anchor="middle", color=c["muted"])
    s.icon_cross(700, by + 70, c["red"], r=12)
    s.text(730, by + 66, "quality gate: BLOCKED", size=13, weight=700, color=c["red"])
    s.text(730, by + 86, "merge is blocked while quality-gate is a required check", size=12, color=c["muted"])
    s.glow(478, by + 38, 184, 64, c["red"], cycle, 0.66, 0.95)

    # Self-test lane
    ty = 498
    s.rect(40, ty, 1120, 166, stroke=c["purple"])
    s.icon_shield(58, ty + 16, c["purple"], 0.9)
    s.text(92, ty + 34, "Gate self-test: proof the gates block", size=14, weight=700, color=c["purple"])
    s.text(56, ty + 60, "Same scripts, same config files, run against examples/insecure/. The job passes only if every gate FAILS there,", size=12.5)
    s.text(56, ty + 80, "for the expected rule ID. The real code stays green; a gate that silently stopped working turns CI red.", size=12.5)
    fixtures = [("fake secret", "Gitleaks"), ("jinja2 2.10, pyyaml 5.3.1", "pip-audit, Trivy"),
                ("App Service with TLS 1.0", "Checkov"), ("root Dockerfile", "Checkov"), ("page without headers", "ZAP")]
    fw = 210
    for i, (fx_, tool) in enumerate(fixtures):
        x = 56 + i * (fw + 12)
        s.rect(x, ty + 98, fw, 52, rx=8)
        s.icon_cross(x + 20, ty + 124, c["red"], r=8)
        s.text(x + 36, ty + 120, fx_, size=12, weight=600)
        s.text(x + 36, ty + 138, f"blocked by {tool}", size=11.5, color=c["muted"])
        s.glow(x - 2, ty + 96, fw + 4, 56, c["purple"], 8.0, 0.1 + i * 0.15, 0.25 + i * 0.15, rx=9)
    return s.render()


# ---------------------------------------------------------------------------
# c) architecture
# ---------------------------------------------------------------------------

def architecture(theme: str) -> str:
    s = Svg(1200, 820, theme, "Architecture: where each gate sits between the repository and Azure",
            "The repository holds the app, Terraform, scanner configs, gate scripts and pipeline definitions. "
            "GitHub Actions runs the gate scripts on every pull request; the Azure Pipelines templates call the same "
            "scripts. Source gates scan the git history, lock files and infrastructure code. The image is built once; "
            "Trivy scans it and writes a CycloneDX SBOM, and OWASP ZAP scans the running container. The quality gate "
            "decides. The release candidate is the target for Azure App Service, described in Terraform and not "
            "deployed by CI.")
    c = s.c
    header(s, "Architecture", "Where each gate sits, from commit to Azure",
           "Solid: runs in this repository's CI. Dashed: provided and validated, not executed here.")

    # Repository column
    rx, ry, rw, rh = 30, 130, 240, 600
    s.rect(rx, ry, rw, rh)
    s.icon_branch(rx + 16, ry + 16, c["text"])
    s.text(rx + 50, ry + 36, "Repository", size=15, weight=700)
    items = [("app/", "Flask API, Dockerfile, locks", c["accent"]),
             ("infra/terraform/", "App Service target", c["purple"]),
             ("security/", "one config per scanner", c["amber"]),
             ("scripts/", "one script per gate", c["green"]),
             ("examples/insecure/", "fixtures that must fail", c["red"]),
             (".github/workflows/ci.yml", "GitHub Actions", c["text"]),
             ("pipelines/azure-devops/", "Azure Pipelines templates", c["text"])]
    for i, (name, sub, col) in enumerate(items):
        yy = ry + 66 + i * 76
        s.rect(rx + 14, yy, rw - 28, 62, fill=c["bg"], rx=8)
        s.add(f'<rect x="{rx+14}" y="{yy}" width="4" height="62" rx="2" fill="{col}"/>')
        s.text(rx + 30, yy + 26, name, size=12.5, weight=700, mono=True)
        s.text(rx + 30, yy + 46, sub, size=11.5, color=c["muted"])

    # CI box
    cx, cy0, cw, ch = 310, 130, 560, 600
    s.rect(cx, cy0, cw, ch, fill=c["bg"], stroke=c["accent"], sw=1.6)
    s.text(cx + 18, cy0 + 28, "CI runner (Ubuntu, no cloud credentials)", size=14, weight=700, color=c["accent"])
    s.pill(cx + 18, cy0 + 42, 230, 24, "GitHub Actions: every PR", c["green"], size=11.5)
    s.add(f'<rect x="{cx+258}" y="{cy0+42}" width="284" height="24" rx="12" fill="none" stroke="{c["muted"]}" stroke-width="1.2" stroke-dasharray="5 4"/>')
    s.text(cx + 400, cy0 + 58, "Azure Pipelines: same scripts", size=11.5, color=c["muted"], anchor="middle", weight=600)

    def stage(y, h, title):
        s.rect(cx + 16, y, cw - 32, h, rx=9)
        s.text(cx + 30, y + 22, title, size=12.5, weight=700, color=c["muted"])

    # Stage 1: source gates
    s1y = cy0 + 84
    stage(s1y, 176, "1  SOURCE GATES (parallel)")
    src = [("Gitleaks", "every commit in history"), ("pip-audit", "app/requirements*.txt"),
           ("Checkov", "Terraform, Dockerfile, CI YAML"), ("Trivy fs", "lock files in the repo")]
    src_pos = []
    for i, (n, sub) in enumerate(src):
        col, row = i % 2, i // 2
        x = cx + 30 + col * 256
        yy = s1y + 36 + row * 66
        src_pos.append((x, yy))
        s.rect(x, yy, 242, 56, rx=8)
        s.icon_shield(x + 10, yy + 14, c["green"], 0.75)
        s.text(x + 40, yy + 24, n, size=13, weight=700, mono=True)
        s.text(x + 40, yy + 43, sub, size=11.5, color=c["muted"])

    # Stage 2: build once
    s2y = s1y + 190
    stage(s2y, 84, "2  BUILD ONCE")
    s.icon_box(cx + 30, s2y + 38, c["accent"], 0.9)
    s.text(cx + 62, s2y + 52, "docker build (python:3.13 alpine, non-root 10001)", size=12.5, weight=600)
    s.text(cx + 62, s2y + 70, "saved as fleet-status-image.tar; every later step uses this file", size=11.5, color=c["muted"])

    # Stage 3: artifact gates
    s3y = s2y + 98
    stage(s3y, 112, "3  ARTIFACT GATES (parallel)")
    art = [("Trivy image", "OS + Python packages; SBOM"), ("ZAP baseline", "container read-only, no caps")]
    art_pos = []
    for i, (n, sub) in enumerate(art):
        x = cx + 30 + i * 256
        yy = s3y + 38
        art_pos.append((x, yy))
        s.rect(x, yy, 242, 58, rx=8)
        (s.icon_doc if i == 0 else s.icon_search)(x + 10, yy + 15, c["green"], 0.75)
        s.text(x + 40, yy + 25, n, size=13, weight=700, mono=True)
        s.text(x + 40, yy + 44, sub, size=11.5, color=c["muted"])

    # Stage 4: quality gate
    s4y = s3y + 126
    stage(s4y, 76, "4  DECIDE")
    gate_diamond(s, cx + 52, s4y + 46, "", size=11)
    s.text(cx + 78, s4y + 42, "quality-gate needs every job above + the gate self-test", size=12.5, weight=600)
    s.text(cx + 78, s4y + 60, "one PASS/BLOCKED verdict and a summary table in the run", size=11.5, color=c["muted"])

    # Outputs and Azure
    ox = 910
    s.rect(ox, 214, 260, 150, stroke=c["green"])
    s.icon_box(ox + 16, 230, c["green"])
    s.text(ox + 52, 248, "Release candidate", size=14.5, weight=700)
    for i, l in enumerate(["main only, after the quality gate", "fleet-status-image.tar", "sbom.cdx.json (CycloneDX)", "SHA256SUMS"]):
        s.text(ox + 16, 280 + i * 20, l, size=12, color=c["muted"] if i == 0 else c["text"], mono=i > 0)

    az = 420
    s.rect(ox, az, 260, 310, dash=True, stroke=c["purple"])
    s.icon_cloud(ox + 14, az + 14, c["purple"])
    s.text(ox + 52, az + 34, "Azure target", size=14.5, weight=700)
    s.text(ox + 16, az + 56, "infra/terraform · not deployed by CI", size=11.5, color=c["muted"])
    az_items = ["App Service (Linux container)", "image pinned by @sha256 digest", "HTTPS only, TLS 1.3, no FTP",
                "Entra ID sign-in required", "user-assigned managed identity", "health check on /healthz",
                "logs to Log Analytics"]
    for i, l in enumerate(az_items):
        yy = az + 88 + i * 30
        s.icon_check(ox + 26, yy - 4, c["purple"], r=7)
        s.text(ox + 42, yy, l, size=12)

    # Flows
    s.line(f"M270 {s1y+80} H{cx+28}", color=c["green"])
    s.line(f"M270 {s2y+50} H{cx+28}", color=c["accent"])
    s.line(f"M{cx+cw/2} {s2y+84} V{s3y+36}", color=c["accent"])
    s.line(f"M{cx+cw/2} {s3y+112} V{s4y}", color=c["muted"])
    s.line(f"M{cx+cw-16} {s4y+40} C{cx+cw+20} {s4y+40} {ox-30} 300 {ox} 300", color=c["green"])
    s.line(f"M{ox+130} 364 V{az}", color=c["purple"], dash=True)
    s.text(ox + 140, 396, "terraform apply", size=11.5, color=c["purple"], weight=600)
    s.text(ox + 140, 411, "(manual, optional)", size=11.5, color=c["muted"])

    cyc = 9.0
    s.packet(f"M270 {s1y+80} L{cx+28} {s1y+80}", c["green"], dur=cyc, r=4.5, key_points="0;1;1", key_times=kt(0.12))
    for i, (x, yy) in enumerate(src_pos):
        s.glow(x - 2, yy - 2, 246, 60, c["green"], cyc, 0.12 + i * 0.03, 0.4, rx=9)
    s.packet(f"M270 {s2y+50} L{cx+28} {s2y+50}", c["accent"], dur=cyc, r=4.5,
             key_points="0;0;1;1", key_times=kt(0.18, 0.28))
    s.packet(f"M{cx+cw/2} {s2y+84} L{cx+cw/2} {s3y+36}", c["accent"], dur=cyc, r=4.5,
             key_points="0;0;1;1", key_times=kt(0.32, 0.42))
    for i, (x, yy) in enumerate(art_pos):
        s.glow(x - 2, yy - 2, 246, 62, c["green"], cyc, 0.44 + i * 0.03, 0.66, rx=9)
    s.packet(f"M{cx+cw-16} {s4y+40} C{cx+cw+20} {s4y+40} {ox-30} 300 {ox} 300", c["green"], dur=cyc, r=4.5,
             key_points="0;0;1;1", key_times=kt(0.68, 0.8))
    s.glow(ox - 2, 212, 264, 154, c["green"], cyc, 0.8, 0.98)

    # Legend
    lgy = 790
    x = 310
    for col, label in [(c["green"], "gate / passing flow"), (c["accent"], "build"), (c["purple"], "Azure target (sample)"), (c["red"], "insecure fixtures")]:
        s.add(f'<circle cx="{x}" cy="{lgy-4}" r="5" fill="{col}"/>')
        s.text(x + 12, lgy, label, size=12, color=c["muted"])
        x += 190
    return s.render()


# ---------------------------------------------------------------------------
# d) pipeline
# ---------------------------------------------------------------------------

def pipeline(theme: str) -> str:
    s = Svg(1200, 720, theme, "CI/CD pipeline as implemented in .github/workflows/ci.yml",
            "Triggers: pull request, push to main, manual. Unit tests, then build. In parallel: secret scan, dependency "
            "check, IaC scan and the gate self-test. After the build: Trivy with SBOM and the ZAP baseline scan. The "
            "quality gate needs every job. On main it is followed by the release candidate job. The Azure Pipelines "
            "templates mirror the same jobs and add an approval on the release stage; they are not run by this repository.")
    c = s.c
    header(s, "CI/CD", "What runs on every pull request",
           ".github/workflows/ci.yml · 10 jobs · permissions: contents: read · no secrets")

    cycle = 10.0
    trig = [("pull_request", 150), ("push: main", 204), ("workflow_dispatch", 258)]
    for name, y in trig:
        s.pill(30, y, 170, 34, name, c["accent"], mono=True, size=12)
    hub = (222, 221)
    for _, y in trig:
        s.line(f"M200 {y+17} C212 {y+17} 212 {hub[1]} {hub[0]} {hub[1]}", color=c["stroke"], arrow=False)

    jw, jh = 250, 50

    def job(x, y, name, sub, col=None, dashed=False, w=jw):
        s.rect(x, y, w, jh, stroke=col, dash=dashed)
        s.text(x + 14, y + 21, name, size=13.5, weight=700, mono=True)
        s.text(x + 14, y + 39, sub, size=11.5, color=c["muted"])

    colA = 260
    rowsA = [("unit-tests", "pip --require-hashes, pytest"), ("secret-scan", "Gitleaks, full history"),
             ("dependency-scan", "pip-audit, lock files"), ("iac-scan", "terraform validate, Checkov"),
             ("gate-self-test", "every gate must block fixtures")]
    ya = [130 + i * 70 for i in range(len(rowsA))]
    for (n, sub), y in zip(rowsA, ya):
        job(colA, y, n, sub, col=c["purple"] if n == "gate-self-test" else None)
    colB = 560
    job(colB, ya[0], "build", "docker build, save image.tar")
    colC = 860
    job(colC, ya[0] - 22, "trivy", "fs + image gates, SBOM", w=260)
    job(colC, ya[0] + 40, "dast", "ZAP baseline vs container", w=260)

    # fan-out
    fan = []
    for y in ya:
        d = f"M{hub[0]} {hub[1]} C240 {hub[1]} 240 {y+jh/2} {colA} {y+jh/2}"
        s.line(d, color=c["stroke"])
        fan.append(d)
    s.line(f"M{colA+jw} {ya[0]+25} H{colB-2}", color=c["muted"])
    b2t = f"M{colB+jw} {ya[0]+25} C{colB+jw+40} {ya[0]+25} {colC-40} {ya[0]+3} {colC} {ya[0]+3}"
    b2d = f"M{colB+jw} {ya[0]+25} C{colB+jw+40} {ya[0]+25} {colC-40} {ya[0]+65} {colC} {ya[0]+65}"
    s.line(b2t, color=c["muted"])
    s.line(b2d, color=c["muted"])

    # quality gate
    qx, qy = 720, 470
    gate_diamond(s, qx, qy, "", size=14)
    s.rect(qx + 30, qy - 30, 380, 60, stroke=c["amber"])
    s.text(qx + 46, qy - 7, "quality-gate", size=14, weight=700, mono=True)
    s.text(qx + 46, qy + 14, "needs all 8 jobs; table in the run summary", size=11.5, color=c["muted"])
    fan_in = []
    for y in ya[1:]:
        d = f"M{colA+jw} {y+jh/2} C{colA+jw+120} {y+jh/2} {qx-120} {qy} {qx-18} {qy}"
        s.line(d, color=c["stroke"], arrow=False)
        fan_in.append(d)
    d_t = f"M{colC+130} {ya[0]+90} C{colC+130} {qy-120} {qx} {qy-120} {qx} {qy-18}"
    s.line(d_t, color=c["stroke"], arrow=False)
    fan_in.append(d_t)

    # release
    rx, ry = 870, 560
    s.rect(rx, ry, 290, 64, dash=True, stroke=c["green"])
    s.text(rx + 14, ry + 25, "release", size=14, weight=700, mono=True)
    s.text(rx + 84, ry + 25, "main only", size=12, color=c["green"], weight=600)
    s.text(rx + 14, ry + 46, "image + SBOM + SHA256SUMS artifact", size=11.5, color=c["muted"])
    s.line(f"M{qx+410} {qy+12} C{qx+440} {qy+12} {rx+140} {ry-30} {rx+140} {ry-2}", color=c["muted"])

    # packets
    for i, d in enumerate(fan):
        s.packet(d, c["accent"], dur=cycle, r=4, key_points="0;1;1", key_times=kt(0.12 + i * 0.015))
    for i, d in enumerate(fan_in):
        s.packet(d, c["green"], dur=cycle, r=4, key_points="0;0;1;1", key_times=kt(0.48 + i * 0.02, 0.66))
    s.packet(f"M{colB+jw} {ya[0]+25} C{colB+jw+40} {ya[0]+25} {colC-40} {ya[0]+3} {colC} {ya[0]+3}", c["accent"], dur=cycle, r=4,
             key_points="0;0;1;1", key_times=kt(0.24, 0.32))
    s.packet(f"M{colB+jw} {ya[0]+25} C{colB+jw+40} {ya[0]+25} {colC-40} {ya[0]+65} {colC} {ya[0]+65}", c["accent"], dur=cycle, r=4,
             key_points="0;0;1;1", key_times=kt(0.24, 0.32))
    for i, y in enumerate(ya):
        s.glow(colA - 2, y - 2, jw + 4, jh + 4, c["green"], cycle, 0.16 + i * 0.03, 0.66, rx=11)
    s.glow(colB - 2, ya[0] - 2, jw + 4, jh + 4, c["green"], cycle, 0.22, 0.66, rx=11)
    s.glow(colC - 2, ya[0] - 24, 264, jh + 4, c["green"], cycle, 0.34, 0.66, rx=11)
    s.glow(colC - 2, ya[0] + 38, 264, jh + 4, c["green"], cycle, 0.38, 0.66, rx=11)
    s.glow(qx + 28, qy - 32, 384, 64, c["amber"], cycle, 0.68, 0.82)
    s.glow(rx - 2, ry - 2, 294, 68, c["green"], cycle, 0.84, 0.98)

    # Azure lane
    ly = 560
    s.rect(30, ly, 810, 130, fill=c["bg"], dash=True)
    s.text(46, ly + 26, "pipelines/azure-devops/", size=13.5, weight=700, mono=True)
    s.text(250, ly + 26, "same scripts as Azure Pipelines templates; not run by this repo's CI", size=12, color=c["muted"])
    steps = [("SecurityGates stage", "9 job templates", c["accent"]), ("Environment approval", "fleet-status-release", c["amber"]),
             ("Release stage", "main, after all gates", c["green"])]
    for i, (t, sub, col) in enumerate(steps):
        x = 46 + i * 266
        s.rect(x, ly + 44, 244, 66, stroke=col, dash=True)
        if i == 1:
            s.icon_lock(x + 14, ly + 58, col, 0.8)
        else:
            s.icon_gear(x + 12, ly + 58, col, 0.8)
        s.text(x + 44, ly + 72, t, size=13, weight=700)
        s.text(x + 44, ly + 92, sub, size=11.5, color=c["muted"])
        if i < 2:
            s.line(f"M{x+244} {ly+77} H{x+264}", color=c["muted"])
    return s.render()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    builders = {
        "current-state": current_state,
        "solution": solution,
        "architecture": architecture,
        "pipeline": pipeline,
    }
    for name, fn in builders.items():
        for theme in THEMES:
            path = OUT / f"{name}-{theme}.svg"
            path.write_text(fn(theme), encoding="utf-8")
            print(f"wrote {path.relative_to(OUT.parent.parent)} ({path.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
