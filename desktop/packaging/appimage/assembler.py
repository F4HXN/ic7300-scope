"""Assemblage de l'AppDir, exécuté dans le conteneur Ubuntu 22.04 (voir build-appimage.sh)."""
from pathlib import Path
import re
import shutil
import subprocess
import sys

deb, tools, out, here = map(Path, sys.argv[1:])
app = Path('/AppDir')
run = lambda *c, **k: subprocess.run([str(x) for x in c], check=True, **k)
text = lambda *c: subprocess.run([str(x) for x in c], check=True, capture_output=True, text=True).stdout

# 1. L'appli : exactement le contenu du .deb publié.
run('dpkg-deb', '-x', deb, app)
(app / 'usr/bin/ic7300-scope-desktop').unlink()
lib = app / 'usr/lib/ic7300-scope-desktop'
shutil.copy(here / 'lanceur.py', lib)
shutil.copy(here / 'AppRun', app); (app / 'AppRun').chmod(0o755)

# 2. Python et ses bibliothèques.
(app / 'usr').mkdir(exist_ok=True)
run('tar', '-xzf', tools / 'python.tar.gz', '-C', app / 'usr')
python = app / 'usr/python/bin/python3.14'
run(python, '-I', '-m', 'pip', 'install', '--no-cache-dir', '--no-compile', '--no-deps', '--only-binary=:all:', '-r', here / 'requirements.txt')
run(python, '-I', '-m', 'pip', 'check')
site = app / 'usr/python/lib/python3.14/site-packages'
std = site.parent
for name in ('test', 'idlelib', 'tkinter', 'turtledemo', 'ensurepip', 'config-3.14-x86_64-linux-gnu'):
    shutil.rmtree(std / name, ignore_errors=True)
for p in [*(app / 'usr/python/lib').glob('tcl*'), *(app / 'usr/python/lib').glob('tk*'), *(app / 'usr/python/lib').glob('itcl*'),
          *(app / 'usr/python/lib').glob('thread*'), *(app / 'usr/python').glob('include'), *(app / 'usr/python').glob('share'),
          *site.glob('pip*')]:
    shutil.rmtree(p) if p.is_dir() else p.unlink()
for p in [*(std / 'lib-dynload').glob('_tkinter*'), *(app / 'usr/python/lib').glob('libtcl*'), *(app / 'usr/python/lib').glob('libtk*')]:
    p.unlink()
for name in ('numpy', 'scipy', 'pyqtgraph'):
    for p in [*(site / name).rglob('tests'), *(site / name).glob('examples')]:
        if p.is_dir() and p.parent.name != '_core': shutil.rmtree(p, ignore_errors=True)

# 3. Qt : seulement les modules utiles et ce dont ils dépendent.
qt = site / 'PyQt5'
keep = {'QtCore', 'QtGui', 'QtWidgets', 'QtSvg', 'QtTest', 'QtDBus', 'QtOpenGL', 'QtPrintSupport', 'QtNetwork', 'sip'}
for p in qt.glob('*.so'):
    if p.name.split('.')[0] not in keep: p.unlink()
for name in ('bindings', 'Qt5/qml', 'Qt5/qsci', 'pylupdate', 'Qt5/libexec', 'Qt5/resources'):
    shutil.rmtree(qt / name, ignore_errors=True)
plugins = {'platforms', 'platformthemes', 'platforminputcontexts', 'imageformats', 'iconengines', 'styles',
           'xcbglintegrations', 'wayland-shell-integration', 'wayland-decoration-client', 'wayland-graphics-integration-client'}
for p in (qt / 'Qt5/plugins').iterdir():
    if p.name not in plugins: shutil.rmtree(p)
for p in (qt / 'Qt5/translations').glob('*.qm'):
    if not re.match(r'(qt|qtbase)_(fr|en)\.qm', p.name): p.unlink()


def needed(path):
    return text('patchelf', '--print-needed', path).split()


# Fournies par tout bureau Linux et liées au noyau, au pilote graphique ou à l'affichage : jamais embarquées.
SYSTEM = re.compile(r'^(ld-linux|libc\.|libm\.|libdl|libpthread|librt|libresolv|libutil|libanl|libnss|libGL|libEGL|libGLX|libOpenGL|'
                    r'libdrm|libgbm|libX11\.|libX11-xcb|libxcb\.so|libxcb-dri|libfontconfig|libfreetype|libstdc\+\+|libgcc_s|libz\.|'
                    r'libexpat|libasound|libwayland)')
cache = {}
for line in text('ldconfig', '-p').splitlines():
    m = re.match(r'\s+(\S+) \(libc6,x86-64.*=> (\S+)', line)
    if m: cache.setdefault(m[1], m[2])
packages = set()


def bundle(starts, folder):
    """Copier dans folder les bibliothèques Ubuntu manquantes, avec un chemin relatif."""
    queue, seen, missing = list(starts), set(), set()
    while queue:
        for name in needed(queue.pop()):
            if name in seen or SYSTEM.match(name): continue
            seen.add(name)
            dest = folder / name
            if not dest.exists():
                if name not in cache: missing.add(name); continue
                shutil.copy(Path(cache[name]).resolve(), dest); dest.chmod(0o755)
                run('patchelf', '--set-rpath', '$ORIGIN', dest)
                real = str(Path(cache[name]).resolve())
                found = subprocess.run(['dpkg', '-S', '*' + real.removeprefix('/usr')], capture_output=True, text=True).stdout
                packages.add(found.split(':')[0])
            queue.append(dest)
    return seen, missing


