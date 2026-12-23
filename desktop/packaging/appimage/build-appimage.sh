#!/bin/sh
# Construire l'AppImage à partir du .deb : ./build-appimage.sh paquet.deb dossier-de-sortie
# Demande Docker. Tout se fait dans un conteneur Ubuntu 22.04 jetable, sans sudo.
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
DEB=$(readlink -f "$1"); mkdir -p "$2"; OUT=$(readlink -f "$2")
TOOLS=$OUT/outils; mkdir -p "$TOOLS"
python3 - "$HERE/tools.lock.json" "$TOOLS" <<'PY'
import hashlib, json, pathlib, sys, urllib.request
for name, item in json.load(open(sys.argv[1])).items():
    path = pathlib.Path(sys.argv[2]) / name
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != item['sha256']:
        data = urllib.request.urlopen(item['url'], timeout=90).read()
        if hashlib.sha256(data).hexdigest() != item['sha256']: sys.exit('Empreinte incorrecte : ' + name)
        path.write_bytes(data)
PY
docker build -q -t ic7300-appimage "$HERE" >/dev/null
docker run --rm -v "$DEB:/paquet.deb:ro" -v "$HERE:/ici:ro" -v "$OUT:/sortie" ic7300-appimage sh -c "
  python3 /ici/assembler.py /paquet.deb /sortie/outils /sortie /ici && chown $(id -u):$(id -g) /sortie/*.AppImage"
cd "$OUT"; for f in *.AppImage; do sha256sum "$f" > "$f.sha256"; done; cat ./*.sha256
