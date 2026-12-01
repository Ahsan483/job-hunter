#!/usr/bin/env bash
# Installs JobHunter.apk on a running emulator, opens it, and checks that the window came up with the Python
# engine behind it (the page shows "Starting Job Hunter..." until the engine answers). Used by release.yml.
set -u
apk="$1"
pkg=com.codeprojects.jobhunter
fail() { echo "::error title=Android smoke test::$1"; adb logcat -d | grep -E "python|chromium|AndroidRuntime|$pkg" | tail -60; exit 1; }

adb install -r "$apk" || fail "adb install failed"
adb logcat -c
adb shell am start -W -n "$pkg/.MainActivity" || fail "the app did not start"

seen=""
for i in $(seq 1 45); do
  sleep 4
  adb shell pidof "$pkg" >/dev/null || fail "the app closed (crashed) after $((i * 4)) s"
  adb shell uiautomator dump /sdcard/ui.xml >/dev/null 2>&1
  seen=$(adb shell cat /sdcard/ui.xml 2>/dev/null | grep -oE '(text|content-desc)="[^"]+"' | sed 's/^[a-z-]*="//; s/"$//' | sort -u | tr '\n' '|')
  # First start opens "Connect your accounts" (Gemini key) over the window; either screen means the engine answered.
  if echo "$seen" | grep -qE "Find jobs|Gemini" && ! echo "$seen" | grep -q "Starting Job Hunter"; then
    echo "::notice title=Android smoke test::The window opened and the engine answered. On screen: ${seen:0:600}"
    adb exec-out screencap -p > android-screen.png
    adb logcat -d | grep -iE "Traceback|FATAL" && fail "an error was logged while starting"
    exit 0
  fi
done
fail "the window did not finish loading in 3 minutes. On screen: ${seen:0:600}"
