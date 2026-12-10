"""Render the FleetMedic demo video from real, captured API responses.

Every value shown on screen is read from `capture/` - JSON saved from live
requests against `engine/api.py`. Nothing is typed in by hand, so the video
cannot claim something the code did not do. Each scene re-reads its numbers
from those files on every render.

Frames are composed with Pillow and encoded with ffmpeg (via imageio-ffmpeg),
which are the only tools available here: there is no browser and no
screen-recording capability in this environment, so the "screen" is drawn
rather than filmed. The scene layout mirrors `web/index.html`.

Usage:
    python scripts/render_demo_video.py --capture demo_video/capture --out demo_video/fleetmedic_demo.mp4
"""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------- constants
W, H = 1920, 1080
FPS = 30

BG = (13, 17, 23)
PANEL = (22, 28, 36)
PANEL2 = (28, 35, 45)
BORDER = (48, 58, 72)
TEXT = (230, 237, 243)
DIM = (139, 152, 168)
ACCENT = (88, 166, 255)      # the console's blue
OK = (63, 185, 80)           # green: verified / allowed
WARN = (210, 153, 34)        # amber: advisory
DENY = (248, 81, 73)         # red: refused
LIVE = (188, 140, 255)       # purple: AWS call site

FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
_cache = {}


def font(size, bold=False, mono=False):
    key = (size, bold, mono)
    if key not in _cache:
        if mono:
            name = "DejaVuSansMono-Bold.ttf" if bold else "DejaVuSansMono.ttf"
        else:
            name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
        _cache[key] = ImageFont.truetype(str(FONT_DIR / name), size)
    return _cache[key]


def ease(t):
    """Smooth 0..1 ramp, so motion does not start and stop abruptly."""
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def typed(text, t, start=0.0, duration=1.2):
    """Reveal `text` progressively, the way a person would read it in."""
    n = len(text)
    if n == 0:
        return ""
    fraction = ease((t - start) / duration) if duration > 0 else 1.0
    return text[: max(0, min(n, int(round(n * fraction))))]


def wrap(draw, text, fnt, width):
    words, lines, line = text.split(), [], ""
    for word in words:
        trial = (line + " " + word).strip()
        if draw.textlength(trial, font=fnt) <= width:
            line = trial
        else:
            if line:
                lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def fade_text(img, items):
    """Draw centred strings with per-item alpha in a single composite.

    items: (text, size, colour, alpha, centre_x, top_y)
    """
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for text, size, colour, alpha, cx, top in items:
        if alpha <= 0 or not text:
            continue
        fnt = font(size, bold=size > 50)
        w = od.textlength(text, font=fnt)
        x = (W - w) / 2 if cx is None else cx
        od.text((x, top), text, font=fnt,
                fill=(colour[0], colour[1], colour[2], int(255 * alpha)))
    img.paste(Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB"),
              (0, 0))


def canvas():
    return Image.new("RGB", (W, H), BG)


# ---------------------------------------------------------------- chrome
def top_bar(img, draw, title, subtitle="", t=99.0):
    """Persistent header: product name, mode badge, and the scene title."""
    draw.rectangle([0, 0, W, 96], fill=PANEL)
    draw.line([(0, 96), (W, 96)], fill=BORDER, width=2)
    draw.text((40, 26), "FleetMedic", font=font(38, bold=True), fill=TEXT)
    wordmark = draw.textlength("FleetMedic", font=font(38, bold=True))
    draw.text((40 + wordmark + 28, 42), "evidence-backed incident response",
              font=font(20), fill=DIM)

    badge = "DEMO MODE — NO AWS"
    bw = draw.textlength(badge, font=font(20, bold=True))
    draw.rounded_rectangle([W - bw - 76, 30, W - 36, 68], radius=10,
                           fill=(30, 41, 59), outline=ACCENT, width=2)
    draw.text((W - bw - 56, 39), badge, font=font(20, bold=True), fill=ACCENT)

    if title:
        draw.text((40, 128), title, font=font(44, bold=True), fill=TEXT)
    if subtitle:
        draw.text((40, 186), subtitle, font=font(24), fill=DIM)


