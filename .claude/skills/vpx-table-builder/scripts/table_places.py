"""Where this title has its flippers, shooter lane, outlanes and drains: what the test harness and the reports need to know.

Worked out from the spec's parts. Until 2026-12-22 these were fixed numbers in gen_table.py, templates/autotest*.vbs and
suite_report.py; on Elvira every formula gives exactly the number that stood there (her packs are the same in every file).
The heights hang on the flipper pivots, the lane on the plunger: those two are what differs from table to table.
"""
import math
import re

MAIN = (('L', 'LeftFlipper'), ('R', 'RightFlipper'))   # the lower pair: names fixed, VPW's code and the harness use them


def is_left(p):
    """Does this flipper point right at rest, as a left one does (VPX: 0 = up, clockwise)? `side` in the spec overrides."""
    return p['side'] == 'L' if 'side' in p else float(p['start']) > 0


def flippers(spec):
    """One letter -> flipper part: L and R for the lower pair, then U, V, W ... for the others in the spec's order (or the
    part's own `key`). The letter names a flipper in test items (flip:U:50) and in suite.shots `flipper`."""
    by = {p['name']: p for p in spec['parts'] if p['type'] == 'flipper'}
    out = {k: by.pop(n) for k, n in MAIN if n in by}
    free = [c for c in 'UVWXYZ' if c not in {p.get('key') for p in by.values()}]
    for p in by.values():
        k = p.get('key') or free.pop(0)
        if not re.fullmatch('[A-Z]', k) or k in out:
            raise SystemExit('flipper %s: key %r is taken or not one capital letter' % (p['name'], k))
        out[k] = p
    return out


def flipper_word(spec, key):
    """How a report names this flipper: left, right, else the part's own name."""
    return {'L': 'left', 'R': 'right'}.get(key) or flippers(spec)[key]['name']


def main_pair(spec):
    f = flippers(spec)
    if 'L' not in f or 'R' not in f:
        raise SystemExit('the spec needs flippers named LeftFlipper and RightFlipper')
    return f['L'], f['R']


def plunger(spec):
    p = next((p for p in spec['parts'] if p.get('role') == 'impulse_plunger'), None)
    if not p:
        raise SystemExit('the spec needs a trigger with role impulse_plunger, where the ball rests in the shooter lane')
    return p


def places(spec):
    """The %NAMES% in templates/autotest*.vbs. In brackets: Elvira's value."""
    l, r = main_pair(spec)
    pl = plunger(spec)
    y = (l['y'] + r['y']) / 2
    v = {
        'LANE_X': pl['x'] - 47,          # (850) the shooter lane's left wall: right of it a ball is in the lane
        'LANE_REST_X': pl['x'] - 37,     # (860) a ball at rest in the lane
        'LANE_Y': pl['y'] - 115,         # (1900) below this a ball in the lane is on the plunger
        'LANE_LEFT_Y': pl['y'] - 135,    # (1880) above this it has left the plunger
        'BACK_Y': y - 326,               # (1450) a ball down here is back at the lanes and flippers
        'CRADLE_Y': y - 126,             # (1650) below this a ball lies on a raised bat
        'BATS_Y': y - 116,               # (1660) a ball that turns round below this touched a bat (suite_report.py)
        'BAT_TOP': y - 136, 'BAT_LOW': y - 16,         # (1640, 1760) the box of a ball in a cradle, or queued behind it
        'LEFT_BAT_A': l['x'] - 96, 'LEFT_BAT_B': l['x'] + 54,      # (180, 330)
        'RIGHT_BAT_A': r['x'] - 54, 'RIGHT_BAT_B': r['x'] + 96,    # (538, 688)
        'LEFT_LANES_X': l['x'] - 76, 'RIGHT_LANES_X': r['x'] + 76,   # (200, 668) outside these a ball that came down is in a lane
        'INPATH_Y': y - 276, 'AWAY_Y': y - 476,        # (1500, 1300) the inlane item: log the path from here, gone back up above that
        'TAP_FLY_MS': spec.get('test', {}).get('physics', {}).get('tap_fly_ms', 1200),   # a tap pass that takes longer didn't go straight over
        'LINE1_Y': y - 376, 'LINE2_Y': y - 726,        # (1400, 1050) the repeat item: where a shot's spread is measured
    }
    return {k: int(round(n)) for k, n in v.items()}


def fill(text, spec, where):
    """A template with its %NAMES% filled in. One left over is a mistake in the template."""
    for k, n in dict(places(spec), TAP_WAY=' '.join(map(str, tap_way(spec)))).items():
        text = text.replace('%' + k + '%', str(n))
    left = sorted(set(re.findall(r'%[A-Z][A-Z0-9_]+%', text)))
    if left:
        raise SystemExit('%s: no value for %s (scripts/table_places.py)' % (where, ' '.join(left)))
    return text


def middle_x(spec):
    l, r = main_pair(spec)
    return (l['x'] + r['x']) / 2


def middle_drain(spec, p):
    """The drain between the flippers (it catches a ball in a wider circle than the ones under the outlanes)."""
    l, r = main_pair(spec)
    return p.get('role') == 'drain' and l['x'] < p['x'] < r['x']


def lane_switch(spec):
    """The switch under the ball waiting on the plunger: suite.lane_switch, else the trigger at the plunger. 0: none."""
    n = spec.get('suite', {}).get('lane_switch')
    if n:
        return int(n)
    pl = plunger(spec)
    near = [(math.hypot(p['x'] - pl['x'], p['y'] - pl['y']), p['switch']) for p in spec['parts'] if p['type'] == 'trigger' and 'switch' in p and 'x' in p]
    d, sw = min(near, default=(999, 0))
    return int(sw) if d <= 60 else 0


def is_outlane(spec, p):
    """A lane switch whose ball goes to a drain. Some games name their lanes after letters (Deadpool: (B)OOM), so besides the
    label: right above a drain at the side."""
    if p['type'] != 'trigger' or 'switch' not in p:
        return False
    if p.get('role') == 'outlane' or 'outlane' in p.get('label', '').lower():
        return True
    return any(q.get('role') == 'drain' and not middle_drain(spec, q) and abs(p['x'] - q['x']) <= 40 and 0 < q['y'] - p['y'] <= 300 for q in spec['parts'])


def tap_way(spec):
    """The switches a ball closes only when it goes the long way from one flipper to the other: the lanes beside the slingshots, and the slingshots."""
    lanes = {p['switch'] for p in spec['parts'] if p['type'] == 'trigger' and 'switch' in p and (is_outlane(spec, p) or re.search(r'\breturn lane|inlane', p.get('label', ''), re.I))}
    return sorted(lanes | {p['switch'] for p in spec['parts'] if p.get('sling') and 'switch' in p})


def display(spec):
    """Width and height of the game's own display in pixels (table.display): 1360 x 768 on most Spike 2 games."""
    w, h = spec['table'].get('display') or (1360, 768)
    return int(w), int(h)
