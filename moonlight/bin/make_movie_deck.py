#!/usr/bin/env python3
"""Build ~/fs42-lib/moviesdeck: many shuffled passes of every movie (symlinks), so the Movies channel plays each
movie once before any repeats. Re-run to reshuffle, then rebuild the Movies catalog and schedule."""
import io, json, os, random, shutil, sys
LIB = os.path.expanduser("~/fs42-lib"); SRC = LIB + "/movies"; DECK = LIB + "/moviesdeck"
DESC = os.path.expanduser("~/FieldStation42/runtime/guide_desc.json")
PASSES = int(sys.argv[1]) if len(sys.argv) > 1 else 30
movies = sorted(f for f in os.listdir(SRC) if f.endswith(".mp4"))
shutil.rmtree(DECK, ignore_errors=True); os.makedirs(DECK)
desc = json.load(io.open(DESC, encoding="utf8"))
# drop any older deck entries
desc = {k: v for k, v in desc.items() if not (k[:4].isdigit() and k[4:7] == " - " and k[:4] != "" and k[7:].rsplit(".", 1)[0] in {m[:-4] for m in movies} and int(k[:4]) >= 1000)}
order, prev = [], None
for p in range(PASSES):
    deck = movies[:]
    while True:
        random.shuffle(deck)
        if prev is None or deck[0] != prev: break
    order += deck; prev = deck[-1]
for i, m in enumerate(order):
    stem = "%04d - %s" % (1000 + i, m[:-4])          # numbers start at 1000 so the guide's title cleaner keeps them out of the title
    os.symlink(os.path.join(SRC, m), os.path.join(DECK, stem + ".mp4"))
    if m[:-4] in desc: desc[stem] = desc[m[:-4]]
io.open(DESC, "w", encoding="utf8").write(json.dumps(desc, ensure_ascii=False, indent=1))
print(len(movies), "movies x", PASSES, "passes =", len(order), "links;", sum(1 for m in order if m[:-4] in desc), "have descriptions")