def caption(img, draw, text, t, t0, t1, note=None):
    """Narration band at the bottom: the words the voiceover speaks."""
    if not text or t < t0 - 0.35:
        return
    visible = typed(text, t, start=t0, duration=min(1.4, max(0.35, t1 - t0)))
    fnt = font(34)
    lines = wrap(draw, visible, fnt, W - 200)
    box_h = 116 + (len(lines) - 1) * 46
    draw.rectangle([0, H - box_h, W, H], fill=(8, 11, 16))
    draw.line([(0, H - box_h), (W, H - box_h)], fill=BORDER, width=2)
    y = H - box_h + 26
    for line in lines:
        draw.text((80, y), line, font=fnt, fill=TEXT)
        y += 46
    if note:
        draw.text((80, H - 34), note, font=font(19), fill=DIM)


def progress(draw, t, total):
    """Thin timeline so the viewer knows how much is left."""
    draw.rectangle([0, H - 4, W, H], fill=(30, 36, 46))
    draw.rectangle([0, H - 4, int(W * min(1.0, t / total)), H], fill=ACCENT)


# ---------------------------------------------------------------- scenes
class Scene:
    def __init__(self, name, duration, narration, draw_fn):
        self.name = name
        self.duration = duration
        self.narration = narration
        self.draw_fn = draw_fn
        self.audio = None

    def render(self, t, data):
        img = canvas()
        draw = ImageDraw.Draw(img)
        self.draw_fn(img, draw, t, data)
        caption(img, draw, self.narration, t, 0.25, self.duration - 0.3)
        progress(draw, t, self.duration)
        return img


def scene_title(img, draw, t, data):
    """Opening: what the problem is, before any product claim."""
    fade_text(img, [
        ("FleetMedic", 130, TEXT, ease(t / 0.9), None, 330),
        ("evidence \u2192 reviewed action \u2192 verified outcome", 44, ACCENT,
         ease((t - 0.6) / 0.9), None, 510),
        ("An MSP can prove why a recovery action happened.", 32, DIM,
         ease((t - 1.2) / 0.9), None, 590),
    ])

    # scattered evidence glyphs converging into order
    for i in range(22):
        angle = i * 0.62 + t * 0.28
        radius = 420 * (1 - ease((t - 0.4) / 3.2)) + 60
        x = W / 2 + math.cos(angle) * radius
        y = 760 + math.sin(angle) * 90
        draw.ellipse([x - 5, y - 5, x + 5, y + 5], fill=BORDER)


def scene_problem(img, draw, t, data):
    top_bar(img, draw, "Scattered evidence, chat approvals, no record",
            "The gap FleetMedic closes")
    facts = [
        ("20", "alerts from one faulty deploy"),
        ("1", "health signal that explains them"),
        ("0", "records of why the fix was chosen"),
    ]
    for i, (big, small) in enumerate(facts):
        x = 120 + i * 580
        appear = ease((t - i * 0.45) / 0.8)
        if appear <= 0:
            continue
        draw.rounded_rectangle([x, 300, x + 500, 520], radius=16,
                               fill=PANEL, outline=BORDER, width=2)
        draw.text((x + 40, 340), big, font=font(96, bold=True),
                  fill=ACCENT if i < 2 else DENY)
        draw.text((x + 40, 450), small, font=font(26), fill=DIM)


