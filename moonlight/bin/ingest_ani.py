import os, re, shutil, sys
folder, width = sys.argv[1], int(sys.argv[2])
src = os.path.expanduser("~/ani-work/" + folder); dst = os.path.expanduser("~/fs42-lib/" + folder)
os.makedirs(dst, exist_ok=True)
n = 0
for f in sorted(os.listdir(src)):
    m = re.search(r"Episode (\d+)\.(mp4|vtt)$", f)
    if not m: print("skip", f); continue
    new = "%0*d - %s" % (width, int(m.group(1)), f)
    shutil.move(os.path.join(src, f), os.path.join(dst, new)); n += 1
print(folder, "moved", n)
