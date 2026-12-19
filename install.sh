#!/bin/bash
# Restore the original game into /opt/game: the ISO and the unpacked files in /opt/game/install/Program_Executable_Files.
# Usage: git fetch --depth 1 origin game-files && git worktree add /tmp/gf origin/game-files && bash /tmp/gf/install.sh
set -e
here=$(cd "$(dirname "$0")" && pwd)
(cd "$here" && sha256sum -c SHA256SUMS)
mkdir -p /opt/game/iso
cp "$here/iso/Horde.iso" /opt/game/iso/Horde.iso
work=$(mktemp -d)
(cd "$work" && 7z x -y /opt/game/iso/Horde.iso >/dev/null)
cab=$(find "$work" -iname data1.cab | head -1)
rm -rf /opt/game/install
(cd /opt/game && unshield -d install x "$cab" >/dev/null)
rm -rf "$work"
ls /opt/game/install/Program_Executable_Files/NORWIND.EXE
