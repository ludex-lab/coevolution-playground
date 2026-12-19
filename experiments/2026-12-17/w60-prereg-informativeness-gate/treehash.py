"""W60 build folder manifest and tree hash (stdlib). DONE-WHEN B20 rule with the X12 and X13 additions.
  * root = the experiment folder given as ROOT, by realpath;
  * every regular file anywhere under the root is listed, recursively;
  * excluded, and only these: root STAMP-A.txt, root STAMP-B.txt, root ORK-RECEIPT.txt, and root receipt copies
    whose name fullmatches ORK-RECEIPT-[0-9]{3}.txt (X12: root only, exactly 3 digits; subfolder copies and 4-digit
    names are listed);
  * a symbolic link anywhere under the root (file or folder) -> DENY symlink_present, exit 2; so is any FIFO, socket or device;
  * a name that is not valid UTF-8, or that contains a control character (U+0000..U+001F, U+007F), -> DENY bad_name, exit 2 (X13);
  * paths relative to the root, "/" separators, no leading "./", UTF-8 bytes as stored on disk;
  * sorted by UTF-8 bytes (LC_ALL=C order);
  * each line: <64 lowercase hex sha256 of the file bytes> + two ASCII spaces + <path> + LF, including after the last line;
  * tree hash = SHA-256 of the manifest bytes.
Stamp A (STAMP-A.txt) is exactly this manifest. It contains no seed.
Usage: python3 -I -B treehash.py --out DIR ROOT   (--out new empty folder, not ROOT or inside it). Writes DIR/manifest.txt."""
import hashlib, os, re, stat, sys
sys.dont_write_bytecode = True
def usage(msg):
    sys.stderr.write(f"usage: treehash.py --out DIR ROOT ({msg})\n"); sys.exit(2)
args = sys.argv[1:]
if args.count("--out") != 1: usage("--out is required exactly once")
i = args.index("--out"); rest = args[:i] + args[i + 2:]
if i + 1 >= len(args) or len(rest) != 1: usage("--out needs one value and exactly one ROOT")
OUTD = os.path.realpath(args[i + 1]); ROOT = os.path.realpath(rest[0])
if not os.path.isdir(ROOT): usage("ROOT must be a folder")
if OUTD == ROOT or OUTD.startswith(ROOT + os.sep): usage("--out must not be ROOT or inside it")
if os.path.exists(OUTD) and (not os.path.isdir(OUTD) or os.listdir(OUTD)): usage("--out must be a new empty folder")
EXCL_ROOT = {b"STAMP-A.txt", b"STAMP-B.txt", b"ORK-RECEIPT.txt"}
RECEIPT_ROOT = re.compile(rb"ORK-RECEIPT-[0-9]{3}\.txt", re.ASCII)
CTRL = re.compile(r"[\x00-\x1f\x7f]")
class Bad(Exception):
    def __init__(s, code, name): super().__init__(code); s.code = code; s.name = name
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""): h.update(chunk)
    return h.hexdigest()
def check_name(name, rel):
    try: s = name.decode("utf-8")
    except UnicodeDecodeError: raise Bad("bad_name", rel.decode("utf-8", "replace"))
    if CTRL.search(s): raise Bad("bad_name", rel.decode("utf-8", "replace"))
def manifest(root):
    rows = []
    stack = [b""]
    while stack:
        rel = stack.pop()
        d = os.path.join(os.fsencode(root), rel)
        for name in os.listdir(d):
            r = name if not rel else rel + b"/" + name
            check_name(name, r)
            st = os.lstat(os.path.join(os.fsencode(root), r))
            if stat.S_ISLNK(st.st_mode): raise Bad("symlink_present", r.decode("utf-8", "replace"))
            if stat.S_ISDIR(st.st_mode): stack.append(r)
            elif stat.S_ISREG(st.st_mode):
                if not rel and (r in EXCL_ROOT or RECEIPT_ROOT.fullmatch(r)): continue
                rows.append(r)
            else: raise Bad("symlink_present", r.decode("utf-8", "replace"))
    rows.sort()
    return b"".join(sha(os.path.join(os.fsencode(root), r)).encode() + b"  " + r + b"\n" for r in rows)
try: man = manifest(ROOT)
except Bad as e:
    sys.stderr.write(f"DENY {e.code}: {e.name}\n"); sys.exit(2)
os.makedirs(OUTD, exist_ok=True)
open(os.path.join(OUTD, "manifest.txt"), "wb").write(man)
print(f"files={man.count(chr(10).encode())} manifest_sha256={hashlib.sha256(man).hexdigest()} tree_sha256={hashlib.sha256(man).hexdigest()}")