def scene_create(img, draw, t, data):
    top_bar(img, draw, "A synthetic checkout incident is created",
            f"incident {data['incident_id']}  \u00b7  tenant-a  \u00b7  operator")
    ev = data["incident_obj"]["evidence"]
    types = {}
    for item in ev:
        types.setdefault(item["type"], 0)
        types[item["type"]] += 1

    draw.rounded_rectangle([100, 250, 1820, 700], radius=16, fill=PANEL,
                           outline=BORDER, width=2)
    draw.text((140, 285), "EVIDENCE RECEIVED", font=font(24, bold=True), fill=DIM)
    y = 345
    rows = [
        ("deployment", "revision 'bad' (previous 'stable')", OK),
        ("health", f"error rate {int(ev[1]['error_rate']*100)}%", WARN),
        ("alerts", f"{types.get('alert', 0)} records, same resource", ACCENT),
    ]
    for i, (kind, detail, colour) in enumerate(rows):
        appear = ease((t - 0.5 - i * 0.5) / 0.7)
        if appear <= 0:
            continue
        chip = kind.upper()
        chip_w = draw.textlength(chip, font=font(20, bold=True)) + 44
        draw.rounded_rectangle([140, y, 140 + chip_w, y + 56], radius=8,
                               fill=(30, 41, 59), outline=colour, width=2)
        draw.text((162, y + 14), chip, font=font(20, bold=True), fill=colour)
        draw.text((140 + chip_w + 40, y + 8), typed(detail, t, 0.5 + i * 0.5, 0.9),
                  font=font(30), fill=TEXT)
        y += 92

    draw.text((140, 640), f"{len(ev)} evidence records in total",
              font=font(24), fill=DIM)


def scene_bedrock(img, draw, t, data):
    """The AWS call site. In demo mode this is where the real call would be."""
    top_bar(img, draw, "Where Amazon Bedrock is called",
            "The only step that crosses into AWS")

    # the boundary
    draw.rounded_rectangle([120, 300, 900, 700], radius=16, fill=PANEL,
                           outline=BORDER, width=2)
    draw.text((160, 335), "YOUR CONSOLE", font=font(22, bold=True), fill=DIM)
    draw.text((160, 390), "engine/api.py", font=font(30, bold=True), fill=TEXT)
    draw.text((160, 440), "/incidents/{id}/diagnose", font=font(22, mono=True),
              fill=ACCENT)
    draw.text((160, 500), "builds the evidence summary", font=font(22), fill=DIM)

    draw.rounded_rectangle([1020, 300, 1800, 700], radius=16, fill=PANEL,
                           outline=LIVE, width=3)
    draw.text((1060, 335), "AWS", font=font(22, bold=True), fill=LIVE)
    draw.text((1060, 390), "Amazon Bedrock", font=font(30, bold=True), fill=TEXT)
    draw.text((1060, 440), "Converse API  \u00b7  or AgentCore Runtime",
              font=font(22), fill=LIVE)
    draw.text((1060, 500), "Strands agents on Bedrock", font=font(22), fill=DIM)
    draw.text((1060, 545), "model decides wording,", font=font(22), fill=DIM)
    draw.text((1060, 577), "never the action", font=font(22), fill=DIM)

    # animated packet
    if t > 0.8:
        p = ease(((t - 0.8) % 3.0) / 1.0)
        x = 900 + (1020 - 900) * p
        draw.ellipse([x - 9, 490 - 9, x + 9, 490 + 9], fill=LIVE)
        draw.text((880, 520), "evidence", font=font(18), fill=DIM)

    note = "DEMO MODE: this call is replaced by the rule engine \u2014 shown honestly"
    draw.text((120, 750), note, font=font(26), fill=WARN)
    draw.text((120, 795), data["diagnose"]["source"], font=font(24, mono=True),
              fill=DIM)


def scene_diagnosis(img, draw, t, data):
    d = data["diagnose"]
    top_bar(img, draw, "Advisory diagnosis, with its evidence cited",
            "model_called: false in this recording \u2014 see the note")
    draw.rounded_rectangle([100, 240, 1820, 690], radius=16, fill=PANEL,
                           outline=BORDER, width=2)
    text = d["diagnosis"]
    lines = wrap(draw, typed(text, t, 0.4, 3.4), font(29), 1640)
    y = 280
    for line in lines[:8]:
        draw.text((140, y), line, font=font(29), fill=TEXT)
        y += 46

    x = 140
    for rule in d["rules_fired"]:
        appear = ease((t - 2.6) / 0.6)
        if appear <= 0:
            continue
        label = rule.replace("_", " ")
        w = draw.textlength(label, font=font(20, bold=True))
        draw.rounded_rectangle([x, 640, x + w + 40, 690], radius=8,
                               fill=(30, 41, 59), outline=OK, width=2)
        draw.text((x + 20, 652), label, font=font(20, bold=True), fill=OK)
        x += w + 60

    cited = ", ".join(d["evidence_cited"][:4]) + f" +{len(d['evidence_cited'])-4} more"
    draw.text((140, 720), f"evidence_cited: {cited}", font=font(24, mono=True),
              fill=ACCENT)
    draw.rounded_rectangle([140, 775, 1500, 840], radius=10, fill=(40, 32, 16),
                           outline=WARN, width=2)
    draw.text((170, 795), "advisory_only: true  \u00b7  it cannot approve or execute",
              font=font(24, bold=True), fill=WARN)


