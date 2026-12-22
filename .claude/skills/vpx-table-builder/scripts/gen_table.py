"""Turn a table spec (titles/<set>/spec.json) into a VPZ folder pack that VPX's -Convert packs into a .vpx.

    python -I gen_table.py <spec.json> <template pack folder> <out pack folder> <work folder> [--autotest]

Usually run through Build-Table.ps1. --autotest adds templates/autotest.vbs and its AutoTestTimer (test builds only).

The work folder (on SERVER, outside the repo) holds the title's source material: the playfield image the spec names.
Stern's manual art and photos never go into the repo.

The template pack is the repo's src/assets/exampleTable.vpz: every part we write starts as a copy of one of its
parts (so every key the part's loader expects is there), then gets the spec's name, place and settings. VPX ignores
unknown or misspelt keys without a word, so after packing, convert the .vpx back to a pack and diff it with this one
(SKILL.md, step "round trip").

The script is built from templates/spike2-native.vbs: the spec's switches, kickers and coils become the
handlers between the  '#BEGIN GENERATED'  and  '#END GENERATED'  markers.
"""
import copy, json, math, os, re, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # Build-Table runs this with python -I, which leaves the script's own folder out
import gen_sounds
import looks_build
import shot_ways
import table_places as places

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)

# template part (in exampleTable.vpz/parts) for each spec type
TEMPLATES = {
    'flipper': 'LeftFlipper',
    'wall': 'LeftSlingShot',
    'bumper': 'Bumper1',
    'trigger': 'sw6',
    'kicker': 'Drain',
    'timer': 'RollingTimer',
    'gate': 'Gate',
    'target': 'sw11',      # a hittarget
    'droptarget': 'sw11',  # the same hittarget part as a drop target (target_type 2)
    'spinner': 'Spinner',
    'light': 'l2',
    'ramp': 'Ramp1',
    'post': 'LeftSlingShot',   # a post is a small round wall (surface), see make_part
    'rubber': 'Rubber1',       # a collidable rubber (tube of `thickness` along a closed spline), hit events on
    'plunger': 'Plunger',      # the manual shooter (exampleTable's own plunger part)
}
# VPW physics materials, craft.md 1.3 (from the VPW example table's materials.json): elasticity, falloff, friction,
# scatter (degrees). The template pack has no zCol_* materials, so parts get these values with overwrite_physics on.
ZCOL = {
    'zCol_RubberBands': (0.85, 0.13, 0.9, 0),
    'zCol_RubberBands_Middles': (0.813, 0.15, 0.9, 0),
    'zCol_RubberPosts': (0.9, 0.1, 0.9, 1),
    'zCol_RubberPegs': (0.9, 0.1, 0.9, 0),
    'zCol_Sleeves': (0.765, 0.1, 0.9, 1),
    'zCol_Metal': (0.4, 0, 0.2, 0),
    'zCol_Plastics': (0.42, 0, 0.3, 0),
    'zCol_Wood': (0.4, 0.1, 0.3, 0),
    'SpringSteel': (0.1, 0, 0.2, 0),   # ours, not VPW's: a thin guide or diverter blade that gives, so the ball hugs it
    'zCol_Targets': (0.625, 0, 0.3, 1),
    'zCol_DropTarget': (0.625, 0.05, 0.3, 1),
}
# Opt-in VPW physics: spec "table": {"physics": "vpw"} (absent: none of this, the pack is what it was without it).
# m7-physics-plan.md steps 2-3. [VPWS:n] = the VPW ROM Example Table 1.7 script.vbs line n
# (github.com/jsm174/vpw-example-tables @ 977143d), which templates/vpw-physics.vbs copies.
# Table: playfield friction (VPW example table gamedata 0.22; [VPWS:2370] 0.15-0.25), element scatter [VPWS:2374], slope
# (example gamedata 6.5; Elvira manual "recommended 6.5 pitch"). A title overrides any of them in its "table" block.
VPW_TABLE = {'friction': 0.22, 'default_scatter': 2.0, 'slope': 6.5}
# Flipper part values per era ("table": {"era": ...}, default "90s+"), [VPWS:2414-2425]. Mass 1 on 10.8 is 1.14 on 10.9
# (docs/Upgrading Table 10.9.0.md). EOS torque 0.375 is right only with FlipperTricks running; with the F12 option
# "VPW physics" off the script puts 0.75 back (BldVpwApply). Only eras whose InitPolarity block is in the template.
VPW_FLIPPER = {
    '90s+': {'mass': 1.14, 'strength': 3250.0, 'elasticity': 0.88, 'elasticity_falloff': 0.15, 'friction': 0.9,
             'return': 0.055, 'ramp_up': 2.5, 'scatter': 0.0, 'torque_damping': 0.375, 'torque_damping_angle': 6.0},
}
VPW_FLIPPERS = (('LeftFlipper', 'LF'), ('RightFlipper', 'RF'))   # the two flippers VPW's code names
VPW_PLAIN_EOS = {'torque_damping': 0.75, 'torque_damping_angle': 6.0}   # a flipper without FlipperTricks (docs/PhysicValues.txt)
# assets the table keeps from the template (everything else is dropped)
KEEP_IMAGES = ['ball_HDR', 'Scratches', 'environment', 'ColorGradeLUT256x16_ConSat']
GROUP = 'Layout'


def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def save(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write('\n')


def signed_area(pts):
    return sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts))) / 2


def dragpoints(template_dp, pts, sling=None):
    """Closed wall outline. VPX's own walls wind with a negative signed area (y down); a sling flag on point i makes
    the segment i -> i+1 the kicking face. `sling` is [a, b] in the spec's point order."""
    order = list(range(len(pts)))
    if signed_area(pts) > 0:
        order.reverse()
    out = []
    for k, i in enumerate(order):
        dp = copy.deepcopy(template_dp)
        dp['center'] = {'x': float(pts[i][0]), 'y': float(pts[i][1])}
        dp['smooth'] = False
        nxt = order[(k + 1) % len(order)]
        dp['slingshot'] = bool(sling) and {i, nxt} == set(sling)
        out.append(dp)
    if sling and not any(d['slingshot'] for d in out):
        raise SystemExit(f'sling segment {sling} is not an edge of the outline')
    return out


def guide_outline(line, thick):
    """A closed outline for a thin guide wall along a polyline (e.g. a path traced from the manual's vector figure):
    the polyline offset by +-thick/2 along the averaged segment normals."""
    n = len(line)
    norms = []
    for i in range(n):
        a, b = line[max(i - 1, 0)], line[min(i + 1, n - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1.0
        norms.append((-dy / L * thick / 2, dx / L * thick / 2))
    left = [[round(x + nx, 1), round(y + ny, 1)] for (x, y), (nx, ny) in zip(line, norms)]
    right = [[round(x - nx, 1), round(y - ny, 1)] for (x, y), (nx, ny) in zip(line, norms)]
    return left + right[::-1]


def vpw_era(spec):
    """None without VPW physics (spec table.physics absent), else the flipper era."""
    tb = spec['table']
    if tb.get('physics') is None:
        return None
    if tb['physics'] != 'vpw':
        raise SystemExit('table.physics %r: "vpw" or absent' % tb['physics'])
    era = tb.get('era', '90s+')
    if era not in VPW_FLIPPER:
        raise SystemExit('table.era %r: one of %s (another era needs its InitPolarity block, VPW script.vbs:2442-2579, '
                         'in templates/vpw-physics.vbs)' % (era, sorted(VPW_FLIPPER)))
    names = {p['name'] for p in spec['parts'] if p['type'] == 'flipper'}
    if not all(n in names for n, _ in VPW_FLIPPERS):
        raise SystemExit('table.physics "vpw" needs flippers named LeftFlipper and RightFlipper (VPW\'s code names them)')
    return era


def vpw_parts(spec, base_radius, end_radius):
    """The parts VPW's flipper code needs: TriggerLF / TriggerRF and CorTimer (10 ms, the ball speeds the dampeners read
    [VPWS:190-192]). The trigger is the area within 27 units of the bat, all round it, from its rest angle to 3 degrees past
    its end angle [VPWS:2403-2404]. Until 2026-12-21 it was a pie slice with its point on the pivot, which a ball resting
    on the first quarter of the bat is never in: shots from there missed VPW's aim correction. Measured on Elvira, old -> fixed (degrees
    right of straight up): 10 % of the bat -2 -> -5, 25 % 4 -> -3, 42 % 4 -> 0, 55 % 6 -> 5, 67 % and more the same. VPW's Iron Maiden
    and Medieval Madness, and 8 of the 9 other tables read that have this trigger, hold a resting ball at every place on the bat."""
    out = []
    for p in spec['parts']:
        side = dict(VPW_FLIPPERS).get(p['name'])
        if p['type'] != 'flipper' or not side:
            continue
        s, e, L = float(p['start']), float(p['end']), float(p['length'])
        e2 = e + (3 if e > s else -3)
        n = max(2, int(math.ceil(abs(e2 - s) / 5)))          # the tip every 5 degrees or less
        tip = lambda a, d=L: (p['x'] + d * math.sin(math.radians(a)), p['y'] - d * math.cos(math.radians(a)))   # VPX: 0 = up, clockwise
        disks = [(p['x'], p['y'], base_radius + 27)] + [(*tip(s + (e2 - s) * k / n), end_radius + 27) for k in range(n + 1)]
        # 24-sided disks drawn around the circles, so no side cuts inside the 27
        hull = convex_hull([(x + r / math.cos(math.pi / 24) * math.cos(k * math.pi / 12), y + r / math.cos(math.pi / 24) * math.sin(k * math.pi / 12))
                            for x, y, r in disks for k in range(24)])
        hull = [[round(x, 1), round(y, 1)] for x, y in hull]
        for a in (s, e):                                     # a ball resting on the bat, down or up, must be in it, at any place
            up = 90 if e > s else -90
            for d in range(0, int(L) + 1, 6):
                (bx, by), h = tip(a, d), base_radius + (end_radius - base_radius) * d / L + 25
                q = (bx + h * math.sin(math.radians(a + up)), by - h * math.cos(math.radians(a + up)))
                if not all((x2 - x1) * (q[1] - y1) - (y2 - y1) * (q[0] - x1) >= 0 for (x1, y1), (x2, y2) in zip(hull, hull[1:] + hull[:1])):
                    raise SystemExit(f"Trigger{side}: a ball resting {d} down the bat at {a} degrees is outside it")
        out.append({'type': 'trigger', 'name': 'Trigger' + side, 'x': p['x'], 'y': p['y'], 'vpw_outline': hull,
                    'src': 'VPW flipper trigger for %s: 27 units all round the bat (VPW script.vbs:2403-2404)' % p['name']})
    out.append({'type': 'timer', 'name': 'CorTimer', 'interval': 10, 'enabled': True})
    return out


def set_physics(part, name):
    """Give a part a VPW zCol_* material's values (ZCOL) as its own physics."""
    if name not in ZCOL:
        raise SystemExit(f'unknown physics {name!r}: one of {sorted(ZCOL)}')
    part['elasticity'], part['elasticity_falloff'], part['friction'], part['scatter'] = (float(v) for v in ZCOL[name])
    part['physics_material'] = ''
    part['overwrite_physics'] = True


def target_physics(p):
    """The zCol_* physics of a standup or drop target: the spec's "physics", else VPW's for its type."""
    return p.get('physics') or ('zCol_DropTarget' if p['type'] == 'droptarget' else 'zCol_Targets')


def convex_hull(pts):
    """Monotone chain; returns the hull with positive signed_area (the formula above), no collinear points."""
    pts = sorted(set((float(x), float(y)) for x, y in pts))
    if len(pts) < 3:
        return pts
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for q in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], q) <= 0:
            lower.pop()
        lower.append(q)
    for q in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], q) <= 0:
            upper.pop()
        upper.append(q)
    return lower[:-1] + upper[:-1]


def rubber_path(posts, R, step=math.pi / 8):
    """Drag points for a rubber whose centreline wraps the posts at distance R from each post centre (R = post radius +
    half the rubber's thickness). One post: a circle. Two or more: the outline of a band stretched around them, i.e. the
    convex hull of the circles: an arc around each hull post, joined by straight runs along the outer tangents.
    Returns [(x, y, smooth)] in the templates' winding (Rubber1, Ring001: angle about the centre decreasing in x/y).
    The tangent points are not smooth, so VPX's spline (dragpoint.h GetRgVertex) draws each straight run as a line."""
    if len(posts) == 1:
        (cx, cy), = posts
        n = max(8, int(math.ceil(2 * math.pi / step)))
        return [(cx + R * math.cos(-k * 2 * math.pi / n), cy + R * math.sin(-k * 2 * math.pi / n), True) for k in range(n)]
    hull = convex_hull(posts)
    if len(hull) < len(set(map(tuple, posts))):
        raise SystemExit(f'rubber posts {posts}: every post must be on the outside of the band (convex hull)')
    out = []
    m = len(hull)
    for i, (cx, cy) in enumerate(hull):
        (px, py), (nx_, ny_) = hull[i - 1], hull[(i + 1) % m]
        # outward normals of the edges into and out of this post: an edge (dx, dy) turned -90 degrees, (dy, -dx)
        a_in = math.atan2(cy - py, cx - px) - math.pi / 2
        a_out = math.atan2(ny_ - cy, nx_ - cx) - math.pi / 2
        sweep = (a_out - a_in) % (2 * math.pi)
        n = max(1, int(math.ceil(sweep / step)))
        for k in range(n + 1):
            a = a_in + sweep * k / n
            out.append((cx + R * math.cos(a), cy + R * math.sin(a), 0 < k < n))
    return out[::-1]


def expand_parts(parts):
    """A post with "ring" (the ring's thickness) becomes the post plus a rubber ring around it, named <post>_ring."""
    out = []
    for p in parts:
        out.append(p)
        if p['type'] == 'post' and p.get('ring'):
            r = {'type': 'rubber', 'name': p['name'] + '_ring', 'x': p['x'], 'y': p['y'], 'radius': p['radius'],
                 'thickness': p['ring']}
            for k in ('ring_material', 'ring_height', 'ring_physics'):
                if k in p:
                    r[k[5:]] = p[k]
            out.append(r)
    return out


