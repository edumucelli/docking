#!/usr/bin/env bash
# Build an ARM64 guest on a Debian build host without executing ARM64 package scripts.
set -euo pipefail
cd -- "$(dirname -- "$0")/../.."

output=${1:-artifacts/live/docking-2.35.0-aarch64-compact-r95.erofs}
output=$(realpath -m "$output")
cache=$(realpath -m "${DOCKING_LIVE_BUILD_CACHE:-artifacts/live-work}")
mkdir -p "$cache" "$(dirname "$output")"
temp=$(mktemp -d "$cache/image.XXXXXX")
trap 'rm -rf -- "$temp"' EXIT
guest="$temp/root"
mkdir -p "$guest"

fetch() {
    local url=$1 file=$2 hash=$3
    if [[ ! -f "$file" ]] || ! printf '%s  %s\n' "$hash" "$file" | sha256sum --check --status; then
        curl --fail --silent --show-error --location "$url" --output "$temp/download"
        printf '%s  %s\n' "$hash" "$temp/download" | sha256sum --check --status
        mv "$temp/download" "$file"
    fi
}

fetch https://github.com/pithings/unkernel/releases/download/v0.2.0-261127-3b71fa5/debian.erofs \
    "$cache/debian.erofs" 18e863fd85a63b26f1b017ad76f560f169e8dde74619f0378f72bfaae22db30d
fetch https://github.com/edumucelli/docking/releases/download/v2.35.0/docking-2.35.0-linux-aarch64.deb \
    "$cache/docking.deb" 2534dc58e5585eb5f5f61debbb1924453127dbb28861f0dbce0041a188fa53df
fetch https://deb.debian.org/debian/pool/main/x/xcompmgr/xcompmgr_1.1.8.orig.tar.gz \
    "$cache/xcompmgr-1.1.8.tar.gz" ba10933678a5665d06fa7096bd08f37316add8ed84aaacd7ba26a97e8f2e0498
fsck.erofs --extract="$guest" --no-preserve-owner --preserve-perms "$cache/debian.erofs"

apt="$temp/apt"
mkdir -p "$apt/lists/partial" "$apt/cache/archives/partial" "$apt/etc/empty"
cat > "$apt/etc/sources.list" <<'SOURCES'
deb [arch=arm64 signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] https://deb.debian.org/debian trixie main
deb [arch=arm64 signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] https://deb.debian.org/debian-security trixie-security main
SOURCES
cat > "$temp/apt.conf" <<CONF
Dir::Etc::parts "$apt/etc/empty";
Dir::Etc::main "/dev/null";
Dir::Etc::sourcelist "$apt/etc/sources.list";
Dir::Etc::sourceparts "$apt/etc/empty";
Dir::State "$apt";
Dir::State::status "$guest/var/lib/dpkg/status";
Dir::Cache "$apt/cache";
APT::Architecture "arm64";
APT::Architectures { "arm64"; };
Acquire::Languages "none";
CONF
APT_CONFIG="$temp/apt.conf" apt-get update
APT_CONFIG="$temp/apt.conf" apt-get install --download-only -y --no-install-recommends \
    "$cache/docking.deb" tigervnc-standalone-server openbox xcompmgr x11-utils dbus-x11 xterm \
    fonts-dejavu-core pcmanfm scrot papirus-icon-theme libglib2.0-bin shared-mime-info