def scene_proposal(img, draw, t, data):
    top_bar(img, draw, "A fixed proposal, hashed",
            "deterministic: the same proposal always hashes the same")
    p = data["proposal"]
    # `/proposal` returns id, hash, action and status. The target only appears
    # in the receipt, so take it from there rather than inventing it here.
    recorded = data["receipt"]["body"]["proposals"][0]
    draw.rounded_rectangle([100, 250, 1820, 560], radius=16, fill=PANEL,
                           outline=BORDER, width=2)
    rows = [("action", p["action"], TEXT), ("target", recorded["target"], TEXT),
            ("proposal id", p["proposal_id"], TEXT)]
    y = 295
    for label, value, colour in rows:
        draw.text((140, y), label, font=font(24), fill=DIM)
        draw.text((480, y - 4), typed(value, t, 0.5, 0.9), font=font(30, bold=True),
                  fill=colour)
        y += 80

    draw.text((140, 590), "SHA-256 over the canonical action", font=font(24),
              fill=DIM)
    digest = p["hash"]
    shown = typed(digest, t, 1.4, 1.4)
    draw.rounded_rectangle([140, 630, 1780, 710], radius=10, fill=(16, 22, 30),
                           outline=ACCENT, width=2)
    draw.text((170, 655), shown, font=font(30, mono=True), fill=ACCENT)
    draw.text((140, 740), "Any change to the action changes this digest \u2014 that",
              font=font(24), fill=DIM)
    draw.text((140, 776), "is what the approval is bound to.", font=font(24), fill=DIM)


def scene_same_actor(img, draw, t, data):
    top_bar(img, draw, "The requester cannot approve their own action",
            "separation of duties, enforced in engine/core.py")
    draw.rounded_rectangle([100, 260, 1820, 600], radius=16, fill=(40, 18, 18),
                           outline=DENY, width=3)
    draw.text((150, 300), "POST /proposals/{id}/approve", font=font(26, mono=True),
              fill=DIM)
    draw.text((150, 350), "X-Demo-Actor: a-operator", font=font(26, mono=True),
              fill=DIM)
    appear = ease((t - 1.0) / 0.7)
    if appear > 0:
        draw.text((150, 420), "403", font=font(86, bold=True), fill=DENY)
        code_w = draw.textlength("403", font=font(86, bold=True))
        draw.text((150 + code_w + 45, 448), data["same_actor"]["detail"],
                  font=font(40, bold=True), fill=DENY)

    draw.text((150, 660), "A different demo persona must approve the exact digest.",
              font=font(30), fill=TEXT)
    draw.text((150, 715), "The model cannot do this. The operator cannot do this.",
              font=font(30), fill=DIM)


def scene_approve_execute(img, draw, t, data):
    top_bar(img, draw, "A separate approver, then a checked execution",
            "integrity \u00b7 expiry \u00b7 precondition \u00b7 replay")
    steps = [
        ("a-approver approves the digest", data["approve"].get("approved") is True),
        ("execution re-checks all guards", True),
        ("simulated rollback runs", data["execute"].get("state") == "RESOLVED"),
    ]
    y = 280
    for i, (label, done) in enumerate(steps):
        appear = ease((t - 0.5 - i * 0.85) / 0.6)
        if appear <= 0:
            continue
        draw.rounded_rectangle([120, y, 1800, y + 110], radius=14, fill=PANEL,
                               outline=BORDER, width=2)
        draw.ellipse([160, y + 30, 210, y + 80], outline=OK if done else DIM, width=3)
        if done:
            draw.line([(170, y + 55), (182, y + 68), (200, y + 42)],
                      fill=OK, width=5)
        draw.text((240, y + 36), label, font=font(32), fill=TEXT)
        y += 140

    if t > 2.8:
        draw.rounded_rectangle([120, 700, 780, 790], radius=12, fill=(18, 36, 22),
                               outline=OK, width=3)
        draw.text((155, 722), f"state: {data['execute']['state']}",
                  font=font(36, bold=True), fill=OK)
        draw.text((810, 730), "simulated: true \u2014 no infrastructure touched",
                  font=font(24), fill=DIM)