def make_part(tpl_dir, p):
    t = p['type']
    if t == 'wall' and 'guide' in p:
        p = dict(p, points=guide_outline(p['guide'], float(p.get('thick', 8))))
    part = load(os.path.join(tpl_dir, 'parts', TEMPLATES[t] + '.json'))
    part['part_group'] = GROUP
    part['named_layer'] = GROUP
    part['ui_locked'] = False
    if 'center' in part and 'x' in p:
        part['center'] = {'x': float(p['x']), 'y': float(p['y'])}
    if t == 'flipper':
        part['start_angle'] = float(p['start'])
        part['end_angle'] = float(p['end'])
        part['flipper_radius_max'] = float(p['length'])
        part['image'] = ''
        part['material'] = 'Plastic White'
        part['rubber_material'] = 'Red Rubber'
    elif t == 'wall':
        part['dragpoints'] = dragpoints(part['dragpoints'][0], p['points'], p.get('sling'))
        h = float(p.get('height', 50))
        part['height_top'] = h
        part['droppable'] = bool(p.get('mech'))   # a wall a coil raises or drops (a post): spec 'mechs'
        # 'height_bottom': a raised part (a landing, a guide on it): balls on the playfield pass under it from 50 up
        part['height_bottom'] = float(p.get('height_bottom', 0))
        part['is_bottom_solid'] = bool(p.get('bottom_solid', False))   # a ceiling: a ball under it bounces off its underside
        part['visible'] = bool(p.get('visible', True))
        part['side_visible'] = part['visible']
        m = p.get('material', 'Plastic White') if part['visible'] else ''
        part['top_material'] = m
        part['side_material'] = m
        part['hitEvent'] = 'switch' in p or bool(p.get('sling'))
        part['slingshot_animation'] = False
        if not p.get('sling'):
            # VPW wall physics (zCol_Metal / zCol_Plastics). Until M6.8 this was overwrite_physics False with no physics
            # material, so VPX used its default material: elasticity, friction and scatter all 0 (surface.cpp SetupHitObject).
            # Every wall hit was a dead stop (m7-physics-plan.md; lesson 45)
            set_physics(part, p.get('physics') or ('zCol_Metal' if 'Metal' in p.get('material', '') else 'zCol_Plastics'))
    elif t == 'bumper':
        part['radius'] = float(p.get('radius', 45))
        # VPW standard pop physics (craft.md: force 12-15, hit threshold 1.6-2, scatter 2). The template's force 7 /
        # threshold 1 fired on a touch and kicked weakly: balls bounced between the pops and never left (#46, lesson 42)
        part['force'] = float(p.get('force', 13))
        part['threshold'] = float(p.get('threshold', 1.8))
        part['scatter'] = float(p.get('scatter', 2))
        part['height_scale'] = float(p.get('height_scale', part['height_scale']))   # a pop under a ramp must stay below its floor (Elvira's lower pop)
    elif t == 'trigger':
        r = float(p.get('radius', 25))
        part['radius'] = r
        part['shape'] = 1          # a wire rollover; its hit area is the drag-point outline, NOT the radius
        # (only Star and Button shapes use the radius: src/parts/trigger.cpp). The template's outline sits elsewhere
        # on its table, so rebuild it around this trigger, or the trigger never fires (measured 2026-12-20).
        dp0 = part['dragpoints'][0]
        part['dragpoints'] = dragpoints(dp0, [[p['x'] - r, p['y'] - r], [p['x'] + r, p['y'] - r], [p['x'] + r, p['y'] + r], [p['x'] - r, p['y'] + r]])
        part['visible'] = p.get('role') not in ('impulse_plunger', 'flap_in', 'magnet')
        part['enabled'] = True
        # a switch on a ramp (an opto, a ramp rollover): "surface" names the ramp, and VPX puts the trigger at the ramp's
        # height there (PinTable::GetSurfaceHeight looks up walls and ramps)
        part['surface'] = p.get('surface', '')
        if 'vpw_outline' in p:   # a VPW flipper trigger (vpw_parts): its own outline, shape 0 = TriggerNone, not drawn,
            part['dragpoints'] = dragpoints(dp0, p['vpw_outline'])   # hit height 150 (VPW's Trigger.TriggerLF.json)
            part['shape'] = 0
            part['visible'] = False
            part['hit_height'] = 150.0
    elif t == 'kicker':
        part['radius'] = float(p.get('radius', 25))
        part['type'] = 0           # invisible
        part['orientation'] = float(p.get('kick_angle', 0))
        part['surface'] = p.get('surface', '')          # a kicker on a ramp (a lock's exit onto a ramp return)
        part['enabled'] = bool(p.get('enabled', True))  # a lock's exit kicker is off: it only makes and kicks balls,
        # it must not catch one rolling past (core.vbs cvpmBallStack.KickOut creates the ball, then kicks it)
    elif t == 'plunger':   # the manual shooter (PlungerKey pulls and fires it: BldPlungerKey), an analog plunger drives it too
        part['center'] = {'x': float(p['x']), 'y': float(p['y'])}
        part['stroke'] = float(p.get('stroke', 80))
        part['width'] = float(p.get('width', 25))
        # release speed scales with speed_fire/100 x stroke (src/physics/hitplunger.cpp:258): a short stroke needs more
        part['speed_fire'] = float(p.get('speed_fire', 100))
        part['mech_plunger'] = True
        part['auto_plunger'] = False
        part['image'] = ''
        part['material'] = 'Metal'
        part['visible'] = bool(p.get('visible', True))
    elif t == 'timer':
        part['timer_interval'] = int(p.get('interval', 10))
        part['timer_enabled'] = bool(p.get('enabled', False))
    elif t == 'gate':
        part['rotation'] = float(p.get('rotation', 0))
        part['length'] = float(p.get('length', 80))
        part['two_way'] = bool(p.get('two_way', False))
        # VPX 10.9 gives a visible gate's bracket plates their own colliders, at +-0.335..0.349 x length along the axis,
        # and Collidable = False leaves them on (src/parts/gate.cpp AddBracketColliders, put_Collidable). A gate across an
        # orbit lane can stand a bracket in the ball's path: "bracket": false drops them (r80le: the open ControlGate's
        # bracket at 549,17 turned every full plunge down behind the house)
        part['show_bracket'] = bool(p.get('bracket', True))
    elif t in ('target', 'droptarget'):
        # a standup: rot_z -90 faces +x (right), 90 faces -x, 0 faces the player (template's banks: -75 / 70)
        part['position'] = {'x': float(p['x']), 'y': float(p['y']), 'z': 0.0, 'w': 0.0}
        part['rot_z'] = float(p.get('rot', 0))
        if 'size_x' in p:   # a wider face than the standard standup (Elvira's pop target 68, ~70 wide: m6-front-house-notes)
            part['size'] = dict(part['size'], x=float(p['size_x']))
        part['target_type'] = 4 if t == 'target' else 2   # HitTargetRectangle (standup) / DropTargetSimple
        if t == 'droptarget':   # a hit drops it by itself (hittarget.cpp: hit -> m_moveDown), firing _Dropped / _Raised
            part['is_dropped'] = False
            part['hitEvent'] = True
        part['image'] = ''
        part['material'] = 'Plastic White'
        # VPW target physics (m7-physics-plan.md 1.5). The template's 0.3 with falloff 0.5 returned 0.19 at speed 20
        set_physics(part, target_physics(p))
    elif t == 'spinner':
        part['rotation'] = float(p.get('rotation', 0))
        part['length'] = float(p.get('length', 70))
        part['image'] = ''
    elif t == 'ramp':
        # A ramp is a centreline of drag points. VPX's height at a point = that point's position_z + the straight slope from
        # height_bottom to height_top along the ramp's length (src/parts/ramp.cpp:321-324), so a ramp that climbs, turns and
        # comes back down is made of separate ramps with matching heights where they join (VPW does the same: craft.md 2.3)
        dp0 = part['dragpoints'][0]
        dps = []
        for q in p['points']:
            d = copy.deepcopy(dp0)
            d['center'] = {'x': float(q[0]), 'y': float(q[1])}
            d['position_z'] = float(q[2]) if len(q) > 2 else 0.0
            d['smooth'] = bool(p.get('smooth', True))
            dps.append(d)
        part['dragpoints'] = dps
        part['height_bottom'] = float(p.get('height_bottom', 0))
        part['height_top'] = float(p.get('height_top', 0))
        part['width_bottom'] = float(p.get('width_bottom', 80))
        part['width_top'] = float(p.get('width_top', p.get('width_bottom', 80)))
        part['type'] = int(p.get('ramp_type', 0))          # 0 flat (plastic), 1 4-wire, 2 2-wire, 3/4 3-wire, 5 1-wire
        if part['type']:                                   # a wire ramp's own width is not read: VPX collides it as wide as its wires are apart + 20, a
            if p.get('width_top', part['width_bottom']) != part['width_bottom']:                                    # single wire as wide as it is thick ("radius" in the file)
                raise SystemExit('ramp %s: VPX gives a wire ramp one width from end to end' % p['name'])            # (ramp.cpp GetRampVertex)
            part['radius' if part['type'] == 5 else 'wire_distance_x'] = part['width_bottom'] - (0 if part['type'] == 5 else 20)
        part['left_wall_height'] = float(p.get('wall', 62))
        part['right_wall_height'] = float(p.get('wall', 62))
        part['left_wall_height_visible'] = float(p.get('wall_visible', 40))
        part['right_wall_height_visible'] = float(p.get('wall_visible', 40))
        part['visible'] = bool(p.get('visible', True))
        part['collidable'] = bool(p.get('collidable', True))   # a second position of a moving ramp starts off (spec motors)
        part['material'] = p.get('material', 'Opacity80')
        part['image'] = ''
        part['hitEvent'] = False
    elif t == 'post':
        # A post is a round wall: a 16-sided outline around (x, y), collidable to its height. VPW collides rubber posts as
        # zCol primitives (craft.md 1.2); a wall collides the same way for a round post and needs no mesh. The template's
        # outline is elsewhere on its own table (lessons.md 5/11): rebuild it here. A ring (expand_parts) is its own part.
        r = float(p['radius'])
        circle = [[p['x'] + r * math.cos(a * math.pi / 8), p['y'] + r * math.sin(a * math.pi / 8)] for a in range(16)]
        part['dragpoints'] = dragpoints(part['dragpoints'][0], circle)
        part['height_top'] = float(p.get('height', 50))
        part['height_bottom'] = 0.0
        part['visible'] = bool(p.get('visible', True))
        part['side_visible'] = part['visible']
        m = p.get('material', 'Plastic White') if part['visible'] else ''
        part['top_material'] = m
        part['side_material'] = m
        part['slingshot_animation'] = False
        part['hitEvent'] = True    # VPW: every post in dPosts with hit events (craft.md 1.6)
        set_physics(part, p.get('physics', 'zCol_Plastics'))
    elif t == 'rubber':
        # A rubber is a tube `thickness` thick (an int in VPX, rubber.cpp WDTP) along a closed spline through its drag
        # points, at hit_height (rubber.cpp GenerateMesh). Its centreline runs at post radius + thickness/2 around the
        # post(s), so the inside of the tube touches the posts.
        th = int(round(float(p.get('thickness', part['thickness']))))
        posts = p['posts'] if 'posts' in p else [[p['x'], p['y']]]
        R = float(p.get('post_r', p.get('radius', 0))) + th / 2
        dp0 = part['dragpoints'][0]
        dps = []
        for x, y, smooth in rubber_path([[float(a), float(b)] for a, b in posts], R):
            d = copy.deepcopy(dp0)
            d['center'] = {'x': round(x, 3), 'y': round(y, 3)}
            d['smooth'] = smooth
            d['slingshot'] = False
            dps.append(d)
        part['dragpoints'] = dps
        part['thickness'] = th
        h = float(p.get('height', 25))   # the ball's centre (ball radius 25 VPU, def.h:723)
        part['hit_height'] = h
        part['height_top'] = h
        part['collidable'] = True
        part['visible'] = bool(p.get('visible', True))
        part['material'] = p.get('material', 'Rubber White')
        part['image'] = ''
        part['hitEvent'] = True
        part['rot_x'] = part['rot_y'] = part['rot_z'] = 0.0
        set_physics(part, p.get('physics', 'zCol_RubberPosts' if len(posts) == 1 else 'zCol_RubberBands'))
    elif t == 'light':
        # A classic (insert) light lights the playfield inside its drag-point outline, so give it its own circle
        # (the template's outline is elsewhere on its table, as with triggers).
        r = float(p.get('radius', 22))
        circle = [[p['x'] + r * math.cos(a * math.pi / 8), p['y'] + r * math.sin(a * math.pi / 8)] for a in range(16)]
        part['dragpoints'] = dragpoints(part['dragpoints'][0], p.get('outline', circle))   # outline: a shaped insert (an arrow)
        part['radius'] = float(p.get('falloff', r * 2))
        part['falloff_power'] = float(p.get('falloff_power', 2.0))
        part['color'] = int(p.get('color', 4243711))
        part['color2'] = int(p.get('color2', p.get('color', 4243711)))   # color: outer (falloff); color2: centre
        part['intensity'] = float(p.get('intensity', 10))
        part['bulb_light'] = bool(p.get('bulb', False))
        if part['bulb_light']:   # a raised light (a house window): glows at its height, not on the playfield
            part['height'] = part['bulb_halo_height'] = float(p.get('height', 100))
        part['show_bulb_mesh'] = False
        part['image'] = p.get('image', '')   # an insert in a playfield with art: the playfield's own image, lit through the lamp's outline
        part['state'] = 0.0
        part['fade_speed_up'] = 0.2
        part['fade_speed_down'] = 0.2
    return part


# Colours are VPX's 0x00BBGGRR ints
INSERT_COLOR = 255 + 192 * 256 + 64 * 65536        # warm yellow
GI_COLOR = 255 + 220 * 256 + 180 * 65536           # warm white
RGB_OFF_COLOR = 200 + 190 * 256 + 170 * 65536      # an unlit RGB insert: its clear plastic (BldRgbLed sets the colour once a channel lights)


def vpx_color(h):
    """'#rrggbb' (a colour as seen on screen or in a photo) -> VPX's 0x00BBGGRR int for a light. VPX uses a light's colour
    as linear light (src/utils/color.h convertColor: no gamma), so a screen colour is made linear first: given as is,
    orange #ff7810 came out salmon and warm windows yellow (r88lp picture)."""
    r, g, b = (round(255 * (int(h[i:i + 2], 16) / 255) ** 2.2) for i in (1, 3, 5))
    return r + g * 256 + b * 65536


# One light per RGB LED. core.vbs sets State (0..1, the channel's brightness) on whatever sits in Lights(n): for a channel
# that is a small object, which hands the level to its LED. VPX light colours are linear, so the levels go in as they are:
# the colour is the mix scaled to full, the light's State its brightness.
RGB_LED_VBS = """
' an RGB LED: one light, its colour mixed from three lamp numbers (red, green, blue)
Class BldRgbLed
	Public Part
	Private mR, mG, mB
	Public Sub Channel(i, v)
		Dim m, c
		If i = 0 Then mR = v
		If i = 1 Then mG = v
		If i = 2 Then mB = v
		m = mR
		If mG > m Then m = mG
		If mB > m Then m = mB
		If m > 0 Then c = RGB(CInt(255 * mR / m), CInt(255 * mG / m), CInt(255 * mB / m)) Else c = %d
		Part.Color = c : Part.ColorFull = c
		Part.State = m
	End Sub
End Class
Class BldRgbChannel
	Public Led, Index, Name
	Private mV
	Public Property Let State(v) : mV = v : Led.Channel Index, v : End Property
	Public Property Get State : State = mV : End Property
	Public Property Get X : X = Led.Part.X : End Property
	Public Property Get Y : Y = Led.Part.Y : End Property
End Class
Function BldRgbCh(led, i, n)
	Dim o : Set o = New BldRgbChannel
	Set o.Led = led : o.Index = i : o.Name = n
	Set BldRgbCh = o
End Function
""" % RGB_OFF_COLOR


def lights_from_figure(path):
    """Light parts from a lights file (titles/<set>/lights-*.json): figure readings plus the map to VPX units.
    An 'a-b' range is one RGB LED: one light part ('rgb': its three lamp numbers) whose colour the script mixes from the
    three channels (BldRgbLed). Three overlapping lights do not add up: an insert light is opaque, the top one hides the
    others, so every mixed colour showed as plain red or blue (r88lp picture).
    Inserts are classic lights (an opaque plastic, its colour visible unlit). GI, flashers, floods and pop lamps have no
    insert: bulb lights, a soft additive glow that fades to nothing at its edge.
    An entry's optional 5th element: "color"/"color2" ('#rrggbb', outer and centre: scripts/lamp_colors.py), "src";
    "at" [x, y] (VPX units: the drawn insert instead of the p22 label), "r" (its radius), "outline" (its corners),
    "height" (a glow's height: above the toy that would hide it)."""
    f = load(path)
    m = f['map']
    out, seen = [], {}
    for entry in f['lamps']:
        num, x22, y22, kind = entry[:4]
        extra = entry[4] if len(entry) > 4 else {}
        x = round(m['cx'] + (x22 - m['cx_fig']) * m['scale'])
        y = round(m['cy'] + (y22 - m['cy_fig']) * m['scale'])
        if '-' in num:
            a, b = (int(v) for v in num.split('-'))
            chans = list(zip(range(a, b + 1), 'RGB'))
        else:
            chans = [(int(num), None)]
        if 'at' in extra:
            x, y = extra['at']
        for lamp, ch in chans[:1]:
            k = seen.get(lamp, 0)
            seen[lamp] = k + 1
            p = {'type': 'light', 'name': 'L%d' % lamp + ('_%d' % k if k else ''), 'lamp': lamp, 'x': x, 'y': y,
                 'src': extra.get('src', 'fig p22 label (%s,%s)' % (x22, y22))}
            if kind == 'window':   # a house window: a bulb at window height (it is on the toy, not in the playfield)
                p.update(radius=14, falloff=30, intensity=2.5, bulb=True, height=extra.get('height', 100), color=INSERT_COLOR)
            elif kind == 'gi':
                p.update(radius=110, falloff=110, intensity=1.2, bulb=True, height=extra.get('height', 30), color=GI_COLOR)
            elif kind == 'flash' and 'r' not in extra:   # a dome; with a radius it is a flasher under an insert (below)
                p.update(radius=140, falloff=140, intensity=5, bulb=True, height=extra.get('height', 40), color=16777215)
            elif kind == 'flood':
                p.update(radius=180, falloff=180, intensity=2.5, bulb=True, height=extra.get('height', 60))
            elif kind == 'pop':
                p.update(radius=90, falloff=90, intensity=3, bulb=True, height=extra.get('height', 60), color=16777215)
            else:
                r = extra.get('r', 18)
                p.update(radius=r, falloff=round(r * 1.3, 1), falloff_power=0.5, intensity=5 if kind == 'flash' else 2.5, color=INSERT_COLOR)
                if 'outline' in extra:
                    p.update(outline=extra['outline'], falloff=round(1.1 * max(math.dist((x, y), q) for q in extra['outline']), 1))
            if ch:
                p['rgb'] = [c for c, _ in chans]
                p['color'] = p['color2'] = RGB_OFF_COLOR
            elif 'color' in extra:
                p['color'] = vpx_color(extra['color'])
                p['color2'] = vpx_color(extra.get('color2', extra['color']))
            out.append(p)
    return out


def lamp_channels(p):
    """The lamp numbers a light part answers to: [(lamp number, name in the lamp log)]. An RGB LED has three."""
    return [(n, 'L%d' % n) for n in p['rgb']] if p.get('rgb') else [(p['lamp'], p['name'])]


TEST_ITEMS = None   # set by build_script in test builds; main writes it beside the pack


def inside_any_wall(spec, x, y, margin):
    """True if a ball centred at x,y would overlap a collidable wall, post or bumper (grid points to skip)."""
    def inside(poly):
        c = False
        for i in range(len(poly)):
            (ax, ay), (bx, by) = poly[i - 1][:2], poly[i][:2]
            if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
                c = not c
        return c
    def near(poly):
        for i in range(len(poly)):
            (ax, ay), (bx, by) = poly[i - 1][:2], poly[i][:2]
            L = (bx - ax) ** 2 + (by - ay) ** 2
            t = 0 if L == 0 else max(0, min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / L))
            if math.hypot(x - ax - t * (bx - ax), y - ay - t * (by - ay)) < margin:
                return True
        return False
    for p in spec['parts']:
        if p['type'] == 'wall' and p.get('height_bottom', 0) < 50:   # a raised wall is over a ball on the playfield
            poly = guide_outline(p['guide'], float(p.get('thick', 8))) if 'guide' in p else p['points']
            if inside(poly) or near(poly):
                return True
        elif p['type'] in ('post', 'bumper') and math.hypot(x - p['x'], y - p['y']) < p.get('radius', 45) + margin:
            return True
    return False


def pop_start(spec, p):
    """Where the switch sweep lets a ball at a pop go, and how fast: from straight below when there is floor, else from the nearest side that has some
    (the draft of 2026-12-22 had a wall under two of its three pops: the ball lay in it and never touched them)."""
    for a in (0, 30, -30, 60, -60, 90, -90, 120, -120, 150, -150, 180):
        u, v = math.sin(math.radians(a)), math.cos(math.radians(a))
        if not any(inside_any_wall(spec, p['x'] + d * u, p['y'] + d * v, 24) for d in (70, 70 - (70 - 25 - p.get('radius', 45)) / 2)):
            return (p['x'] + round(70 * u), p['y'] + round(70 * v), round(-5 * u, 1) + 0.0, round(-5 * v, 1) + 0.0) if a else (p['x'], p['y'] + 70, 0, -5)
    return p['x'], p['y'] + 70, 0, -5


def lane_start(spec, p):
    """Where the switch sweep lets a ball at a rollover go, and how fast: 45 above it, nearer when a wall is there, else from the first side that has floor,
    toward the switch. A ball that starts in a wall is pushed through it (left loop of the draft, 2026-12-22), or lies in it for ever (the draft's hole under a hood,
    the same day). A ramp's switch is left as it was."""
    x, y = p['x'], p['y']
    if (p['type'] == 'trigger' or p.get('role') == 'vuk') and not p.get('surface') and inside_any_wall(spec, x, y - 45, 20):
        for d in (35, 28):
            if not inside_any_wall(spec, x, y - d, 20):
                return x, y - d, 0, 3
        for a in (s * k for k in range(15, 181, 15) for s in (1, -1)):
            u, v = math.sin(math.radians(a)), -math.cos(math.radians(a))
            if not any(inside_any_wall(spec, x + d * u, y + d * v, 22) for d in (45, 25)):
                return x + round(45 * u), y + round(45 * v), round(-5 * u, 1) + 0.0, round(-5 * v, 1) + 0.0
    return x, y - 45, 0, 3

def covered(spec, x, y, top=112):
    """Is a raised wall or a ramp over a ball at x,y, lower than `top`? (a ball lifted 60 reaches 110)"""
    for p in spec['parts']:
        if p['type'] == 'wall' and 0 < p.get('height_bottom', 0) < top:
            pts = p['points']
            for dx, dy in ((0, 0), (25, 0), (-25, 0), (0, 25), (0, -25)):
                odd = False
                for i in range(len(pts)):
                    (ax, ay), (bx, by) = pts[i - 1][:2], pts[i][:2]
                    if (ay > y + dy) != (by > y + dy) and x + dx < (bx - ax) * (y + dy - ay) / (by - ay) + ax:
                        odd = not odd
                if odd:
                    return True
        elif p['type'] == 'ramp' and p.get('collidable', True) and min(p.get('height_bottom', 0), p.get('height_top', 0)) < top:
            for (ax, ay), (bx, by) in zip([q[:2] for q in p['points']], [q[:2] for q in p['points'][1:]]):
                t = max(0, min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2 or 1)))
                if math.hypot(x - ax - t * (bx - ax), y - ay - t * (by - ay)) < max(p.get('width_bottom', 80), p.get('width_top', 80)) / 2 + 25:
                    return True
    return False


