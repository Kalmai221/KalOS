#!/usr/bin/env bash
# Makes the files of one KalOS update release: the kalos-system package (KalOS's own files), the
# AUR packages, a pacman repository holding them, and release.json. Run as root in an Arch container.
# .github/workflows/release.yml publishes the result when VERSION changes; installed systems read it
# (usr/lib/kalos/update/).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$ROOT/config.env"
OUT="${OUT:-$ROOT/out/update}"
SNAP="$(tr -d '[:space:]' < "$ROOT/snapshot.date")"

die() { echo "error: $*" >&2; exit 1; }
retry() { local i; for i in {1..8}; do "$@" && return 0; echo "==> attempt $i failed, retrying"; sleep 15; done; return 1; }

[[ $EUID -eq 0 ]] || die "run as root (inside an Arch container)"
[[ $SNAP =~ ^[0-9]{4}/[0-9]{2}/[0-9]{2}$ ]] || die "snapshot.date must look like YYYY/MM/DD"
# A new folder every time, so nothing old needs clearing away.
[[ ! -e $OUT || -z "$(ls -A "$OUT")" ]] || die "$OUT is not empty; move it away or set OUT to a new folder"

echo "==> Pinning to Arch snapshot $SNAP"
echo "Server = https://archive.archlinux.org/repos/$SNAP/\$repo/os/\$arch" > /etc/pacman.d/mirrorlist
retry pacman -Syyuu --noconfirm
retry pacman -S --noconfirm --needed base-devel git sudo rsync python

WORK="$(mktemp -d /tmp/kalos-update.XXXXXX)"
chmod 755 "$WORK"
mkdir -p "$WORK/kalos-system/files" "$WORK/aur" "$OUT"
id builder &>/dev/null || useradd -m builder
echo 'builder ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/builder
chmod 440 /etc/sudoers.d/builder

# KalOS's own files. Left out: what belongs only on the live system (the installer removes these,
# see engine.clean()) and files an installed system owns itself.
FILES="$WORK/kalos-system/files"
rsync -r --exclude=__pycache__ \
  --exclude=/etc/hostname --exclude=/etc/sudoers.d --exclude=/etc/sddm.conf.d/10-live.conf \
  --exclude=/etc/sysusers.d/liveuser.conf --exclude=/etc/tmpfiles.d/liveuser.conf \
  --exclude=/etc/skel/Desktop/org.kalos.install.desktop \
  --exclude=/etc/skel/.config/autostart/org.kalos.welcome.desktop \
  --exclude=/usr/share/applications/org.kalos.install.desktop --exclude=/usr/lib/kalos/install \
  "$ROOT/overlay/airootfs/" "$FILES/"
python "$ROOT/scripts/release-info.py" "$ROOT" "$FILES/usr/share/kalos"
# One-off steps for systems updating past a version (migrations/README.md). All of them ship, so
# that a system several releases behind runs each one.
mkdir -p "$FILES/usr/share/kalos/migrations"
for script in "$ROOT"/migrations/*.sh; do
  [[ -e $script ]] || continue
  bash -n "$script" || die "$script has a syntax error"
  sed 's/$//' "$script" > "$FILES/usr/share/kalos/migrations/$(basename "$script")"
done
find "$FILES" -type d -exec chmod 755 {} +
find "$FILES" -type f -exec chmod 644 {} +
chmod 755 "$FILES"/usr/local/bin/*

cat > "$WORK/kalos-system/PKGBUILD" <<EOF
pkgname=kalos-system
pkgver=$VERSION
pkgrel=1
pkgdesc="$DISTRO_NAME's desktop, apps and settings"
arch=(any)
url="https://github.com/Kalmai221/KalOS"
license=(custom)
options=(!strip !debug)
backup=(etc/xdg/kdeglobals etc/xdg/mimeapps.list etc/sddm.conf.d/20-kalos.conf)
package() {
  cp -r --preserve=mode "\$startdir/files/." "\$pkgdir/"
}
EOF
chown -R builder "$WORK" "$OUT"
sudo -u builder bash -c 'cd "$1" && PKGDEST="$2" makepkg --nodeps --noconfirm' _ "$WORK/kalos-system" "$OUT"

# The same AUR packages as the ISO, rebuilt against this snapshot.
while read -r pkg commit; do
  echo "--> $pkg ${commit:-}"
  sudo -u builder bash -euo pipefail -c '
    cd "$4"
    git clone --quiet "https://aur.archlinux.org/$1.git" && cd "$1"
    [[ -z $2 ]] || git checkout --quiet "$2"
    PKGDEST="$3" makepkg -s --noconfirm --needed
  ' _ "$pkg" "${commit:-}" "$OUT" "$WORK/aur"
done < <(sed -e 's/#.*//' -e 's/[[:space:]]*$//' "$ROOT/packages/aur.txt" | awk 'NF')

cd "$OUT"
packages=()
for file in *.pkg.tar.zst; do [[ $file == *-debug-* ]] || packages+=("$file"); done
repo-add -q "$REPO_NAME.db.tar.gz" "${packages[@]}"
# Release downloads cannot be links: make the names pacman asks for real files.
for name in db files; do
  cp --remove-destination "$(readlink -f "$REPO_NAME.$name")" "$REPO_NAME.$name"
done
python "$ROOT/scripts/release-info.py" "$ROOT" "$OUT"
ls -lh "$OUT"
