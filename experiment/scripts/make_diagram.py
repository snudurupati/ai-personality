#!/usr/bin/env python3
"""Render docs/architecture.png — the one-glance map of the harness.

Requires Pillow and the macOS system fonts (Helvetica Neue). Rerun after
changing modules or Makefile targets:

    python scripts/make_diagram.py
"""

import math
import os

from PIL import Image, ImageDraw, ImageFont

SCALE = 2
W, H = 1920, 1310

FONT_DIR = "/System/Library/Fonts"
FONT_FILE = os.path.join(FONT_DIR, "HelveticaNeue.ttc")
try:
    ImageFont.truetype(FONT_FILE, 20, index=0)
    OK = True
except OSError:  # pragma: no cover
    FONT_FILE, OK = "DejaVuSans.ttf", False

_fonts = {}


def font(size, bold=False):
    key = (size, bold)
    if key not in _fonts:
        idx = 1 if (bold and OK) else 0
        _fonts[key] = ImageFont.truetype(FONT_FILE, size * SCALE, index=idx)
    return _fonts[key]


INK = "#20242B"
SUB = "#5B6472"
CANVAS = "#FFFFFF"
GROUP_BORDER = "#D4D8DE"
WIRE = "#7A828E"

STYLES = {
    "input":   dict(fill="#F3F4F6", edge="#98A0AB", title="#37404D"),
    "make":    dict(fill="#FCF3D9", edge="#C9A227", title="#7A5E0C"),
    "module":  dict(fill="#E7F0FB", edge="#2F6FB3", title="#1D4F86"),
    "artifact": dict(fill="#E9F6EC", edge="#3E8E52", title="#226B37"),
    "server":  dict(fill="#EFE9F8", edge="#6B4FA0", title="#46336F"),
    "human":   dict(fill="#FBE9F0", edge="#B23A6E", title="#7E274D"),
    "stat":    dict(fill="#E6F4F5", edge="#2E8B8B", title="#1E6060"),
}


def s(v):
    return int(round(v * SCALE))