def check_geometry(spec):
    """Problems a ball would find before any test runs (#47: a crypt hood narrower than a ball, house targets standing
    in the stairs). Returns a list of sentences; the build stops on any."""
    errs = []
    walls = [p for p in spec['parts'] if p['type'] == 'wall']
    for k in spec['parts']:
        if k['type'] != 'kicker' or k.get('surface') or k.get('fit_ok'):   # on a ramp (above the walls), or inside a wall by design (fit_ok says why)
            continue
        others = dict(spec, parts=[p for p in spec['parts'] if p is not k])
        if inside_any_wall(others, k['x'], k['y'], 25.5):
            errs.append('kicker %s at %s,%s: a ball there (radius 25) overlaps a wall, post or bumper' % (k['name'], k['x'], k['y']))
    ramps = [r for r in spec['parts'] if r['type'] == 'ramp' and r.get('collidable', True)]
    def ramp_at(r, x, y):   # (inside the ramp's footprint, its height there)
        pts = r['points']; seg = []
        tot = sum(math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1)) or 1
        run = 0
        for i in range(len(pts) - 1):
            (ax, ay), (bx, by) = pts[i][:2], pts[i + 1][:2]
            L = math.hypot(bx - ax, by - ay) or 1
            t = max(0, min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / L ** 2))
            f = (run + t * L) / tot
            w = r.get('width_bottom', 80) + (r.get('width_top', r.get('width_bottom', 80)) - r.get('width_bottom', 80)) * f
            h = r.get('height_bottom', 0) + (r.get('height_top', 0) - r.get('height_bottom', 0)) * f
            seg.append((math.hypot(x - ax - t * (bx - ax), y - ay - t * (by - ay)) <= w / 2, h))
            run += L
        hits = [h for inside, h in seg if inside]
        return (bool(hits), min(hits) if hits else None)
    for t in spec['parts']:
        if t['type'] not in ('target', 'droptarget'):
            continue
        a = math.radians(t.get('rot', 0)); half = 0.69 * float(t.get('size_x', 32))   # the VPX standup mesh is x -0.69..0.66 times size x
        for s in (-half, 0, half):
            x, y = t['x'] + math.cos(a) * s, t['y'] + math.sin(a) * s
            for r in ramps:
                inside, h = ramp_at(r, x, y)
                if inside and h < 60:
                    errs.append('target %s (%s wide at %s,%s) reaches into ramp %s where it is %d high' % (t['name'], round(2 * half), t['x'], t['y'], r['name'], h))
                    break
    return sorted(set(errs))


def check_callbacks(script):
    """Subs called by name from strings must take the arguments the caller passes. core.vbs runs a vpmTimer.AddTimer
    string as `Execute cb & " " & arg` (src/scripts/core.vbs:287): "Name '" comments the arg out (0 arguments), "Name a'"
    passes a; a SolCallback string gets 1 (on/off). The compile check cannot see this: a mismatch is a run-time
    "Wrong number of arguments" on every call (Gary's M6.7 games: BldPostUp13; every autotest: BldExitCheck*, so the
    EXIT BLOCKED check never ran)."""
    subs = {}
    for m in re.finditer(r'(?im)^\s*(?:Public\s+|Private\s+)?Sub\s+(\w+)\s*(\(([^)]*)\))?', script):
        subs[m.group(1).lower()] = len([a for a in (m.group(3) or '').split(',') if a.strip()])
    bad = []
    for m in re.finditer(r'AddTimer\s+[^,\n]+,\s*"(\w+)([^"\n]*)"', script):
        name, rest = m.group(1), m.group(2)
        if name.lower() not in subs or ':' in rest or '=' in rest:
            continue   # a statement, not a call of one of our subs
        args = rest.split("'")[0]
        n = len([a for a in args.split(',') if a.strip()]) + (0 if "'" in rest else 1)
        if subs[name.lower()] != n:
            bad.append('vpmTimer.AddTimer "%s%s" calls %s with %d argument(s); Sub %s takes %d' % (name, rest, name, n, name, subs[name.lower()]))
    for m in re.finditer(r'SolCallback\(\d+\)\s*=\s*"(\w+)"', script):
        name = m.group(1)
        if name.lower() in subs and subs[name.lower()] != 1:
            bad.append('SolCallback "%s": Sub %s takes %d argument(s), the solenoid passes 1' % (name, name, subs[name.lower()]))
    return sorted(set(bad))


def first_sentence(text, n=150):
    t = (text or '').split('. ')[0].strip()
    return t if len(t) <= n else t[:n - 1].rsplit(' ', 1)[0] + '...'


def describe_items(spec, items):
    """A plain sentence for every test item, keyed by the name the test logs ("ball placed on <name>")."""
    shots = {s['name']: s for s in spec.get('shots', [])}
    parts = {p['name']: p for p in spec['parts']}
    dwell = {d['name']: d for d in spec.get('test', {}).get('dwell', [])}
    out = {}
    for name, x, y, vx, vy in items:
        if name in out:
            continue
        if name.startswith('shot:'):
            s = shots.get(name[5:], {})
            exp = ' Expect switches %s.' % ', '.join(map(str, s['expect'])) if s.get('expect') else ''
            out[name] = 'Shot "%s": a ball fired from %d,%d. %s.%s' % (name[5:], x, y, first_sentence(s.get('note') or s.get('src')), exp)
        elif name.startswith('flip:'):
            _, side, pct = name.split(':')
            out[name] = '%s flipper hits a rolling ball %s%% of the way down the bat (pivot = 0%%): where does that shot go?' % (
                places.flipper_word(spec, side).capitalize(), pct)
        elif name.startswith('plunge:'):
            ms = name[7:].rstrip('g')
            if ms.startswith('d'):
                out[name] = 'Plunger pulled slowly until the ball is %s back, then let go, with the control gate open: which skill shot?' % ms[1:]
                continue
            out[name] = ('Plunger pulled for %s ms, then let go, with the control gate opened as the game does after a real plunge: '
                         'a full plunge must go round to the left orbit.' % ms) if name.endswith('g') else \
                'Plunger pulled for %s ms, then let go: which skill shot does that strength make?' % ms
        elif name.startswith('phys:'):
            k = name.split(':')
            side = {'L': 'Left', 'R': 'Right'}.get(k[2], k[2])
            out[name] = {
                'cor': lambda: 'Bounce test: a ball fired at %s at speed %s, speed in and out measured (VPW rubber curve).' % (k[2], k[3]),
                'swing': lambda: '%s flipper fired with no ball: how many ms to the top?' % side,
                'lat': lambda: '%s flipper key pressed 5 times: ms from the key to the coil (through the game ROM).' % side,
                'inlane': lambda: 'Ball down the %s inlane (%s) onto the held flipper: does it stay on the bat or run over it?' % (
                    side.lower(), {'slow': 'slow, from its top', 'ramp': 'off the ramp'}.get(k[3], 'let go %s units before the bat' % k[3][1:])),
                'path': lambda: 'A ball put down at %s with a given speed and left alone: what does it hit, and where does it end?' % k[2],
                'cradle': lambda: 'Ball dropped onto the held %s flipper: how often does it bounce, when is it still?' % side.lower(),
                'catch': lambda: 'Live catch on the %s flipper: the bat up %s ms before the ball lands. Does it die on the bat?' % (side.lower(), k[3]),
                'tap': lambda: 'Tap pass: %s flipper let down for %s ms with the ball cradled. Does it reach the other flipper?' % (side.lower(), k[3]),
            }[k[1]]()
        elif name.startswith('dwell:'):
            out[name] = 'A ball dropped at "%s" and left alone for 20 s: it must find its way out (fails if TRAPPED or NOT BACK).' % name[6:]
        else:
            p = parts.get(name, {})
            what = p.get('label') or name
            out[name] = 'Switch check: a ball rolled over %s (%s, switch %s): the game must see it.' % (name, what, p.get('switch', '-'))
    return out


PHYS_ITEMS = None   # set by build_script in a -Physics test build: what physics_report.py needs to judge the items


def physics_class(p):
    """The part class a bounce (COR) item reports under: post, sleeve, band, pegs (rubbers by their physics, as
    vpw_hooks dampens them), metal, plastic, wood (walls), target."""
    if p['type'] == 'rubber':
        phys = p.get('physics', 'zCol_RubberPosts' if len(p.get('posts', [0])) == 1 else 'zCol_RubberBands')
        return {'zCol_RubberPosts': 'post', 'zCol_RubberPegs': 'pegs', 'zCol_Sleeves': 'sleeve'}.get(phys, 'band'), phys
    if p['type'] == 'wall':
        phys = p.get('physics') or ('zCol_Metal' if 'Metal' in p.get('material', '') else 'zCol_Plastics')
        return {'zCol_Metal': 'metal', 'zCol_Wood': 'wood'}.get(phys, 'plastic'), phys
    if p['type'] in ('target', 'droptarget'):
        return 'target', target_physics(p)
    raise SystemExit('test.physics.cor: %s is a %s; bounce items take rubbers, walls and targets' % (p['name'], p['type']))


def bat_point(f, along, above):
    """A point over a raised flipper: `along` its length (0 pivot, 1 tip), `above` its centreline on the upper side."""
    a = math.radians(float(f['end']))        # raised angle; VPX: 0 = up, clockwise positive
    nx, ny = math.cos(a), math.sin(a)        # a normal of the bat; take the one on its upper side (y < 0)
    if ny > 0:
        nx, ny = -nx, -ny
    d = float(f['length']) * along
    return f['x'] + math.sin(a) * d + nx * above, f['y'] - math.cos(a) * d + ny * above


def physics_items(spec):
    """The "phys:" test items (m7-physics-plan.md section 3; templates/autotest-physics.vbs runs them): a -Physics test build
    runs them all, a normal test build only those a scenario names (Play-Test -Scenario 'phys:...'). Returns the items, the
    scenario-only ones, and name -> (z, vz, roll) for the items that start off the playfield. Spec test.physics: cor (part
    names), speeds, repeat, inlane {L: {start: [x, y, z, vx, vy, vz, roll]}, R: ...}, cradle_vy, catch_offsets, catch_speed, tap_ms, lat_items, swing_repeat,
    path {name: [x, y, z, vx, vy, vz, roll]} (scenario only) with path_ends [[name, x0, y0, x1, y1]] and path_seconds. Each bounce item starts the ball up to 60 units before its expected
    contact, along a direction whose path is clear of every other wall, post, rubber, target and bumper (checked here,
    tried in 15 degree steps). A slow ball starts nearer (3 ticks of travel, enough for the 10 ms CoR tracker): from 60
    units gravity bent its path past the part (r87ph: a speed 4 ball missed the post by 200 units)."""
    cfg = spec['test']['physics']
    parts = {p['name']: p for p in spec['parts']}
    rep = int(cfg.get('repeat', 2))
    park = spec['test'].get('rescue', [spec['table']['width'] // 2, spec['table']['height'] // 2])
    items, extra, starts, meta = [], [], {}, {}
    W, H = spec['table']['width'], spec['table']['height']

    def seg_dist(x, y, ax, ay, bx, by):
        L = (bx - ax) ** 2 + (by - ay) ** 2
        t = 0 if L == 0 else max(0, min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / L))
        return math.hypot(x - ax - t * (bx - ax), y - ay - t * (by - ay))

    def touches_part(others, x, y, m=2):   # another part a ball at x, y comes within m units of. r87ph's "wall" bounces off
        # TrunkBlock and RightBankBlock were bounces off the standups in front of them (0.625, a target's); r88ph's off
        # RightOrbitGuide were off the band on its face, and a ball under a ramp never got to CryptBox
        for q in others['parts']:
            if q['type'] in ('target', 'droptarget'):
                r, w = math.radians(q.get('rot', 0)), float(q.get('size_x', 32)) * 0.8
                if seg_dist(x, y, q['x'] - math.cos(r) * w, q['y'] - math.sin(r) * w, q['x'] + math.cos(r) * w, q['y'] + math.sin(r) * w) < 34 + m:
                    return True
            elif q['type'] == 'rubber':
                ps = q['posts'] if 'posts' in q else [[q['x'], q['y']]]
                R = float(q.get('post_r', q.get('radius', 0))) + float(q.get('thickness', 0)) + 25 + m
                if any(seg_dist(x, y, *ps[i - 1][:2], *ps[i][:2]) < R for i in range(len(ps))):
                    return True
            elif q['type'] == 'kicker' and q.get('enabled', True) and math.hypot(x - q['x'], y - q['y']) < float(q.get('radius', 25)) + 20 + m:
                return True   # a hole: r89pj's ball for HouseLeftWing fell into the back door
            elif q['type'] == 'ramp' and q.get('collidable', True) and min([q.get('height_bottom', 0), q.get('height_top', 0)]) < 60:
                ps = q['points']
                if any(seg_dist(x, y, *ps[i][:2], *ps[i + 1][:2]) < max(q.get('width_bottom', 80), q.get('width_top', 80)) / 2 + 25 + m for i in range(len(ps) - 1)):
                    return True
        return False

    def clear(others, cx, cy, nx, ny, d0):
        # how far back from the contact (up to 60 units) every ball centre is in open space and on the table
        if touches_part(others, cx + nx * d0, cy + ny * d0, 0):
            return -1
        for k in range(0, 61, 4):
            x, y = cx + nx * (d0 + 4 + k), cy + ny * (d0 + 4 + k)
            if not (30 < x < W - 30 and 30 < y < H - 30) or inside_any_wall(others, x, y, 27) or touches_part(others, x, y):
                return k
        return 60

    for name in cfg.get('cor', []):
        p = parts.get(name)
        if not p:
            raise SystemExit('test.physics.cor: no part %s' % name)
        cls, phys = physics_class(p)
        skip = {name, name[:-5] if name.endswith('_ring') else name}
        others = dict(spec, parts=[q for q in spec['parts'] if q['name'] not in skip])
        cands = []   # (centre x, y, normal x, y, distance from the centre to the ball centre at contact)
        if p['type'] == 'rubber' and 'posts' not in p:   # a ring round a post: ball from above first (gravity speeds it up)
            R = float(p['radius']) + float(p.get('thickness', 0)) + 25
            for k in sorted(range(24), key=lambda k: min(abs(k - 12), 24 - abs(k - 12))):
                a = math.radians(k * 15)
                cands.append((p['x'], p['y'], math.sin(a), math.cos(a), R))
        elif p['type'] == 'rubber':   # a band between two posts: the middle of its straight run
            (ax, ay), (bx, by) = p['posts'][0], p['posts'][1]
            L = math.hypot(bx - ax, by - ay)
            R = float(p.get('post_r', 0)) + float(p.get('thickness', 0)) + 25
            for s in (1, -1):
                cands.append(((ax + bx) / 2, (ay + by) / 2, s * -(by - ay) / L, s * (bx - ax) / L, R))
        elif p['type'] == 'wall':   # the middle of each long side, on its outer side, longest first
            pts = guide_outline(p['guide'], float(p.get('thick', 8))) if 'guide' in p else p['points']
            segs = []
            for i in range(len(pts)):
                (ax, ay), (bx, by) = pts[i - 1][:2], pts[i][:2]
                L = math.hypot(bx - ax, by - ay)
                if L >= 40:
                    segs.append((L, (ax + bx) / 2, (ay + by) / 2, -(by - ay) / L, (bx - ax) / L))
            for L, mx, my, nx, ny in sorted(segs, reverse=True):
                for s in (1, -1):
                    if not inside_any_wall(dict(spec, parts=[p]), mx + s * nx * 3, my + s * ny * 3, 0.1):
                        cands.append((mx, my, s * nx, s * ny, 25))
        else:   # a target: its face normal, as the switch sweep uses (gen_table BldSweep)
            r = math.radians(p.get('rot', 0))
            cands.append((p['x'], p['y'], -math.sin(r), math.cos(r), 30))
        room = [clear(others, *c) for c in cands]
        speeds = [v for v in cfg.get('speeds', [4, 6, 16, 30]) if min(60, 3 * v) <= max(room, default=0)]
        if not speeds:
            raise SystemExit('test.physics.cor: no clear approach to %s (give another part)' % name)
        cx, cy, nx, ny, d0 = cands[room.index(max(room))]   # the first direction with the most room
        meta[name] = {'class': cls, 'physics': phys, 'contact': [round(cx + nx * d0, 1), round(cy + ny * d0, 1)], 'normal': [round(nx, 4), round(ny, 4)]}
        for v in speeds:   # a part with little room in front of it gets the slow speeds only
            back = min(60, 3 * v)
            sx, sy = cx + nx * (d0 + back), cy + ny * (d0 + back)
            items += [('phys:cor:%s:%d' % (name, v), sx, sy, -nx * v, -ny * v)] * rep
    rx, ry = park
    for side in ('L', 'R'):
        items += [('phys:swing:' + side, rx, ry, 0, 0)] * int(cfg.get('swing_repeat', 3))
        items += [('phys:lat:' + side, rx, ry, 0, 0)] * int(cfg.get('lat_items', 2))   # 5 presses each
        # inlane: name -> [x, y, z, vx, vy, vz, roll 0..1]: "slow" from the top of the inlane, "ramp" on the ramp's return, at the
        # speed and height a made ramp shot had there
        for name, (ix, iy, iz, vx, vy, vz, roll) in cfg['inlane'][side].items():
            items += [('phys:inlane:%s:%s' % (side, name), ix, iy, vx, vy)] * rep
            starts['phys:inlane:%s:%s' % (side, name)] = (iz, vz, roll)
        f = parts['LeftFlipper' if side == 'L' else 'RightFlipper']
        # scenarios only: a ball let go at rest on the lane guide, 20..140 units before it meets the raised bat (at 6,-52 from the
        # pivot, r115in): each gives another speed at the bat. The guide lies along the resting bat's upper edge
        a = math.radians(abs(float(f['start'])) - 90 + 4.3)
        for g in (20, 40, 60, 80, 100, 120, 140):
            sg = 1 if side == 'L' else -1
            extra.append(('phys:inlane:%s:g%d' % (side, g), f['x'] + sg * (6 - g * math.cos(a)), f['y'] - 52 - g * math.sin(a), 0, 0))
        # cradle and tap pass: the ball dropped onto the raised bat half way along it, from 70 units above its centreline (it
        # touches at about 41). A ball down the inlane runs over the raised bat into the drain (r87ph: no cradle in 26
        # tries), so that is its own item (phys:inlane)
        hx, hy = bat_point(f, 0.5, 70)
        for vy in cfg.get('cradle_vy', [2, 8]):
            items += [('phys:cradle:%s:%d' % (side, vy), hx, hy, 0, vy)] * rep
        for ms in cfg.get('tap_ms', [40, 60, 80, 100, 120]):
            items += [('phys:tap:%s:%d' % (side, ms), hx, hy, 0, 0)] * rep
        # live catch: the ball sent onto the raised bat 60 % along it, from 150 units above
        cv = float(cfg.get('catch_speed', 15))
        sx, sy = bat_point(f, 0.6, 150)
        nx, ny = (sx - bat_point(f, 0.6, 0)[0]) / 150, (sy - bat_point(f, 0.6, 0)[1]) / 150
        if inside_any_wall(spec, sx, sy, 27):
            raise SystemExit('test.physics: the live-catch start %d,%d for %s is inside a wall' % (sx, sy, side))
        for off in cfg.get('catch_offsets', [-8, -4, 0, 4, 8, 12, 16, 24]):
            items += [('phys:catch:%s:%d' % (side, off), sx, sy, -nx * cv, -ny * cv)]
    # real balls out of test logs, put down again with their own place, speed and roll: the same ball on two builds (scenarios only)
    for name, (ix, iy, iz, vx, vy, vz, roll) in cfg.get('path', {}).items():
        extra.append(('phys:path:' + name, ix, iy, vx, vy))
        starts['phys:path:' + name] = (iz, vz, roll)
    global PHYS_ITEMS
    PHYS_ITEMS = {'cor': meta, 'curve': [[0, 1.1], [3.77, 0.97], [5.76, 0.967], [15.84, 0.874], [56, 0.64]], 'sleeve_coef': 0.85,
                  'src': 'curve: VPW ROM Example Table 1.7 script.vbs 3242-3246 (RubbersD), sleeves 0.85x (SleevesD.CopyCoef)'}
    return items, extra, starts


def flip_drop_point(p):
    """Where a flipper shot drops the ball: above the middle of the raised bat (it rolls down to the cradle). 50 above the
    centreline: a ball touches the bat there at about 41. From 35 it started inside the bat and was thrown off it now and
    then ("cradle L failed", r88ph)."""
    return bat_point(p, 0.5, 50)


def drop_points(spec):
    """The drop sweep's grid: every `step` over `box`, minus points inside a wall, post or bumper (a ball can't be there)
    and minus `skip` boxes (places no ball can reach, e.g. under the apron)."""
    tb = spec['table']
    d = spec.get('suite', {}).get('drop', {})
    at = places.places(spec)
    x0, y0, x1, y1 = d.get('box', [30, 30, tb['width'] - 30, at['LINE1_Y'] + 200])
    step = int(d.get('step', 70))
    skip = d.get('skip', [])
    ok = reachable(spec, d.get('seed', [round(places.middle_x(spec)), at['INPATH_Y']]))
    pts = []
    for gy in range(y0, y1 + 1, step):
        for gx in range(x0, x1 + 1, step):
            if any(a <= gx <= c and b <= gy <= e for a, b, c, e in (s[:4] for s in skip)):
                continue
            if ok(gx, gy) and not inside_any_wall(spec, gx, gy, 27):
                pts.append((gx, gy))
    return pts


def reachable(spec, seed, cell=12, margin=20):
    """Where a ball can be: a flood fill over a 12-unit grid from `seed` (open playfield by the flippers), a cell blocked
    when a ball there would overlap a wall, post or bumper (margin 20, under the ball's 25, so tight lanes stay open).
    Pockets walled off from the playfield (outside the outer walls, inside closed blocks) are not reached, so the drop
    sweep never puts a ball where no ball can go. Returns ok(x, y)."""
    W, H = spec['table']['width'], spec['table']['height']
    shapes = []   # (bbox, polygon or None, post x, y, r)
    for p in spec['parts']:
        if p['type'] == 'wall' and p.get('collidable', True) and p.get('height_bottom', 0) < 50:
            poly = [q[:2] for q in (guide_outline(p['guide'], float(p.get('thick', 8))) if 'guide' in p else p['points'])]
            xs, ys = [q[0] for q in poly], [q[1] for q in poly]
            shapes.append(((min(xs) - margin, min(ys) - margin, max(xs) + margin, max(ys) + margin), poly))
        elif p['type'] in ('post', 'bumper'):
            r = p.get('radius', 45) + margin
            shapes.append(((p['x'] - r, p['y'] - r, p['x'] + r, p['y'] + r), (p['x'], p['y'], r)))

    def blocked(x, y):
        for (a, b, c, e), sh in shapes:
            if not (a <= x <= c and b <= y <= e):
                continue
            if isinstance(sh, tuple):
                if math.hypot(x - sh[0], y - sh[1]) < sh[2]:
                    return True
                continue
            inside = False
            for i in range(len(sh)):
                (ax, ay), (bx, by) = sh[i - 1], sh[i]
                if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
                    inside = not inside
                L = (bx - ax) ** 2 + (by - ay) ** 2
                t = 0 if L == 0 else max(0, min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / L))
                if math.hypot(x - ax - t * (bx - ax), y - ay - t * (by - ay)) < margin:
                    return True
            if inside:
                return True
        return False
    nx, ny = W // cell + 1, H // cell + 1
    seen = set()
    sx, sy = int(seed[0]) // cell, int(seed[1]) // cell
    if blocked(sx * cell, sy * cell):
        raise SystemExit('suite.drop.seed %s is inside a wall: pick an open point by the flippers' % seed)
    todo = [(sx, sy)]
    seen.add((sx, sy))
    while todo:
        i, j = todo.pop()
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            k = (i + di, j + dj)
            if 0 <= k[0] < nx and 0 <= k[1] < ny and k not in seen and not blocked(k[0] * cell, k[1] * cell):
                seen.add(k)
                todo.append(k)
    return lambda x, y: (int(round(x / cell)), int(round(y / cell))) in seen


