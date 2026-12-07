#!/usr/bin/env python3
"""Build the animated SVG diagrams used in the README.

Writes docs/images/<name>-dark.svg and docs/images/<name>-light.svg for:
current-state, solution, architecture, pipeline.

Animation uses SMIL (<animate>, <animateMotion>), which GitHub renders
inside <img>. Moving parts carry class="motion" and are hidden when the
viewer asks for reduced motion, so every diagram also reads without
animation. Same look as the other projects in this portfolio.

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
            "Scenario. Engineers on a robotaxi software team push changes; the pipeline only runs unit tests; "
            "the change is released to Azure. Months later an audit or penetration test finds a leaked key in git "
            "history, a library with a published vulnerability, insecure web app settings, missing security headers "
            "and no list of what each release contains.")
    c = s.c
    header(s, "Scenario · today", "Security problems reach production and are found in an audit",
           "Fleet-operations software for a robotaxi service. The pipeline proves the code works; nothing checks whether it is safe to ship.")

    cycle = 10.0
    y, h = 130, 120
    cy = y + h / 2
    s.packet(f"M140 {cy} L420 {cy} L720 {cy} L1030 {cy}", c["amber"], dur=cycle, r=5,
             key_points="0;0.33;0.33;0.66;0.66;1", key_times=kt(0.18, 0.28, 0.46, 0.56, 0.9))
    nodes = [
        (40, 200, "Engineer", ["pushes a change", "to the fleet API"]),
        (300, 240, "Pipeline today", ["unit tests only", "green = ship it"]),
        (600, 240, "Release", ["code deployed to", "Azure App Service"]),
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

    bx, by, bw, bh = 40, 290, 520, 200
    s.rect(bx, by, bw, bh)
    s.text(bx + 18, by + 28, "What the pipeline checks before release", size=14, weight=700)
    checks = [("Code installs and starts", True), ("Unit tests pass", True),
              ("Secrets in commits", False), ("Risky patterns in the code", False),
              ("Known-vulnerable libraries", False), ("Terraform security settings", False),
              ("Headers of the live website", False), ("List of components (SBOM)", False)]
    for i, (label, ok) in enumerate(checks):
        col, row = i % 2, i // 2
        x = bx + 30 + col * 250
        yy = by + 62 + row * 34
        (s.icon_check if ok else s.icon_cross)(x, yy - 4, c["green"] if ok else c["red"], r=8)
        s.text(x + 16, yy, label, size=12.5, color=c["text"] if ok else c["muted"])

    fx, fy, fw, fh = 600, 290, 560, 200
    s.rect(fx, fy, fw, fh, stroke=c["red"])
    s.text(fx + 18, fy + 28, "Found in the audit, not in code review", size=14, weight=700, color=c["red"])
    finds = ["Cloud access key in a commit from months ago",
             "Library with a published vulnerability in production",
             "Web app accepts plain HTTP and FTP uploads",
             "Responses without security headers",
             "No list of what each release contains"]
    for i, f in enumerate(finds):
        yy = fy + 60 + i * 27
        s.icon_cross(fx + 30, yy - 4, c["red"], r=7)
        s.text(fx + 46, yy, f, size=12.5)
        s.pulse(fx + fw - 26, yy - 4, c["red"], begin=i * 0.4, dur=2.2, r0=3.5, r1=11)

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
    s = Svg(1200, 660, theme, "Solution: six security gates between a change and Azure",
            "An engineer pushes a change. The Azure DevOps pipeline runs six gates: Gitleaks, Bandit, pip-audit, "
            "Trivy, Checkov and OWASP ZAP, and writes an SBOM. After a person approves, Terraform updates Azure and "
            "the app is deployed to Azure App Service. A change with a vulnerable library is stopped at pip-audit and "
            "nothing is deployed. Each gate was shown to block a deliberately bad change.")
    c = s.c
    header(s, "Scenario · with this repository", "Every change passes six security gates before it reaches Azure",
           "Problems are found by the pipeline minutes after the push, not months later in an audit.")

    cycle = 12.0
    ry, rh = 140, 150
    cy = ry + rh / 2

    good = f"M115 {cy} L610 {cy} L1045 {cy}"
    s.packet(good, c["green"], dur=cycle, r=5, key_points="0;0.53;0.53;1", key_times=kt(0.15, 0.42))
    s.rect(40, ry, 150, rh)
    s.icon_person(103, ry + 22, c["accent"])
    s.text(115, ry + 78, "Engineer", size=15, weight=600, anchor="middle")
    s.text(115, ry + 100, "pushes a change", size=12, color=c["muted"], anchor="middle")
    s.text(115, ry + 118, "to GitHub", size=12, color=c["muted"], anchor="middle")
    s.rect(220, ry, 150, rh)
    s.icon_gear(283, ry + 20, c["accent"])
    s.text(295, ry + 78, "Pipeline", size=15, weight=600, anchor="middle")
    s.text(295, ry + 100, "Azure DevOps,", size=12, color=c["muted"], anchor="middle")
    s.text(295, ry + 118, "own build machine", size=12, color=c["muted"], anchor="middle")

    gx, gy, gw, gh = 400, 112, 420, 206
    s.rect(gx, gy, gw, gh, fill=c["bg"], stroke=c["accent"], dash=True)
    s.text(gx + 16, gy + 24, "Security gates  ·  any finding stops the run", size=13, weight=700, color=c["accent"])
    chips = [("Gitleaks", "secrets, all commits"), ("Bandit", "risky Python code"), ("pip-audit", "vulnerable libraries"),
             ("Trivy", "libraries + SBOM"), ("Checkov", "Terraform settings"), ("ZAP", "the live website")]
    chip_pos = []
    for i, (name, sub) in enumerate(chips):
        col, row = i % 3, i // 3
        x = gx + 14 + col * 134
        yy = gy + 40 + row * 78
        chip_pos.append((x, yy))
        s.rect(x, yy, 124, 64, rx=8)
        s.text(x + 18, yy + 27, str(i + 1), size=12, weight=700, color=c["accent"], anchor="middle")
        s.text(x + 66, yy + 27, name, size=13.5, weight=700, anchor="middle", mono=True)
        s.text(x + 62, yy + 47, sub, size=11.5, color=c["muted"], anchor="middle")
    s.text(gx + gw / 2, gy + gh - 8, "each gate and its rule: README, CI/CD pipeline", size=11.5, color=c["muted"], anchor="middle")

    qx = 875
    gate_diamond(s, qx, cy, "approval", size=14)
    s.rect(930, ry, 230, rh, stroke=c["green"])
    s.icon_cloud(946, ry + 16, c["green"])
    s.text(984, ry + 36, "Azure App Service", size=15, weight=600)
    s.text(948, ry + 72, "Terraform creates it, then", size=12, color=c["muted"])
    s.text(948, ry + 92, "the code is deployed, only", size=12, color=c["muted"])
    s.text(948, ry + 112, "after the gates pass and", size=12, color=c["muted"])
    s.text(948, ry + 130, "a person approves", size=12, color=c["muted"])

    s.line(f"M190 {cy} H218", color=c["muted"])
    s.line(f"M370 {cy} H398", color=c["muted"])
    s.line(f"M820 {cy} H{qx-18}", color=c["muted"])
    s.line(f"M{qx+18} {cy} H928", color=c["muted"])

    for i, (x, yy) in enumerate(chip_pos):
        s.glow(x - 2, yy - 2, 128, 68, c["green"], cycle, 0.16 + i * 0.035, 0.45, rx=9)
    s.glow(928, ry - 2, 234, rh + 4, c["green"], cycle, 0.46, 0.62)

    # Blocked change lane
    by = 350
    s.rect(40, by, 1120, 110, fill=c["bg"], stroke=c["stroke"])
    s.text(56, by + 26, "A change with a vulnerable library", size=14, weight=700, color=c["red"])
    s.text(56, by + 46, "is stopped before anything is deployed", size=12.5, color=c["muted"])
    s.icon_doc(64, by + 60, c["red"], 0.9)
    s.text(96, by + 80, "urllib3==1.26.4", size=12, color=c["red"], mono=True)
    bad = f"M300 {by+70} L470 {by+70}"
    s.line(f"M300 {by+70} H470", color=c["red"], dash=True)
    s.packet(bad, c["red"], dur=cycle, r=5, key_points="0;0;1;1", key_times=kt(0.5, 0.65))
    s.rect(480, by + 40, 200, 60, stroke=c["red"])
    s.text(580, by + 64, "pip-audit: 20 findings", size=12.5, weight=700, anchor="middle", color=c["red"])
    s.text(580, by + 84, "fix versions listed", size=11.5, anchor="middle", color=c["muted"])
    s.icon_cross(720, by + 70, c["red"], r=12)
    s.text(750, by + 66, "run stops: no plan, no deploy", size=13, weight=700, color=c["red"])
    s.text(750, by + 86, "the engineer sees which library and which version fixes it", size=12, color=c["muted"])
    s.glow(478, by + 38, 204, 64, c["red"], cycle, 0.66, 0.95)

    # Proof lane
    ty = 488
    s.rect(40, ty, 1120, 150, stroke=c["purple"])
    s.icon_shield(58, ty + 16, c["purple"], 0.9)
    s.text(92, ty + 34, "Proven, not assumed: each gate blocked a deliberately bad change", size=14, weight=700, color=c["purple"])
    s.text(56, ty + 60, "The same commands the pipeline runs were tried on one bad change each. Runbook Part J shows how to repeat it.", size=12.5)
    fixtures = [("fake AWS access key", "Gitleaks"), ("shell=True on user input", "Bandit"),
                ("urllib3 1.26.4", "pip-audit"), ("https_only = false", "Checkov"), ("no CSP header", "ZAP")]
    fw = 210
    for i, (fx_, tool) in enumerate(fixtures):
        x = 56 + i * (fw + 12)
        s.rect(x, ty + 80, fw, 52, rx=8)
        s.icon_cross(x + 20, ty + 106, c["red"], r=8)
        s.text(x + 36, ty + 102, fx_, size=12, weight=600)
        s.text(x + 36, ty + 120, f"blocked by {tool}", size=11.5, color=c["muted"])
        s.glow(x - 2, ty + 78, fw + 4, 56, c["purple"], 8.0, 0.1 + i * 0.15, 0.25 + i * 0.15, rx=9)
    return s.render()


# ---------------------------------------------------------------------------
# c) architecture
# ---------------------------------------------------------------------------

def architecture(theme: str) -> str:
    s = Svg(1200, 800, theme, "Architecture: GitHub, Azure DevOps, the build machine and Azure",
            "The code lives on GitHub. Azure DevOps runs azure-pipelines.yml on a self-hosted agent, a small Ubuntu "
            "VM in Azure with every scanner installed. The agent signs in to Azure through a service connection with "
            "workload identity federation, keeps Terraform state in a storage account, creates the App Service plan "
            "and web app after approval, deploys the code and scans the live site with ZAP. GitHub Actions runs the "
            "same tests and gates on every pull request.")
    c = s.c
    header(s, "Architecture", "What runs where, and how it signs in",
           "No passwords or secrets anywhere: Azure DevOps hands the build machine a short-lived token for each run.")

    # GitHub column
    gx, gy, gw, gh = 30, 130, 220, 620
    s.rect(gx, gy, gw, gh)
    s.icon_branch(gx + 16, gy + 16, c["text"])
    s.text(gx + 50, gy + 36, "GitHub repository", size=15, weight=700)
    items = [("app/", "Flask API, tests", c["accent"]),
             ("infra/", "Terraform for Azure", c["purple"]),
             ("security/", "Gitleaks + ZAP rules", c["amber"]),
             ("azure-pipelines.yml", "the full pipeline", c["green"]),
             (".github/workflows/", "checks on GitHub", c["text"]),
             ("docs/", "runbook, decisions", c["muted"])]
    for i, (name, sub, col) in enumerate(items):
        yy = gy + 62 + i * 84
        s.rect(gx + 14, yy, gw - 28, 64, fill=c["bg"], rx=8)
        s.add(f'<rect x="{gx+14}" y="{yy}" width="4" height="64" rx="2" fill="{col}"/>')
        s.text(gx + 30, yy + 27, name, size=12.5, weight=700, mono=True)
        s.text(gx + 30, yy + 47, sub, size=11.5, color=c["muted"])

    # Azure DevOps box
    dx, dy, dw, dh = 290, 130, 300, 300
    s.rect(dx, dy, dw, dh, fill=c["bg"], stroke=c["accent"], sw=1.6)
    s.icon_gear(dx + 16, dy + 14, c["accent"])
    s.text(dx + 50, dy + 34, "Azure DevOps project", size=15, weight=700, color=c["accent"])
    ado = [("Pipeline", "azure-pipelines.yml, 5 stages", None),
           ("Service connection", "workload identity, no secret", "key"),
           ("Environment: dev", "approval before Apply", "lock")]
    ado_pos = []
    for i, (t, sub, ic) in enumerate(ado):
        yy = dy + 58 + i * 78
        ado_pos.append(yy)
        s.rect(dx + 14, yy, dw - 28, 64, rx=8)
        if ic == "key":
            s.icon_key(dx + 26, yy + 18, c["amber"], 0.8)
        elif ic == "lock":
            s.icon_lock(dx + 28, yy + 17, c["amber"], 0.85)
        else:
            s.icon_doc(dx + 26, yy + 18, c["accent"], 0.8)
        s.text(dx + 60, yy + 27, t, size=13, weight=700)
        s.text(dx + 60, yy + 47, sub, size=11.5, color=c["muted"])

    # GitHub Actions box
    ax, ay, aw, ah = 290, 470, 300, 280
    s.rect(ax, ay, aw, ah, dash=True)
    s.icon_check(ax + 28, ay + 30, c["green"], r=11)
    s.text(ax + 50, ay + 36, "GitHub Actions (ci.yml)", size=15, weight=700)
    for i, l in enumerate(["Runs on GitHub's machines, no", "Azure account needed.", "",
                           "Same unit tests and gates 1-5.", "Gate 6: ZAP scans a copy of the", "app started on the runner.", "",
                           "Quality gate: the one check", "required to merge into main."]):
        if l:
            s.text(ax + 20, ay + 70 + i * 20, l, size=12, color=c["muted"] if i in (0, 1) else c["text"])

    # Azure subscription
    zx, zy, zw, zh = 630, 130, 540, 620
    s.rect(zx, zy, zw, zh, fill=c["bg"], stroke=c["purple"], sw=1.6)
    s.icon_cloud(zx + 14, zy + 12, c["purple"])
    s.text(zx + 52, zy + 34, "Azure subscription", size=15, weight=700, color=c["purple"])

    # VM
    vx, vy, vw, vh = zx + 20, zy + 56, zw - 40, 250
    s.rect(vx, vy, vw, vh)
    s.text(vx + 16, vy + 26, "rg-build-agent", size=12, weight=700, color=c["muted"], mono=True)
    s.text(vx + 16, vy + 50, "Build machine: self-hosted agent", size=14, weight=700)
    s.text(vx + 16, vy + 70, "Ubuntu 24.04 VM, Standard_B2ats_v2, SSH from your IP only", size=11.5, color=c["muted"])
    tools = [("pytest", "unit tests"), ("Gitleaks", "gate 1"), ("Bandit", "gate 2"), ("pip-audit", "gate 3"),
             ("Trivy", "gate 4 + SBOM"), ("Checkov", "gate 5"), ("ZAP + Java 17", "gate 6"), ("Terraform", "1.17.3"),
             ("Azure CLI", "sign-in")]
    tool_pos = []
    for i, (t, sub) in enumerate(tools):
        col, row = i % 3, i // 3
        x = vx + 16 + col * 160
        yy = vy + 88 + row * 52
        tool_pos.append((x, yy))
        s.rect(x, yy, 148, 42, rx=8, fill=c["bg"])
        s.text(x + 12, yy + 18, t, size=12, weight=700, mono=True)
        s.text(x + 12, yy + 34, sub, size=11, color=c["muted"])

    # tfstate
    tx, ty, tw, th = zx + 20, vy + vh + 30, 240, 254
    s.rect(tx, ty, tw, th)
    s.text(tx + 16, ty + 26, "rg-tfstate", size=12, weight=700, color=c["muted"], mono=True)
    s.icon_db(tx + 16, ty + 42, c["amber"])
    s.text(tx + 52, ty + 62, "Terraform state", size=14, weight=700)
    for i, l in enumerate(["Storage account, container", "tfstate. Shared keys off:", "sign-in with Entra ID only.",
                           "Locked during a run, so two", "runs can't overwrite it."]):
        s.text(tx + 16, ty + 100 + i * 20, l, size=12, color=c["muted"])

    # app
    px, py, pw, ph = zx + 280, ty, 240, 254
    s.rect(px, py, pw, ph, stroke=c["green"])
    s.text(px + 16, py + 26, "rg-<appName>", size=12, weight=700, color=c["muted"], mono=True)
    s.icon_browser(px + 16, py + 42, c["green"])
    s.text(px + 56, py + 62, "fleet-status web app", size=14, weight=700)
    app_items = ["App Service plan F1 (free)", "Python 3.12, Gunicorn", "HTTPS only, TLS 1.3", "FTP and basic auth off",
                 "health check on /health", "managed identity"]
    for i, l in enumerate(app_items):
        yy = py + 100 + i * 24
        s.icon_check(px + 24, yy - 4, c["green"], r=7)
        s.text(px + 40, yy, l, size=12)

    # Flows
    f_gh_ado = f"M{gx+gw} 230 H{dx-2}"
    f_gh_act = f"M{gx+gw} 600 H{ax-2}"
    f_ado_vm = f"M{dx+dw} {ado_pos[0]+32} C{dx+dw+30} {ado_pos[0]+32} {vx-30} {vy+120} {vx-2} {vy+120}"
    f_vm_state = f"M{tx+tw/2} {vy+vh} V{ty-2}"
    f_vm_app = f"M{px+pw/2} {vy+vh} V{py-2}"
    s.line(f_gh_ado, color=c["muted"])
    s.text((gx + gw + dx) / 2, 222, "push, PR", size=11, color=c["muted"], anchor="middle")
    s.line(f_gh_act, color=c["muted"])
    s.line(f_ado_vm, color=c["accent"])
    s.text(612, 206, "jobs", size=11, color=c["accent"], anchor="middle", weight=600)
    s.line(f"M{dx+dw} {ado_pos[1]+32} C{dx+dw+24} {ado_pos[1]+32} {vx-24} {vy+160} {vx-2} {vy+160}", color=c["amber"], dash=True)
    s.text(612, 330, "token", size=11, color=c["amber"], anchor="middle", weight=600)
    s.line(f_vm_state, color=c["amber"])
    s.text(tx + tw / 2 + 8, vy + vh + 19, "state", size=11, color=c["amber"], weight=600)
    s.line(f_vm_app, color=c["green"])
    s.text(px + pw / 2 + 8, vy + vh + 19, "apply, deploy, ZAP scan", size=11, color=c["green"], weight=600)

    cyc = 10.0
    s.packet(f_gh_ado, c["accent"], dur=cyc, r=4.5, key_points="0;1;1", key_times=kt(0.1))
    s.glow(dx + 12, ado_pos[0] - 2, dw - 24, 68, c["accent"], cyc, 0.1, 0.25, rx=9)
    s.packet(f_ado_vm, c["accent"], dur=cyc, r=4.5, key_points="0;0;1;1", key_times=kt(0.18, 0.28))
    for i, (x, yy) in enumerate(tool_pos[:7]):
        s.glow(x - 2, yy - 2, 152, 46, c["green"], cyc, 0.28 + i * 0.03, 0.5, rx=9)
    s.glow(dx + 12, ado_pos[2] - 2, dw - 24, 68, c["amber"], cyc, 0.5, 0.62, rx=9)
    s.packet(f_vm_state, c["amber"], dur=cyc, r=4.5, key_points="0;0;1;1", key_times=kt(0.56, 0.64))
    s.packet(f_vm_app, c["green"], dur=cyc, r=4.5, key_points="0;0;1;1", key_times=kt(0.64, 0.74))
    s.glow(px - 2, py - 2, pw + 4, ph + 4, c["green"], cyc, 0.74, 0.96)
    s.packet(f_gh_act, c["muted"], dur=cyc, r=4, key_points="0;1;1", key_times=kt(0.1))

    lgy = 780
    x = 290
    for col, label in [(c["accent"], "pipeline run"), (c["green"], "gates and the app"), (c["amber"], "sign-in, state, approval"), (c["purple"], "Azure")]:
        s.add(f'<circle cx="{x}" cy="{lgy-4}" r="5" fill="{col}"/>')
        s.text(x + 12, lgy, label, size=12, color=c["muted"])
        x += 200
    return s.render()


# ---------------------------------------------------------------------------
# d) pipeline
# ---------------------------------------------------------------------------

def pipeline(theme: str) -> str:
    s = Svg(1200, 740, theme, "CI/CD pipeline as implemented in azure-pipelines.yml",
            "Triggers: push to main and pull requests. Stage 1 Checks: unit tests, gates 1 to 5 and an SBOM. Stage 2 "
            "Plan: terraform plan saved as a file. Stage 3 Apply: waits for approval on the dev environment, then "
            "applies that plan. Stage 4 Deploy: zips the app and deploys it to App Service. Stage 5 Scan: ZAP scans the "
            "live site, gate 6. Pull requests run stages 1 and 2 only. GitHub Actions runs the same tests and gates and "
            "a quality gate check.")
    c = s.c
    header(s, "CI/CD", "Five stages, six gates, one approval",
           "azure-pipelines.yml on the self-hosted agent · a stage starts only if the one before it passed")

    s.pill(30, 140, 150, 30, "push to main", c["accent"], size=12)
    s.pill(30, 180, 150, 30, "pull request", c["accent"], size=12)

    x0, sw_, gap = 200, 180, 12
    xs = [x0 + i * (sw_ + gap) for i in range(5)]
    stages = [("1  Checks", "tests + gates 1-5"), ("2  Plan", "terraform plan"), ("3  Apply", "after approval"),
              ("4  Deploy", "code to App Service"), ("5  Scan", "gate 6 on live site")]
    sy, sh = 130, 64
    for i, ((t, sub), x) in enumerate(zip(stages, xs)):
        col = c["amber"] if i == 2 else c["accent"]
        s.rect(x, sy, sw_, sh, stroke=col, sw=1.6)
        s.text(x + 14, sy + 26, t, size=14, weight=700)
        s.text(x + 14, sy + 47, sub, size=11.5, color=c["muted"])
        if i < 4:
            s.line(f"M{x+sw_} {sy+sh/2} H{x+sw_+gap-1}", color=c["muted"])
    s.line(f"M180 155 H{x0-2}", color=c["muted"])
    s.line(f"M180 195 C190 195 190 170 {x0-2} 168", color=c["muted"])

    steps = [
        [("Unit tests", "pytest, 12 tests"), ("1 Secrets", "Gitleaks, all commits"), ("2 Risky code", "Bandit"),
         ("3 Libraries", "pip-audit"), ("4 Libraries", "Trivy, HIGH+ fixable"), ("SBOM", "Trivy, CycloneDX"),
         ("5 Infrastructure", "fmt, validate, Checkov")],
        [("terraform init", "state in Azure Storage"), ("terraform plan", "what would change"), ("Save the plan", "tfplan + lock file")],
        [("Wait for approval", "environment: dev"), ("terraform apply", "exactly the saved plan")],
        [("Zip app/", "ArchiveFiles@2"), ("Deploy", "AzureWebApp@1")],
        [("Wait for /health", "free plan wakes up"), ("6 Live website", "ZAP: Medium+ fails"), ("Save the report", "zap-report artifact")],
    ]
    step_y0, step_h, step_gap = 214, 44, 8
    pos = []
    for si, (col_steps, x) in enumerate(zip(steps, xs)):
        for j, (t, sub) in enumerate(col_steps):
            yy = step_y0 + j * (step_h + step_gap)
            gate = t[0].isdigit()
            color = c["green"] if gate else (c["amber"] if t.startswith("Wait for approval") else None)
            s.rect(x, yy, sw_, step_h, rx=8, stroke=color)
            if t.startswith("Wait for approval"):
                s.icon_lock(x + 10, yy + 10, c["amber"], 0.75)
                tx_ = x + 34
            else:
                tx_ = x + 12
            s.text(tx_, yy + 18, t, size=12.5, weight=700)
            s.text(tx_, yy + 35, sub, size=11, color=c["muted"])
            pos.append((si, x, yy))

    # PR / main brackets
    by = 590
    s.add(f'<path d="M{xs[0]} {by} V{by+8} H{xs[1]+sw_} V{by}" fill="none" stroke="{c["accent"]}" stroke-width="1.4"/>')
    s.text(xs[0] + 4, by + 26, "pull request: stages 1-2 only, Azure is not changed", size=12, color=c["accent"], weight=600)
    s.add(f'<path d="M{xs[2]} {by} V{by+8} H{xs[4]+sw_} V{by}" fill="none" stroke="{c["green"]}" stroke-width="1.4"/>')
    s.text(xs[2] + 4, by + 26, "push to main continues: approve, apply, deploy, scan", size=12, color=c["green"], weight=600)

    # GitHub lane
    ly = 640
    s.rect(30, ly, 1140, 76, fill=c["bg"], dash=True)
    s.text(46, ly + 26, ".github/workflows/ci.yml", size=13, weight=700, mono=True)
    s.text(46, ly + 46, "every PR, two jobs in parallel", size=11.5, color=c["muted"])
    gh = [("Tests and gates 1-5", "same commands, SBOM"), ("Gate 6 - ZAP", "app started on the runner"),
          ("Quality gate", "required to merge main")]
    for i, (t, sub) in enumerate(gh):
        x = 300 + i * 290
        col = c["amber"] if i == 2 else c["green"]
        s.rect(x, ly + 14, 250, 48, rx=8, stroke=col)
        s.text(x + 14, ly + 34, t, size=12.5, weight=700)
        s.text(x + 14, ly + 52, sub, size=11, color=c["muted"])
        if i == 0:
            s.text(x + 270, ly + 43, "+", size=18, weight=700, color=c["muted"], anchor="middle")
        if i == 1:
            s.line(f"M{x+250} {ly+38} H{x+288}", color=c["muted"])

    # Motion: a run moves through the stages, pausing at the approval.
    cycle = 14.0
    path = f"M{180} 155 H{xs[4]+sw_/2}"
    stage_mid = [x + sw_ / 2 for x in xs]
    total = (stage_mid[4] - 180)
    kp = [(m - 180) / total for m in stage_mid]
    s.packet(path, c["green"], dur=cycle, r=5,
             key_points=f"0;{kp[0]:.3f};{kp[0]:.3f};{kp[1]:.3f};{kp[1]:.3f};{kp[2]:.3f};{kp[2]:.3f};{kp[3]:.3f};{kp[3]:.3f};1;1",
             key_times=kt(0.04, 0.3, 0.34, 0.42, 0.46, 0.64, 0.68, 0.74, 0.78))
    windows = {0: (0.04, 0.30), 1: (0.34, 0.42), 2: (0.46, 0.64), 3: (0.68, 0.74), 4: (0.78, 0.94)}
    for si, x, yy in pos:
        a, b = windows[si]
        col_steps = steps[si]
        j = [p for p in pos if p[0] == si].index((si, x, yy))
        start = a + (b - a) * j / max(len(col_steps), 1)
        color = c["amber"] if (si == 2 and j == 0) else c["green"]
        s.glow(x - 2, yy - 2, sw_ + 4, step_h + 4, color, cycle, start, 0.97, rx=9)
    for i, x in enumerate(xs):
        a, b = windows[i]
        s.glow(x - 2, sy - 2, sw_ + 4, sh + 4, c["amber"] if i == 2 else c["green"], cycle, a, 0.97, rx=11)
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
