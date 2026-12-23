# PyInstaller recipe for HazCheques.exe (one file, no console window)
a = Analysis(['chequecrop.py'], datas=[('micr_templates.npz', '.'), ('fonts', 'fonts'),
                                          ('icon/chequecrop.ico', 'icon')],
             excludes=['matplotlib', 'scipy', 'pandas', 'IPython', 'unittest', 'pydoc_data', 'tkinter',
                       'PySide6.QtNetwork', 'PySide6.QtQml', 'PySide6.QtQuick'])
# drop OpenCV's video (ffmpeg) library: the app never reads video, and it is ~25 MB
# drop Qt parts a plain window never uses (3D fallback, web/QML, network, extra formats)
UNUSED = ('ffmpeg', 'opengl32sw', 'd3dcompiler', 'qt6qml', 'qt6quick', 'qt6network', 'qt6pdf', 'qt6svg',
          'qt6virtualkeyboard', 'qt6opengl', 'imageformats', 'networkinformation', 'plugins/tls', 'platforminputcontexts',
          'qdirect2d', 'qminimal', 'qoffscreen')
a.binaries = [b for b in a.binaries if not any(u in b[0].lower().replace('\\', '/') for u in UNUSED)]
a.datas = [d for d in a.datas if 'translations' not in d[0].lower()]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, name='HazCheques', console=False, upx=False,
          icon='icon/chequecrop.ico', version='version_info.txt')
