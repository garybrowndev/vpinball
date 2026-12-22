"""Ready-made files that never change under a build. Every set lies in a folder named by what it is made of.

    python -X utf8 ready.py keep <work folder> <file> [...]    a file made by hand or by another program: a copy with its content in its name;
                                                               prints the name for the looks file
    python -X utf8 ready.py list <work folder>                 the sets on disk: size, age, the builds that used them. Deletes nothing

Two kinds of files, one rule: other numbers, other name. Nothing is ever written over, so a build of an older branch, or one that is running,
still finds its own. Old sets stay until a person clears them.
1. What our scripts draw from numbers (plates.py, hardware_look.py, flat_art.py, floor_views.py, backglass.py). The folder is
   <out>/<name>-<hash>, the hash made of all that goes in: the numbers, the files they name, the scripts' own code. Whoever wants the files asks
   get(): it finds the folder that fits, or makes it, whole or not at all.
2. What comes from outside (a figure out of Blender, a picture worked on by hand). `keep` puts the content's hash into the file's name, the looks
   file names that file, and check() stops a build when the content isn't what the name says."""
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time

DONE = 'ready.json'                                        # written last: a folder without it is no set
KEPT = re.compile(r'-([0-9a-f]{12})\.[A-Za-z0-9]+$')
_sums, USED = {}, []                                       # USED: every set and kept file this run asked for


def content(path):
    """a file's hash; read once per run as long as the file stays the same"""
    s = os.stat(path)
    k = (os.path.abspath(path), s.st_size, s.st_mtime_ns)
    if k not in _sums:
        with open(path, 'rb') as f:
            _sums[k] = hashlib.sha256(f.read()).hexdigest()
    return _sums[k]


def plain(v):
    """numbers without the remarks (keys with _ in front, "src", "why", "note"): a remark makes no new picture"""
    if isinstance(v, dict):
        return {str(k): plain(w) for k, w in v.items() if str(k)[:1] != '_' and k not in ('src', 'why', 'note')}
    if isinstance(v, (list, tuple)):
        return [plain(w) for w in v]
    return v


def key(numbers, files=(), scripts=()):
    """12 signs for all that goes into a set. files: their contents count, not their names; scripts: names beside this one"""
    here = os.path.dirname(os.path.abspath(__file__))
    a = [plain(numbers), [content(f) for f in files], [content(os.path.join(here, s)) for s in scripts]]
    return hashlib.sha256(json.dumps(a, sort_keys=True, default=float).encode()).hexdigest()[:12]


def folder(root, out, name, k):
    return os.path.join(root, *out.replace('\\', '/').split('/'), '%s-%s' % (name, k))


def there(d):
    return os.path.exists(os.path.join(d, DONE))


def words(v):
    """every text in a piece of JSON: which photos does it name?"""
    return {v} if isinstance(v, str) else set().union(*[words(w) for w in (v.values() if isinstance(v, dict) else v)], *([map(str, v)] if isinstance(v, dict) else [])) if isinstance(v, (dict, list, tuple)) else set()


def get(d, make, say=print):
    """the folder d with its files: as it is, or made now by make(an empty folder). Returns d"""
    USED.append(d)
    if there(d):
        return d
    up, t = os.path.dirname(d), time.time()
    os.makedirs(up, exist_ok=True)
    new = tempfile.mkdtemp(prefix='.new-%s-' % os.path.basename(d), dir=up)
    try:
        make(new)
        with open(os.path.join(new, DONE), 'w', encoding='utf-8') as f:
            json.dump({'made': time.strftime('%Y-%m-%dT%H:%M:%S'), 'seconds': round(time.time() - t, 1), 'files': {n: content(os.path.join(new, n)) for n in sorted(os.listdir(new)) if os.path.isfile(os.path.join(new, n))}}, f, indent=1)
        for i in range(40):                                # a virus scanner may hold a new file for a moment
            if there(d):                                   # another build was quicker: the same numbers, the same files
                break
            try:
                if os.path.isdir(d):                       # left behind by a run that was killed
                    shutil.rmtree(d)
                os.rename(new, d)
                break
            except PermissionError:
                time.sleep(.25)
        else:
            raise SystemExit('ready: can\'t put %s in its place: something holds a file in %s' % (os.path.basename(d), new))
        say('ready: made %s in %.0f s' % (d, time.time() - t))
    finally:
        shutil.rmtree(new, ignore_errors=True)
    return d


def check(root, name):
    """the full path of a kept file; stops when its content isn't what its name says"""
    f = os.path.join(root, name)
    m = KEPT.search(name)
    if not os.path.exists(f):
        raise SystemExit('ready: %s is not there' % f)
    if name.replace('\\', '/').startswith('models/'):
        USED.append(f)
        if not m:
            raise SystemExit('ready: %s: a file below models/ can change under a build. Give it a name with its content: python -X utf8 ready.py keep %s %s' % (name, root, f))
    if m and content(f)[:12] != m[1]:
        raise SystemExit('ready: %s was changed after it was named: its content is %s now. Give the new one a name of its own: ready.py keep' % (f, content(f)[:12]))
    return f


def parts(path):
    """a toy's parts list (plates.py) with full paths: the list names its files as they lie beside it"""
    with open(path, encoding='utf-8') as f:
        d = json.load(f)
    for p in d.values():
        for k in ('mesh', 'image'):
            p[k] = os.path.join(os.path.dirname(os.path.abspath(path)), p[k]).replace('\\', '/')
    return d


def note(root, path):
    """what this run used, one line each: `list` reads it"""
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(''.join('%s\n' % n for n in sorted({os.path.relpath(d, root).replace('\\', '/') for d in USED})))


def keep(root, path):
    """a copy of the file with its content in its name, beside it. Returns the name below root"""
    a, ext = os.path.splitext(path)
    dst = '%s-%s%s' % (re.sub(r'-[0-9a-f]{12}$', '', a), content(path)[:12], ext)
    if not os.path.exists(dst):
        shutil.copy2(path, dst + '.new')
        os.replace(dst + '.new', dst)
    return os.path.relpath(dst, root).replace('\\', '/')


def listing(root):
    used = {}
    b = os.path.join(root, 'build')
    for r in os.listdir(b) if os.path.isdir(b) else []:
        f = os.path.join(b, r, 'ready.txt')
        for line in open(f, encoding='utf-8') if os.path.exists(f) else []:
            used.setdefault(line.strip(), []).append(r)
    total = 0
    for at, dirs, files in os.walk(os.path.join(root, 'models')):
        for n in dirs:
            if n.startswith('.new-'):
                print('%-60s half made: a run was killed (or is at it)' % os.path.relpath(os.path.join(at, n), root).replace('\\', '/'))
        if DONE in files:
            n = sum(os.path.getsize(os.path.join(at, f)) for f in files)
            total += n
            name = os.path.relpath(at, root).replace('\\', '/')
            print('%-60s %7.1f MB  %5.1f days  %s' % (name, n / 1e6, (time.time() - os.path.getmtime(os.path.join(at, DONE))) / 86400, ', '.join(used.get(name, ['no build']))))
    print('%.0f MB in all' % (total / 1e6))


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['keep'] and len(a) > 2:
        for f in a[2:]:
            print(keep(a[1], f))
    elif a[:1] == ['list'] and len(a) == 2:
        listing(a[1])
    else:
        raise SystemExit(__doc__)
