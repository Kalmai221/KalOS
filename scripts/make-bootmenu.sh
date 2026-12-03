#!/usr/bin/env bash
# Draws the pictures and fonts of the boot menus into the build profile.
#   usage: make-bootmenu.sh PROFILE-DIR REPO-DIR      (needs grub, librsvg and inter-font)
set -euo pipefail
profile=$1 root=$2
theme="$profile/grub/themes/kalos"
share="$root/overlay/airootfs/usr/share"
mkdir -p "$theme"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

# background: the KalOS wallpaper, a little darker so text stands out
rsvg-convert -w 1920 -h 1080 "$share/wallpapers/kalos.svg" -o "$theme/background.png"
rsvg-convert -w 96 -h 96 "$share/icons/hicolor/scalable/apps/kalos.svg" -o "$theme/logo.png"

# the rounded violet bar behind the chosen entry, as GRUB wants it: nine tiles
tile() {  # name width height x y : a window onto one rounded rectangle
  printf '<svg xmlns="http://www.w3.org/2000/svg" width="%s" height="%s" viewBox="%s %s %s %s"><rect width="30" height="30" rx="10" fill="#7c6cff"/></svg>' \
    "$2" "$3" "$4" "$5" "$2" "$3" > "$tmp/t.svg"
  rsvg-convert "$tmp/t.svg" -o "$theme/select_$1.png"
}
tile nw 10 10 0 0;  tile n 10 10 10 0;  tile ne 10 10 20 0
tile w 10 10 0 10;  tile c 10 10 10 10; tile e 10 10 20 10
tile sw 10 10 0 20; tile s 10 10 10 20; tile se 10 10 20 20

font=$(fc-match -f '%{file}' 'Inter:style=Regular' 2>/dev/null || true)
bold=$(fc-match -f '%{file}' 'Inter:style=Bold' 2>/dev/null || true)
[[ $font == *nter* ]] || font=$(find /usr/share/fonts -iname 'Inter*Regular*' -o -iname 'Inter.ttc' -o -iname 'InterVariable.ttf' | head -1)
[[ $bold == *nter* ]] || bold=$font
grub-mkfont -n "KalOS" -s 16 -o "$theme/ui-16.pf2" "$font"
grub-mkfont -n "KalOS" -s 18 -o "$theme/ui-18.pf2" "$font"
grub-mkfont -n "KalOS Title" -b -s 32 -o "$theme/title-32.pf2" "$bold"

# the older BIOS menu (syslinux) shows the same picture
rsvg-convert -w 640 -h 480 --keep-aspect-ratio "$share/wallpapers/kalos.svg" -o "$profile/syslinux/splash.png"
