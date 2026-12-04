import argparse
import json
import re
import sys
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--leg", required=True)
parser.add_argument("--dir", required=True)
parser.add_argument("--expect", required=True, choices=["hang", "complete", "complete-immediately"])
parser.add_argument("--api", required=True)
parser.add_argument("--scale", required=True)
parser.add_argument("--ticker", required=True, choices=["stock", "fixed"])
args = parser.parse_args()

folder = Path(args.dir)


def read(name):
    path = folder / name
    return path.read_text(errors="replace") if path.exists() else ""


repro = read("repro.txt")
values = {key: value.strip() for key, value in re.findall(r"RESULT (\w+)=(.*)", repro)}
adb_scale = read("scale.txt").strip()
adb_sdk = read("sdk.txt").strip()

checks = []


def check(name, expected, observed, passed):
    checks.append({"check": name, "expected": expected, "observed": observed, "passed": bool(passed)})


def number(key):
    try:
        return float(values.get(key, ""))
    except ValueError:
        return None


check("app ran to the end", "completed=True and DONE marker", f"completed={values.get('completed')}, DONE={' DONE' in repro}",
      values.get("completed") == "True" and " DONE" in repro)
check("emulator API level", args.api, f"adb={adb_sdk}, app={values.get('sdk')}", adb_sdk == args.api and values.get("sdk") == args.api)
check("animator_duration_scale seen by the app", args.scale, values.get("animatorDurationScale"), number("animatorDurationScale") == float(args.scale))
check("ticker type", "DurationScaleAwareTicker" if args.ticker == "fixed" else "PlatformTicker", values.get("tickerType"),
      values.get("tickerType") == ("DurationScaleAwareTicker" if args.ticker == "fixed" else "PlatformTicker"))

fade = values.get("fade")
milliseconds = number("fadeMilliseconds")
opacity = number("opacityAfterFade")
system_enabled = values.get("tickerSystemEnabled")
animate = values.get("animate")
animate_milliseconds = number("animateMilliseconds")
ticker_running = values.get("tickerRunningAfterFade")

if args.expect == "hang":
    check("ticker SystemEnabled (stock ticker ignores the scale below API 26)", "True", system_enabled, system_enabled == "True")
    check("await label.FadeToAsync(0, 250) with a 10 s timeout", "HUNG (the bug)", fade, fade == "HUNG")
    check("opacity after the timeout (animation never reached its end value)", "greater than 0", values.get("opacityAfterFade"), opacity is not None and opacity > 0)
    check("ticker IsRunning after the timeout (ticker stopped while the fade is pending)", "False", ticker_running, ticker_running == "False")
    check("label.Animate(..., finished) with a 10 s timeout (Commit path)", "HUNG (the bug)", animate, animate == "HUNG")
elif args.expect == "complete":
    check("ticker SystemEnabled", "True", system_enabled, system_enabled == "True")
    check("await label.FadeToAsync(0, 250)", "COMPLETED", fade, fade == "COMPLETED")
    check("fade duration (ms)", "150 to 3000", values.get("fadeMilliseconds"), milliseconds is not None and 150 <= milliseconds <= 3000)
    check("opacity after the fade", "0", values.get("opacityAfterFade"), opacity == 0)
    check("label.Animate(..., finished) (Commit path)", "COMPLETED", animate, animate == "COMPLETED")
    check("animate duration (ms)", "150 to 3000", values.get("animateMilliseconds"), animate_milliseconds is not None and 150 <= animate_milliseconds <= 3000)
else:
    check("ticker SystemEnabled (the ticker reads the scale)", "False", system_enabled, system_enabled == "False")
    check("await label.FadeToAsync(0, 250)", "COMPLETED", fade, fade == "COMPLETED")
    check("fade duration (ms), animation skipped", "below 150", values.get("fadeMilliseconds"), milliseconds is not None and milliseconds < 150)
    check("opacity after the fade", "0", values.get("opacityAfterFade"), opacity == 0)
    check("label.Animate(..., finished) (Commit path)", "COMPLETED", animate, animate == "COMPLETED")
    check("animate duration (ms), animation skipped", "below 150", values.get("animateMilliseconds"), animate_milliseconds is not None and animate_milliseconds < 150)

(folder / "results.json").write_text(json.dumps({"leg": args.leg, "values": values, "checks": checks}, indent=2))

rows = ["| Check | Expected | Observed | Result |", "| --- | --- | --- | --- |"]
for item in checks:
    rows.append(f"| {item['check']} | {item['expected']} | {item['observed']} | {'PASS' if item['passed'] else 'FAIL'} |")
summary = f"### Leg `{args.leg}` (API {args.api}, animator_duration_scale {args.scale}, {args.ticker} ticker)\n\n" + "\n".join(rows) + "\n"
(folder / "summary.md").write_text(summary)
print(summary)
sys.exit(0 if all(item["passed"] for item in checks) else 1)
