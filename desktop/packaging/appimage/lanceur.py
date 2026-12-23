"""Entrée de l'AppImage : l'appli, ou le serveur CAT avec --serveur."""
import os
from pathlib import Path
import runpy
import ssl
import sys

root = Path(__file__).resolve().parent
sys.path[:0] = [str(root / 'app'), str(root / 'runtime')]
sys.dont_write_bytecode = True
os.environ.setdefault('PYTHONDONTWRITEBYTECODE', '1')
# Le son passe par les outils de l'AppImage : même version partout (voir assembler.py).
os.environ['PATH'] = str(root.parents[1] / 'son/bin') + os.pathsep + os.environ.get('PATH', '/usr/bin:/bin')
# Certificats du système, dont l'emplacement dépend de la distribution, sinon ceux de l'AppImage.
if 'SSL_CERT_FILE' not in os.environ and not ssl.get_default_verify_paths().cafile:
    found = next((p for p in ('/etc/ssl/certs/ca-certificates.crt', '/etc/pki/tls/certs/ca-bundle.crt',
                              '/etc/ssl/ca-bundle.pem', '/etc/ssl/cert.pem') if os.path.isfile(p)), None)
    if found is None:
        import certifi
        found = certifi.where()
    os.environ['SSL_CERT_FILE'] = found

args = sys.argv[1:]
if '--version' in args:
    print('IC-7300 Scope Desktop ' + (root / 'VERSION').read_text().strip() + ' (AppImage)')
elif '--self-test' in args:
    runpy.run_module('desktop_selftest', run_name='__main__')
elif args[:1] == ['--serveur']:
    sys.argv = [str(root / 'app/cat_server.py'), *args[1:]]
    runpy.run_path(sys.argv[0], run_name='__main__')
else:
    runpy.run_path(str(root / 'app/ic7300_scope.py'), run_name='__main__')
