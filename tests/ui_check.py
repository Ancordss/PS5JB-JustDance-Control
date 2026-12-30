#!/usr/bin/env python3
"""Static regression checks for the embedded smartphone UI (reads HTML on stdin)."""

import re
import sys

html = sys.stdin.read()
errors = []


def must(needle, what=None):
    if needle not in html:
        errors.append(f"missing {what or needle!r}")


def must_re(pattern, what):
    if not re.search(pattern, html, re.S):
        errors.append(f"missing pattern {what}: {pattern}")


# Onboarding -> main flow, settings, help, calibration
for element_id in (
    "viewOnboard", "viewMain", "step1", "step2", "onbNext", "onbStart", "onbSkip",
    "bdg", "st", "bstart", "bDance", "lockMsg", "controls", "bmv",
    "bl1", "br1", "bsel", "bopt", "sens", "vx", "vy", "vz", "rv",
    "btnHelp", "btnSettings", "sheetSettings", "sheetHelp", "calMsg", "helpBody",
):
    if f"id='{element_id}'" not in html and f'id="{element_id}"' not in html:
        errors.append(f"missing id {element_id}")

# Critical D-pad / button mappings (D-pad left/right must not be swapped)
mappings = [
    ("Up", "16", "0", "dpad"),
    ("Left", "128", "0", "dpad"),
    ("Right", "32", "0", "dpad"),
    ("Down", "64", "0", "dpad"),
]
for label, pad, mv, snd in mappings:
    must(
        f"data-pad='{pad}' data-mv='{mv}' data-snd='{snd}' aria-label='{label}'",
        f"{label} mapping pad={pad}",
    )
must("data-pad='0' data-mv='6' data-snd='move'", "MOVE+T mapping")
must("data-pad='16384' data-mv='68' data-snd='confirm'", "OK/Cross mapping")
must("data-pad='8192' data-mv='32'", "Circle mapping")
must("data-pad='4096' data-mv='16'", "Triangle mapping")
must("data-pad='32768' data-mv='128'", "Square mapping")
must("data-pad='1024' data-mv='4'", "L1 mapping")
must("data-pad='2048' data-mv='4'", "R1 mapping")
must("data-pad='1' data-mv='1'", "SELECT mapping")
must("data-pad='8' data-mv='8'", "START mapping")

# Colourful circular wheel + face pills + remote-style pill rows
for cls in ("dial", "dial-btn", "dial-ok", "dial-grid", "face-pill", "top-pills", "bottom-pills"):
    must(cls, f"class {cls}")
must("border-radius:50%", "circular dial style")
must("radial-gradient(circle at 32% 24%", "colourful dial gradient")

# Dancing mode locks controls, header/help/settings, sensor button and sensitivity
for needle in (
    "body.dancing .pad-zone .btn",
    "body.dancing .hdr .icon-btn",
    "body.dancing .sensor-bar .btn-start",
    "body.dancing .tweak-card input",
    "if(dancing)return;initAudio();$('sheetSettings').classList.remove('hidden');",
    "if(dancing)return;initAudio();$('sheetSettings').classList.add('hidden');",
    "function startSensors(){if(dancing)return;",
):
    must(needle)

# Calibration
for needle in ("function calibrateNow(){", "function calVec(v){", "let cal=[1,0,0,0,1,0,0,0,1]"):
    must(needle)

# PWA
must("<link rel='manifest' href='/manifest.webmanifest'>")
must("<link rel='apple-touch-icon' sizes='180x180' href='/apple-touch-icon.png'>")
must("<link rel='icon' type='image/png' href='/icon-192.png'>")
must("apple-mobile-web-app-capable")
must("apple-mobile-web-app-status-bar-style")
must("apple-mobile-web-app-title")
must("theme-color' content='#160733'")

# Three languages and translation hook
for lang in ("es:{", "en:{", "pt:{"):
    must(lang, f"I18N {lang}")
must("applyLang();", "applyLang init hook")
for key in ("cal:", "calBtn:", "helpSteps:["):
    must(key)

# Rebranding guard: no "Just Dance" name in the served UI
if "just dance" in html.lower():
    errors.append("UI must not contain 'Just Dance' branding")

if errors:
    print("ui_check: FAIL", file=sys.stderr)
    for e in errors:
        print(" -", e, file=sys.stderr)
    sys.exit(1)
print("ui_check: ok")
