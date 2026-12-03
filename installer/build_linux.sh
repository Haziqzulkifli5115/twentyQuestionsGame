#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PYTHON="${PYTHON:-python3.12}"

if [ ! -x build/venv/bin/python ]; then
  echo "==> Create build environment"
  "$PYTHON" -m venv build/venv
fi
PY=build/venv/bin/python
VERSION="${1:-$("$PY" -c 'import twenty; print(twenty.__version__)')}"
echo "Building Twenty Questions $VERSION for Linux"

echo "==> Install Python packages"
"$PY" -m pip install --upgrade pip
"$PY" -m pip install -r requirements.txt pyinstaller

echo "==> Build the page"
(
  cd frontend
  if [ -f package-lock.json ]; then npm ci; else npm install; fi
  npm run generate
)

echo "==> Bundle the game"
"$PY" -m PyInstaller installer/twenty.spec --noconfirm --clean --distpath build/pyinstaller/dist --workpath build/pyinstaller/work
APP=build/pyinstaller/dist/TwentyQuestions
mkdir -p dist

echo "==> Make the AppImage"
APPDIR=build/AppDir
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/lib"
cp -a "$APP" "$APPDIR/usr/lib/twenty-questions"
install -m 755 installer/linux/AppRun "$APPDIR/AppRun"
cp installer/linux/twenty-questions.desktop "$APPDIR/twenty-questions.desktop"
cp installer/assets/icon.png "$APPDIR/twenty-questions.png"
TOOL=build/appimagetool
if [ ! -x "$TOOL" ]; then
  curl -fsSL -o "$TOOL" https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
  chmod +x "$TOOL"
fi
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "$TOOL" "$APPDIR" "dist/TwentyQuestions-$VERSION.AppImage"

echo "==> Make the .deb"
DEB=build/deb
rm -rf "$DEB"
mkdir -p "$DEB/DEBIAN" "$DEB/opt" "$DEB/usr/bin" "$DEB/usr/share/applications" "$DEB/usr/share/icons/hicolor/256x256/apps"
cp -a "$APP" "$DEB/opt/twenty-questions"
ln -s /opt/twenty-questions/TwentyQuestions "$DEB/usr/bin/twenty-questions"
sed 's|^Exec=.*|Exec=/opt/twenty-questions/TwentyQuestions|' installer/linux/twenty-questions.desktop > "$DEB/usr/share/applications/twenty-questions.desktop"
cp installer/assets/icon.png "$DEB/usr/share/icons/hicolor/256x256/apps/twenty-questions.png"
cat > "$DEB/DEBIAN/control" <<CONTROL
Package: twenty-questions
Version: $VERSION
Section: games
Priority: optional
Architecture: amd64
Maintainer: Twenty Questions <noreply@example.com>
Description: Twenty Questions guessing game
 Face the Oracle and guess the secret in twenty questions.
 Everything is bundled. Bring your own OpenAI API key.
CONTROL
dpkg-deb --build --root-owner-group "$DEB" "dist/twenty-questions_${VERSION}_amd64.deb"

if grep -aqE "sk-[A-Za-z0-9_-]{20,}" dist/*.AppImage dist/*.deb; then
  echo "The installers contain something that looks like an API key." >&2
  exit 1
fi
echo "Done:"
ls -l dist