def suite_items(spec, say, flippers):
    """The pre-install suite (spec `suite`; Suite-Test.ps1 runs it with AT_SUITE=1, templates/autotest.vbs):
    - one "aim:<shot>" item per shot in the shot map: the harness searches the % down the bat that makes the shot, from
      the path of each try (left or right of the shot's aim point = early or late), finds both edges of the window,
      then repeats the centre `repeat` times;
    - one "drop:x,y" item per grid point: a ball let go there must reach a drain, a kicker, a flipper or an inlane."""
    su = spec.get('suite', {})
    items, aims = [], []
    for s in su.get('shots', []):
        side = s['flipper']
        if side not in flippers:
            raise SystemExit('suite shot %s: no %s flipper' % (s['name'], side))
        if not s.get('made'):
            raise SystemExit('suite shot %s: `made` (the switches that prove it, in order) is required' % s['name'])
        if isinstance(s['made'][0], list) or any(w['made'][0] != s['made'][0] for w in s.get('ways', [])):
            raise SystemExit('suite shot %s: every way starts with the same one switch, `made`[0] (it proves the try)' % s['name'])
        x, y = flip_drop_point(flippers[side])
        items.append(('aim:' + s['name'], x, y, 0, 0))
        lo, hi = s.get('range', [5, 95])
        if s.get('at') is not None and not lo <= s['at'] <= hi:
            raise SystemExit('suite shot %s: at %s is outside its range' % (s['name'], s['at']))
        if s.get('ready_coil') and not s.get('first'):
            raise SystemExit('suite shot %s: ready_coil needs `first`, the switches that bring that coil on' % s['name'])
        if s.get('best') is not None and (s.get('at') is not None or not lo <= s['best'] <= hi):
            raise SystemExit('suite shot %s: best is for a searched shot, inside its range' % s['name'])
        aims.append((s['name'], side, s['made'][0], s['aim'][0], s['aim'][1], s.get('guess', s.get('at', 50)), lo, hi, s))
    plunges = []
    for p in su.get('plunges', []):   # the real plunger: pulled to a depth and let go, `repeat` times each
        rest = spec.get('plunge_tests', {}).get('rest')
        if not rest or not re.fullmatch(r'plunge:(d[\d.]+|\d+)g?', p['item']):
            raise SystemExit('suite plunge %s: needs plunge_tests.rest and an item like plunge:d51g' % p.get('item'))
        plunges += [(p['item'], rest[0], rest[1], 0, 0)] * (int(su.get('repeat', 5)) + 1)   # one spare
    # first what every copy runs (one lit house per game), then the plunges while no shot has locked a ball yet
    first = {'aim:' + s['name'] for s in su.get('shots', []) if s.get('every_copy')}
    items = [i for i in items if i[0] in first] + plunges + [i for i in items if i[0] not in first]
    if not su.get('no_drop'):
        items += [('drop:%d,%d' % (x, y), x, y, 0, 0) for x, y in drop_points(spec)]
    only = su.get('only')
    if isinstance(only, list):   # a quick check: only items whose name starts with one of these (like test.only)
        items = [i for i in items if any(i[0].startswith(p) for p in only)]
        if not items:
            raise SystemExit('suite.only %s matches no suite item' % only)
    say("' the pre-install suite (AT_SUITE=1): aim:<shot> searches the shot's window on its flipper, drop:x,y drops a ball")
    say('Function BldSuite')
    say('\tBldSuite = Array( _')
    say(', _\n'.join('\t\tArray("%s", %d, %d, 0, 0)' % (n, x, y) for n, x, y, _, _ in items) + ')' if items else '\t\tArray("none", 0, 0, 0, 0))')
    say('End Function')
    say("' a suite shot: flipper, first switch that proves it, aim point, first try (% down the bat), search range, repeats, fixed % (-999: search),")
    say("' switches to close before each try, seconds to wait after them, open the control gate,")
    say("' coil that must be on at the stroke (0: none), known best % for the repeats after a search (-999: the middle of the window)")
    say('Function BldAim(n)')
    say('\tBldAim = Empty')
    for name, side, sw0, ax, ay, g, lo, hi, s in aims:
        say('\tIf n = "aim:%s" Then BldAim = Array("%s", %d, %d, %d, %g, %g, %g, %d, %g, "%s", %g, %s, %d, %g)' % (
            name, side, sw0, ax, ay, g, lo, hi, int(su.get('repeat', 5)), s.get('at', -999), ','.join(map(str, s.get('first', []))), s.get('wait', 2), bool(s.get('gate')), s.get('ready_coil', 0), s.get('best', -999)))
    say('End Function')
    say("' the switches of a suite shot's whole path in order, those of one step separated by commas")
    say('Function BldAimMade(n)')
    say('\tBldAimMade = ""')
    for name, *_, s in aims:   # what is no switch ('garage in', 'coil 11') is left to suite_report.py
        steps = [[str(v) for v in (m if isinstance(m, list) else [m]) if isinstance(v, int)] for m in s['made']]
        say('\tIf n = "aim:%s" Then BldAimMade = "%s"' % (name, ';'.join(','.join(g) for g in steps if g)))
    say('End Function')
    say("' suite shots every copy runs, whatever its share of the list: what a game offers once (the house is lit once per game)")
    say('Function BldEveryCopy(n)')
    say('\tBldEveryCopy = %s' % (' Or '.join('n = "aim:%s"' % s['name'] for s in su.get('shots', []) if s.get('every_copy')) or 'False'))
    say('End Function')
    say('Const BldKeepAwake = %d   \' a switch the harness closes when a suite shot has had none for 6 s (spec test.keep_awake; 0 = none)' % int(spec.get('test', {}).get('keep_awake', 0)))
    say('Const BldLaneSwitch = %d   \' the shooter lane: closed by a served ball, never by a shot (suite.lane_switch)' % places.lane_switch(spec))
    say('Function BldDropLimit : BldDropLimit = %d : End Function' % int(su.get('drop', {}).get('limit_s', 20)))
    if TEST_ITEMS is not None:
        for n, x, y, _, _ in items:
            if n.startswith('aim:'):
                s = next(q for q in su['shots'] if q['name'] == n[4:])
                TEST_ITEMS['items'][n] = ('Shot map: "%s" from the %s flipper. Finding the window of contact points (%% down the bat) '
                                          'that make it, from where each try goes, then %d shots at its centre: each must close %s and end at %s.' % (
                                              s['name'], places.flipper_word(spec, s['flipper']), int(su.get('repeat', 5)),
                                              ', or '.join(shot_ways.text(w['made']) for w in shot_ways.ways(s)), ' or '.join(sorted({str(e) for w in shot_ways.ways(s) for e in w.get('end', ['flippers'])}))))
            elif n.startswith('plunge:'):
                p = next(q for q in su['plunges'] if q['item'] == n)
                TEST_ITEMS['items'][n] = 'Plunger, %s: pulled to that depth and let go, %d times. Must close %s.' % (p['label'], int(su.get('repeat', 5)), shot_ways.text(p['made']))
            else:
                TEST_ITEMS['items'][n] = 'Drop test: a ball let go at %d,%d must reach a drain, a kicker, a flipper or an inlane within %d s.' % (
                    x, y, int(su.get('drop', {}).get('limit_s', 20)))
        TEST_ITEMS['suite_count'] = len(items)