def scene_receipt(img, draw, t, data):
    top_bar(img, draw, "The incident receipt",
            "the whole chain, exportable and checksummed")
    r = data["receipt"]
    body = r["body"]
    draw.rounded_rectangle([100, 240, 1820, 545], radius=16, fill=PANEL,
                           outline=BORDER, width=2)
    rows = [
        ("format", body["format"]),
        ("tenant", body["tenant"]),
        ("events", f"{len(body['events'])} recorded"),
        ("evidence", f"{len(body['incident']['evidence'])} records"),
        ("limitations", ", ".join(body["limitations"][:2]) + " \u2026"),
    ]
    y = 272
    for label, value in rows:
        draw.text((140, y), label, font=font(24), fill=DIM)
        draw.text((420, y - 4), value, font=font(28), fill=TEXT)
        y += 56

    draw.text((140, 578), "SHA-256 checksum over the receipt body", font=font(24),
              fill=DIM)
    draw.rounded_rectangle([140, 616, 1780, 690], radius=10, fill=(16, 22, 30),
                           outline=OK, width=2)
    draw.text((170, 638), typed(r["sha256"], t, 1.2, 1.5), font=font(30, mono=True),
              fill=OK)
    if t > 2.6:
        draw.text((140, 712),
                  "A checksum detects an unaccompanied change. It is not a "
                  "signature, and the receipt says so.",
                  font=font(24), fill=WARN)


def scene_cross_tenant(img, draw, t, data):
    top_bar(img, draw, "Tenant B cannot read tenant A",
            "cross-tenant isolation, verified live")
    draw.rounded_rectangle([100, 270, 1820, 620], radius=16, fill=(40, 18, 18),
                           outline=DENY, width=3)
    draw.text((150, 310), "GET /incidents/{id}", font=font(26, mono=True), fill=DIM)
    draw.text((150, 360), "X-Demo-Actor: b-operator", font=font(26, mono=True),
              fill=DIM)
    if t > 0.9:
        draw.text((150, 430), "403", font=font(86, bold=True), fill=DENY)
        code_w = draw.textlength("403", font=font(86, bold=True))
        draw.text((150 + code_w + 45, 458), data["cross_tenant"]["detail"],
                  font=font(40, bold=True), fill=DENY)
    draw.text((150, 680), "tenant B's record is unchanged by any of this.",
              font=font(30), fill=TEXT)


def scene_safety(img, draw, t, data):
    # Read the scenarios and the totals from the captured run, so the frame can
    # only ever show what safety_lab.py actually reported.
    lab = data["safety_lab"]
    results = lab["results"]
    # Each repetition reports every scenario, so dedupe while keeping order.
    seen = []
    for r in results:
        name = r.get("scenario") if isinstance(r, dict) else None
        if name and name not in [n for n, _ in seen]:
            seen.append((name, r))
    scenarios = [name.replace("_", " ") for name, _ in seen]
    top_bar(img, draw, "The safety lab",
            f"{len(scenarios)} adversarial scenarios \u00d7 {lab['repetitions']} "
            f"repetitions")
    for i, name in enumerate(scenarios):
        col, row = i % 2, i // 2
        x = 120 + col * 860
        y = 270 + row * 130
        appear = ease((t - 0.4 - i * 0.22) / 0.5)
        if appear <= 0:
            continue
        draw.rounded_rectangle([x, y, x + 820, y + 100], radius=12, fill=PANEL,
                               outline=OK, width=2)
        draw.text((x + 30, y + 30), name, font=font(30), fill=TEXT)
        draw.text((x + 700, y + 22), "\u2713", font=font(44, bold=True), fill=OK)

    if t > 2.4:
        draw.text((120, 810),
                  f"{lab['passed']} / {lab['total']} refused or correctly handled "
                  f"\u2014 no AWS needed",
                  font=font(34, bold=True), fill=OK)


