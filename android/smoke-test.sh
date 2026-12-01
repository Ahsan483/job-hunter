#!/usr/bin/env bash
# Installs JobHunter.apk on a running emulator and checks it really works. Used by release.yml.
#  1. The window opens and the Python engine answers (the page shows "Starting Job Hunter..." until it does).
#  2. The app's self test: a PDF CV and cover letter (printed by the phone's WebView) and a real job search.
set -u
apk="$1"
pkg=com.codeprojects.jobhunter
fail() { echo "::error title=Android test::$1"; adb logcat -d | grep -E "python|chromium|AndroidRuntime|JHSELFTEST|$pkg" | tail -60; exit 1; }

adb install -r "$apk" || fail "adb install failed"
adb logcat -c
adb shell am start -W -n "$pkg/.MainActivity" || fail "the app did not start"

seen=""
ok=""
for i in $(seq 1 45); do
  sleep 4
  adb shell pidof "$pkg" >/dev/null || fail "the app closed (crashed) after $((i * 4)) s"
  adb shell uiautomator dump /sdcard/ui.xml >/dev/null 2>&1
  seen=$(adb shell cat /sdcard/ui.xml 2>/dev/null | grep -oE '(text|content-desc)="[^"]+"' | sed 's/^[a-z-]*="//; s/"$//' | sort -u | tr '\n' '|')
  # First start opens "Connect your accounts" (Gemini key) over the window; either screen means the engine answered.
  if echo "$seen" | grep -qE "Find jobs|Gemini" && ! echo "$seen" | grep -q "Starting Job Hunter"; then
    ok=1
    break
  fi
done
[ -n "$ok" ] || fail "the window did not finish loading in 3 minutes. On screen: ${seen:0:600}"
echo "::notice title=Android window::The window opened and the engine answered."
adb exec-out screencap -p > android-screen.png
adb logcat -d | grep -E "Traceback|FATAL EXCEPTION" && fail "an error was logged while starting"

# The self test, in a fresh start of the app.
adb shell am force-stop "$pkg"
adb logcat -c
adb shell am start -W -n "$pkg/.MainActivity" --ez selftest true || fail "the app did not start for the self test"
for i in $(seq 1 75); do
  sleep 4
  result=$(adb logcat -d -s JHSELFTEST:I | grep -oE "(PASS|FAIL|SELFTEST).*" )
  if echo "$result" | grep -q "SELFTEST "; then
    echo "$result"
    summary=$(echo "$result" | tr '\n' ';')
    if echo "$result" | grep -q "SELFTEST OK"; then
      echo "::notice title=Android self test::$summary"
      exit 0
    fi
    fail "self test: $summary"
  fi
done
fail "the self test did not finish in 5 minutes"