def build_script(spec, autotest=False, real_random=False):
    def L(m):   # a log line in test builds only
        return (' : ATLog "%s"' % m) if autotest else ''
    with open(os.path.join(SKILL, 'templates', 'spike2-native.vbs'), encoding='utf-8') as f:
        tpl = f.read()
    tb = spec['table']
    g = []
    say = g.append
    say("' Built by vpx-table-builder from titles/%s/spec.json. Edit the spec, not these lines." % tb['rom'].split('_')[0])
    tr = spec['trough']
    sws = ','.join(str(s) for s in tr['switches'])
    for p in spec['parts']:
        if p.get('role') == 'vuk':
            say('Dim bs%s' % p['name'])
    locks = spec.get('locks', [])
    motors = spec.get('motors', [])
    for lk in locks:
        say('Dim bsLock%s' % lk['name'])
    for p, _ in magnets(spec):
        say('Dim mag%s' % p['name'])
    if motors:
        n = max(m['mech'] for m in motors) + 1
        say('Dim BldMechOn(%d), BldMechPos(%d), BldMechLog(%d)   \' motor positions the ROM reports (Controller.GetMech)' % (n, n, n))
    en_coils = sorted({e['enable']['coil'] for lk in locks for e in lk['entries'] if 'coil' in e.get('enable', {})})
    for c in en_coils:
        say('Dim BldCoil%d   \' on while the ROM holds coil %d' % (c, c))
    # core.vbs gives every cvpmBallStack placeholder sound names (ball_stack_exit_ball_default_snd ...) that no table has, so
    # each kick logged "sound was not found". The table has no sounds yet: set them all to none
    def quiet_stack(bs):
        return '\t%s.InitEntrySnd "", "" : %s.InitExitSnd "", "" : %s.InitAddSnd ""' % (bs, bs, bs)
    say('Sub BuilderInit')
    # Spike 2 holds a coil on at a low level after a full-power pulse (ehoh: trunk lid, garage post, house lock at 16/255,
    # m6-rom-probe.md). core.vbs calls a coil on only at >= half power unless SolOnAboveZero is set, so without this a held
    # coil looks like a 50 ms pulse to SolCallback (r47-r54: the garage post and the trunk lid)
    say('\tDim bldI : For bldI = 1 To 68 : SolOnAboveZero(bldI) = True : Next')
    say('\tSet bsTrough = New cvpmBallStack')
    say('\tbsTrough.InitSw 0,%s,%d' % (sws, tr['jam']))
    say('\tbsTrough.Balls = %d' % tr['balls'])
    rel = next(p for p in spec['parts'] if p.get('role') == 'trough_exit')
    say('\tbsTrough.InitKick %s, %s, %s' % (rel['name'], rel.get('kick_angle', 90), rel.get('kick_force', 4)))
    say(quiet_stack('bsTrough'))
    imp = next(p for p in spec['parts'] if p.get('role') == 'impulse_plunger')
    say('\tSet plungerIM = New cvpmImpulseP')
    say('\tplungerIM.InitImpulseP %s, %s, %s' % (imp['name'], imp.get('power', 50), imp.get('time', 0.5)))
    say('\tplungerIM.Random %s' % ('0   \' test build: every launch the same' if autotest and not real_random else '0.3'))
    say('\tplungerIM.InitEntrySnd ""')
    say('\tplungerIM.InitExitSnd "", ""   \' AutoFire plays these: unset, it fails with "Wrong number of arguments"')
    say('\tplungerIM.CreateEvents "plungerIM"')
    slings = [p['name'] for p in spec['parts'] if p.get('sling')]
    pops = [p['name'] for p in spec['parts'] if p['type'] == 'bumper']
    say('\tvpmNudge.TiltObj = Array(%s)' % ', '.join(slings + pops))
    vuks = [p for p in spec['parts'] if p.get('role') == 'vuk']
    for p in vuks:   # a hole the ball rests in: the game sees its switch, its coil kicks the ball out
        say('\tSet bs%s = New cvpmBallStack' % p['name'])
        say('\tbs%s.InitSaucer %s, %d, %s, %s' % (p['name'], p['name'], p['switch'], p.get('kick_angle', 180), p.get('kick_force', 8)))
        say(quiet_stack('bs' + p['name']))
    for lk in locks:   # a lock: balls leave the table at its entries and wait, one per switch; its coil makes one at the exit
        sw = (list(lk['switches']) + [0] * 7)[:7]
        say('\tSet bsLock%s = New cvpmBallStack' % lk['name'])
        say('\tbsLock%s.InitSw 0, %s' % (lk['name'], ', '.join(str(s) for s in sw)))
        say('\tbsLock%s.InitKick %s, %s, %s' % (lk['name'], lk['exit'], lk.get('kick_angle', 180), lk.get('kick_force', 5)))
        if lk.get('kick_angle_spread') or lk.get('kick_force_spread'):   # no coil throws every ball alike: plus or minus this much
            say('\tRandomize')
            say('\tbsLock%s.KickAngleVar = %g : bsLock%s.KickForceVar = %g' % (lk['name'], 2 * lk.get('kick_angle_spread', 0), lk['name'], 2 * lk.get('kick_force_spread', 0)))
        say(quiet_stack('bsLock' + lk['name']))
    for m in spec.get('mechs', []):   # a post its coil raises starts down: the coil's callback only comes when the coil changes
        if m['kind'] == 'post' and not m.get('down_when_on', True) and not m.get('min_down_ms'):
            say('\t%s.IsDropped = True' % m['part'])
    magnet_init(spec, say)
    lamps = {}
    for p in spec['parts']:
        if p['type'] == 'light':
            if p.get('rgb'):   # an RGB LED: each channel is an object with a State, which mixes the light's colour
                say('\tDim rgb%s : Set rgb%s = New BldRgbLed : Set rgb%s.Part = %s' % ((p['name'],) * 4))
                for i, (n, name) in enumerate(lamp_channels(p)):
                    lamps.setdefault(n, []).append('BldRgbCh(rgb%s, %d, "%s")' % (p['name'], i, name))
            else:
                lamps.setdefault(p['lamp'], []).append(p['name'])
    for n in sorted(lamps):   # core.vbs sets Lights(n).State to lamp n's level (UseLamps = 1)
        say('\tLights(%d) = Array(%s)' % (n, ', '.join(lamps[n])))
    if autotest:
        say('\tAutoTestStart')
    say('End Sub')
    say('')
    if any(p.get('rgb') for p in spec['parts'] if p['type'] == 'light'):
        g.extend(RGB_LED_VBS.strip('\n').split('\n') + [''])
    say("' the balls' switches again, once the machine runs (VPMU README: set the trough's switches again)")
    say('Sub BldTroughAgain')
    say('\tDim sw, i, n : sw = Array(%s)' % sws)
    say('\tn = bsTrough.Balls : If n > UBound(sw) + 1 Then n = UBound(sw) + 1   \' r22: Balls once read 7 here (subscript out of range)')
    say('\tFor i = 1 To n : Controller.Switch(sw(i - 1)) = True : Next%s' % L('trough switches set again, balls " & bsTrough.Balls & "'))
    say('End Sub')
    say('')
    if any(p.get('multi_ball') for p in spec['parts']):
        say('Function BldBallIn(x, y, r)   \' from an _UnHit: is any other ball in this square zone (the leaving ball sits on its edge)')
        say('\tDim bl : BldBallIn = False')
        say('\tFor Each bl In GetBalls')
        say('\t\tIf bl.ID <> ActiveBall.ID And Abs(bl.X - x) < r And Abs(bl.Y - y) < r Then BldBallIn = True')
        say('\tNext')
        say('End Function')
    for p in spec['parts']:
        n = p['name']
        if p['type'] == 'trigger' and 'switch' in p:
            say('Sub %s_Hit   : Controller.Switch(%d) = True%s : End Sub  \' %s' % (n, p['switch'], L('sw %d on (%s)' % (p['switch'], n)), p.get('label', '')))
            state = 'False'
            if p.get('multi_ball'):   # two balls can be in it at once: it opens only when the last one has left (r112gt: the garage opto went off with the next ball in it, and the game thought the lock was empty)
                state = 'BldBallIn(%g, %g, %g)' % (p['x'], p['y'], p.get('radius', 25))
            say('Sub %s_UnHit : Controller.Switch(%d) = %s%s : End Sub' % (n, p['switch'], state,
                    L('sw %d off (%s)' % (p['switch'], n)) if p['switch'] in (spec.get('test', {}).get('lock_watch') or {}).get('optos', []) else ''))   # the test logs when a lock's optos open: the game ends the post's pulse on one
        elif p['type'] == 'wall' and 'switch' in p:
            say('Sub %s_Slingshot : vpmTimer.PulseSw %d%s : End Sub' % (n, p['switch'], L('sw %d pulse (%s)' % (p['switch'], n))))
        elif p['type'] == 'bumper':
            say('Sub %s_Hit : vpmTimer.PulseSw %d%s : End Sub' % (n, p['switch'], L('sw %d pulse (%s)' % (p['switch'], n))))
        elif p.get('role') == 'drain':
            say('Sub %s_Hit : bsTrough.AddBall Me%s : End Sub' % (n, L('drained in ' + n)))
        elif p['type'] == 'droptarget':   # switch on while the target is down (the opto's polarity: titles/<set> notes)
            say('Sub %s_Dropped : Controller.Switch(%d) = True%s : End Sub  \' %s' % (n, p['switch'], L('sw %d down (%s)' % (p['switch'], n)), p.get('label', '')))
            say('Sub %s_Raised  : Controller.Switch(%d) = False%s : End Sub' % (n, p['switch'], L('sw %d up (%s)' % (p['switch'], n))))
        elif p['type'] == 'target':
            say('Sub %s_Hit : vpmTimer.PulseSw %d%s : End Sub  \' %s' % (n, p['switch'], L('sw %d pulse (%s)' % (p['switch'], n)), p.get('label', '')))
        elif p['type'] == 'spinner':
            say('Sub %s_Spin : vpmTimer.PulseSw %d%s : End Sub  \' %s' % (n, p['switch'], L('sw %d spin (%s)' % (p['switch'], n)), p.get('label', '')))
        elif p.get('role') == 'vuk':
            entry = (' : vpmTimer.PulseSw %d' % p['entry_switch']) if 'entry_switch' in p else ''
            say('Sub %s_Hit : bs%s.AddBall Me%s%s : End Sub  \' %s' % (n, n, entry, L('sw %d in (%s)' % (p['switch'], n)), p.get('label', '')))
    say('')
    c = spec['coils']
    say('SolCallback(%d) = "BldSolTrough"' % tr['coil'])
    say('Sub BldSolTrough(e) : bsTrough.SolOut e%s : End Sub' % L('coil %d trough " & e & "' % tr['coil']))
    say('SolCallback(GameOnSolenoid) = "BldSolGameOn"')
    say('Sub BldSolGameOn(e) : vpmNudge.SolGameOn e%s : End Sub' % L('GAME ON " & e & "'))
    say('SolCallback(%d) = "BldSolAutoPlunger"' % c['auto_plunger'])
    say('Sub BldSolAutoPlunger(e)')
    if autotest:   # a manual plunge item holds the ball: the ROM's auto launch of a ball back in the lane would throw it first (r80la)
        say('\tIf e And (atPlungeMs > 0 Or (GameTime - atT0) / 1000 < atManualUntil) Then ATLog "coil %d ignored: a manual plunge test holds the ball" : Exit Sub' % c['auto_plunger'])
    say('\tIf e Then plungerIM.AutoFire%s' % L('coil %d auto plunger' % c['auto_plunger']))
    say('End Sub')
    for p in [q for q in spec['parts'] if q.get('role') == 'vuk']:
        say('SolCallback(%d) = "BldSol%s"' % (p['coil'], p['name']))
        say('Sub BldSol%s(e) : bs%s.SolOut e%s : End Sub' % (p['name'], p['name'], L('coil %d %s " & e & "' % (p['coil'], p['name']))))
    # mechs a coil drives directly (spec "mechs"): a post that drops while its coil is on, a drop-target reset
    for m in spec.get('mechs', []):
        cb = 'BldSolMech%d' % m['coil']
        say('SolCallback(%d) = "%s"' % (m['coil'], cb))
        if m['kind'] == 'post' and m.get('min_down_ms'):
            # the ROM pulses a release post (~50 ms, r47): too short for a resting ball to roll past in VPX, so the post
            # stays down min_down_ms after the pulse (VPW tables do the same with a timer)
            say('Sub %s(e)  \' %s' % (cb, m.get('label', '')))
            say('\tIf e Then')
            say('\t\t%s.IsDropped = True' % m['part'])
            if autotest:
                say('\t\tATLog "coil %d %s down"' % (m['coil'], m['part']))
            say('\tElse')
            say('\t\tvpmTimer.AddTimer %d, "BldPostUp%d \'"' % (int(m['min_down_ms']), m['coil']))
            say('\tEnd If')
            say('End Sub')
            say('Sub BldPostUp%d : %s.IsDropped = False : End Sub' % (m['coil'], m['part']))   # no argument: the timer string's ' drops core.vbs's (check_callbacks)
        elif m['kind'] == 'post':
            down = 'e' if m.get('down_when_on', True) else 'Not e'
            say('Sub %s(e) : %s.IsDropped = %s%s : End Sub  \' %s' % (cb, m['part'], down, L('coil %d %s " & e & "' % (m['coil'], m['part'])), m.get('label', '')))
        elif m['kind'] == 'drop_reset':
            say('Sub %s(e)' % cb)
            say('\tIf e Then')
            if autotest:   # never ': ATLog' after Then: that makes a one-line If (lesson: VBScript block form)
                say('\t\tATLog "coil %d reset %s"' % (m['coil'], ' '.join(m['targets'])))
            for tn in m['targets']:
                say('\t\t%s.IsDropped = False' % tn)
            say('\tEnd If')
            say('End Sub')
        elif m['kind'] == 'drop_trip':   # a coil that lets its targets fall (Ghostbusters: 1-BANK DROP DOWN)
            say('Sub %s(e)' % cb)
            say('\tIf e Then')
            if autotest:
                say('\t\tATLog "coil %d drops %s"' % (m['coil'], ' '.join(m['targets'])))
            for tn in m['targets']:
                say('\t\t%s.IsDropped = True' % tn)
            say('\tEnd If')
            say('End Sub')
        elif m['kind'] == 'gate':   # a one-way gate the coil holds out of the way (the real flap lifts clear)
            # Open alone swings the flap to its open angle, where it still deflects a passing ball (#47: every full plunge
            # was turned down into the house at the control gate, r70 path 546,33 -> 467,121): not collidable while open
            say('Sub %s(e) : %s.Open = CBool(e) : %s.Collidable = Not CBool(e)%s : End Sub  \' %s' % (
                cb, m['part'], m['part'], L('coil %d %s open " & e & "' % (m['coil'], m['part'])), m.get('label', '')))
        elif m['kind'] == 'magnet':
            magnet_subs(spec, m, say, L, autotest)
        else:
            raise SystemExit('mech kind %r: post, drop_reset, drop_trip, gate or magnet' % m['kind'])
    # flaps (spec "flaps"): a long spring-steel strip that is the orbit lane's wall for a ball on its left and that a launched
    # ball pushes past from the shooter lane. VPX's one-way gate can't be that (10.9 blocks on only ~0.47 of its length and
    # a glancing ball loses speed swinging it), so it is a wall that stops colliding when a ball crosses the trigger below
    # it and collides again once no ball is in its zone: "zone" = [y, x] points top to bottom, a ball right of that line.
    for fl in spec.get('flaps', []):
        w, z = fl['wall'], fl['zone']
        if not any(p['name'] == fl['trigger'] and p.get('role') == 'flap_in' for p in spec['parts']):
            raise SystemExit('flap %s: no trigger %s with role flap_in' % (w, fl['trigger']))
        say('Sub %s_Hit : %s.Collidable = False : %sTimer.Enabled = True : End Sub  \' %s' % (fl['trigger'], w, w, fl.get('label', '')))
        say('Sub %sTimer_Timer' % w)
        say('\tDim bl, x')
        say('\tFor Each bl In GetBalls')
        say('\t\tx = 9999')
        for (ya, xa), (yb, xb) in zip(z, z[1:]):
            say('\t\tIf bl.Y >= %g And bl.Y < %g Then x = %g + (bl.Y - %g) * %.4f' % (ya, yb, xa, ya, (xb - xa) / float(yb - ya)))
        say('\t\tIf bl.X > x And bl.Z < 60 Then Exit Sub   \' still passing')
        say('\tNext')
        say('\t%s.Collidable = True : %sTimer.Enabled = False' % (w, w))
        say('End Sub')
    # locks (spec "locks"): an entry (a kicker, or a trigger the ball rolls over) takes the ball off the table into the
    # lock's ball stack, which sets the lock's switches; the lock's coil makes a ball at its exit kicker and kicks it.
    # A trigger entry can be gated by a coil the ROM holds (the trunk lid) or a motor position (the house diverter), and
    # by the ball's speed (a slow ball drops into a hole, a fast one passes over).
    for c in en_coils:
        say('SolCallback(%d) = "BldSolHold%d"' % (c, c))
        say('Sub BldSolHold%d(e) : BldCoil%d = CBool(e)%s : End Sub' % (c, c, L('coil %d " & e & "' % c)))
    if locks and autotest:
        say('Function BldMin(a, b)')   # block form: on one line ": End Function" would join the Else (lesson 38)
        say('\tBldMin = b')
        say('\tIf a < b Then BldMin = a')
        say('End Function')
    for lk in locks:
        bs = 'bsLock' + lk['name']
        for e in lk['entries']:
            say('Sub %s_Hit  \' into the %s lock' % (e['part'], lk['name']))
            en = e.get('enable', {})
            if 'coil' in en:
                say('\tIf Not BldCoil%d Then Exit Sub' % en['coil'])
            if 'mech' in en:
                say('\tIf Not BldMechOn(%d) Then Exit Sub' % en['mech'])
            if 'max_speed' in e:
                if autotest:   # the speed of every ball over the hole, to set max_speed from measurements
                    say('\tATLog "%s: ball over it at speed " & Round(Sqr(ActiveBall.VelX ^ 2 + ActiveBall.VelY ^ 2), 1) & " (drops in at <= %s)"' % (e['part'], e['max_speed']))
                say('\tIf Sqr(ActiveBall.VelX ^ 2 + ActiveBall.VelY ^ 2) > %s Then Exit Sub' % e['max_speed'])
            for s in e.get('pulse', []):
                say('\tvpmTimer.PulseSw %d' % s)
            if not autotest:   # a small event log in real builds too: Gary's games leave evidence in vpinball.log (M6.7: 'never comes out' with nothing to read)
                say('\tDebug.Print "BLD lock %s: ball in at %s, now " & (%s.Balls + 1)' % (lk['name'], e['part'], bs))
            if autotest:   # "sw N in" is what plot_tracks counts as the switch closing (the stack sets it, no Hit event)
                say('\tATLog "sw " & Array(%s)(BldMin(%s.Balls, %d)) & " in (lock %s at %s, now " & (%s.Balls + 1) & ")"' % (
                    ', '.join(str(x) for x in lk['switches']), bs, len(lk['switches']) - 1, lk['name'], e['part'], bs))
            say('\t%s.AddBall Me' % bs)
            say('End Sub')
        cb = 'BldSolLock' + lk['name']
        say('SolCallback(%d) = "%s"' % (lk['coil'], cb))
        say('Sub %s(e)  \' %s' % (cb, lk.get('label', '')))
        aim = lk.get('aim')
        if aim:   # the kick's direction follows a motor (a swivelling turret): centre + swing * sin(motor angle)
            say('\tDim bldAim')
            say('\tIf e Then')
            say('\t\tbldAim = %s + %s * Sin(BldMechPos(%d) * 3.14159265 / 180)' % (aim['center'], aim['swing'], aim['mech']))
            say('\t\t%s.InitKick %s, bldAim, %s' % (bs, lk['exit'], lk.get('kick_force', 5)))
            if autotest:
                say('\t\tATLog "coil %d %s out, aim " & Round(bldAim, 1) & " (motor %d at " & BldMechPos(%d) & "), balls " & %s.Balls' % (lk['coil'], lk['name'], aim['mech'], aim['mech'], bs))
            say('\tEnd If')
        elif autotest:
            say('\tIf e Then')
            say('\t\tATLog "coil %d %s out, balls " & %s.Balls' % (lk['coil'], lk['name'], bs))
            say('\tEnd If')
        if not autotest:
            say('\tIf e Then Debug.Print "BLD coil %d %s kick, balls " & %s.Balls' % (lk['coil'], lk['name'], bs))
        say('\t%s.SolOut e' % bs)
        if autotest:   # 3 s after a kick, no ball may still sit at the exit (#47: the crypt ball never left a too-narrow hood)
            say('\tIf e And %s.Balls >= 0 Then vpmTimer.AddTimer 3000, "BldExitCheck%s\'"' % (bs, lk['name']))   # the ' comments out the argument core.vbs appends; the Sub takes none (check_callbacks)
        say('End Sub')
        if autotest:
            ex = {p['name']: p for p in spec['parts']}[lk['exit']]
            say('Sub BldExitCheck%s' % lk['name'])   # no argument (check_callbacks): with (x) it never ran, r76-r82 "Wrong number of arguments"
            say('\tDim bl')
            say('\tFor Each bl In GetBalls')
            say('\t\tIf (bl.X - %d) ^ 2 + (bl.Y - %d) ^ 2 < 1600 And Sqr(bl.VelX ^ 2 + bl.VelY ^ 2) < 1 Then ATLog "EXIT BLOCKED %s: a ball still at %s (" & CInt(bl.X) & "," & CInt(bl.Y) & ") 3 s after the kick"' % (
                ex['x'], ex['y'], lk['name'], lk['exit']))
            say('\tNext')
            say('End Sub')
    # a hole entry with "catch_still": a ball that came in too fast (passed the speed check), then slowed down and stopped
    # inside it is caught too (m6-upper-left-notes: otherwise it would sit in the hole for good, never seen again by Hit)
    still = [(lk, e) for lk in locks for e in lk['entries'] if e.get('catch_still')]
    if still:
        pp = {p['name']: p for p in spec['parts']}
        # bl.DestroyBall alone is wrong: VPX destroys the ball the last event was about there (ActiveBall, src/parts/ball.cpp), whatever
        # bl is. With a second ball in play that one vanished, the resting one was counted again every 0.1 s, and the coil then threw out
        # balls that were never there (ck1 mouth1: 125 for 1, until the stack overflowed). A trigger's DestroyBall takes the balls in its own list, and a ball
        # that rolled in is on it. One a test set down inside is not (r76): it goes if it is the active ball, else it is lifted 60 and
        # falls in over the trigger's top (50 above the playfield, trigger.cpp PhysicSetup), so that _Hit takes it. Not under a plate
        say('Function BldTakeBall(part, bl, lift)   \' the ball at rest in this hole comes off the table; True once it is gone')
        say('\tDim id, act : id = bl.ID : act = False')
        say('\tpart.DestroyBall')
        say('\tIf BldBallThere(id) Then')
        say('\t\tOn Error Resume Next   \' no active ball: no ID')
        say('\t\tact = (ActiveBall.ID = id)')
        say('\t\tOn Error Goto 0')
        say('\t\tIf act Then bl.DestroyBall')
        say('\tEnd If')
        say('\tBldTakeBall = Not BldBallThere(id)')
        say('\tIf Not BldTakeBall Then')
        if autotest:
            say('\t\tATLog "ball at rest at " & CInt(bl.X) & "," & CInt(bl.Y) & " not in the trigger\'s list and not the active ball: lifted " & lift')
        say('\t\tbl.Z = bl.Z + lift')
        say('\tEnd If')
        say('End Function')
        say('Function BldBallThere(id)')
        say('\tDim b : BldBallThere = False')
        say('\tFor Each b In GetBalls')
        say('\t\tIf b.ID = id Then BldBallThere = True')
        say('\tNext')
        say('End Function')
        say('Sub BldLockTimer_Timer   \' balls at rest in a hole they rolled into too fast')
        say('\tDim bl')
        say('\tFor Each bl In GetBalls')
        for lk, e in still:
            q = pp[e['part']]
            say('\t\tIf (bl.X - %d) ^ 2 + (bl.Y - %d) ^ 2 < %d And Sqr(bl.VelX ^ 2 + bl.VelY ^ 2) < %g Then' % (q['x'], q['y'], int(q.get('radius', 25)) ** 2, e.get('catch_speed', 0.5)))
            say('\t\t\tIf Not BldTakeBall(%s, bl, %d) Then Exit Sub' % (e['part'], 0 if covered(spec, q['x'], q['y']) else 60))
            for sw in e.get('pulse', []):
                say('\t\t\tvpmTimer.PulseSw %d' % sw)
            if autotest:
                say('\t\t\tATLog "sw " & Array(%s)(BldMin(bsLock%s.Balls, %d)) & " in (lock %s at %s, caught at rest)"' % (
                    ', '.join(str(x) for x in lk['switches']), lk['name'], len(lk['switches']) - 1, lk['name'], e['part']))
            # counted into the stack with no part (AddBall 0): the ball is already gone
            say('\t\t\tbsLock%s.AddBall 0 : Exit Sub' % lk['name'])
            say('\t\tEnd If')
        say('\tNext')
        say('End Sub')
    # motors the ROM drives (spec "motors"): VPMU moves each one and sets its switches itself (devices/<rom>.csv); the
    # table reads the position (Controller.GetMech) and moves its parts to match. "active" is the position range in which
    # the actions apply ("collide:X" X solid and shown, "nocollide:X" the opposite, "drop:X" X dropped, "raise:X" X up,
    # "enable:X" a kicker or trigger on); outside it they are reversed.
    if motors:
        say('Sub BldMechTimer_Timer')
        say('\tDim bldP, bldOn   \' not p/a: VBScript names ignore case, and a part may be called A')
        say('\tOn Error Resume Next')
        for m in motors:
            k = m['mech']
            say('\tbldP = Controller.GetMech(%d)' % k)
            say('\tIf Err.Number = 0 Then')
            say('\t\tBldMechPos(%d) = bldP' % k)
            if autotest:
                step = m.get('log_step', 30)
                say('\t\tIf IsEmpty(BldMechLog(%d)) Then BldMechLog(%d) = -9999' % (k, k))
                say('\t\tIf Abs(bldP - BldMechLog(%d)) >= %s Then BldMechLog(%d) = bldP : ATLog "motor %d (%s) at " & bldP' % (k, step, k, k, m.get('label', '')))
            if 'active' in m:
                lo, hi = m['active']
                cond = ('(bldP >= %s And bldP <= %s)' if lo <= hi else '(bldP >= %s Or bldP <= %s)') % (lo, hi)
                say('\t\tbldOn = %s' % cond)
                say('\t\tIf IsEmpty(BldMechOn(%d)) Or BldMechOn(%d) <> bldOn Then' % (k, k))
                say('\t\t\tBldMechOn(%d) = bldOn' % k)
                for act in m.get('actions', []):
                    kind, part = act.split(':')
                    v = {'collide': 'bldOn', 'nocollide': 'Not bldOn', 'drop': 'bldOn', 'raise': 'Not bldOn', 'enable': 'bldOn'}[kind]
                    if kind in ('collide', 'nocollide'):
                        say('\t\t\t%s.Collidable = %s : %s.Visible = %s' % (part, v, part, v))
                    elif kind in ('drop', 'raise'):
                        say('\t\t\t%s.IsDropped = %s' % (part, v))
                    else:
                        say('\t\t\t%s.Enabled = %s' % (part, v))
                if autotest:
                    say('\t\t\tIf bldOn Then ATLog "motor %d (%s) %s at " & bldP Else ATLog "motor %d (%s) %s at " & bldP' % (
                        k, m.get('label', ''), m.get('on_name', 'on'), k, m.get('label', ''), m.get('off_name', 'off')))
                say('\t\tEnd If')
            say('\tElse')
            say('\t\tErr.Clear')
            say('\tEnd If')
        say('End Sub')
    if autotest:   # coils the table does nothing with yet: log them, to learn when the ROM fires them
        for c in spec.get('log_coils', []):
            say('SolCallback(%d) = "BldSolLog%d"' % (c, c))
            say('Sub BldSolLog%d(e) : ATLog "coil %d " & e : End Sub' % (c, c))
    mp = next((p['name'] for p in spec['parts'] if p['type'] == 'plunger'), None)
    say('Sub BldPlungerKey(down)   \' the plunger key: the manual shooter if the table has one, else the Launch button')
    if mp:
        # block form: a one-line "If c Then X.PullBack Else X.Fire" is a syntax error (r57: an argument-less call
        # before Else)
        say('\tIf down Then')
        say('\t\t%s.PullBack' % mp)
        say('\tElse')
        say('\t\t%s.Fire' % mp)
        say('\tEnd If')
    else:
        say('\tController.Switch(swLaunch) = down')
    say('End Sub')
    if autotest:   # "plunge:d<depth>" pulls slowly, so the ball is let go at that depth and not a frame past it
        say('Dim bldPull : bldPull = 0')
        say('Sub BldPlungerSlow(slow)')
        if mp:
            say('\tIf slow Then')
            say('\t\tbldPull = %s.PullSpeed : %s.PullSpeed = 0.0025' % (mp, mp))
            say('\tElse')
            say('\t\t%s.PullSpeed = bldPull' % mp)
            say('\tEnd If')
        say('End Sub')
    eos = spec['flipper_eos']
    era = vpw_era(spec)
    for side, flip in (('L', 'LeftFlipper'), ('R', 'RightFlipper')):
        say('Sub BldSol%sFlipper(e)' % side)
        if autotest:   # a test flipper shot moves the bat itself; the game's coil callbacks would drop it (r27)
            say('\tATPhysCoil "%s", e   \' the key-to-coil test item times the coil (templates/autotest-physics.vbs)' % side)
            say('\tIf atFlip Or atPhysHold Then Exit Sub')
        say('\tIf e Then')
        if era:   # VPW: the coil fires the bat through FlipperPolarity, which records the balls on it [VPWS:730-746]
            say('\t\tIf BldVpwOn Then')
            say('\t\t\t%sF.Fire%s' % (side, L(flip + ' up')))
            say('\t\tElse')
            say('\t\t\t%s.RotateToEnd%s' % (flip, L(flip + ' up')))
            say('\t\tEnd If')
        else:
            say('\t\t%s.RotateToEnd%s' % (flip, L(flip + ' up')))
        say('\tElse')
        say('\t\t%s.RotateToStart' % flip)
        say('\tEnd If')
        say('\tController.Switch(%d) = CBool(e)   \' EOS follows the coil (the machine\'s follows the bat)' % eos['left' if side == 'L' else 'right'])
        say('End Sub')
    extra_flipper_subs(spec, say, L, autotest)
    if era:
        vpw_hooks(spec, say, autotest)
    if autotest:
        say("' the switch sweep: every switch part, the ball placed to hit it (name, x, y, vx, vy); the outlanes last")
        say('Function BldSweep')
        say('\tBldSweep = Array( _')
        items, lane, mid = [], places.lane_switch(spec), places.middle_x(spec)
        for p in spec['parts']:
            t, sw = p['type'], p.get('switch')
            if (sw is not None and sw == lane) or (sw is None and p.get('role') != 'vuk'):
                continue
            if t in ('target', 'droptarget'):
                r = math.radians(p.get('rot', 0)); nx, ny = -math.sin(r), math.cos(r)
                items.append((p['name'], p['x'] + nx * 50, p['y'] + ny * 50, -nx * 6, -ny * 6))
            elif t == 'trigger' or p.get('role') == 'vuk':
                items.append((p['name'], *lane_start(spec, p)))
            elif t == 'spinner':
                items.append((p['name'], p['x'], p['y'] + 45, 0, -10))
            elif t == 'bumper':
                items.append((p['name'], *pop_start(spec, p)))
            elif t == 'wall' and p.get('sling'):
                a, b = (p['points'][i] for i in p['sling'])
                mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
                side = 1 if mx < mid else -1
                items.append((p['name'], mx + side * 40, my - 30, -side * 3, 4))
        # shots: a ball fired from a point with a velocity; the log shows which switches it closed and where it ended
        test = spec.get('test', {})
        rep_n = int(test.get('repeat', 3))   # every shot and flipper shot this many times (Gary: verify each shot a few times)
        for s in spec.get('shots', []):
            items += [('shot:' + s['name'], s['x'], s['y'], s['vx'], s['vy'])] * rep_n
        # flipper shots: the ball dropped onto the raised flipper rolls to the cradle; the harness drops the flipper and
        # refires it after each delay (ms), so the bat meets the ball at a different point each time (templates/autotest.vbs)
        fs = spec.get('flipper_shots', {})
        for side, p in places.flippers(spec).items():
            x, y = flip_drop_point(p)
            # fired when the ball, rolling down the dropped bat, reaches this far along it (% from pivot to tip): Gary
            # makes the same shot by hand from "ball about 2/3 down the bat" (r30: timed refires only covered the base third)
            for pct in fs.get('at_pct', [10, 20, 30, 40, 50, 60, 70, 80, 90]):
                items += [('flip:%s:%d' % (side, pct), x, y, 0, 0)] * rep_n
        # order: shots first, then the switches, then the VUKs (a ball still held in a kicker ignores a placement:
        # r11, the shot after the crypt VUK never moved), the outlanes last (they drain the ball)
        vuks = {p['name'] for p in spec['parts'] if p.get('role') == 'vuk'}
        outlanes = {p['name'] for p in spec['parts'] if places.is_outlane(spec, p)}
        # plunges: the ball put on the manual plunger, which is pulled for each time (ms) and let go (skill shots)
        pt = spec.get('plunge_tests', {})
        for ms in pt.get('pull_ms', []):
            items += [('plunge:%d' % ms, pt['rest'][0], pt['rest'][1], 0, 0)] * rep_n
        for ms in pt.get('rom_gate', {}).get('pull_ms', []):   # 'g': the harness opens the gate as the ROM does after a real plunge
            items += [('plunge:%dg' % ms, pt['rest'][0], pt['rest'][1], 0, 0)] * rep_n
        for dp in pt.get('pull_to', []):   # how far the ball goes back with the plunger (VPX units), gate opened as above
            items += [('plunge:d%gg' % dp, pt['rest'][0], pt['rest'][1], 0, 0)] * rep_n
        # dwells: a ball dropped somewhere and left alone 20 s: does it ever leave (the TRAPPED check, lesson 39)
        for dw in test.get('dwell', []):
            items += [('dwell:' + dw['name'], dw['x'], dw['y'], dw.get('vx', 0), dw.get('vy', 0))] * rep_n
        # a dwell grid: balls dropped every `step` over a box, skipping points inside a wall (pockets show up all at once,
        # not one per play session: lesson 42). test.only = "grid" runs nothing else (a pocket hunt)
        grid = test.get('dwell_grid')
        if grid:
            x0, y0, x1, y1 = grid['box']
            gitems = [('dwell:grid %d,%d' % (gx, gy), gx, gy, 0, 0)
                      for gy in range(y0, y1 + 1, grid['step']) for gx in range(x0, x1 + 1, grid['step'])
                      if not inside_any_wall(spec, gx, gy, 27)]
            items = gitems if test.get('only') == 'grid' else items + gitems
        phys = physics_items(spec) if test.get('physics') else ([], [], {})
        if spec.get('_physics'):   # a -Physics test build: the physics items and the flipper shots, nothing else
            items = phys[0] + [i for i in items if i[0].startswith('flip:')]
        only = test.get('only')
        if isinstance(only, list):   # a quick check while working: only the items whose name starts with one of these (Gary 2026-12-21: test what you change, at that moment)
            items = [i for i in items if any(i[0].startswith(p) for p in only)]
            if not items:
                raise SystemExit('test.only %s matches no test item' % only)
        items.sort(key=lambda i: (-1 if i[0].startswith('phys:') else 0 if i[0].startswith(('shot:', 'flip:', 'plunge:', 'dwell:')) else 2 if i[0] in vuks else 3 if i[0] in outlanes else 1))
        say(', _\n'.join('\t\tArray("%s", %d, %d, %g, %g)' % (n, x, y, vx, vy) for n, x, y, vx, vy in items) + ')')
        # one plain sentence per item, for the caption window over a running test (Show-TestCaption.ps1, Gary 2026-12-21)
        global TEST_ITEMS
        TEST_ITEMS = {'count': len(items), 'items': describe_items(spec, items)}
        say('End Function')
        uniq = list({i[0]: i for i in phys[0] + phys[1]}.values())   # each physics item once: a scenario can name it in any test build
        TEST_ITEMS['physics'] = bool(spec.get('_physics'))
        TEST_ITEMS['scenario_items'] = describe_items(spec, uniq)
        say("' the physics items a scenario may name (Play-Test -Scenario 'phys:...'), and where one starts off the playfield: Array(z, vz, roll)")
        say('Function BldPhys')
        say('\tBldPhys = Array( _\n' + ', _\n'.join('\t\tArray("%s", %d, %d, %g, %g)' % i for i in uniq) + ')' if uniq else '\tBldPhys = Array()')
        say('End Function')
        say('Function BldPhysStart(n)')
        say('\tBldPhysStart = Array(25, 0, 0)')
        say('\tSelect Case n')
        for n, (z, vz, roll) in phys[2].items():
            say('\t\tCase "%s" : BldPhysStart = Array(%g, %g, %g)' % (n, z, vz, roll))
        say('\tEnd Select')
        say('End Function')
        pc = test.get('physics') or {}
        ends = pc.get('path_ends') or [['bottom', 0, places.places(spec)['CRADLE_Y'], tb['width'], tb['height']]]
        say("' where a phys:path ball's way ends: Array(name, x0, y0, x1, y1), and after how many ms at the latest")
        say('Function BldPathEnds : BldPathEnds = Array(%s) : End Function' % ', '.join('Array("%s", %g, %g, %g, %g)' % tuple(e) for e in ends))
        say('Const BldPathMs = %d' % (1000 * float(pc.get('path_seconds', 8))))
        # shots with the same "group" are steps of one event (the left 3-bank 25-27, then the ramp: the trunk opens) and
        # stay on one copy: split by name, each target went to another copy and no copy ever opened the trunk (r83lp2)
        say("' items that stay together on one copy (spec shots \"group\"): the split key of an item")
        say('Function BldSweepGroup(n)')
        say('\tBldSweepGroup = n')
        say('\tSelect Case n')
        groups = {}
        for s in spec.get('shots', []):
            if s.get('group'):
                groups.setdefault(s['group'], []).append(s['name'])
        for grp, names in groups.items():
            say('\t\tCase %s : BldSweepGroup = "group:%s"' % (', '.join('"shot:%s"' % n for n in names), grp))
        say('\tEnd Select')
        say('End Function')
        # the skill shot: the first ball the game serves on the last copy is plunged and, as it leaves the lane, put above
        # this top lane, so the lane is its first switch (ehoh: the ROM strobes lamp 183 then, m6-rom-probe lp1/lp2)
        say("' the skill shot (spec test.skill_switch): Array(switch, x, y) above that lane, or Array(0, 0, 0): none")
        sk = next((p for p in spec['parts'] if p['type'] == 'trigger' and p.get('switch') == test.get('skill_switch')), None) if test.get('skill_switch') and not spec.get('_physics') else None
        if test.get('skill_switch') and not sk and not spec.get('_physics'):
            raise SystemExit('test.skill_switch %s: no trigger with that switch' % test['skill_switch'])
        say('Function BldSkillShot')
        say('\tBldSkillShot = Array(%s)' % ('%d, %d, %d' % (sk['switch'], sk['x'], sk['y'] - 45) if sk else '0, 0, 0'))
        say('End Function')
        if sk:
            TEST_ITEMS['items']['skill:%d' % sk['switch']] = 'Skill shot: the served ball is plunged and drops through top lane switch %d first.' % sk['switch']
        suite_items(spec, say, places.flippers(spec))
        basic_items(spec, say)
        # where a ball may rest by design (kickers, the plunger tip): the stall detector ignores balls near these
        rest = [(p['x'], p['y']) for p in spec['parts'] if p['type'] == 'kicker']
        rest += [(p['x'], p['y']) for p in spec['parts'] if p.get('role') == 'impulse_plunger']
        rest += [tuple(q) for q in spec.get('test', {}).get('rest', [])]   # e.g. ball locks held by a post (r50)
        rest += extra_rest_spots(spec)
        say("' places a ball rests by design (kickers, plunger): the AUTOTEST stall detector ignores balls within 40 of them")
        # drains: a test build never loses the ball. A ball about to reach a drain kicker is put back at the rescue point
        drains = [(p['x'], p['y'], 110 if places.middle_drain(spec, p) else 60) for p in spec['parts'] if p.get('role') == 'drain']
        rx, ry = test.get('rescue') or open_point(spec)   # mid playfield: away from every shot's start (r26: the inlane point collided with the inlane-roll shot)
        say("' drain kickers (x, y, catch radius) and where a test build puts a ball instead of letting it drain")
        say('Function BldDrainSpots')
        say('\tBldDrainSpots = Array(%s)' % ', '.join('Array(%d, %d, %d)' % d for d in drains))
        say('End Function')
        fl = {}
        for k, p in places.flippers(spec).items():
            a = math.radians(float(p['start']))
            fl[k] = (p['x'], p['y'], math.sin(a), -math.cos(a), float(p['length']))
        say("' flipper pivots, resting direction (unit) and length: the cradle check, and where along the bat a ball is")
        say('Function BldPivots')
        say('\tBldPivots = Array(%s)' % ', '.join('Array("%s", %d, %d, %.4f, %.4f, %.1f)' % ((k,) + v) for k, v in sorted(fl.items())))
        say('End Function')
        # the state of a ball that has rolled down a dropped bat, for ATFlipPin: Array(k, d0, h0, taper): speed^2 = k x (d - d0),
        # measured per title (spec flipper_shots.roll); h0 - taper x d = the ball's centre off the bat's centreline when it touches
        # the face, from the part's own radii (the face runs from the base circle to the end circle)
        roll = fs.get('roll')
        say("' how a ball rolls down the bat, for the exact state at the stroke (autotest.vbs ATFlipPin); Empty: not measured, no pin")
        say('Function BldFlipRoll')
        if roll:
            fp = load(os.path.join(spec['_tpl_dir'], 'parts', TEMPLATES['flipper'] + '.json'))
            s_fa = (fp['base_radius'] - fp['end_radius']) / next(float(p['length']) for p in spec['parts'] if p['name'] == 'LeftFlipper')
            c_fa = math.sqrt(1 - s_fa * s_fa)
            say('\tBldFlipRoll = Array(%g, %g, %.4f, %.5f)' % (roll['k'], roll['d0'], (fp['base_radius'] + 25) / c_fa, s_fa / c_fa))
        say('End Function')
        say("' flipper start and end angles, pivot and length (templates/autotest-physics.vbs)")
        say('Function BldFlipAngles')
        say('\tBldFlipAngles = Array(%s)' % ', '.join('Array("%s", %g, %g, %g, %g, %g)' % (k, float(p['start']), float(p['end']), p['x'], p['y'], float(p['length']))
                                                     for k, p in places.flippers(spec).items()))
        say('End Function')
        say('Function BldVpwIsOn   \' the VPW physics switch, for the PHYS log lines')
        say('\tBldVpwIsOn = %s' % ('BldVpwOn' if era else 'False'))
        say('End Function')
        say('Function BldEosTime(side)   \' VPW on: when FlipperTricks saw this bat reach its end (the start of the live-catch window), 0 = not yet; -1: no VPW')
        say('\tBldEosTime = -1')
        if era:
            say('\tIf BldVpwOn Then')
            say('\t\tIf side = "L" Then BldEosTime = LFCount Else BldEosTime = RFCount')
            say('\tEnd If')
        say('End Function')
        say("' a physics item's options (autotest-physics.vbs ATPhysOpt): VPW's own copies of the end angle and the elasticity; elasticity -1 = the table's")
        say('Dim bldElast0 : bldElast0 = -1')
        say('Sub BldVpwEndAngle(side, a)')
        if era:
            say('\tIf side = "L" Then LFEndAngle = a')
            say('\tIf side = "R" Then RFEndAngle = a')
        say('End Sub')
        say('Sub BldVpwElast(v)')
        if era:
            say('\tIf bldElast0 < 0 Then bldElast0 = FElasticity')
            say('\tIf v < 0 Then FElasticity = bldElast0')
            say('\tIf v >= 0 Then FElasticity = v')
        say('End Sub')
        say('Sub BldVpwForceSet(v)   \' Play-Test -Vpw on|off (AT_VPW): the F12 "VPW physics" option forced for this copy')
        if era:
            say('\tBldVpwForce = v')
            say('\tIf (v = 1) <> BldVpwOn Then BldVpwOn = (v = 1) : BldVpwApply')
            say('\tATLog "VPW physics forced " & IIf(v = 1, "on", "off") & " (AT_VPW)"')
        else:
            say('\tATLog "AT_VPW ignored: this table has no VPW physics"')
        say('End Sub')
        say('Const BldRealRandom = %s   \' True: a -RealRandom test build, which keeps the real table\'s randomness' % real_random)
        pl = next(p for p in spec['parts'] if p.get('role') == 'impulse_plunger')   # half way up the shooter lane: off every shot's path
        say('Function BldPark   \' where other loose balls wait while a flipper shot runs (autotest.vbs ATKeepClear)')
        say('\tBldPark = Array(%d, %d)' % (pl['x'], pl['y'] - 400))
        say('End Function')
        say('Function BldRescue')
        say('\tBldRescue = Array(%d, %d)' % (rx, ry))
        say('End Function')
        # the gate the ROM opens (plunge_tests.rom_gate, shots with gate_open): hand-placed test balls never get it from
        # the ROM (r73), so the harness opens it the way the ROM does after a real plunge / a right orbit (M6.8)
        checks = spec.get('flipper_shots', {}).get('checks', [])
        gcoils = {spec.get('plunge_tests', {}).get('rom_gate', {}).get('coil')} | {s.get('gate_open') for s in spec.get('shots', []) + checks}
        gcoils.discard(None)
        if len(gcoils) > 1:
            raise SystemExit('test gate: one coil only, got %s' % sorted(gcoils))
        say('Sub BldTestGate(e)')
        for c in gcoils:
            if not any(m['coil'] == c and m['kind'] == 'gate' for m in spec.get('mechs', [])):
                raise SystemExit('test gate: no gate mech on coil %d' % c)
            say('\tBldSolMech%d e' % c)
        say('End Sub')
        say('Function BldShotGate(n)')
        say('\tBldShotGate = False')
        for s in spec.get('shots', []):
            if s.get('gate_open'):
                say('\tIf n = "shot:%s" Then BldShotGate = True' % s['name'])
        for c in checks:
            for q in c['at_pct'] if c.get('gate_open') else []:
                say('\tIf n = "flip:%s:%d" Then BldShotGate = True' % (c['side'], q))
        say('End Function')
        # how much a placed ball already rolls (0 = slides, 1 = rolls): a real shot is about 55% rolling by the time it is where
        # a shot starts. With friction 0.22 a ball without spin loses twice the speed (r88: the left orbit test shot)
        say('Function BldShotRoll(n)')
        say('\tBldShotRoll = 0')
        for s in spec.get('shots', []):
            roll = s.get('roll', 0.55 if s['vy'] <= -20 else 0)
            if roll:
                say('\tIf n = "shot:%s" Then BldShotRoll = %g' % (s['name'], roll))
        say('End Function')
        # shots with targets_down: knock those drop targets down as the ball is fired, as a first hit would. The ROM keeps a
        # hit target down (r50), so without this a shot's first run tests the raised target, later runs the open lane (r82ga)
        names = {p['name'] for p in spec['parts'] if p['type'] == 'droptarget'}
        say('Sub BldShotPrep(n)')
        for s in spec.get('shots', []):
            for t in s.get('targets_down', []):
                if t not in names:
                    raise SystemExit('shot %s: targets_down %s is not a drop target' % (s['name'], t))
                say('\tIf n = "shot:%s" Then %s.IsDropped = True' % (s['name'], t))
        for s in spec.get('suite', {}).get('shots', []):
            for key, state in (('targets_down', True), ('targets_up', False)):
                for t in s.get(key, []):
                    if t not in names:
                        raise SystemExit('suite shot %s: %s %s is not a drop target' % (s['name'], key, t))
                    say('\tIf n = "aim:%s" Then %s.IsDropped = %s' % (s['name'], t, state))
        say('End Sub')
        rg = spec.get('plunge_tests', {}).get('rom_gate', {})
        say('Function BldGateTimes')
        say('\tBldGateTimes = Array(%d, %d)' % (rg.get('delay_ms', 80), rg.get('hold_ms', 3100)))
        say('End Function')
        say("' the kicker holding a ball at x,y, kicked loose (Kick on an empty kicker does nothing); its name, or nothing")
        say('Function BldFreeKick(x, y)')
        say('\tBldFreeKick = ""')
        for p in spec['parts']:
            if p['type'] == 'kicker':
                say('\tIf Abs(x - %d) < 40 And Abs(y - %d) < 40 Then %s.Kick 0, 1, 0 : BldFreeKick = "%s"' % (p['x'], p['y'], p['name'], p['name']))
        say('End Function')
        say('Function BldRestSpots')
        say('\tBldRestSpots = Array(%s)' % ', '.join('Array(%d, %d)' % r for r in rest))
        say('End Function')
        lw = test.get('lock_watch')   # a lock behind a post: its box, the box its balls leave through, and how high a ball in it can be (ATLockWatch)
        say('Function BldLockWatch')
        say('\tBldLockWatch = Array(%s)' % (', '.join(['"%s"' % lw['name']] + ['%g' % x for x in lw['in'] + lw['out'] + [lw['balls'], lw['coil'], lw.get('max_height', 30)]]) if lw else ''))
        say('End Function')
        cups = test.get('ramp_cups', [])   # the cup at a ramp's end: how long each ball stays there (ATCupWatch)
        for c in cups:
            if not any(p.get('switch') == c['switch'] for p in spec['parts']):
                raise SystemExit('test.ramp_cups %s: no part with switch %s' % (c['name'], c['switch']))
        say('Function BldCups   \' name, x, y, radius, the inlane switch behind it')
        say('\tBldCups = Array(%s)' % ', '.join('Array("%s", %g, %g, %g, %d)' % (c['name'], c['at'][0], c['at'][1], c['r'], c['switch']) for c in cups))
        say('End Function')
        say('Const BldCupMax = %g   \' seconds from getting into a cup to its switch; longer = it hangs there (spec test.cup_max_s)' % test.get('cup_max_s', 2))
        say('Function BldLockExits   \' where each lock lets a ball go: its path is logged (ATFollowOut)')
        exits = {p['name']: p for p in spec['parts']}
        say('\tBldLockExits = Array(%s)' % ', '.join('Array("%s", %d, %d)' % (lk['name'], exits[lk['exit']]['x'], exits[lk['exit']]['y'])
                                                    for lk in locks if lk['exit'] in exits))
        say('End Function')
        say('Function BldLockedBalls   \' balls waiting in the locks, off the table')
        say('\tBldLockedBalls = %s' % (' + '.join('bsLock%s.Balls' % lk['name'] for lk in locks) or '0'))
        say('End Function')
        say('Function BldSlamSwitch   \' spec test.slam_switch: ends a game at once, for the scenario option "newgame" (0: none)')
        say('\tBldSlamSwitch = %s' % test.get('slam_switch', 'swSlamTilt'))   # the title's own number, from spike2.vbs
        say('End Function')
        say('Function BldLampNums   \' the lamps with light parts: the lamp watch (autotest.vbs ATLampWatch) logs each part as it lights')
        say('\tBldLampNums = Array(%s)' % ', '.join(str(n) for n in sorted(lamps)))
        say('End Function')
        with open(os.path.join(SKILL, 'templates', 'autotest.vbs'), encoding='utf-8') as f:
            at = f.read()
        if era:   # test flipper shots go through the same VPW flipper path Gary plays (m7-physics-plan.md step 3)
            at = replace_once(at, '\tIf up Then\n\t\tf.RotateToEnd\n\tElse\n\t\tf.RotateToStart\n\tEnd If\n',
                              '\tIf BldVpwOn Then   \' VPW physics (gen_table.py): FlipperActivate + LF.Fire, as the key and coil do\n'
                              '\t\tBldVpwBat side, up\n\tElseIf up Then\n\t\tf.RotateToEnd\n\tElse\n\t\tf.RotateToStart\n\tEnd If\n', 'autotest.vbs ATBat')
        g.append(harness(spec, 'autotest.vbs', at))
        with open(os.path.join(SKILL, 'templates', 'autotest-physics.vbs'), encoding='utf-8') as f:   # the phys: items' runner
            g.append(harness(spec, 'autotest-physics.vbs', f.read()))
        with open(os.path.join(SKILL, 'templates', 'autotest-repeat.vbs'), encoding='utf-8') as f:   # phys:repeat: the same shot many times
            g.append(harness(spec, 'autotest-repeat.vbs', f.read()))
        if first_playable(spec):
            with open(os.path.join(SKILL, 'templates', 'autotest-basic.vbs'), encoding='utf-8') as f:   # the basic: items
                g.append(harness(spec, 'autotest-basic.vbs', f.read()))
    gen = '\n'.join(g)
    out = tpl.replace("'#GENERATED", gen)
    if autotest and not real_random:   # the same Rnd sequence in every run (autotest.vbs ATSeed starts it again at every item)
        out = replace_once(out, 'Option Explicit\nRandomize\n', 'Option Explicit\nRnd -1 : Randomize 0   \' test build: the same random numbers every run\n', 'spike2-native.vbs')
    out = out.replace('%ROM%', tb['rom']).replace('%B2S%', tb.get('b2s_name', tb['rom']))
    if era:   # the flipper buttons tell FlipperTricks the button is held [VPWS:581-612], before core.vbs sees the key
        out = replace_once(out, '\tIf vpmKeyDown(KeyCode) Then Exit Sub\n', '\tBldVpwKey KeyCode, True   \' VPW physics: FlipperActivate\n'
                           '\tIf vpmKeyDown(KeyCode) Then Exit Sub\n', 'Table1_KeyDown')
        out = replace_once(out, '\tIf vpmKeyUp(KeyCode) Then Exit Sub\n', '\tBldVpwKey KeyCode, False   \' VPW physics: FlipperDeActivate\n'
                           '\tIf vpmKeyUp(KeyCode) Then Exit Sub\n', 'Table1_KeyUp')
    twice = double_coils(out)
    if twice:
        raise SystemExit('\n'.join(twice))
    return out


