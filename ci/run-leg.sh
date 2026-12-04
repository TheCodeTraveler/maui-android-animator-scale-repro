#!/usr/bin/env bash
set -u -o pipefail

leg="${1:?usage: run-leg.sh <leg> <animator-duration-scale>}"
scale="${2:?usage: run-leg.sh <leg> <animator-duration-scale>}"
package="com.example.animatorscalerepro"
out="artifacts/$leg"
mkdir -p "$out"

apk=$(find bin/Release -name "*-Signed.apk" | head -1)
[ -n "$apk" ] || { echo "No signed APK found."; exit 1; }

adb logcat -G 16M
timeout 300 adb install -r "$apk" > "$out/install.txt" 2>&1 || { sleep 10; timeout 300 adb install -r "$apk" > "$out/install.txt" 2>&1; } || { cat "$out/install.txt"; exit 1; }

adb shell settings put global animator_duration_scale "$scale"
echo "adb read-back: animator_duration_scale=$(adb shell settings get global animator_duration_scale | tr -d '\r')" | tee "$out/scale.txt"
adb shell getprop ro.build.version.sdk | tr -d '\r' > "$out/sdk.txt"

adb logcat -c
timeout 60 adb shell monkey -p "$package" -c android.intent.category.LAUNCHER 1 > "$out/am-start.txt" 2>&1

waited=0
done_seen=0
while [ "$waited" -lt 120 ]; do
    adb logcat -d -s AnimatorScaleRepro:I > "$out/poll.txt"
    if grep -q ' DONE' "$out/poll.txt"; then done_seen=1; break; fi
    sleep 3
    waited=$((waited + 3))
done
echo "done_seen=$done_seen after ${waited}s"

adb logcat -d > "$out/logcat.txt"
adb logcat -d -s AnimatorScaleRepro:I > "$out/repro.txt"
adb logcat -d -b crash > "$out/crash.txt"
adb shell am force-stop "$package"
[ "$done_seen" -eq 1 ]
