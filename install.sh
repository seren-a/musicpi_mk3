#!/bin/bash
# MusicPI, seren.a edition. On the Pi, as the normal user (mpi), not with sudo:
#   bash <(curl -fsSL https://raw.githubusercontent.com/seren-a/musicpi_mk3/musicpi-daw/install.sh)
# Installs the program "musicpi", lets you tick the plugins you want and then, if you agree, installs the DAW. Running it again repairs or updates.
set -euo pipefail
BASE="${MUSICPI_BASE:-https://raw.githubusercontent.com/seren-a/musicpi_mk3}"   # one folder per branch
stop() { echo "$*" >&2; exit 1; }
[ "$(id -u)" != 0 ] || stop "Please run it without sudo."
[ "$(uname -m)" = aarch64 ] || [ -n "${MUSICPI_TEST:-}" ] || stop "This needs a 64-bit ARM system, for example a Raspberry Pi 4 or 5."
v=$(getconf GNU_LIBC_VERSION | awk '{print $2}')
[ "$(printf '%s\n2.36\n' "$v" | sort -V | head -1)" = 2.36 ] || stop "The system is too old (glibc $v). Debian 12 or newer is needed."
for c in curl python3 sha256sum tar; do command -v $c >/dev/null || stop "$c is missing: sudo apt install $c"; done

echo "Fetching the musicpi program ..."
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
curl -fsSL "$BASE/musicpi-daw/catalog.json" -o "$t/catalog.json" || stop "No connection to GitHub."
read -r url sum <<< "$(python3 -c "
import json, sys
p = [x for x in json.load(open(sys.argv[1]))['plugins'] if x['id'] == 'store'][0]; print(p['url'], p['sha256'])" "$t/catalog.json")"
curl -fsSL "$BASE/musicpi-daw/$url" -o "$t/store.tar.gz"
echo "$sum  $t/store.tar.gz" | sha256sum -c --quiet - || stop "The download is damaged. Nothing was changed."
mkdir -p "$t/x" "$HOME/.local/share/musicpi" "$HOME/.local/bin" "$HOME/.lv2" "$HOME/Schwung/UserLibrary/Samples" "$HOME/Schwung/UserLibrary/Recordings" "$HOME/Schwung/schwung/"{cache,tmp,presets,module_data}
tar xzf "$t/store.tar.gz" -C "$t/x"; cp -r "$t/x/store/." "$HOME/.local/share/musicpi/"
chmod +x "$HOME/.local/share/musicpi/musicpi.py" "$HOME/.local/share/musicpi/bin/"*
ln -sf "$HOME/.local/share/musicpi/musicpi.py" "$HOME/.local/bin/musicpi"
m() { python3 "$HOME/.local/share/musicpi/musicpi.py" "$@"; }
for r in daw synths effects; do m source add "$BASE/musicpi-$r/catalog.json" >/dev/null; done
python3 - "$HOME" "$t/catalog.json" <<'P'
import json, os, sys, time
f = sys.argv[1] + "/.local/share/musicpi/installed.json"; d = json.load(open(f)) if os.path.exists(f) else {}
p = [x for x in json.load(open(sys.argv[2]))["plugins"] if x["id"] == "store"][0]
d["store"] = dict(version=p["version"], bundles=[], source="musicpi-daw", when=int(time.time())); json.dump(d, open(f, "w"), indent=1)
P

[ -d "$HOME/maschinepi/samples" ] && [ ! -e "$HOME/Schwung/UserLibrary/Samples/MusicPI" ] && ln -s "$HOME/maschinepi/samples" "$HOME/Schwung/UserLibrary/Samples/MusicPI"
# Some modules look for their files under /data/UserData, as on the Move.
if [ -z "${MUSICPI_TEST:-}" ] && [ ! -e /data/UserData ]; then
  echo "One link outside your home folder is needed: /data/UserData -> ~/Schwung"
  sudo mkdir -p /data && sudo ln -sfn "$HOME/Schwung" /data/UserData || echo "That did not work. A few plugins will not find their files."
fi
# For every terminal, not only for a login over SSH: that one often has the folder from ~/.profile, others do not.
grep -qs '^export PATH="$HOME/.local/bin' "$HOME/.bashrc" || echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.bashrc"

echo; echo "musicpi is ready."
# First time: which plugins? Whoever has some already uses "musicpi choose" or BROWSER on the device.
some=$(m --json list 2>/dev/null | python3 -c 'import json,sys
try: print(sum(bool(p["installed"]) for p in json.load(sys.stdin) if p["kind"] != "app"))
except Exception: print(0)' || echo 0)
: > "$t/ids"
if [ -t 0 ] && [ -t 1 ] && [ "$some" = 0 ]; then
  m choose --save "$t/ids" || echo "The list could not be shown. Later: musicpi choose"
fi
n=$(grep -c . "$t/ids" || true)
[ "$n" = 0 ] || echo "$n plugins chosen. They come right after the DAW."
if [ -t 0 ] || [ -n "${MUSICPI_YES:-}" ]; then
  a=y; [ -n "${MUSICPI_YES:-}" ] || read -rp "Install the DAW now? The original is kept and can be brought back. [Y/n] " a
  case "$a" in [nN]*) ;; *) m install daw;; esac
fi
if [ "$n" != 0 ]; then
  echo; mapfile -t ids < "$t/ids"
  m install "${ids[@]}" || echo "Not everything worked. What is missing can be fetched again at any time."
fi
cat <<'T'

Next:
  musicpi choose               tick plugins in a list and get them all at once
  musicpi install plaits 303   or by name
  musicpi update               newer versions of everything you have
On the device: BROWSER, once more for the plugins. The encoder pressed ticks them, D5 installs.
(In this terminal window once: source ~/.bashrc)
T
