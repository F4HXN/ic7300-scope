# Licences de l'AppImage

Le code d'IC-7300 Scope (auteur : F4HXN) est sous **licence MIT**.

L'AppImage contient aussi **PyQt5**, sous **GPL version 3**. Le fichier AppImage, pris comme un tout,
est donc distribué selon la **GPL version 3**. Le code de l'appli seul reste utilisable sous MIT.

| Composant | Licence | Sources |
|---|---|---|
| PyQt5, PyQt5-sip | GPL v3, BSD (sip) | https://pypi.org/project/PyQt5/#files |
| Qt 5 | LGPL v3 | https://download.qt.io/archive/qt/5.15/ |
| Python | PSF | https://github.com/astral-sh/python-build-standalone |
| NumPy, SciPy, pyserial | BSD | https://pypi.org |
| pyqtgraph | MIT | https://pypi.org/project/pyqtgraph/ |
| ONNX Runtime, DeepCW | MIT | https://github.com/microsoft/onnxruntime, https://github.com/e04/deepcw-engine |
| PulseAudio (pactl, parec…) et ses bibliothèques | LGPL v2.1 et autres | `composants-ubuntu/VERSIONS.txt` |

Les textes complets sont dans les dossiers `*.dist-info` des bibliothèques Python et dans
`composants-ubuntu/`. Les scripts de construction sont dans `desktop/packaging/appimage/` du dépôt
https://github.com/F4HXN/ic7300-scope.