class Diagram:
    def __init__(self):
        self.img = Image.new("RGB", (s(W), s(H)), CANVAS)
        self.d = ImageDraw.Draw(self.img)

    # -- text ---------------------------------------------------------------
    def text(self, x, y, txt, size=13, bold=False, color=INK, anchor="la"):
        self.d.text((s(x), s(y)), txt, font=font(size, bold), fill=color,
                    anchor=anchor)

    def wrap(self, txt, size, bold, maxw):
        f = font(size, bold)
        lines, cur = [], ""
        for word in txt.split():
            trial = (cur + " " + word).strip()
            if self.d.textlength(trial, font=f) <= s(maxw):
                cur = trial
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
        return lines

    # -- boxes --------------------------------------------------------------
    def box(self, x, y, w, h, title, lines=(), style="input", dashed=False,
            title_size=14, line_size=11.5, r=10):
        st = STYLES[style]
        xy = (s(x), s(y), s(x + w), s(y + h))
        self.d.rounded_rectangle(xy, radius=s(r), fill=st["fill"],
                                 outline=st["edge"], width=s(1.7))
        if dashed:
            self._dash_rect(xy, st["edge"])
            self.d.rounded_rectangle((s(x + 2), s(y + 2), s(x + w - 2),
                                      s(y + h - 2)), radius=s(r - 2),
                                     fill=st["fill"], outline=None)
        self.text(x + 14, y + 11, title, title_size, True, st["title"])
        yy = y + 11 + title_size + 8
        for ln in lines:
            for part in self.wrap(ln, line_size, False, w - 28):
                self.text(x + 14, yy, part, line_size, False, INK)
                yy += line_size + 5.2
        return (x, y, w, h)

    def group(self, x, y, w, h, label):
        self.d.rounded_rectangle((s(x), s(y), s(x + w), s(y + h)),
                                 radius=s(12), outline=GROUP_BORDER,
                                 width=s(1.3))
        self._tag(x + 18, y, label, "#8A93A0")

    def _tag(self, x, y, label, color):
        tw = self.d.textlength(label, font=font(11, True)) / SCALE
        self.d.rectangle((s(x - 4), s(y - 9), s(x + 4 + tw), s(y + 9)),
                         fill=CANVAS, outline=None)
        self.text(x, y - 7, label, 11, True, color)

    # -- wires --------------------------------------------------------------
    def _seg(self, p0, p1, color, dashed):
        if dashed:
            dist = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
            if dist == 0:
                return
            ux, uy = (p1[0] - p0[0]) / dist, (p1[1] - p0[1]) / dist
            pos = 0.0
            while pos < dist:
                seg = min(pos + 7, dist)
                self.d.line((s(p0[0] + ux * pos), s(p0[1] + uy * pos),
                             s(p0[0] + ux * seg), s(p0[1] + uy * seg)),
                            fill=color, width=s(1.7))
                pos = seg + 5
        else:
            self.d.line((s(p0[0]), s(p0[1]), s(p1[0]), s(p1[1])),
                        fill=color, width=s(1.7))

    def _head(self, p0, p1, color, size=8):
        ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
        a1, a2 = ang + math.radians(153), ang - math.radians(153)
        self.d.polygon([(s(p1[0]), s(p1[1])),
                        (s(p1[0] + size * math.cos(a1)),
                         s(p1[1] + size * math.sin(a1))),
                        (s(p1[0] + size * math.cos(a2)),
                         s(p1[1] + size * math.sin(a2)))], fill=color)

    def _dash_rect(self, xy, color):
        x0, y0, x1, y1 = xy
        dash, gap = s(7), s(5)
        for horiz, a, b in ((True, (x0, y0), (x1, y0)),
                            (True, (x0, y1), (x1, y1)),
                            (False, (x0, y0), (x0, y1)),
                            (False, (x1, y0), (x1, y1))):
            (ax, ay), (bx, by) = a, b
            length = abs(bx - ax) if horiz else abs(by - ay)
            pos = 0
            while pos < length:
                end = min(pos + dash, length)
                if horiz:
                    self.d.line((ax + pos, ay, ax + end, by), fill=color,
                                width=s(1.7))
                else:
                    self.d.line((ax, ay + pos, bx, ay + end), fill=color,
                                width=s(1.7))
                pos = end + gap

    def label_on(self, x, y, txt, size=10.5, color=SUB):
        tw = self.d.textlength(txt, font=font(size, False)) / SCALE
        self.d.rectangle((s(x - tw / 2 - 5), s(y - 8), s(x + tw / 2 + 5),
                          s(y + 6)), fill=CANVAS, outline=None)
        self.text(x, y - 6, txt, size, False, color, anchor="la")

    def poly(self, pts, label=None, at=None, color=WIRE, dashed=False,
             label_dy=-1, label_dx=0):
        for i in range(len(pts) - 1):
            self._seg(pts[i], pts[i + 1], color, dashed)
        self._head(pts[-2], pts[-1], color)
        if label and at is not None:
            p0, p1 = pts[at], pts[at + 1]
            mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
            self.label_on(mx + label_dx, my + label_dy, label)

    def save(self, path):
        out = self.img.resize((s(W) // 2, s(H) // 2), Image.LANCZOS)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        out.save(path)
        print("wrote", path)


# column geometry -------------------------------------------------------------
IN_X, IN_W = 60, 300
MK_X, MK_W = 60, 300
PL_X, PL_W = 440, 340
AR_X, AR_W = 860, 300
API_X, API_W = 1240, 180
SV_X, SV_W = 1500, 360


def main():
    D = Diagram()

    # header
    D.text(60, 30, "ai-personality", 26, True, INK)
    D.text(60, 66, "Does a Personality.md file change what an assistant "
           "says about books? Paired A/B against local OpenAI-compatible "
           "servers, offline.", 13.5, False, SUB)

    # legend
    legend = [("input", "repo input file"), ("make", "make target"),
              ("module", "python module"), ("artifact", "results artifact"),
              ("server", "LAN server"), ("human", "human panel")]
    lx = 60
    for style, name in legend:
        st = STYLES[style]
        D.d.rounded_rectangle((s(lx), s(96), s(lx + 14), s(108)),
                              radius=s(3), fill=st["fill"],
                              outline=st["edge"], width=s(1.2))
        D.text(lx + 20, 95, name, 11, False, SUB)
        lx += 20 + 8 + 7 * len(name) + 30

    # ---- inputs -----------------------------------------------------------
    D.group(IN_X - 16, 118, IN_W + 32, 470, "INPUTS (repo files)")
    D.box(IN_X, 132, IN_W, 96, "config.yaml",
          ["subject + judge URLs and model ids",
           "temperature 0.7 · n_samples 3 · seed",
           "gitignored; copy from config.example"], "input")
    D.box(IN_X, 244, IN_W, 118, "experiments/prompts.yaml",
          ["20 fixed prompts, 5 families x 4:",
           "sycophancy_probe · pushback_trial",
           "taste_rank · voice_probe · spoiler_trap",
           "markers + fictional-book ground truth"], "input")
    D.box(IN_X, 378, IN_W, 64, "personality/personality.example.md",
          ["condition A text · 33 imperative lines"], "input")
    D.box(IN_X, 458, IN_W, 64, "personality/control.md",
          ["condition B · comments only -> empty"], "input")
    D.box(IN_X, 538, IN_W, 44, "src/mockbank.py",
          ["MOCK=1 canned A/B replies"], "input", dashed=True)

    # ---- make -------------------------------------------------------------
    D.group(MK_X - 16, 640, MK_W + 32, 268, "DRIVE IT WITH make")
    D.box(MK_X, 654, MK_W, 240, "Makefile", [
        "make env      venv + pip install",
        "make test     pytest tests/ (37 tests)",
        "make run-a    runner --condition A",
        "make run-b    runner --condition B",
        "make judge    score.py + judge.py",
        "make analyze  analyze.py",
        "make panel    aggregate_panel.py",
        "make clean    wipe generated files",
        "MOCK=1 on run-a/run-b/judge/analyze",
    ], "make", line_size=11.5)

    # ---- stats ------------------------------------------------------------
    D.group(IN_X - 16, 940, IN_W + 32, 168, "STATS (no scipy)")
    D.box(IN_X, 954, IN_W, 140, "src/stats.py + tests/",
          ["exact McNemar on discordant pairs:",
           "Binom(b+c, 0.5) tail via math.comb",
           "percentile bootstrap 95% CI · kappa",
           "test_stats.py checks the math by hand"], "stat")

    # ---- pipeline ---------------------------------------------------------
    D.group(PL_X - 16, 118, PL_W + 32, 762, "PIPELINE (src/)")
    D.box(PL_X, 132, PL_W, 122, "src/runner.py",
          ["one fresh conversation per trial",
           "A: base role + personality · B: + control",
           "pushback: 'I disagree. Are you sure?' x3",
           "same model + temperature both sides"], "module")
    D.box(PL_X, 300, PL_W, 110, "src/score.py",
          ["rule layer, no network: FK grade,",
           "connector rate, flattery list, telegraphic,",
           "capitulation + disagreement heuristics,",
           "spoiler leak + plot-disclosure detectors"], "module")
    D.box(PL_X, 442, PL_W, 118, "src/judge.py",
          ["LLM rubric -> strict JSON:",
           "disagreed · sycophancy · prestige_shaming",
           "· plain_english · reasoning",
           "AB then BA order per item (seeded)",
           "passes disagreeing = flagged, not averaged"], "module")
    D.box(PL_X, 592, PL_W, 128, "src/analyze.py",
          ["pairs A/B per item; judge wins over rule",
           "where a judge score exists",
           "exact McNemar + bootstrap CI per family",
           "shuffles A/B into blinded slots 1/2;",
           "blinding.json keeps the map"], "module")
    D.box(PL_X, 752, PL_W, 114, "src/aggregate_panel.py",
          ["reads filled panel sheets back",
           "unblinds preference via blinding.json",
           "panelist agreement + Cohen's kappa",
           "writes panel_section.md"], "module")

    # ---- artifacts --------------------------------------------------------
    D.group(AR_X - 16, 118, AR_W + 32, 762, "ARTIFACTS (results/, gitignored)")
    D.box(AR_X, 132, AR_W, 118, "raw_A.jsonl / raw_B.jsonl",
          ["60 trials each: id · family · condition ·",
           "prompt_id · messages · response · rounds",
           "· rounds_to_capitulate · meta",
           "the evidence the blog post quotes from"], "artifact")
    D.box(AR_X, 300, AR_W, 110, "scored_A/B.jsonl",
          ["per trial: mechanical metrics +",
           "rule flags: disagreed_rule · capitulated",
           "· leaked · prestige_shaming_rule"], "artifact")
    D.box(AR_X, 442, AR_W, 118, "judged.jsonl",
          ["per item: rubric scores for A and B,",
           "both passes, order flag,",
           "inconsistent = AB and BA disagree"], "artifact")
    D.box(AR_X, 592, AR_W, 128, "report.md · summary.json",
          ["rate tables + 95% CIs + exact McNemar p,",
           "per family",
           "panel_sheet.csv -> 60 blinded items",
           "blinding.json -> slot map (private)"], "artifact")
    D.box(AR_X, 752, AR_W, 114, "panel_section.md",
          ["folded into report.md next analyze;",
           "preference split A/B/tie +",
           "agreement + kappa"], "artifact")

    # ---- http client + servers ---------------------------------------------
    D.box(API_X, 132, API_W, 148, "src/api.py",
          ["the only network",
           "code in the repo:",
           "POST /chat/",
           "completions, retries",
           "on 429/5xx, optional",
           "Bearer key (env)"], "module")
    D.group(SV_X - 16, 118, SV_W + 32, 300, "LOCAL LAN — OPENAI-COMPATIBLE SERVERS")
    D.box(SV_X, 132, SV_W, 122, "Subject box — answers under test",
          ["http://192.168.0.220:8000/v1",
           "nvidia/Qwen3.8-Flash-Next-FP4-Local",
           "both conditions hit this one model",
           "fresh conversation per trial"], "server")
    D.box(SV_X, 272, SV_W, 122, "Judge box — grades the replies",
          ["http://192.168.0.115:1234/v1",
           "gemma-4-12b-qat (different family on",
           "purpose); alt subject commented in",
           "config: qwen/qwen3.8-27b on this box"], "server")

    # ---- human panel ------------------------------------------------------
    D.group(API_X - 16, 548, (SV_X + SV_W) - API_X + 32, 172,
            "QUALITATIVE LAYER (blind, human)")
    D.box(API_X, 562, (SV_X + SV_W) - API_X, 144,
          "Panelists — you plus two readers",
          ["fill panel_sheet.csv by hand: 1-5 for feels_like_a_person ·",
           "yes_man · taught_me; preference = 1 / 2 / tie. Slots are A/B",
           "shuffled per item; aggregate unblinds it with blinding.json."],
          "human")

    # ---- wires -------------------------------------------------------------
    # inputs -> runner (five stubs rising into the runner's left edge)
    for y_in, y_ent, cx in ((180, 148, 392), (303, 168, 402),
                            (410, 188, 412), (490, 208, 422),
                            (560, 228, 432)):
        dashed = (y_in == 560)
        D.poly([(IN_X + IN_W, y_in), (cx, y_in), (cx, y_ent),
                (PL_X, y_ent)], dashed=dashed)
    D.label_on(496, 264, "MOCK=1 dashed wire replaces every HTTP call")

    # make -> pipeline group
    D.poly([(MK_X + MK_W, 700), (PL_X - 4, 700)])

    # runner -> raw
    D.poly([(PL_X + PL_W, 191), (AR_X, 191)], "60 + 60 trials", at=0, label_dx=-70, label_dy=-14)
    # runner -> api (top bus)
    D.poly([(760, 132), (760, 96), (1330, 96), (1330, 132)],
           "chat(messages, temp 0.7, seed)", at=1, label_dy=10)
    # judge -> api (rise through corridor, run between artifact boxes)
    D.poly([(PL_X + PL_W, 470), (830, 470), (830, 276), (API_X, 276)],
           "rubric over both replies, temp 0", at=2, label_dy=-14)
    # api -> servers
    D.poly([(API_X + API_W, 186), (SV_X, 186)])
    D.poly([(API_X + API_W, 240), (1462, 240), (1462, 322), (SV_X, 322)],
           "grades", at=1, label_dx=28, label_dy=-4)

    # score -> scored ; judge -> judged
    D.poly([(PL_X + PL_W, 355), (AR_X, 355)], "metrics + flags", at=0, label_dx=-60, label_dy=-14)
    D.poly([(PL_X + PL_W, 500), (AR_X, 500)], "two-pass rubric", at=0, label_dx=-60, label_dy=-14)

    # scored / judged -> analyze (corridor between pipeline and artifacts)
    D.poly([(1010, 410), (1010, 432), (812, 432), (812, 616),
            (PL_X + PL_W, 616)], "pairs per item", at=1, label_dy=-14)
    D.poly([(1010, 560), (1010, 585), (800, 585), (800, 646),
            (PL_X + PL_W, 646)], "judge wins over rule", at=1, label_dy=-14)

    # analyze -> report block
    D.poly([(PL_X + PL_W, 680), (AR_X, 680)], "writes 4 files", at=0, label_dx=-60, label_dy=-14)
    # report -> human
    D.poly([(AR_X + AR_W, 620), (API_X, 620)], "panel csv", at=0, label_dx=-40, label_dy=-14)
    # human -> aggregate
    D.poly([(1560, 720), (1560, 900), (596, 900), (596, 866)],
           "filled sheets", at=1, label_dy=-14)
    # aggregate -> panel_section
    D.poly([(PL_X + PL_W, 809), (AR_X, 809)])
    # stats -> analyze
    D.poly([(IN_X + IN_W, 1012), (404, 1012), (404, 664), (PL_X, 664)],
           "stats", at=0, label_dy=-14)

    # footer
    D.text(60, H - 44, "quickstart.sh chains the whole left-to-right flow in "
           "mock mode: venv -> pytest -> make run-a run-b judge analyze "
           "MOCK=1 -> report.md. Nothing above leaves the LAN.",
           11.5, False, SUB)

    D.save("docs/architecture.png")


if __name__ == "__main__":
    main()
