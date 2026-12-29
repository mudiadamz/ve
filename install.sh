#!/bin/sh
# Puts ve on this computer (Linux, macOS), for you alone, or takes it off.
#
#   curl -fsSL https://raw.githubusercontent.com/mudiadamz/ve/main/install.sh | sh
#   curl -fsSL https://raw.githubusercontent.com/mudiadamz/ve/main/install.sh | sh -s -- --uninstall
#
#   sh install.sh               the same, from a folder that has ve in it
#   sh install.sh --uninstall   gone again; your settings stay
#   PREFIX=/opt/x sh install.sh another place than ~/.local
#
# ve goes in ~/.local/share/ve, its command in ~/.local/bin. Needs Python 3.8
# or newer. Run it again to update.
set -eu

url=${VE_URL:-https://raw.githubusercontent.com/mudiadamz/ve/main}

fetch() {       # fetch NAME FILE
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL "$url/$1" -o "$2"
    elif command -v wget >/dev/null 2>&1; then
        wget -q "$url/$1" -O "$2"
    else
        echo "this needs curl or wget" >&2
        return 1
    fi
}

# All of it in a function: a download cut short runs nothing.
main() {
    prefix=${PREFIX:-$HOME/.local}
    share=$prefix/share/ve
    bin=$prefix/bin

    if [ "${1:-}" = --uninstall ]; then
        rm -f "$share/ve" "$share/ve.py"
        rmdir "$share" 2>/dev/null || true
        if [ -L "$bin/ve" ]; then rm -f "$bin/ve"; fi
        echo "ve is off this computer. Your settings stay in ${XDG_CONFIG_HOME:-$HOME/.config}/ve"
        return 0
    elif [ $# -gt 0 ]; then
        echo "usage: sh install.sh [--uninstall]" >&2
        return 2
    fi

    if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 8))' 2>/dev/null; then
        echo "ve needs Python 3.8 or newer (python3)" >&2
        return 1
    fi
    if [ -e "$bin/ve" ] && [ ! -L "$bin/ve" ]; then
        echo "$bin/ve is something else: nothing was changed" >&2
        return 1
    fi

    # Run as a file: ve is beside it. Through a pipe: from GitHub, never from
    # whatever is in the folder you are in.
    case $0 in
        *install.sh) from=$(cd "$(dirname "$0")" && pwd) ;;
        *)  from=$(mktemp -d)
            trap 'rm -rf "$from"' EXIT
            if ! fetch ve "$from/ve" || ! fetch ve.py "$from/ve.py"; then
                echo "could not download ve: nothing was changed" >&2
                return 1
            fi ;;
    esac
    if ! said=$(python3 "$from/ve.py" --version); then
        echo "what came is not ve: nothing was changed" >&2
        return 1
    fi

    mkdir -p "$share" "$bin"
    cp "$from/ve" "$from/ve.py" "$share/"
    chmod 755 "$share/ve" "$share/ve.py"
    ln -sf "$share/ve" "$bin/ve"
    echo "$said is in $share"
    case ":$PATH:" in
        *":$bin:"*) echo "Type:  ve --tutor" ;;
        *) echo "Add this line to your ~/.bashrc or ~/.zshrc, and open a new terminal:"
           echo "    export PATH=\"$bin:\$PATH\"" ;;
    esac
}

main "$@"
