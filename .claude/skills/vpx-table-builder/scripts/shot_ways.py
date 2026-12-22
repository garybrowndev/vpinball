"""The right ways for a shot to go, judged the same by suite_report.py and plot_tracks.py.

One shot can have several right endings, and which one is right can depend on what the game did (titles/<id>/rules.md): a
right orbit goes round to 32 when the game opened the control gate (coil 19), else into the top lanes and the pops.
A shot in the spec has `made` (one way), or `ways`, a list of:
    {"made": [81, 83, [63, 64], [65, 66, 67]], "when": {"coil 19": false}, "end": ["flippers"], "avoid": [2], "name": "gate shut"}
`made`: switches in order; a list inside it means any one of them. `when`: "coil N": true = the game had it on at some moment of
the shot, false = never; "motor N": "UP" = where that toy stood when the shot's first switch closed (the word the log uses). A
state the log never gave counts for every way. A repeat is right when it follows one way whose `when` holds.
"""
import re

COIL = re.compile(r"coil (\d+)\b.*\b(True|False)$")
MOTOR = re.compile(r"motor (\d+) \([^)]*\) (UP|DOWN|open|closed|lifted|down)\b")


def state_change(msg):
    """('coil 19', True) or ('motor 1', 'UP') when a log line says so, else None."""
    m = COIL.match(msg)
    if m:
        return 'coil ' + m.group(1), m.group(2) == 'True'
    m = MOTOR.match(msg)
    return ('motor ' + m.group(1), m.group(2)) if m else None


def one_of(m):
    return m if isinstance(m, list) else [m]


def text(made):
    return ', '.join(' or '.join(map(str, one_of(m))) for m in made)


def ways(shot):
    return shot.get('ways') or [{'made': shot.get('made', []), 'end': shot.get('end', ['flippers']), 'avoid': shot.get('avoid', [])}]


def progress(sw, made):
    """(how many of `made` closed in order, the index of the last of them, the one still missing or None)."""
    i = -1
    for n, m in enumerate(made):
        j = next((k for k in range(i + 1, len(sw)) if sw[k] in one_of(m)), None)
        if j is None:
            return n, i, m
        i = j
    return len(made), i, None


def holds(when, on, motors):
    """`on`: coils that were on at some moment of the shot; `motors`: where the toys stood when its first switch closed."""
    for k, v in (when or {}).items():
        if k.startswith('coil ') and (int(k[5:]) in on) != bool(v):
            return False
        if k.startswith('motor ') and k in motors and motors[k] != v:
            return False
    return True


def follow(sw, shot, on=(), motors=None):
    """The way this ball followed, or came closest to: (way, how many switches, index of the last, missing or None)."""
    all_ways = ways(shot)
    fit = [w for w in all_ways if holds(w.get('when'), on, motors or {})] or all_ways
    best = None
    for w in fit:
        n, i, miss = progress(sw, w['made'])
        if miss is None:
            return w, n, i, None
        if best is None or n > best[1]:
            best = (w, n, i, miss)
    return best
