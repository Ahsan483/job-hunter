#!/usr/bin/env bash
# Builds the macOS app: build/mac/JobHunter-mac-<arch>.dmg  (arch: arm64 for Apple silicon M1-M4, x86_64 for Intel)
#
#   bash installer/build-mac.sh              (version from bot.py)
#   bash installer/build-mac.sh 2.1.0
#
# Needs macOS 12+, Python 3.10+ and Node.js 20+. GitHub Actions runs this for every v* tag on an Apple silicon
# and an Intel Mac (.github/workflows/release.yml).
#
# The app is not signed with a paid Apple Developer ID, so the first time it opens macOS says it cannot check it:
# open System Settings > Privacy & Security and press "Open Anyway" (once). The README explains this.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
app_version="$(sed -n 's/^VERSION = "\(.*\)".*/\1/p' "$root/bot.py")"
version="${1:-$app_version}"
if [ "$version" != "0.0.0" ] && [ "$version" != "$app_version" ]; then
  echo "Version $version does not match VERSION = \"$app_version\" in bot.py. Update bot.py first." >&2
  exit 1
fi
arch="$(uname -m)"
out="$root/build/mac"
mkdir -p "$out"

if [ "${SKIP_UI_BUILD:-}" != "1" ]; then
  (cd "$root/ui" && npm ci --no-audit --no-fund && npm run build)
fi

# pywebview on macOS uses the system WebKit through PyObjC (installed with it). Pillow turns icon.png into .icns.
python3 -m pip install --disable-pip-version-check --quiet "pyinstaller==6.20.0" "pywebview==6.2.1" "pillow==12.0.0"

python3 -m PyInstaller --noconfirm --clean --windowed --onedir --name JobHunter \
  --osx-bundle-identifier com.codeprojects.jobhunter \
  --icon "$root/ui/public/icon.png" --add-data "$root/ui/dist:ui/dist" \
  --exclude-module tkinter \
  --distpath "$out/dist" --workpath "$out/work" --specpath "$out" \
  "$root/jobhunter.py"

app="$out/dist/JobHunter.app"
plist="$app/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Set :CFBundleDisplayName Job Hunter" "$plist" 2>/dev/null \
  || /usr/libexec/PlistBuddy -c "Add :CFBundleDisplayName string Job Hunter" "$plist"
/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString $version" "$plist"
/usr/libexec/PlistBuddy -c "Add :LSMinimumSystemVersion string 12.0" "$plist" 2>/dev/null || true
/usr/libexec/PlistBuddy -c "Add :NSHighResolutionCapable bool true" "$plist" 2>/dev/null || true
# Free "ad-hoc" signature: Apple silicon will not run an app with no signature at all.
codesign --force --deep --sign - "$app"

# The disk image: drag Job Hunter into Applications.
stage="$out/dmg"
rm -rf "$stage"
mkdir -p "$stage"
cp -R "$app" "$stage/Job Hunter.app"
ln -s /Applications "$stage/Applications"
dmg="$out/JobHunter-mac-$arch.dmg"
rm -f "$dmg"
hdiutil create -volname "Job Hunter" -srcfolder "$stage" -ov -format UDZO "$dmg" >/dev/null
rm -rf "$stage"
echo "Done: $dmg"
