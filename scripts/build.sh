#!/usr/bin/env bash
# Builds the ISO. Run as root inside an Arch Linux container (see README).
#   1. pin the build environment to the Arch snapshot in snapshot.date
#   2. build AUR packages into a local pacman repo
#   3. start from the stock archiso "releng" profile and inject our changes
#   4. run mkarchiso
#
# VARIANT picks the ISO:
#   live       (default) boots to the KalOS desktop to try; installs by copying itself. No internet needed.
#   offline    boots straight to the installer; installs by copying itself. No internet needed.
#   installer  small: only the installer. It downloads Arch (pinned snapshot) and KalOS (the GitHub
#              release of this VERSION). EMBED_KALOS=1 puts KalOS's own packages on the ISO instead,
#              for test builds of a version that is not released.
#   installer-cli  the same, in text mode: smaller still.
# FAST=1 compresses with zstd instead of xz: several times quicker, a larger ISO. For test builds.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=../config.env
source "$ROOT/config.env"

WORK="${WORK:-/tmp/kalos-work}"
OUT="${OUT:-$ROOT/out}"
SNAP="$(tr -d '[:space:]' < "$ROOT/snapshot.date")"

VARIANT="${VARIANT:-live}"
die() { echo "error: $*" >&2; exit 1; }
case $VARIANT in live|offline|installer|installer-cli) ;; *) die "VARIANT must be live, offline, installer or installer-cli" ;; esac
# Print list entries: strip comments, trailing spaces and blank lines.
read_list() { sed -e 's/#.*//' -e 's/[[:space:]]*$//' "$1" | awk 'NF'; }
# The Arch archive is slow and sometimes stalls: retry (finished downloads stay cached).
retry() { local i; for i in {1..8}; do "$@" && return 0; echo "==> attempt $i failed, retrying"; sleep 15; done; return 1; }
# Fewer parallel downloads, so the archive stalls less.
gentle() { sed -i 's/^#\?ParallelDownloads.*/ParallelDownloads = 2/' "$1"; }

[[ $EUID -eq 0 ]] || die "run as root (inside an Arch container)"
[[ $SNAP =~ ^[0-9]{4}/[0-9]{2}/[0-9]{2}$ ]] || die "snapshot.date must look like YYYY/MM/DD"

# ---------------------------------------------------------------- 1. pin
echo "==> Pinning to Arch snapshot $SNAP"
cat > /etc/pacman.d/mirrorlist <<EOF
Server = https://archive.archlinux.org/repos/$SNAP/\$repo/os/\$arch
EOF
gentle /etc/pacman.conf
retry pacman -Syyuu --noconfirm
retry pacman -S --noconfirm --needed archiso base-devel git sudo rsync grub librsvg inter-font python

rm -rf "$WORK"
mkdir -p "$WORK" "$OUT"
PROFILE="$WORK/profile"
cp -r /usr/share/archiso/configs/releng "$PROFILE"
gentle "$PROFILE/pacman.conf"

# Drop the releng packages listed in packages/remove.txt, and what releng set up for them.
while read -r name _; do
  sed -i "/^${name}\$/d" "$PROFILE/packages.x86_64"
done < <(read_list "$ROOT/packages/remove.txt" | sed 's/#.*//' | awk 'NF')
rm -rf "$PROFILE/airootfs/etc/systemd/system/cloud-init.target.wants"
DOWNLOADS=
[[ $VARIANT == installer* ]] && DOWNLOADS=1
if [[ $DOWNLOADS ]]; then
  # what the installer downloads: everything the other ISOs carry, minus what only an ISO needs
  { sed 's/#.*//' "$PROFILE/packages.x86_64"; read_list "$ROOT/packages/base.txt"; } | awk 'NF && !seen[$1]++ {print $1}' \
    | grep -vxF -f <(read_list "$ROOT/packages/live-only.txt") > "$WORK/install-packages.list"
  # the ISO itself: only the installer
  read_list "$ROOT/packages/installer-iso.txt" > "$PROFILE/packages.x86_64"
  if [[ $VARIANT == installer ]]; then read_list "$ROOT/packages/installer-gui.txt" >> "$PROFILE/packages.x86_64"; fi
