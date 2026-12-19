#!/bin/bash
set -euo pipefail

project=$(cd "$(dirname "$0")/.." && pwd)
if [ "$(id -u)" -ne 0 ] || [ "$(dpkg --print-architecture)" != amd64 ]; then
    echo "Run this build as root on Debian amd64." >&2
    exit 1
fi

mkdir -p "$project/.work" "$project/output"
work=$(mktemp -d "$project/.work/live.XXXXXXXX")
printf 'Build directory %s\n' "$work"
cd "$work"
lb config --mode debian --distribution trixie --architecture amd64 \
    --binary-image iso-hybrid --bootloaders "syslinux,grub-efi" \
    --archive-areas "main non-free-firmware" --firmware-chroot false \
    --apt-recommends false --apt-source-archives false \
    --debootstrap-options "--include=ca-certificates" \
    --mirror-bootstrap https://deb.debian.org/debian \
    --mirror-chroot https://deb.debian.org/debian \
    --mirror-chroot-security https://security.debian.org/debian-security \
    --mirror-binary https://deb.debian.org/debian \
    --mirror-binary-security https://security.debian.org/debian-security \
    --debian-installer live --debian-installer-gui false --chroot-squashfs-compression-type xz \
    --bootappend-live "boot=live components live-config.nocomponents=sudo username=christos hostname=christos locales=en_US.UTF-8 keyboard-layouts=us quiet" \
    --iso-application "ChristOS Installable Alpha" --iso-publisher "ChristOS" \
    --iso-volume "CHRISTOS_ALPHA" --image-name christos --checksums sha256

cp -a "$project/live/." config/
mkdir -p config/bootloaders/{isolinux,syslinux_common,grub-pc}
templates=/usr/share/live/build/bootloaders
sed -E 's/^timeout .*/timeout 50/' "$templates/isolinux/isolinux.cfg" \
    > config/bootloaders/isolinux/isolinux.cfg
sed 's/Boot menu/ChristOS Alpha/' "$templates/syslinux_common/menu.cfg" \
    > config/bootloaders/syslinux_common/menu.cfg
sed 's/Start \^installer/\^Install ChristOS/' "$templates/syslinux_common/install_text.cfg" \
    > config/bootloaders/syslinux_common/install_text.cfg
sed "s/menuentry 'Install' /menuentry 'Install ChristOS' /g" "$templates/grub-pc/install_text.cfg" \
    > config/bootloaders/grub-pc/install_text.cfg
sed "s/Start installer/Install ChristOS/" "$templates/grub-pc/install_start_text.cfg" \
    > config/bootloaders/grub-pc/install_start_text.cfg
cp "$templates/grub-pc/config.cfg" config/bootloaders/grub-pc/config.cfg
printf '\nset timeout=5\n' >> config/bootloaders/grub-pc/config.cfg

root=config/includes.chroot
share=$root/usr/local/share/christos
install -m 644 "$project/docs/art/crown-after-the-storm.jpg" "$share/wallpapers/"
install -m 644 "$project/docs/art/watch-on-the-ridge.jpg" "$share/wallpapers/"
install -Dm644 "$project/docs/christos.svg" "$root/usr/share/pixmaps/christos.svg"
install -Dm644 "$root/etc/firefox/policies/policies.json" "$root/usr/lib/firefox-esr/distribution/policies.json"
python3 "$project/build/prepare-scripture.py" "$project/vendor/engwebp-vpl.zip" \
    "$share/scripture/verses.js" "$share/daily-verses.tsv"

chmod 755 "$root"/usr/local/bin/christos-* "$root/etc/skel/.icewm/startup" \
    "$root/etc/skel/.xinitrc" "$root"/etc/skel/Desktop/*.desktop \
    "$root/etc/initramfs-tools/hooks/christos-hyperv"
lb build 2>&1 | tee "$project/output/build.log"

image=christos-amd64.hybrid.iso
test -s "$image"
install -m 644 "$image" "$project/output/christos-alpha-amd64.iso"
install -m 644 christos-amd64.packages "$project/output/packages.txt"
cd "$project/output"
sha256sum christos-alpha-amd64.iso > SHA256SUMS
chown -R --reference="$project" "$project/output"
