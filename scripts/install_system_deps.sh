#!/usr/bin/env bash
# Install the non-Python dependencies cadqa needs:
#   - PrusaSlicer CLI (prusa-slicer)  slicing checks
#   - CalculiX (ccx)                  FEA checks
#   - gmsh runtime libraries          meshing (Debian/Ubuntu)
#   - poppler-utils                   PDF page rendering
# Safe to run more than once: packages already installed are skipped.
set -euo pipefail

APT_PACKAGES=(prusa-slicer calculix-ccx libglu1-mesa libxcursor1 libxinerama1 libxft2 poppler-utils)

say() { printf '[cadqa] %s\n' "$*"; }

windows_help() {
  cat <<'TXT'
[cadqa] Windows detected. This script does not install anything on Windows.
  1. Python deps:   pip install "cadqa @ git+https://github.com/bully911210/cadqa@v0.1.0"
  2. PrusaSlicer:   install from https://www.prusa3d.com/page/prusaslicer_424/
                    (or: winget install --id Prusa3D.PrusaSlicer) and add the folder
                    holding prusa-slicer-console.exe to PATH.
  3. CalculiX ccx:  install a Windows build (e.g. from https://www.calculix.de or the
                    bConverged / FreeCAD bundles) and put ccx.exe on PATH.
  4. Recommended:   run cadqa inside WSL2 (Ubuntu) and use this script there.
  Check with:       cadqa env
TXT
}

macos_help() {
  cat <<'TXT'
[cadqa] macOS detected. This script does not install anything on macOS.
  1. Python deps:   pip install "cadqa @ git+https://github.com/bully911210/cadqa@v0.1.0"
  2. PrusaSlicer:   brew install --cask prusaslicer
                    then link the CLI, e.g.
                    ln -s /Applications/PrusaSlicer.app/Contents/MacOS/PrusaSlicer /usr/local/bin/prusa-slicer
  3. CalculiX ccx:  brew install calculix-ccx   (if unavailable: conda install -c conda-forge calculix)
  4. PDF render:    brew install poppler
  Check with:       cadqa env
TXT
}

case "$(uname -s 2>/dev/null || echo unknown)" in
  Linux) ;;
  Darwin) macos_help; exit 0 ;;
  MINGW*|MSYS*|CYGWIN*|Windows_NT) windows_help; exit 0 ;;
  *) say "Unrecognised OS '$(uname -s 2>/dev/null)'. Install prusa-slicer and ccx manually, then run: cadqa env"; exit 0 ;;
esac

if ! command -v apt-get >/dev/null 2>&1; then
  say "This Linux system has no apt-get. Install these with your package manager:"
  say "  PrusaSlicer (prusa-slicer), CalculiX (ccx), poppler-utils, and the GLU/Xcursor/Xinerama/Xft libraries gmsh needs."
  exit 0
fi

SUDO=""
if [ "$(id -u)" -ne 0 ]; then
  if command -v sudo >/dev/null 2>&1; then
    SUDO="sudo"
  else
    say "Not root and sudo is not available. Re-run as root."
    exit 1
  fi
fi

missing=()
for pkg in "${APT_PACKAGES[@]}"; do
  if dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null | grep -q "install ok installed"; then
    say "already installed: $pkg"
  else
    missing+=("$pkg")
  fi
done

if [ "${#missing[@]}" -eq 0 ]; then
  say "All system packages already installed."
else
  say "Installing: ${missing[*]}"
  export DEBIAN_FRONTEND=noninteractive
  $SUDO apt-get update
  # Try all at once; if one package is unavailable on this release, fall back per package.
  if ! $SUDO apt-get install -y --no-install-recommends "${missing[@]}"; then
    failed=()
    for pkg in "${missing[@]}"; do
      $SUDO apt-get install -y --no-install-recommends "$pkg" || failed+=("$pkg")
    done
    if [ "${#failed[@]}" -gt 0 ]; then
      say "Could not install: ${failed[*]}"
      say "prusa-slicer is missing from some Ubuntu/Debian releases; use the AppImage from"
      say "https://github.com/prusa3d/PrusaSlicer/releases or: flatpak install flathub com.prusa3d.PrusaSlicer"
    fi
  fi
fi

for bin in prusa-slicer ccx pdftoppm; do
  if command -v "$bin" >/dev/null 2>&1; then
    say "found on PATH: $bin -> $(command -v "$bin")"
  else
    say "NOT on PATH: $bin"
  fi
done
say "Done. Verify with: cadqa env"
