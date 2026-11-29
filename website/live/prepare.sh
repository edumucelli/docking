#!/bin/sh
# Create writable session state for this browser guest.
set -eu
install -d -m 1777 /tmp/.X11-unix
install -d -m 700 -o user -g user /home/user
dbus-uuidgen --ensure=/etc/machine-id