def replace_once(text, old, new, where):
    if text.count(old) != 1:
        raise SystemExit('the hook point in %s is not there exactly once (template changed?)' % where)
    return text.replace(old, new)


def vpw_hooks(spec, say, autotest):
    """The calls VPW's flipper and dampener code needs from the table (templates/vpw-physics.vbs, appended here), and the
    F12 option "VPW physics" that turns all of it off: the A/B lever (m7-physics-plan.md step 3)."""
    log = 'ATLog' if autotest else 'Debug.Print'
    say("' ---- VPW physics hooks (spec table.physics = \"vpw\"; the VPW code itself follows them) ----")
    say('Dim BldVpwOn : BldVpwOn = True   \' F12 option "VPW physics" (Table1_OptionEvent); the parts start with VPW values')
    if autotest:
        say('Dim BldVpwForce : BldVpwForce = -1   \' a test copy forced on (1) or off (0) by AT_VPW (BldVpwForceSet); -1: the option decides')
    say('Sub Table1_OptionEvent(ByVal eventId)')
    say('\tDim bldV : bldV = (Table1.Option("VPW physics", 0, 1, 1, 1, 0, Array("Off", "On")) = 1)')
    if autotest:
        say('\tIf BldVpwForce >= 0 Then bldV = (BldVpwForce = 1)')
    say('\tIf bldV <> BldVpwOn Then')
    say('\t\tBldVpwOn = bldV')
    say('\t\tBldVpwApply')
    say('\tEnd If')
    say('\tIf eventId = 0 Then   \' the game started: say which physics it plays with (vpinball.log)')
    say('\t\tIf BldVpwOn Then')
    say('\t\t\t%s "BLD VPW physics on"' % log)
    say('\t\tElse')
    say('\t\t\t%s "BLD VPW physics off"' % log)
    say('\t\tEnd If')
    say('\tEnd If')
    say('End Sub')
    say("' on: the flipper values FlipperTricks starts from; off: a plain flipper, EOS torque 0.75 over 6 degrees (the value")
    say("' for a table without the script: docs/PhysicValues.txt), end angle and elasticity as the part has them")
    say('Sub BldVpwApply')
    say('\tLF.Enabled = BldVpwOn : RF.Enabled = BldVpwOn')
    say('\tDim f')
    say('\tFor Each f In Array(LeftFlipper, RightFlipper)')
    say('\t\tf.Elasticity = FElasticity')
    say('\t\tf.RampUp = Frampup')
    say('\t\tIf BldVpwOn Then')
    say('\t\t\tf.EOSTorque = EOST')
    say('\t\t\tf.EOSTorqueAngle = EOSA')
    say('\t\tElse')
    say('\t\t\tf.EOSTorque = 0.75')
    say('\t\t\tf.EOSTorqueAngle = 6')
    say('\t\tEnd If')
    say('\tNext')
    say('\tLeftFlipper.EndAngle = LFEndAngle : RightFlipper.EndAngle = RFEndAngle   \' FlipperTricks moves it 3 degrees at rest')
    say('\tLFState = 0 : RFState = 0 : LFPress = 0 : RFPress = 0   \' FlipperTricks sets its rest values again on its next tick')
    say('End Sub')
    say('Sub BldVpwKey(keycode, down)   \' [VPWS:581-612]: the button held, for FlipperTricks (the bat itself moves by the coil)')
    say('\tIf Not BldVpwOn Then Exit Sub')
    for flip, side, key in (('LeftFlipper', 'LF', 'LeftFlipperKey'), ('RightFlipper', 'RF', 'RightFlipperKey')):
        say('\tIf keycode = %s Then' % key)
        say('\t\tIf down Then')
        say('\t\t\tFlipperActivate %s, %sPress' % (flip, side))
        say('\t\tElse')
        say('\t\t\tFlipperDeActivate %s, %sPress' % (flip, side))
        say('\t\tEnd If')
        say('\tEnd If')
    say('End Sub')
    if autotest:
        say('Sub BldVpwBat(side, up)   \' a test flipper shot (autotest ATBat) the way a player\'s press goes: button held, then the coil')
        for flip, side in VPW_FLIPPERS:
            say('\tIf side = "%s" Then' % side[0])
            say('\t\tIf up Then')
            say('\t\t\tFlipperActivate %s, %sPress' % (flip, side))
            say('\t\t\t%s.Fire' % side)
            say('\t\tElse')
            say('\t\t\tFlipperDeActivate %s, %sPress' % (flip, side))
            say('\t\t\t%s.RotateToStart' % flip)
            say('\t\tEnd If')
            say('\tEnd If')
        for k, p in extra_flippers(spec):   # no FlipperTricks for these: the bat just moves
            say('\tIf side = "%s" Then' % k)
            say('\t\tIf up Then')
            say('\t\t\t%s.RotateToEnd' % p['name'])
            say('\t\tElse')
            say('\t\t\t%s.RotateToStart' % p['name'])
            say('\t\tEnd If')
            say('\tEnd If')
        say('End Sub')
    for flip, side in VPW_FLIPPERS:   # [VPWS:785-795]
        say('Sub %s_Collide(parm)' % flip)
        if autotest:
            say('\tATPhysCollide "%s", parm   \' the live-catch item: the hit as CheckLiveCatch sees it (templates/autotest-physics.vbs)' % side[0])
        say('\tIf BldVpwOn Then')
        say('\t\tCheckLiveCatch ActiveBall, %s, %sCount, parm' % (flip, side))
        say('\t\t%s.ReProcessBalls ActiveBall' % side)
        say('\tEnd If')
        say('End Sub')
    say('Sub OnBallBallCollision(ball1, ball2, velocity)   \' [VPWS:2280-2282]')
    say('\tIf BldVpwOn Then FlipperCradleCollision ball1, ball2, velocity')
    say('End Sub')
    # Rubber dampeners [VPWS:3216-3232]: VPW collects posts in dPosts and sleeves in dSleeves (collections firing hit events);
    # here each ring's own Hit calls the same sub. Bands are not dampened (VPW's collections hold posts and sleeves only)
    for p in spec['parts']:
        if p['type'] != 'rubber' or 'switch' in p:
            continue
        phys = p.get('physics', 'zCol_RubberPosts' if len(p.get('posts', [0])) == 1 else 'zCol_RubberBands')   # as make_part
        sub = {'zCol_RubberPosts': 'dPosts_Hit', 'zCol_RubberPegs': 'dPosts_Hit', 'zCol_Sleeves': 'dSleeves_Hit'}.get(phys)
        if sub:
            say('Sub %s_Hit' % p['name'])
            say('\tIf BldVpwOn Then %s 0%s' % (sub, ' : ATPhysDamp' if autotest else ''))   # a bounce item counts the calls: damp=
            say('End Sub')
    lengths = [float(p['length']) for p in spec['parts'] if p['name'] in dict(VPW_FLIPPERS)]
    with open(os.path.join(SKILL, 'templates', 'vpw-physics.vbs'), encoding='utf-8') as f:
        mode = spec['table'].get('coil_rampup', 0)   # FlipperTricks' coil ramp-up from rest: a feel choice (tap passes)
        if mode not in (0, 1, 2):
            raise SystemExit('table.coil_rampup %r: 0 (fast, VPW\'s default), 1 (medium) or 2 (slow)' % mode)
        stroke = float(spec['table'].get('stroke_elasticity', 0))   # the bat's elasticity while it swings up; 0 = VPW's own (0.88)
        if not 0 <= stroke <= 1:
            raise SystemExit('table.stroke_elasticity %r: 0 (VPW\'s own) to 1' % stroke)
        say(f.read().replace('%VPW_LIVE_MAX%', str(int(min(lengths)) - 1)).replace('%VPW_RAMPUP%', str(mode))
            .replace('%VPW_STROKE_EL%', '%g' % stroke))


