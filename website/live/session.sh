#!/bin/sh
set -eu

demo=/usr/lib/docking-demo
export DISPLAY=:7 GDK_BACKEND=x11 XDG_SESSION_TYPE=x11 DOCKING_BACKEND=x11 NO_AT_BRIDGE=1
export XDG_CONFIG_HOME="$HOME/.config" XDG_DATA_HOME="$HOME/.local/share"

mkdir -p "$XDG_CONFIG_HOME/docking" "$XDG_DATA_HOME/applications" \
    "$HOME/Tour files/Tour notes" "$HOME/Pictures" \
    "$XDG_DATA_HOME/Trash/files" "$XDG_DATA_HOME/Trash/info"
ln -s ../Pictures "$HOME/Tour files/Pictures"
cp "$demo/dock.json" "$XDG_CONFIG_HOME/docking/dock.json"
cp "$demo/applications/"*.desktop "$XDG_DATA_HOME/applications"
printf '%s\n' '[Desktop Entry]' 'Type=Application' 'Name=Docking' 'NoDisplay=true' \
    'MimeType=image/png;' 'Exec=/usr/bin/python3 /usr/lib/docking-demo/desktop.py %f' \
    > "$XDG_DATA_HOME/applications/docking-screenshot.desktop"
printf '%s\n' '[Default Applications]' 'inode/directory=pcmanfm.desktop;' \
    'image/png=docking-screenshot.desktop;' > "$XDG_CONFIG_HOME/mimeapps.list"
printf 'Explore the live shelf.\n' > "$HOME/Tour files/Tour checklist.txt"
printf 'Try pinning a file or opening a menu.\n' > "$HOME/Tour files/Tour notes/Ideas.txt"
printf 'A demo draft\n' > "$XDG_DATA_HOME/Trash/files/Old draft.txt"
printf '[Trash Info]\nPath=/home/user/Old%%20draft.txt\nDeletionDate=2026-01-01T10:00:00\n' \
    > "$XDG_DATA_HOME/Trash/info/Old draft.txt.trashinfo"
mkdir -p "$XDG_CONFIG_HOME/gtk-3.0"
printf '[Settings]\ngtk-icon-theme-name=Adwaita\n' > "$XDG_CONFIG_HOME/gtk-3.0/settings.ini"

# Present X11 changes directly through VNC without polling a second framebuffer.
# The software desktop uses XRender. Disabling GLX and DRI3 skips Mesa startup.
Xtigervnc "$DISPLAY" -geometry 960x540 -depth 24 -nolisten tcp -noreset \
    -localhost -SecurityTypes None -rfbport 5900 -FrameRate "${DOCKING_DEMO_FRAME_RATE:-30}" \
    -extension GLX -extension DRI3 &
xserver=$!
trap 'kill "$xserver" 2>/dev/null || true' EXIT
for attempt in $(seq 1 40); do
    if xdpyinfo >/dev/null 2>&1; then break; fi
    sleep .25
done
xdpyinfo >/dev/null
openbox_preload=${LD_PRELOAD:-}
if [ "${DOCKING_DEMO_GDK_RENDERING:-similar}" = image ] && [ -f "$demo/openbox-empty-shape.so" ]; then
    openbox_preload="$demo/openbox-empty-shape.so${openbox_preload:+:$openbox_preload}"
fi
LD_PRELOAD="$openbox_preload" openbox &
for attempt in $(seq 1 40); do
    if xprop -root _NET_SUPPORTING_WM_CHECK | grep -q 'window id'; then break; fi
    sleep .25
done
xprop -root _NET_SUPPORTING_WM_CHECK | grep -q 'window id'
# Blend the dock's transparent X11 surface with the wallpaper.
if [ "${DOCKING_DEMO_GDK_RENDERING:-similar}" = image ]; then
    export DOCKING_FRAME_COVER=1
fi
xcompmgr -n &
/usr/bin/python3 "$demo/desktop.py" &
if [ "${DOCKING_DEMO_PREPARE_FILE_WINDOW:-}" = 1 ]; then
    DOCKING_DEMO_PREPARE_TOUR_TAB="$HOME/Tour files" \
        /tmp/docking-file-manager/pcmanfm --daemon-mode &
fi
docking_preload=${LD_PRELOAD:-}
if [ "${DOCKING_DEMO_GDK_RENDERING:-similar}" = image ] && [ -f "$demo/gdk-ungrab.so" ]; then
    docking_preload="$demo/gdk-ungrab.so${docking_preload:+:$docking_preload}"
fi
GDK_RENDERING="${DOCKING_DEMO_GDK_RENDERING:-similar}" LD_PRELOAD="$docking_preload" docking &
dock=$!

# GTK also creates a 10×10 unmapped window titled Docking before the shelf exists.
for attempt in $(seq 1 180); do
    kill -0 "$dock"
    for id in $(xprop -root _NET_CLIENT_LIST | grep -o '0x[0-9a-fA-F]*'); do
        if xprop -id "$id" _NET_WM_WINDOW_TYPE | grep -q '_NET_WM_WINDOW_TYPE_DOCK' &&
            xwininfo -id "$id" | grep -q 'Map State: IsViewable' &&
            dbus-send --session --print-reply --reply-timeout=3000 --dest=org.docking.Docking \
                /org/docking/Docking org.docking.Docking.Items1.ListPinnedIds >/dev/null 2>&1; then
            printf 'DOCKING_DEMO_READY\n'
            wait "$xserver"
            exit
        fi
    done
    sleep 1
done
exit 1
