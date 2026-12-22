# Adds real scanned digit shapes (from known-good sample cheques) to the template set.
import sys, numpy as np, cv2, chqcore as c
truth = sys.argv[2]  # e.g. digits of MICR that must be matched exactly
d = np.load("micr_templates.npz"); labels=list(d["labels"]); vecs=list(d["vecs"]); asp=list(d["aspects"])
p = c.load_pages(sys.argv[1])[0]; added=0
for s in (1, 2, 3):
    img = cv2.resize(p, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC) if s > 1 else p
    for b in c.find_cheques(img):
        col=[]; txt=c.read_micr_line(img[b[1]:b[3], b[0]:b[2]], col)
        digits=[x for x in col if x[0].isdigit() and x[1] > 0.35]
        if "".join(x[0] for x in digits)[6:] != truth: continue
        for lab, sc, v, a in digits:
            labels.append(lab); vecs.append(v); asp.append(a); added+=1
o = np.argsort(np.array(labels), kind="stable")  # sort so no digit sequence (account no.) is stored
np.savez("micr_templates.npz", labels=np.array(labels)[o], vecs=np.array(vecs)[o], aspects=np.array(asp)[o])
print("added", added)