# ---- more than two flippers, magnets, and the test harness of a title that is not Elvira (places: scripts/table_places.py) ----
# templates/autotest*.vbs know L and R only. With a third flipper these lines change (file, line, instead)
EXTRA_FLIPPER_LINES = (
    ('autotest.vbs', 'If side = "L" Then Set f = LeftFlipper Else Set f = RightFlipper', 'Set f = BldFlipObj(side)'),
    ('autotest.vbs', 'ElseIf (side = "LEFT") = (am(0) = "L") Then', 'ElseIf (side = "LEFT") = BldFlipLeft(am(0)) Then'),
    ('autotest.vbs', 'sg = IIf(am(0) = "L", 1, -1)', 'sg = IIf(BldFlipLeft(am(0)), 1, -1)'),
    ('autotest.vbs', 'If atFlip Then ATRestSpot = ATRestSpot Or bl.Y > %CRADLE_Y% ', 'If atFlip Then ATRestSpot = ATRestSpot Or bl.Y > %CRADLE_Y% Or bl.ID = atTrackID '),
    # the measured roll (spec flipper_shots.roll) is the lower pair's: another bat lies at another angle
    ('autotest.vbs', 'If Not IsArray(q) Or pct < 7 Then Exit Function', 'If Not IsArray(q) Or pct < 7 Or (side <> "L" And side <> "R") Then Exit Function'),
    ('autotest-physics.vbs', 'If side = "L" Then Set ATFlObj = LeftFlipper Else Set ATFlObj = RightFlipper', 'Set ATFlObj = BldFlipObj(side)'),
)


def extra_flippers(spec):
    return [(k, p) for k, p in places.flippers(spec).items() if k not in ('L', 'R')]


def extra_flipper_subs(spec, say, L, autotest):
    """Every flipper besides the lower pair: moved by its own coil. VPMU gives that coil under its Driver Reference number, and
    its button is the second leaf of the lower one's (spike2.vbs swULFlip / swURFlip), which the flipper keys close."""
    extra = extra_flippers(spec)
    for k, p in extra:
        if 'coil' not in p:
            raise SystemExit('flipper %s: "coil" is missing, its number in the device list (LeftFlipper and RightFlipper need none)' % p['name'])
        say('SolCallback(%d) = "BldSolFlip%d"' % (p['coil'], p['coil']))
        say('Sub BldSolFlip%d(e)   \' %s' % (p['coil'], p.get('label', p['name'])))
        if autotest:
            say('\tIf atFlip Or atPhysHold Then Exit Sub')
        say('\tIf e Then')
        say('\t\t%s.RotateToEnd%s' % (p['name'], L(p['name'] + ' up')))
        say('\tElse')
        say('\t\t%s.RotateToStart' % p['name'])
        say('\tEnd If')
        if 'eos' in p:
            say('\tController.Switch(%d) = CBool(e)' % p['eos'])
        say('End Sub')
    if autotest and (extra or first_playable(spec)):
        say('Function BldFlipObj(side)   \' the flipper with this letter')
        say('\tSelect Case side')
        for k, p in places.flippers(spec).items():
            say('\t\tCase "%s" : Set BldFlipObj = %s' % (k, p['name']))
        say('\tEnd Select')
        say('End Function')
        say('Function BldFlipLeft(side)   \' a left flipper: a later stroke sends the ball further right')
        say('\tBldFlipLeft = (InStr("%s", side) > 0)' % ''.join(k for k, p in places.flippers(spec).items() if places.is_left(p)))
        say('End Function')