fi

# Download the ISO's official packages up front, so a stall doesn't abort mkarchiso.
echo "==> Downloading ISO packages"
mkdir -p "$WORK/db"
if [[ $DOWNLOADS ]]; then
  mapfile -t PKGS < "$PROFILE/packages.x86_64"
else
  mapfile -t PKGS < <({ cat "$PROFILE/packages.x86_64"; read_list "$ROOT/packages/base.txt"; echo cage; } | sed 's/#.*//' | awk 'NF' | sort -u)
fi
retry pacman -Syw --noconfirm --dbpath "$WORK/db" "${PKGS[@]}"

# ---------------------------------------------------------------- 2. AUR
if [[ ! $DOWNLOADS && -n "$(read_list "$ROOT/packages/aur.txt")" ]]; then
  echo "==> Building AUR packages"
  REPO="$WORK/repo"
  mkdir -p "$REPO"
  id builder &>/dev/null || useradd -m builder
  echo 'builder ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/builder
  chmod 440 /etc/sudoers.d/builder
  chown builder "$REPO"

  while read -r pkg commit; do
    echo "--> $pkg ${commit:-}"
    sudo -u builder bash -euo pipefail -c '
      pkg=$1; commit=${2:-}; export PKGDEST=$3
      mkdir -p ~/aur && cd ~/aur && rm -rf "$pkg"
      git clone --quiet "https://aur.archlinux.org/$pkg.git"
      cd "$pkg"
      [[ -z $commit ]] || git checkout --quiet "$commit"
      makepkg -s --noconfirm --needed
    ' _ "$pkg" "${commit:-}" "$REPO"
    rm -f "$REPO"/*-debug-*.pkg.tar.*
    # Install so later AUR packages can depend on earlier ones.
    pacman -U --noconfirm --needed "$REPO"/*.pkg.tar.*
  done < <(read_list "$ROOT/packages/aur.txt")

  repo-add "$REPO/$REPO_NAME.db.tar.gz" "$REPO"/*.pkg.tar.*
  cat >> "$PROFILE/pacman.conf" <<EOF

[$REPO_NAME]
SigLevel = Optional TrustAll
Server = file://$REPO
EOF
fi

# ---------------------------------------------------------------- 3. inject
echo "==> Injecting packages and overlay"
if [[ ! $DOWNLOADS ]]; then
  {
    cat "$PROFILE/packages.x86_64"
    read_list "$ROOT/packages/base.txt"
    read_list "$ROOT/packages/aur.txt" | awk '{print $1}'
    if [[ $VARIANT == offline ]]; then echo cage; fi
  } | awk 'NF && !seen[$0]++' > "$WORK/packages.new"
  mv "$WORK/packages.new" "$PROFILE/packages.x86_64"
fi

# Branding in profiledef and boot menus
SUFFIX="-$VARIANT"
[[ $VARIANT == live ]] && SUFFIX=
sed -i \
  -e "s|^iso_name=.*|iso_name=\"$ISO_NAME$SUFFIX\"|" \
  -e "s|^iso_label=.*|iso_label=\"${ISO_LABEL}_\$(date +%Y%m)\"|" \
  -e "s|^iso_publisher=.*|iso_publisher=\"$ISO_PUBLISHER\"|" \
  -e "s|^iso_application=.*|iso_application=\"$DISTRO_NAME $VARIANT\"|" \
  "$PROFILE/profiledef.sh"
grep -rlI "Arch Linux" "$PROFILE"/{grub,syslinux,efiboot} 2>/dev/null \
  | xargs -r sed -i "s/Arch Linux/$DISTRO_NAME/g"

# Your overlay: mirrors the profile layout (airootfs/, grub/, syslinux/, ...)
if [[ $DOWNLOADS ]]; then
  # of KalOS itself only the installer and what it draws with
  rsync -a --exclude=/airootfs "$ROOT/overlay/" "$PROFILE/"
  (cd "$ROOT/overlay/airootfs" && rsync -aR usr/lib/kalos/install usr/lib/kalos/common \
    usr/share/icons/hicolor/scalable/apps/kalos.svg "$PROFILE/airootfs/")
  install -Dm644 "$WORK/install-packages.list" "$PROFILE/airootfs/usr/share/kalos/install-packages.list"
  # releng gives root the zsh shell, which these ISOs do not carry: without it nothing can log in
  sed -i 's|/usr/bin/zsh|/usr/bin/bash|' "$PROFILE/airootfs/etc/passwd"
else
  rsync -a "$ROOT/overlay/" "$PROFILE/"
fi

# The KalOS boot menu: GRUB with a theme instead of the plain systemd-boot list (overlay/grub/).
sed -i "s/'uefi.systemd-boot'/'uefi.grub'/" "$PROFILE/profiledef.sh"
bash "$ROOT/scripts/make-bootmenu.sh" "$PROFILE" "$ROOT"
sed -i "s/^MENU TITLE .*/MENU TITLE $DISTRO_NAME/" "$PROFILE/syslinux/archiso_head.cfg"

