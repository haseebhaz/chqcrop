# PyInstaller recipe for ChequeCrop.exe (one file, no console window)
a = Analysis(['chequecrop.py'], datas=[('micr_templates.npz', '.')],
             excludes=['matplotlib', 'scipy', 'pandas', 'IPython', 'unittest', 'pydoc_data'])
# drop OpenCV's video (ffmpeg) library: the app never reads video, and it is ~25 MB
a.binaries = [b for b in a.binaries if 'ffmpeg' not in b[0].lower()]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, name='ChequeCrop', console=False, upx=False)