def magnets(spec):
    """(trigger, mech) of every magnet: a trigger with role "magnet" (its radius = how far it pulls) and a mech of kind "magnet"."""
    by, out = {p['name']: p for p in spec['parts']}, []
    for m in spec.get('mechs', []):
        if m['kind'] == 'magnet':
            p = by.get(m['part'])
            if not p or p['type'] != 'trigger' or p.get('role') != 'magnet':
                raise SystemExit('magnet on coil %d: %s must be a trigger with role "magnet"' % (m['coil'], m['part']))
            if 'switch' in p:
                raise SystemExit('magnet %s: give the switch that sees the held ball its own trigger' % p['name'])
            out.append((p, m))
    lone = {p['name'] for p in spec['parts'] if p.get('role') == 'magnet'} - {p['name'] for p, _ in out}
    if lone:
        raise SystemExit('no mech of kind "magnet" drives %s' % ', '.join(sorted(lone)))
    return out


def magnet_init(spec, say):
    """core.vbs cvpmMagnet pulls every ball inside the trigger while MagnetOn, every 10 ms; with GrabCenter a ball within 20 units of
    the middle stops there. The strength is a feel value: a guess until it is set by how fast a ball the real one stops."""
    for p, m in magnets(spec):
        say('\tSet mag%s = New cvpmMagnet' % p['name'])
        say('\tmag%s.InitMagnet %s, %g' % (p['name'], p['name'], m.get('strength', 20)))
        say('\tmag%s.GrabCenter = %s' % (p['name'], bool(m.get('grab', True))))


def magnet_subs(spec, m, say, L, autotest):
    n = m['part']
    for ev, call in (('Hit', 'AddBall'), ('UnHit', 'RemoveBall')):
        say('Sub %s_%s : mag%s.%s ActiveBall%s : End Sub' % (n, ev, n, call, L('magnet %s: ball %s, on " & mag%s.MagnetOn & "' % (n, 'in' if ev == 'Hit' else 'out', n))))
    say('Sub BldSolMech%d(e) : mag%s.MagnetOn = CBool(e)%s : End Sub  \' %s' % (m['coil'], n, L('coil %d %s " & e & "' % (m['coil'], n)), m.get('label', '')))


def extra_rest_spots(spec):
    """Where else a ball may lie still: on a magnet, and at the foot of a raised upper flipper."""
    return [(p['x'], p['y']) for p, _ in magnets(spec)] + [tuple(round(v) for v in bat_point(p, 0.15, 45)) for _, p in extra_flippers(spec)]


def open_point(spec):
    """Where a test build puts a ball back (test.rescue): the open spot nearest the middle of the table."""
    cx, cy = spec['table']['width'] // 2, spec['table']['height'] // 2
    for r in range(0, 400, 25):
        for a in range(0, 360, 30):
            x, y = round(cx + r * math.sin(math.radians(a))), round(cy - r * math.cos(math.radians(a)))
            if not inside_any_wall(spec, x, y, 40):
                return [x, y]
    raise SystemExit('no open spot near the middle of the table: set test.rescue')


def double_coils(script):
    """Two things on one coil: core.vbs keeps the last SolCallback only, and the first one would never move."""
    seen = re.findall(r'(?m)^SolCallback\((\d+)\)', script)
    return ['coil %s is used twice (mechs, locks, flippers, log_coils): only the last one would work' % n for n in sorted({n for n in seen if seen.count(n) > 1}, key=int)]


def first_playable(spec):
    """A table without a shot list yet: its suite starts with the basic check, and the install gate asks for that (SKILL.md)."""
    return not spec.get('suite', {}).get('shots')


def basic_items(spec, say):
    """What templates/autotest-basic.vbs needs: the flippers with their buttons, the drains with a spot above each."""
    if not first_playable(spec):
        return
    flips = [(k, {'L': 'swLLFlip', 'R': 'swLRFlip'}.get(k) or ('swULFlip' if places.is_left(p) else 'swURFlip'), p) for k, p in places.flippers(spec).items()]
    drains = []
    for d in (p for p in spec['parts'] if p.get('role') == 'drain'):
        lane = next((p for p in spec['parts'] if places.is_outlane(spec, p) and abs(p['x'] - d['x']) <= 60 and p['y'] < d['y']), None)
        l, r = places.main_pair(spec)
        # from above its outlane switch, or from between the flippers, so that the way into the drain is tested too
        drains.append((d['name'], lane['x'], lane['y'] - 45) if lane else (d['name'], d['x'], round((l['y'] + r['y']) / 2)) if places.middle_drain(spec, d) else (d['name'], d['x'], d['y'] - 110))
    say("' the basic check (templates/autotest-basic.vbs): flipper letter and button switch; drain, and where its ball starts")
    say('Function BldBasicFlips')
    say('\tBldBasicFlips = Array(%s)' % ', '.join('Array("%s", %s)' % (k, sw) for k, sw, _ in flips))
    say('End Function')
    say('Function BldBasicDrains')
    say('\tBldBasicDrains = Array(%s)' % ', '.join('Array("%s", %d, %d)' % d for d in drains))
    say('End Function')
    say('Const BldBasicBalls = %d   \' balls in the machine (trough.balls)' % spec['trough']['balls'])
    manual = any(p['type'] == 'plunger' for p in spec['parts'])
    say('Const BldBasicManual = %s   \' True: the table has a manual plunger, False: the plunger key is the Launch button' % manual)
    say('')
    if TEST_ITEMS is not None:
        t = TEST_ITEMS['items']
        t['basic:trough'] = 'The game serves the first ball: it must come to rest in the shooter lane and close its switch.'
        t['basic:plunger'] = '%s: the ball must reach the playfield.' % ('The manual plunger, pulled right back' if manual else 'The Launch button')
        for k, _, p in flips:
            t['basic:flipper:' + k] = '%s flipper: its button, through the game, must raise the bat and let it down again.' % places.flipper_word(spec, k).capitalize()
        for n, x, y in drains:
            t['basic:drain:' + n] = 'A ball let go at %d,%d must end in %s.' % (x, y, n)
        t['basic:next_ball'] = 'After a drain the game serves the next ball.'
        t['basic:auto_plunger'] = "The auto plunger's coil must send the ball onto the playfield."
        t['basic:ball_count'] = 'No ball lost or made: the trough, the table and the locks hold %d together.' % spec['trough']['balls']
        TEST_ITEMS['suite_count'] += len([k for k in t if k.startswith('basic:')])


def harness(spec, name, text):
    """A test template for this title. Elvira's comes out as it was before the places had names (2026-12-22)."""
    if name == 'autotest.vbs' and first_playable(spec):
        text = replace_once(text, '\n\t\tCase 3\n\t\t\tIf atEnding > 0 Then', '\n\t\tCase 3\n\t\t\tIf atBasic Then ATBasicStep s : Exit Sub   \' templates/autotest-basic.vbs\n\t\t\tIf atEnding > 0 Then', name)
    if extra_flippers(spec):
        for where, old, new in EXTRA_FLIPPER_LINES:
            if where == name:
                text = replace_once(text, old, new, name)
    return places.fill(text, spec, name)


def main(spec_path, tpl_dir, out_dir, work_dir, *flags):
    spec = load(spec_path)
    autotest = '--autotest' in flags
    # a test build that keeps the real table's randomness (difficulty, scatter, Randomize): the proof before an install
    real_random = '--real-random' in flags
    if real_random and not autotest:
        raise SystemExit('--real-random is for test builds (--autotest): a real build always has it')
    if '--physics' in flags:   # a physics test build (Build-Table -Physics): phys: items + flipper shots only
        if not autotest or not spec.get('test', {}).get('physics'):
            raise SystemExit('--physics needs --autotest and a spec test.physics block')
        spec['_physics'] = True
    if spec['table'].get('lights_file'):   # inserts, GI and flashers from a figure (titles/<set>/lights-*.json)
        spec['parts'] += lights_from_figure(os.path.join(os.path.dirname(spec_path), spec['table']['lights_file']))
    looks = load(os.path.join(os.path.dirname(spec_path), spec['table']['looks_file'])) if spec['table'].get('looks_file') else None
    art = looks and looks.get('playfield')   # a looks file without it: the drawn figure stays the playfield, so ramps or toys can be tried before the photo is there
    if art:   # an insert shows the playfield's own image: unlit VPX leaves it to the playfield, lit it brightens the art and
        # leaves dark lettering dark (light.cpp Render, fs_classic_light). It must be the same image as the table's
        for p in spec['parts']:
            if p['type'] == 'light' and not p.get('bulb'):
                p.update(art.get('inserts', {}).get('light', {}), image='Playfield')
    if looks:
        looks_build.move_lamps(spec['parts'], spec_path)   # lamps under a plate go where it lets them show
    lx = looks_build.Looks(spec_path, work_dir, os.path.dirname(os.path.abspath(out_dir)))   # plates and toys: kept apart from spec['parts'], so no check, no test and no shot sees them
    spec['parts'] += lx.timers()
    if autotest:   # test builds only: a timer that drives a game, see templates/autotest.vbs
        spec['parts'].append({'type': 'timer', 'name': 'AutoTestTimer', 'interval': 100, 'enabled': False})
        spec['parts'].append({'type': 'timer', 'name': 'TrackTimer', 'interval': 20, 'enabled': False})   # ball path + flipper shots
        spec['parts'].append({'type': 'timer', 'name': 'FlipTimer', 'interval': 1, 'enabled': False})   # flipper shots, 1 ms steps (ACCURATETIMERS: timers fire in the physics loop)
    if any(e.get('catch_still') for lk in spec.get('locks', []) for e in lk['entries']):   # holes that catch a ball at rest
        spec['parts'].append({'type': 'timer', 'name': 'BldLockTimer', 'interval': 100, 'enabled': True})
    for fl in spec.get('flaps', []):   # closes a one-way flap once the ball is past it (build_script)
        spec['parts'].append({'type': 'timer', 'name': fl['wall'] + 'Timer', 'interval': 5, 'enabled': False})
    if spec.get('motors'):   # reads the ROM's motor positions and moves the parts to match (build_script)
        spec['parts'].append({'type': 'timer', 'name': 'BldMechTimer', 'interval': 50, 'enabled': True})
    snd = gen_sounds.load(os.path.dirname(os.path.abspath(spec_path)), spec['table']['sounds']) if spec['table'].get('sounds') else None
    if snd:   # mechanical sounds (spec table.sounds): one timer part; the script and the collections follow below
        spec['parts'] += gen_sounds.parts(snd)
    era = vpw_era(spec)   # opt-in VPW physics (spec table.physics = "vpw"): flipper triggers and the CorTimer
    if era:
        fj = load(os.path.join(tpl_dir, 'parts', TEMPLATES['flipper'] + '.json'))
        spec['parts'] += vpw_parts(spec, float(fj['base_radius']), float(fj['end_radius']))
    problems = check_geometry(spec)   # before anything is written: a ball would find these on the first play
    # test balls must start in open space: M6.8 moved TrunkBlock over the "rest trunk" start (130,1019), and the test then
    # reported a ball trapped inside the wall as a table trap (r82)
    for s in spec.get('shots', []) + spec.get('test', {}).get('dwell', []):
        if inside_any_wall(spec, s['x'], s['y'], 5):   # overlapping a wall (pocket checks sit close to walls on purpose)
            problems.append('test item "%s" starts at %d,%d, inside a wall/post/bumper: move it into open space' % (s['name'], s['x'], s['y']))
    if problems:
        raise SystemExit('geometry check failed:\n  ' + '\n  '.join(problems))
    spec['parts'] = expand_parts(spec['parts'])   # posts with a ring -> post + rubber
    tb = spec['table']
    if os.path.exists(out_dir) and os.listdir(out_dir):
        raise SystemExit(f'{out_dir} is not empty: use a new folder')
    os.makedirs(out_dir, exist_ok=True)

    names = [p['name'] for p in spec['parts']]
    dup = {n for n in names if names.count(n) > 1}
    if dup:
        raise SystemExit(f'duplicate part names: {dup}')
    if lx.check(names):
        raise SystemExit('\n'.join(lx.check(names)))

    # parts
    group = load(os.path.join(tpl_dir, 'parts', 'Main_Layout.json'))
    save(os.path.join(out_dir, 'parts', GROUP + '.json'), group)
    for p in spec['parts']:
        part = make_part(tpl_dir, p)
        if era and p['type'] == 'flipper':
            part.update(VPW_FLIPPER[era], **VPW_PLAIN_EOS)   # an upper or lower extra flipper (the main pair is set just below)
        if era and p['name'] in dict(VPW_FLIPPERS):   # VPW flipper values for the era [VPWS:2414-2425]
            part.update(VPW_FLIPPER[era])
            if p['name'] == 'RightFlipper':   # its timer runs FlipperTricks every 1 ms (the script sets it too) [VPWS:2959-2960]
                part['timer_interval'] = 1
                part['timer_enabled'] = True
        if autotest and not real_random and 'scatter' in part:
            part['scatter'] = 0.0   # no random deflection in test builds (template walls 0.5, targets 5)
        lx.dress(p['name'], part)   # hidden under a plate, or another material: last, so its physics stay
        save(os.path.join(out_dir, 'parts', p['name'] + '.json'), part)

    # materials (all, they are small), render probe
    for d in ('materials', 'renderprobes'):
        shutil.copytree(os.path.join(tpl_dir, d), os.path.join(out_dir, d))

    # images: keep the few the table uses, add the playfield
    os.makedirs(os.path.join(out_dir, 'images'))
    for f in os.listdir(os.path.join(tpl_dir, 'images')):
        if os.path.splitext(f)[0] in KEEP_IMAGES:
            shutil.copy2(os.path.join(tpl_dir, 'images', f), os.path.join(out_dir, 'images', f))
    if art:   # the playfield's art, made here from the photo the looks file names (scripts/playfield_image.py)
        import playfield_image
        pf_src = 'Playfield.webp'
        img, info = playfield_image.make(spec_path, work_dir, os.path.join(os.path.dirname(os.path.abspath(out_dir)), 'playfield-sources.png'))
        w, h = img.size
        img.save(os.path.join(out_dir, 'images', pf_src), quality=95, method=4)
        print('playfield image:', json.dumps(info))
    else:
        pf_src = os.path.join(work_dir, tb['playfield_image'])
        from PIL import Image
        img = Image.open(pf_src)
        w, h = img.size[0] // 4 * 4, img.size[1] // 4 * 4   # GPU texture compression wants multiples of 4 (audit warning)
        img.crop((0, 0, w, h)).save(os.path.join(out_dir, 'images', 'Playfield.png'))
    save(os.path.join(out_dir, 'images', 'Playfield.json'),
         {'$type': 'image', 'import_path': os.path.basename(pf_src), 'width': w, 'height': h, 'alpha_test': -1.0, 'opaque': True})

    lx.write(tpl_dir, GROUP, dragpoints, save, out_dir)

    # table.json
    t = load(os.path.join(tpl_dir, 'table.json'))
    t['right'] = float(tb['width'])
    t['bottom'] = float(tb['height'])
    t['image'] = 'Playfield'
    t['parts'] = [GROUP] + names + lx.names()
    t['materials'] = sorted(os.path.splitext(f)[0] for f in os.listdir(os.path.join(out_dir, 'materials')))
    t['table_name'] = tb['table_name']
    t['author'] = tb['author']
    t['table_version'] = tb['version']
    t['description'] = 'Built from a spec by the vpx-table-builder skill. Personal use only: Stern artwork and code.'
    t['web_site'] = ''
    t['blurb'] = ''
    t['notes_text'] = ''
    t['collections'] = gen_sounds.write(spec, snd, out_dir) if snd else []   # also copies the sound files into the pack
    t['ball_spherical_mapping'] = False   # audit: spherical mapping draws the ball as a 2D object
    if era:   # VPW table physics (VPW_TABLE); a test build still zeroes the scatter just below
        t['friction'] = float(tb.get('friction', VPW_TABLE['friction']))
        t['default_scatter'] = float(tb.get('default_scatter', VPW_TABLE['default_scatter']))
        t['angle_tilt_min'] = t['angle_tilt_max'] = float(tb.get('slope', VPW_TABLE['slope']))
    if autotest and not real_random:   # test builds play the same shot the same way every time (Gary, 2026-12-20): no difficulty spread
        t['difficulty'] = 0.0
        t['scatter'] = 0.0
        t['default_scatter'] = 0.0
    save(os.path.join(out_dir, 'table.json'), t)
    figures = lx.finish(save, out_dir)

    m = load(os.path.join(tpl_dir, 'manifest.json'))
    m['name'] = tb['table_name']
    m['author'] = tb['author']
    m['version'] = tb['version']
    m['description'] = ''
    save(os.path.join(out_dir, 'manifest.json'), m)

    spec['_tpl_dir'] = tpl_dir
    script = build_script(spec, autotest, real_random)
    if snd:
        script = gen_sounds.script(spec, snd, script, out_dir)
    script = lx.script(script)
    bgl = os.path.join(os.path.dirname(os.path.abspath(spec_path)), 'backglass.json')
    if looks and os.path.exists(bgl):   # the backbox speaker lights on the backglass screen ("lights": false in that file leaves them out)
        import backglass
        script = backglass.wire(bgl, script)
    bad = check_callbacks(script)
    if bad:
        raise SystemExit('callback argument mismatch (core.vbs would raise "Wrong number of arguments" at run time):\n  ' + '\n  '.join(bad))
    with open(os.path.join(out_dir, 'script.vbs'), 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(script)
    if looks and looks.get('light'):   # the light plan: last, it changes the table, the lights and their arrays in the script
        import apply_light
        log, n = apply_light.apply(out_dir, os.path.join(os.path.dirname(os.path.abspath(spec_path)), looks['light']),
                                   os.path.join(os.path.dirname(os.path.abspath(spec_path)), tb['lights_file']))
        print('light plan: %d values changed, lights: %s' % (len(log), n))
    if looks:   # which ready-made sets this build is made of (ready.py list)
        import ready
        ready.note(work_dir, os.path.join(os.path.dirname(os.path.abspath(out_dir)), 'ready.txt'))
    if TEST_ITEMS:   # beside the pack, not in it: the caption window over a running test reads it
        with open(os.path.join(os.path.dirname(os.path.abspath(out_dir)), 'test-items.json'), 'w', encoding='utf-8') as f:
            json.dump(TEST_ITEMS, f, indent=1)
    if PHYS_ITEMS:   # what physics_report.py needs: each bounce item's part class, contact point and the VPW curve
        with open(os.path.join(os.path.dirname(os.path.abspath(out_dir)), 'physics-items.json'), 'w', encoding='utf-8') as f:
            json.dump(PHYS_ITEMS, f, indent=1)
    print('pack written:', out_dir, '-', len(names), 'parts' + (' + %d looks parts' % (len(lx.names()) + figures) if lx.names() else ''))


if __name__ == '__main__':
    main(*sys.argv[1:])
