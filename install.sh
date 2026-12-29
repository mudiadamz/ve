#!/bin/sh
# Puts ve on this computer (Linux, macOS), for you alone, or takes it off.
#
#   sh install.sh               ve in ~/.local/share/ve, its command in ~/.local/bin
#   sh install.sh --uninstall   both gone; your settings stay
#   PREFIX=/opt/x sh install.sh another place than ~/.local
#
# Needs Python 3.8 or newer. Run it again from a newer download to update.
set -eu
from=$(cd "$(dirname "$0")" && pwd)
prefix=${PREFIX:-$HOME/.local}
share=$prefix/share/ve
bin=$prefix/bin

if [ "${1:-}" = --uninstall ]; then
    rm -f "$share/ve" "$share/ve.py"
    rmdir "$share" 2>/dev/null || true
    if [ -L "$bin/ve" ]; then rm -f "$bin/ve"; fi
    echo "ve is off this computer. Your settings stay in ${XDG_CONFIG_HOME:-$HOME/.config}/ve"
    exit 0
elif [ $# -gt 0 ]; then
    echo "usage: sh install.sh [--uninstall]" >&2
    exit 2
fi

if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 8))' 2>/dev/null; then
    echo "ve needs Python 3.8 or newer (python3)" >&2
    exit 1
fi
if [ -e "$bin/ve" ] && [ ! -L "$bin/ve" ]; then
    echo "$bin/ve is something else: nothing was changed" >&2
    exit 1
fi
mkdir -p "$share" "$bin"
cp "$from/ve" "$from/ve.py" "$share/"
chmod 755 "$share/ve" "$share/ve.py"
ln -sf "$share/ve" "$bin/ve"
echo "ve is in $share"
case ":$PATH:" in
    *":$bin:"*) echo "Type:  ve --tutor" ;;
    *) echo "Add this line to your ~/.bashrc or ~/.zshrc, and open a new terminal:"
       echo "    export PATH=\"$bin:\$PATH\"" ;;
esac