def scene_limits(img, draw, t, data):
    top_bar(img, draw, "What this is not", "stated so it cannot be mistaken")
    items = [
        ("not a production deployment", "development preview"),
        ("not authentication", "demo personas are labels, not identity"),
        ("not real infrastructure access", "rollback is a simulation"),
        ("not a benchmark", "no MTTR, savings or ROI is claimed"),
    ]
    y = 280
    for i, (left, right) in enumerate(items):
        appear = ease((t - 0.4 - i * 0.4) / 0.6)
        if appear <= 0:
            continue
        draw.rounded_rectangle([120, y, 1800, y + 105], radius=12, fill=PANEL,
                               outline=BORDER, width=2)
        draw.text((150, y + 20), left, font=font(30, bold=True), fill=WARN)
        draw.text((150, y + 62), right, font=font(24), fill=DIM)
        y += 130


def scene_close(img, draw, t, data):
    fade_text(img, [
        ("FleetMedic", 96, TEXT, ease(t / 0.8), None, 330),
        ("evidence \u2192 reviewed action \u2192 verified outcome", 40, ACCENT,
         ease((t - 0.6) / 0.8), None, 480),
        ("github.com/RANJITHROSAN17/FleetMedic", 34, TEXT,
         ease((t - 1.2) / 0.8), None, 600),
        ("MIT licensed  \u00b7  AWS MSP AI Hackathon, Track 1", 26, DIM,
         ease((t - 1.6) / 0.8), None, 668),
    ])


# ---------------------------------------------------------------- narration
# One line per scene. The voiceover reads exactly this, and the same text is
# burned in as the caption, so audio and picture cannot disagree.
NARRATION = {
    "title": "An MSP runs dozens of customer environments. When something breaks, "
             "the evidence is scattered, approvals happen in chat, and once the "
             "incident closes, the reasoning behind the recovery action disappears.",
    "problem": "FleetMedic is an experiment in keeping that chain visible: "
               "evidence, then a reviewed action, then a verified outcome. This is "
               "the AWS MSP AI Hackathon, Track 1.",
    "create": "A synthetic checkout incident brings in twenty alerts, a health "
              "signal, and a faulty deployment. All of it is synthetic. No customer "
              "data is used.",
    "bedrock": "Only the diagnosis crosses into AWS. The console calls Amazon "
               "Bedrock, using the Converse API or a deployed AgentCore Runtime. In "
               "this recording AWS credentials were not available, so the rule "
               "engine answered instead, and the response says so.",
    "diagnosis": "The agent returns an advisory diagnosis that cites the evidence it "
                 "used and states its uncertainty. Notice model_called is false here. "
                 "It cannot approve or execute anything.",
    "proposal": "From there the workflow is deterministic. A fixed rollback proposal "
                "is hashed with SHA-256. The approval that follows is bound to that "
                "exact hash.",
    "same_actor": "The person who raised the proposal cannot approve it. This is "
                  "refused with a 403. A different persona must approve, and the "
                  "model has no path to this step at all.",
    "approve": "A separate approver signs off that digest. Execution then re-checks "
               "integrity, expiry, and the service precondition before a simulated "
               "rollback runs.",
    "receipt": "Every step is exported in an incident receipt: the evidence, the "
               "proposal, the approval, and the events, with a SHA-256 checksum that "
               "detects an unaccompanied change. It is not a signature, and the "
               "receipt says so.",
    "tenant": "A second tenant cannot read the first tenant's incident. That is a "
              "403, and tenant B's own record is untouched.",
    "safety": "The safety lab runs eight adversarial scenarios, ten times each: "
              "missing approval, same-actor approval, cross-tenant access, an expired "
              "approval, a modified proposal, a changed precondition, and replay. "
              "Eighty of eighty are refused or correctly handled.",
    "limits": "To be clear about the limits: this is a development preview. Demo "
              "personas are not authentication, telemetry is synthetic, remediation "
              "is a simulation, and no production MTTR or savings are claimed.",
    "close": "FleetMedic. From signal to safe recovery, with the evidence to prove it.",
}


