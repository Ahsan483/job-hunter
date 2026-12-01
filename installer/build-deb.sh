#!/usr/bin/env bash
# Builds the Linux package: build/linux/job-hunter_<version>_all.deb (Ubuntu 22.04+, Debian 12+, Mint, Pop!_OS).
#
#   bash installer/build-deb.sh              (version from bot.py)
#   bash installer/build-deb.sh 2.1.0
#
# Needs Python 3.10+, Node.js 20+ and dpkg-deb. GitHub Actions runs this for every v* tag (.github/workflows/release.yml).
#
# The package needs no PyInstaller: it uses the system's Python 3 and WebKitGTK (apt installs them as
# dependencies) and carries pywebview, which is pure Python, in /opt/job-hunter/lib.
# Install:  sudo apt install ./job-hunter_<version>_all.deb    (or double-click it in the App Center)
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
app_version="$(sed -n 's/^VERSION = "\(.*\)".*/\1/p' "$root/bot.py")"
version="${1:-$app_version}"
if [ "$version" != "0.0.0" ] && [ "$version" != "$app_version" ]; then
  echo "Version $version does not match VERSION = \"$app_version\" in bot.py. Update bot.py first." >&2
  exit 1
fi

# The window: the React page in ui/, built to ui/dist.
if [ "${SKIP_UI_BUILD:-}" != "1" ]; then
  (cd "$root/ui" && npm ci --no-audit --no-fund && npm run build)
fi

out="$root/build/linux"
pkg="$out/job-hunter_${version}_all"
rm -rf "$pkg"
opt="$pkg/opt/job-hunter"
mkdir -p "$opt/ui" "$pkg/DEBIAN" "$pkg/usr/bin" "$pkg/usr/share/applications" \
         "$pkg/usr/share/icons/hicolor/256x256/apps" "$pkg/usr/share/doc/job-hunter"

cp "$root"/{bot,backend,cv,osutil,webapp,jobhunter,selftest}.py "$opt/"
cp -r "$root/ui/dist" "$opt/ui/dist"
cp "$root/ui/public/icon.png" "$opt/icon.png"
cp "$root/ui/public/icon.png" "$pkg/usr/share/icons/hicolor/256x256/apps/job-hunter.png"
cp "$root/LICENSE" "$pkg/usr/share/doc/job-hunter/copyright"
# pywebview and its small pure-Python helpers. Its GTK back end uses the system's python3-gi (PyGObject).
python3 -m pip install --disable-pip-version-check --quiet --no-deps --no-compile --target "$opt/lib" \
  "pywebview==6.2.1" "proxy_tools==0.1.0" "bottle==0.13.4" "typing_extensions==4.15.0"
rm -rf "$opt/lib"/*.dist-info/RECORD "$opt/lib/bin"

cat > "$pkg/usr/bin/job-hunter" <<'EOF'
#!/bin/sh
# Job Hunter keeps your keys, profile, CVs and tracker in ~/.local/share/job-hunter.
export JOBHUNTER_HOME="${JOBHUNTER_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/job-hunter}"
export JOBHUNTER_INSTALLED=1
exec /usr/bin/python3 -I /opt/job-hunter/jobhunter.py "$@"
EOF
chmod 755 "$pkg/usr/bin/job-hunter"

cat > "$pkg/usr/share/applications/job-hunter.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Job Hunter
GenericName=Remote job search
Comment=Find remote jobs and make tailored CVs with free Gemini AI
Exec=job-hunter
Icon=job-hunter
Terminal=false
Categories=Office;Network;
Keywords=jobs;cv;resume;remote;career;
StartupWMClass=Job Hunter
EOF

size_kb="$(du -sk "$pkg" | cut -f1)"
cat > "$pkg/DEBIAN/control" <<EOF
Package: job-hunter
Version: $version
Section: utils
Priority: optional
Architecture: all
Installed-Size: $size_kb
Depends: python3 (>= 3.10), python3-gi, python3-gi-cairo, gir1.2-gtk-3.0, gir1.2-webkit2-4.1 | gir1.2-webkit2-4.0
Suggests: chromium | google-chrome-stable
Maintainer: Code Projects Official <https://github.com/Ahsan483/job-hunter/issues>
Homepage: https://www.codeprojectsofficial.com/tools/job-hunter
Description: Free AI remote job search bot with tailored CVs
 Searches 19 job sites and 150+ company career pages at once, filters by your
 keywords, country and work type, finds the application email and uses Google
 Gemini (free tier) to write a tailored CV, cover letter and email for each
 job. It never sends anything on its own.
 .
 Making PDF CVs needs Google Chrome or Chromium.
EOF

cat > "$pkg/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then update-desktop-database -q /usr/share/applications || true; fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then gtk-update-icon-cache -q -t /usr/share/icons/hicolor || true; fi
EOF
chmod 755 "$pkg/DEBIAN/postinst"

find "$pkg" -type d -exec chmod 755 {} +
find "$opt" -type f -exec chmod 644 {} +
dpkg-deb --build --root-owner-group "$pkg" "$out/job-hunter_${version}_all.deb" >/dev/null
rm -rf "$pkg"
echo "Done: $out/job-hunter_${version}_all.deb"