for package in "$apt/cache/archives/"*.deb; do
    if [[ ${package##*/} == papirus-icon-theme_* ]]; then
        dpkg-deb --extract "$package" "$temp/icons"
    else
        dpkg-deb --extract "$package" "$guest"
    fi
done
dpkg-deb --extract "$cache/docking.deb" "$guest"
for change in webapps-on-demand tooltip-fast-path lazy-applet-menu context-menu-reuse \
    pointer-event-fast-path layout-fast-path icon-cache-fast-path render-buffer \
    animation-deadline stack-label-cache drag-save drag-result clock-raster-cache; do
    patch --batch --fuzz=0 -d "$guest/usr/lib/docking/python" -p1 < "website/live/$change.patch"
done
tar -xzf "$cache/xcompmgr-1.1.8.tar.gz" -C "$temp"
compositor="$temp/xcompmgr-1.1.8"
patch --batch --fuzz=0 -d "$compositor" -p1 < website/live/xcompmgr-clip.patch
patch --batch --fuzz=0 -d "$compositor" -p1 < website/live/xcompmgr-cover.patch
cc=cc
if [[ $(dpkg --print-architecture) != arm64 ]]; then cc=aarch64-linux-gnu-gcc; fi
x11="$guest/usr/lib/aarch64-linux-gnu"
"$cc" -O2 -Wl,-s -DVERSION='"1.1.8"' -DPACKAGE_VERSION='"1.1.8"' \
    "$compositor/xcompmgr.c" -L"$x11" -Wl,-rpath-link,"$x11" \
    -l:libXcomposite.so.1 -l:libXdamage.so.1 -l:libXfixes.so.3 -l:libXrender.so.1 \
    -l:libX11.so.6 -l:libXext.so.6 -lm -o "$guest/usr/bin/xcompmgr"
icons="$guest/usr/share/icons/hicolor/48x48/apps"
mkdir -p "$icons"
for icon in google-chrome firefox sublime-text terminator pycharm system-file-manager; do
    cp -L "$temp/icons/usr/share/icons/Papirus/48x48/apps/$icon.svg" "$icons/"
done
cp -a "$temp/icons/usr/share/doc/papirus-icon-theme" "$guest/usr/share/doc/"
demo="$guest/usr/lib/docking-demo"
PYTHONPATH=. python3 website/live/seed.py "$demo"
install -m 644 website/live/{prepare.sh,desktop.py} "$demo/"
"$cc" -O3 -ffreestanding -nostdlib -shared -fPIC -Wl,-s \
    website/live/ink-bounds.c -o "$demo/ink-bounds.so"
"$cc" -O2 -shared -fPIC -Wl,-s,-z,defs \
    website/live/openbox-empty-shape.c -ldl -o "$demo/openbox-empty-shape.so"
if printf '%s  %s\n' 4e6c156bd76bf00ad727cdf5f9760e75da00b4c7f6798aeac97330f171c31be0 \
    "$x11/libgdk-3.so.0" | sha256sum --check --status; then
    sources=(website/live/gdk-ungrab.c)
    if printf '%s  %s\n' 7b26385c4944997b1eb1dde04112d50d3d113c87dc9b2e5191600c9fab1b62c4 \
        "$x11/libgtk-3.so.0" | sha256sum --check --status; then
        sources+=(website/live/gdk-menu-transfer.c)
    fi
    "$cc" -O2 -shared -fPIC -Wl,-s,-z,defs -L"$x11" -Wl,-rpath-link,"$x11" \
        "${sources[@]}" -l:libX11.so.6 -o "$demo/gdk-ungrab.so"
fi
rm -f "$guest/etc/machine-id"
rm -rf "$guest/var/lib/apt/lists"
python3 -m compileall -q -s "$guest" -p / \
    "$demo" "$guest/usr/lib/docking/python" "$guest/usr/lib/python3/dist-packages" "$guest/usr/lib/python3.13"
# Run the host-independent Debian triggers before building the final image. The
# ARM64 loader caches need the real ARM64 tools, which run in Unkernel on the host.
update-mime-database "$guest/usr/share/mime"
glib-compile-schemas "$guest/usr/share/glib-2.0/schemas"
mkdir -p "$temp/caches"
mkfs.erofs --quiet -L kwroot --all-root "$temp/cache-base.erofs" "$guest"
node --experimental-wasm-jspi website/live/precache.mjs "$temp/cache-base.erofs" "$temp/caches"
install -m 644 "$temp/caches/ld.so.cache" "$guest/etc/ld.so.cache"
install -m 644 "$temp/caches/loaders.cache" \
    "$guest/usr/lib/aarch64-linux-gnu/gdk-pixbuf-2.0/2.10.0/loaders.cache"
mkfs.erofs --quiet -zzstd,level=3 -C65536 -L kwroot --all-root "$temp/docking.erofs" "$guest"
fsck.erofs "$temp/docking.erofs"
mv "$temp/docking.erofs" "$output"
ls -lh "$output"
