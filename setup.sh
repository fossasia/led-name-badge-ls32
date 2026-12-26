#!/bin/sh
# One-time setup for Linux: installs the required packages, allows access to the
# badge without sudo, and makes the command 'badge' available everywhere.
set -e
cd "$(dirname "$0")"
dir=$(pwd -P)
link=/usr/local/bin/badge

if [ "$(uname -s)" != Linux ]; then
    echo "This script is for Linux only. Please see README.md for other systems." >&2
    exit 1
fi

if command -v apt-get >/dev/null; then
    sudo apt-get update || true
    sudo apt-get install -y python3-usb python3-pil
elif command -v dnf >/dev/null; then
    sudo dnf install -y python3-pyusb python3-pillow
elif command -v pacman >/dev/null; then
    sudo pacman -S --needed --noconfirm python-pyusb python-pillow
else
    echo "Unknown package manager. Please install pyusb and pillow for Python 3 yourself."
fi

rules=99-led-badge-44x11.rules
if [ -e "/etc/udev/rules.d/$rules" ] && ! cmp -s "$rules" "/etc/udev/rules.d/$rules"; then
    echo "/etc/udev/rules.d/$rules exists with different content, leaving it unchanged."
else
    sudo cp "$rules" /etc/udev/rules.d/
fi
sudo udevadm control --reload-rules
sudo udevadm trigger

# An existing command is only replaced, if it is a link to a copy of this tool.
if [ -e "$link" ] && { [ ! -L "$link" ] || [ ! -e "$(dirname "$(readlink -f "$link")")/lednamebadge.py" ]; }; then
    echo "$link already exists and is something else, leaving it unchanged. Use $dir/badge instead."
else
    sudo mkdir -p /usr/local/bin
    sudo ln -sfn "$dir/badge" "$link"
    echo "Done. Connect the badge and try: badge Hello"
fi