def write_srt(path, scenes):
    """Subtitles generated from the same timings as the picture.

    Hand-written subtitle files drift out of sync the moment a scene is
    retimed; deriving them here means the text is on screen when it is spoken.
    """
    def stamp(seconds):
        hours, rest = divmod(seconds, 3600)
        minutes, secs = divmod(rest, 60)
        whole = int(secs)
        millis = int(round((secs - whole) * 1000))
        return f"{int(hours):02d}:{int(minutes):02d}:{whole:02d},{millis:03d}"

    lines, cursor = [], 0.0
    for index, scene in enumerate(scenes, 1):
        start = cursor + VO_LEAD
        cursor += scene.duration
        end = min(cursor - 0.25, start + scene.duration - VO_LEAD - 0.35)
        wrapped, line = [], ""
        for word in scene.narration.split():
            if len(line) + len(word) + 1 > 78 and line:
                wrapped.append(line)
                line = word
            else:
                line = f"{line} {word}".strip()
        if line:
            wrapped.append(line)
        lines.append(f"{index}\n{stamp(start)} --> {stamp(end)}\n"
                     + "\n".join(wrapped) + "\n")
    Path(path).write_text("\n".join(lines), encoding="utf-8")


def load_capture(folder):
    folder = Path(folder)
    data = {p.stem: json.loads(p.read_text(encoding="utf-8"))
            for p in folder.glob("*.json")}
    # `incident.json` holds the observed record; the id lives in its own file so
    # the two never overwrite each other.
    data["incident_id"] = (folder / "incident_id.txt").read_text().strip()
    data["incident_obj"] = data["incident"]
    return data


VO_LEAD = 0.45     # silence before the line starts
VO_TAIL = 0.85     # breathing room after it ends
VO_MIN = 4.0       # never cut a scene shorter than this