# Room for installing things on the live system: half the memory instead of archiso's 256 MB.
# (Used only as it fills. overlay/grub/grub.cfg has the same for UEFI.)
sed -i '/archisobasedir=/ s/$/ cow_spacesize=50%/' "$PROFILE"/syslinux/*.cfg

# Replace networkd/iwd (stock releng) with NetworkManager, and enable SDDM.
# (Symlinks are created here, not stored in the repo, so Windows checkouts work.)
SYSD="$PROFILE/airootfs/etc/systemd/system"
find "$SYSD" -type l \( -name 'systemd-networkd*' -o -name 'iwd.service' \) -delete
mkdir -p "$SYSD/multi-user.target.wants"
if [[ ! $DOWNLOADS ]]; then
ln -sf /usr/lib/systemd/system/sddm.service "$SYSD/display-manager.service"
fi
ln -sf /usr/lib/systemd/system/NetworkManager.service "$SYSD/multi-user.target.wants/NetworkManager.service"
# Bluetooth and printing, for their pages in KalOS Settings
if [[ ! $DOWNLOADS ]]; then
  ln -sf /usr/lib/systemd/system/bluetooth.service "$SYSD/multi-user.target.wants/bluetooth.service"
  mkdir -p "$SYSD/sockets.target.wants"
  ln -sf /usr/lib/systemd/system/cups.socket "$SYSD/sockets.target.wants/cups.socket"
fi

# Installer and offline ISOs: straight into the installer. The marker also stops the login screen.
if [[ $VARIANT != live ]]; then
  : > "$PROFILE/airootfs/etc/kalos-installer-only"
  service=kalos-installer.service
  [[ $VARIANT == installer-cli ]] && service=kalos-installer-cli.service
  install -Dm644 "$ROOT/installer/$service" "$PROFILE/airootfs/usr/lib/systemd/system/kalos-installer.service"
  ln -sf /usr/lib/systemd/system/kalos-installer.service "$SYSD/multi-user.target.wants/kalos-installer.service"
fi
if [[ $VARIANT == offline ]]; then
  install -Dm644 "$ROOT/installer/sddm-not-here.conf" "$PROFILE/airootfs/etc/systemd/system/sddm.service.d/installer.conf"
fi

# os-release
cat > "$PROFILE/airootfs/etc/os-release" <<EOF
NAME="$DISTRO_NAME"
PRETTY_NAME="$DISTRO_NAME"
ID=$ISO_NAME
ID_LIKE=arch
VERSION="$VERSION"
VERSION_ID="$VERSION"
BUILD_ID=snapshot-${SNAP//\//-}
EOF

# This build's version and package list, which the updater compares releases with
python "$ROOT/scripts/release-info.py" "$ROOT" "$PROFILE/airootfs/usr/share/kalos"

# A test build of a version that is not on GitHub: carry KalOS's own packages along
if [[ $DOWNLOADS && ${EMBED_KALOS:-0} == 1 ]]; then
  echo "==> Putting KalOS's packages on the ISO (test build)"
  EMBED="$(mktemp -d "$WORK/embed.XXXXXX")"
  chmod 755 "$EMBED"
  OUT="$EMBED" bash "$ROOT/scripts/make-update.sh"
  mkdir -p "$PROFILE/airootfs/usr/share/kalos/repo"
  find "$EMBED" -name '*.pkg.tar.zst' ! -name '*-debug-*' -exec cp -t "$PROFILE/airootfs/usr/share/kalos/repo/" {} +
  cp -L "$EMBED"/kalos.db "$EMBED"/kalos.files "$PROFILE/airootfs/usr/share/kalos/repo/"
fi

# Keep the installed/live system on the same pinned snapshot
install -Dm644 /etc/pacman.d/mirrorlist "$PROFILE/airootfs/etc/pacman.d/mirrorlist"

# Permissions for files added above (mkarchiso doesn't keep modes)
cat >> "$PROFILE/profiledef.sh" <<'EOF'
file_permissions+=(["/etc/sudoers.d/10-wheel"]="0:0:440")
# KalOS Settings answers to these names instead of KDE System Settings
file_permissions+=(["/usr/local/bin/systemsettings"]="0:0:755")
file_permissions+=(["/usr/local/bin/kcmshell6"]="0:0:755")
# The installer (removed again from installed systems)
file_permissions+=(["/etc/skel/Desktop/org.kalos.install.desktop"]="0:0:755")
EOF
# the installer ISOs have only some of these files
if [[ $DOWNLOADS ]]; then
  sed -i -e '/\["\/etc\/sudoers.d\/10-wheel"\]/d' -e '/\["\/usr\/local\/bin\//d' -e '/org.kalos.install.desktop/d' "$PROFILE/profiledef.sh"
fi

# Dev builds only: if dev.pub exists, let that key SSH in as root so
# scripts/vm-sync.ps1 can update a running VM. It is gitignored, so CI ISOs
# never contain it. Don't share an ISO built with it.
if [[ -f "$ROOT/dev.pub" ]]; then
  echo "==> Adding dev SSH key (do not share this ISO)"
  install -Dm600 "$ROOT/dev.pub" "$PROFILE/airootfs/root/.ssh/authorized_keys"
  ln -sf /usr/lib/systemd/system/sshd.service "$SYSD/multi-user.target.wants/sshd.service"
  cat >> "$PROFILE/profiledef.sh" <<'EOF'
file_permissions+=(["/root/.ssh"]="0:0:700" ["/root/.ssh/authorized_keys"]="0:0:600")
EOF
  # Kernel messages (including panics) also go to the VM's serial port.
  grep -rlI 'archisobasedir=' "$PROFILE"/{grub,syslinux,efiboot} \
    | xargs -r sed -i '/archisobasedir=/ s/$/ console=ttyS0,115200 console=tty0/'
fi

# ---------------------------------------------------------------- 4. build
if [[ ${FAST:-0} == 1 ]]; then
  echo "==> Fast build: zstd compression (not for releases)"
  sed -i "s/^airootfs_image_tool_options=.*/airootfs_image_tool_options=('-comp' 'zstd' '-Xcompression-level' '3' '-b' '1M')/" "$PROFILE/profiledef.sh"
  sed -i -e 's/^COMPRESSION=.*/COMPRESSION="zstd"/' -e 's/^COMPRESSION_OPTIONS=.*/COMPRESSION_OPTIONS=(-3 -T0)/' \
    "$PROFILE/airootfs/etc/mkinitcpio.conf.d/archiso.conf"
fi
echo "==> mkarchiso"
mkarchiso -v -w "$WORK/tmp" -o "$OUT" "$PROFILE"
echo "==> Done in $((SECONDS / 60)) min $((SECONDS % 60)) s:"
ls -lh "$OUT"
