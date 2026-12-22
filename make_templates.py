import sys, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, '.')
from chqcore import _norm, _glyphs
font = ImageFont.truetype(sys.argv[1], 120)
labels, vecs, aspects = [], [], []
for ch in "0123456789ABCD":
    im = Image.new("L", (200, 200), 0); ImageDraw.Draw(im).text((20, 20), ch, 255, font=font)
    a = (np.array(im) > 127).astype(np.uint8) * 255
    for blur in (0, 1):  # clean + slightly thickened (scanner bleed)
        b = cv2.dilate(a, np.ones((5, 5), np.uint8)) if blur else a
        ys, xs = np.where(b > 0)
        labels.append(ch); vecs.append(_norm(b).ravel())
        aspects.append((xs.max()-xs.min()+1)/(ys.max()-ys.min()+1))
np.savez("micr_templates.npz", labels=np.array(labels), vecs=np.array(vecs), aspects=np.array(aspects))
print(dict(zip(labels[::2], np.round(aspects[::2], 2))))