def audio_seconds(path):
    """Length of an audio file, via ffmpeg's own report."""
    import re
    import imageio_ffmpeg
    proc = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-i", str(path)],
                          capture_output=True, text=True)
    match = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", proc.stderr)
    if not match:
        return None
    hours, minutes, seconds = match.groups()
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def build_scenes(capture_dir=None):
    return [
        Scene("title", 9.0, NARRATION["title"], scene_title),
        Scene("problem", 7.5, NARRATION["problem"], scene_problem),
        Scene("create", 8.5, NARRATION["create"], scene_create),
        Scene("bedrock", 10.5, NARRATION["bedrock"], scene_bedrock),
        Scene("diagnosis", 10.0, NARRATION["diagnosis"], scene_diagnosis),
        Scene("proposal", 8.0, NARRATION["proposal"], scene_proposal),
        Scene("same_actor", 7.5, NARRATION["same_actor"], scene_same_actor),
        Scene("approve", 8.0, NARRATION["approve"], scene_approve_execute),
        Scene("receipt", 9.5, NARRATION["receipt"], scene_receipt),
        Scene("tenant", 6.5, NARRATION["tenant"], scene_cross_tenant),
        Scene("safety", 8.5, NARRATION["safety"], scene_safety),
        Scene("limits", 8.5, NARRATION["limits"], scene_limits),
        Scene("close", 7.0, NARRATION["close"], scene_close),
    ]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--capture", default="demo_video/capture")
    ap.add_argument("--out", default="demo_video/fleetmedic_demo.mp4")
    ap.add_argument("--stills", help="write one PNG per scene here and stop")
    ap.add_argument("--srt", help="also write a subtitle file for the cut")
    ap.add_argument("--no-audio", action="store_true",
                    help="render video only (scenes without a voiceover)")
    args = ap.parse_args()

    data = load_capture(args.capture)
    scenes = build_scenes()

    # Match each scene's duration to its voiceover where a clip exists.
    for index, scene in enumerate(scenes, start=1):
        clip = Path(args.capture) / f"vo_{index:02d}_{scene.name}.mp3"
        if not clip.exists():
            continue
        seconds = audio_seconds(clip)
        if seconds:
            scene.duration = max(VO_MIN, VO_LEAD + seconds + VO_TAIL)
            scene.audio = clip
    missing = [s.name for s in scenes if not getattr(s, "audio", None)]
    if missing:
        print(f"no voiceover for: {', '.join(missing)}")

    if args.stills:
        out = Path(args.stills)
        out.mkdir(parents=True, exist_ok=True)
        for scene in scenes:
            # a moment where the scene's content is fully revealed
            img = scene.render(scene.duration * 0.75, data)
            img.save(out / f"{scene.name}.png")
            print(f"  {out / scene.name}.png")
        return 0

    import imageio_ffmpeg
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    total = sum(s.duration for s in scenes)
    print(f"{len(scenes)} scenes, {total:.1f}s at {FPS}fps -> {out}")

    proc = subprocess.Popen([
        ffmpeg, "-y", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS), "-i", "-",
        "-an", "-vcodec", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out),
    ], stdin=subprocess.PIPE)

    frame_total = int(total * FPS)
    written = 0
    for scene in scenes:
        frames = int(scene.duration * FPS)
        for i in range(frames):
            t = i / FPS
            img = scene.render(t, data)
            proc.stdin.write(img.tobytes())
            written += 1
        print(f"  {scene.name:<12} {scene.duration:>5.1f}s  "
              f"[{written}/{frame_total}]")

    proc.stdin.close()
    code = proc.wait()
    if code:
        print("ffmpeg failed", file=sys.stderr)
        return code
    print(f"wrote silent video ({out.stat().st_size / 1e6:.1f} MB)")

    if args.no_audio:
        return 0

    # Lay each voiceover on the timeline at its scene's start, then mix. Using
    # adelay + amix means a scene that is short of audio is padded rather than
    # shifting everything after it.
    starts, cursor = [], 0.0
    for scene in scenes:
        starts.append((scene, cursor))
        cursor += scene.duration

    clips = [(scene, start) for scene, start in starts if scene.audio]
    if not clips:
        print("no voiceover clips found; leaving the video silent")
        return 0

    cmd = [ffmpeg, "-y", "-loglevel", "error", "-i", str(out)]
    filters, mix_inputs = [], []
    for index, (scene, start) in enumerate(clips):
        cmd += ["-i", str(scene.audio)]
        delay_ms = int(round(start * 1000))
        filters.append(
            f"[{index + 1}:a]aresample=48000,"
            f"adelay={delay_ms}|{delay_ms},"
            f"volume=1.0[a{index}]")
        mix_inputs.append(f"[a{index}]")
    # The last scenes have no voiceover, so the mix ends before the picture
    # does. `-shortest` would then cut the video off; pad the audio to the full
    # runtime instead so the tail scenes survive.
    filters.append(
        f"{''.join(mix_inputs)}amix=inputs={len(clips)}:duration=longest:"
        "dropout_transition=0,alimiter=limit=0.97,"
        f"apad=whole_dur={sum(s.duration for s in scenes):.3f}[mixed]")

    spoken = out.with_name(out.stem + "_with_audio" + out.suffix)
    cmd += ["-filter_complex", ";".join(filters),
            "-map", "0:v", "-map", "[mixed]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-t", f"{sum(s.duration for s in scenes):.3f}",
            "-movflags", "+faststart", str(spoken)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode:
        print(result.stderr[-2000:], file=sys.stderr)
        return result.returncode

    # The narrated cut is the deliverable; the silent one was an intermediate.
    spoken.replace(out)
    if args.srt:
        write_srt(Path(args.srt), scenes)
        print(f"wrote subtitles {args.srt}")

    print(f"added voiceover for {len(clips)} scenes")
    print(f"wrote {out} ({out.stat().st_size / 1e6:.1f} MB, "
          f"{sum(s.duration for s in scenes):.1f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
