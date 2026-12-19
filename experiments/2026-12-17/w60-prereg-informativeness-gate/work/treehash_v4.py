"""W60 v4 folder manifest and tree hash (FIX-R3-2, stdlib). One fixed rule:
  * the root is the experiment folder (the folder given as ROOT), taken by realpath;
  * every regular file anywhere under the root is listed, recursively, except files whose path relative to the root is
    exactly STAMP-A.txt, STAMP-B.txt or ORK-RECEIPT.txt, and except every file inside the run's --out folder if that
    folder lies under the root (it must not; see B19);
  * a symbolic link anywhere under the root (file or folder) is an error: DENY symlink_present, exit 2; so is any other
    non-regular entry (FIFO, socket, device);
  * each path is relative to the root, with "/" separators, no leading "./", UTF-8 bytes as stored on disk;
  * paths are sorted by their UTF-8 bytes (LC_ALL=C order);
  * each line is "<64 lowercase hex sha256 of the file bytes>  <path>" (two ASCII spaces), LF after every line, including the last;
  * the manifest is those lines; the tree hash is the SHA-256 of the manifest bytes.
Stamp A is exactly this manifest of the experiment folder. The folder tree hash is the tree hash above.
Usage: python3 -I -B treehash_v4.py --out DIR ROOT   (--out new empty folder, not ROOT or inside it). Writes DIR/manifest.txt."""
import hashlib, os, stat, sys
sys.dont_write_bytecode = True
def usage(msg):
    sys.stderr.write(f"usage: treehash_v4.py --out DIR ROOT ({msg})\n"); sys.exit(2)
args = sys.argv[1:]
if args.count("--out") != 1: usage("--out is required exactly once")
i = args.index("--out"); rest = args[:i] + args[i + 2:]
if i + 1 >= len(args) or len(rest) != 1: usage("--out needs one value and exactly one ROOT")
OUTD = os.path.realpath(args[i + 1]); ROOT = os.path.realpath(rest[0])
if not os.path.isdir(ROOT): usage("ROOT must be a folder")
if OUTD == ROOT or OUTD.startswith(ROOT + os.sep): usage("--out must not be ROOT or inside it")
if os.path.exists(OUTD) and (not os.path.isdir(OUTD) or os.listdir(OUTD)): usage("--out must be a new empty folder")
EXCL = {b"STAMP-A.txt", b"STAMP-B.txt", b"ORK-RECEIPT.txt"}
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""): h.update(chunk)
    return h.hexdigest()
def manifest(root):
    rows = []
    stack = [b""]
    while stack:
        rel = stack.pop()
        d = os.path.join(os.fsencode(root), rel)
        for name in os.listdir(d):
            r = name if not rel else rel + b"/" + name
            st = os.lstat(os.path.join(os.fsencode(root), r))
            if stat.S_ISLNK(st.st_mode): raise ValueError(r.decode("utf-8", "replace"))
            if stat.S_ISDIR(st.st_mode): stack.append(r)
            elif stat.S_ISREG(st.st_mode):
                if r not in EXCL: rows.append(r)
            else: raise ValueError(r.decode("utf-8", "replace"))
    rows.sort()
    return b"".join(sha(os.path.join(os.fsencode(root), r)).encode() + b"  " + r + b"\n" for r in rows)
try: man = manifest(ROOT)
except ValueError as e:
    sys.stderr.write(f"DENY symlink_present: {e}\n"); sys.exit(2)
os.makedirs(OUTD, exist_ok=True)
open(os.path.join(OUTD, "manifest.txt"), "wb").write(man)
print(f"files={man.count(b'\n')} manifest_sha256={hashlib.sha256(man).hexdigest()} tree_sha256={hashlib.sha256(man).hexdigest()}")