qtlib = qt / 'Qt5/lib'
used, missing = bundle([*qt.glob('*.so'), *(qt / 'Qt5/plugins').rglob('*.so')], qtlib)
for so in list((qt / 'Qt5/plugins').rglob('*.so')):       # greffon dont une dépendance n'existe pas : inutile
    if set(needed(so)) & missing:
        print('greffon retiré :', so.name, set(needed(so)) & missing); so.unlink()
used, missing = bundle([*qt.glob('*.so'), *(qt / 'Qt5/plugins').rglob('*.so')], qtlib)
assert not missing, missing
for p in qtlib.iterdir():
    if p.name not in used: shutil.rmtree(p) if p.is_dir() else p.unlink()

# 4. pactl, parec, paplay, parecord. pactl 15.99 écrit « 0,00 » dans son JSON sous une langue à virgule
#    décimale, ce qui le rend illisible : il est toujours lancé avec le point décimal.
son = app / 'usr/son'
for name in ('bin', 'lib', 'libexec'): (son / name).mkdir(parents=True)
for name in ('pactl', 'pacat'):
    shutil.copy(f'/usr/bin/{name}', son / 'libexec')
    run('patchelf', '--set-rpath', '$ORIGIN/../lib', son / 'libexec' / name)
(son / 'bin/pactl').write_text('#!/bin/sh\nexec env LC_ALL=C.UTF-8 "$(dirname "$(readlink -f "$0")")/../libexec/pactl" "$@"\n')
(son / 'bin/pactl').chmod(0o755)
for name in ('pacat', 'parec', 'paplay', 'parecord'): (son / 'bin' / name).symlink_to('../libexec/pacat')
cache['libpulsecommon-15.99.so'] = '/usr/lib/x86_64-linux-gnu/pulseaudio/libpulsecommon-15.99.so'
_, missing = bundle([son / 'libexec/pactl', son / 'libexec/pacat'], son / 'lib')
assert not missing, missing

# 5. Licences des paquets Ubuntu repris, avec leurs versions exactes.
packages |= {'pulseaudio-utils'}
packages.discard('')
doc = app / 'usr/share/doc/ic7300-scope-desktop/composants-ubuntu'
doc.mkdir(parents=True)
lines = []
for p in sorted(packages):
    src = Path('/usr/share/doc') / p / 'copyright'
    shutil.copy(src.resolve(), doc / (p + '.copyright'))
    lines.append(text('dpkg-query', '-W', '-f', '${source:Package} ${source:Version} (${binary:Package})\n', p).splitlines()[0])
(doc / 'VERSIONS.txt').write_text('Paquets Ubuntu 22.04 (sources : https://launchpad.net/ubuntu/+source/NOM/VERSION)\n' + '\n'.join(lines) + '\n')
shutil.copy(here / 'LICENCES.md', app / 'usr/share/doc/ic7300-scope-desktop/LICENCES-APPIMAGE.md')

# 6. Menu et icône.
desktop = (app / 'usr/share/applications/ic7300-scope-desktop.desktop')
desktop.write_text(re.sub(r'(?m)^TryExec=.*\n', '', desktop.read_text()))
shutil.copy(desktop, app)
icon = app / 'usr/share/icons/hicolor/scalable/apps/ic7300-scope-desktop.svg'
shutil.copy(icon, app); (app / '.DirIcon').symlink_to(icon.name)

# Rien d'utile n'a été retiré : bibliothèques et modèle CW chargés pour de vrai.
run(app / 'AppRun', '--self-test', env={'PATH': '/usr/bin:/bin', 'HOME': '/tmp'})
for _ in range(5):                                       # l'affichage démarre à chaque fois
    run(python, '-I', '-B', '-c', 'import pyqtgraph; from PyQt5 import QtWidgets, QtSvg; QtWidgets.QApplication([])', env={'QT_QPA_PLATFORM': 'offscreen', 'HOME': '/tmp'})
for p in app.rglob('__pycache__'): shutil.rmtree(p)
# Modules déjà compilés : l'AppImage est en lecture seule, Python ne pourrait pas les garder d'un lancement à l'autre.
subprocess.run([python, '-I', '-m', 'compileall', '-q', '-j', '4', '--invalidation-mode', 'unchecked-hash',
                '-s', app, '-p', '/', std, lib], stdout=subprocess.DEVNULL)
# glibc réellement exigée
versions = set()
for p in app.rglob('*'):
    if p.is_file() and not p.is_symlink() and p.open('rb').read(4) == b'\x7fELF':
        versions |= {tuple(map(int, v.split('.'))) for v in re.findall(r'GLIBC_(\d+\.\d+)', text('objdump', '-T', p))}
print('glibc exigée :', max(versions))
version = (lib / 'VERSION').read_text().strip()
target = out / f'IC-7300-Scope-{version}-x86_64.AppImage'
run('chmod', '+x', tools / 'appimagetool')
run(tools / 'appimagetool', '--appimage-extract-and-run', '--no-appstream', '--runtime-file', tools / 'runtime', app, target,
    env={'ARCH': 'x86_64', 'PATH': '/usr/bin:/bin', 'HOME': '/tmp', 'VERSION': version})
print(text('du', '-sh', app), target.stat().st_size // 2**20, 'Mio')
