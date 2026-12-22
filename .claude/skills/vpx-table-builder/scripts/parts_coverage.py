"""Parts coverage: is every physical part of the real machine tied to a part in the generated table?

Inputs (stdlib only; run with `python -I -X utf8`):
  --spec        titles/<id>/spec.json
  --devices     the ROM's device list (VPMU `PINMAME_DEVICES` CSV: kind,pinmame,number,address,name,details)
  --assemblies  optional titles/<id>/assemblies.json: the manual's parts (see titles/ehoh/assemblies.json for the format)
  --out         write the markdown report here (default: stdout)

The report lists:
  1. every switch, coil and motor in the device list, with the spec part(s) that carry its number, or MISSING;
  2. spec parts with no device and no assembly link (traced from a drawing, a VPX stand-in, or no source at all);
  3. every manual assembly / playfield part with the spec part it maps to, or its status.

Exit code: 0 when the inputs are readable and consistent, MISSING parts included; 2 on an input error (unreadable
file, a `spec_part` that names no spec part, an unknown status, a `built` entry with no spec part).
"""
import argparse
import csv
import json
import re
import sys
from collections import defaultdict

STATUSES = ('built', 'not built', 'not a ball-path part', 'unsure')

# spec keys that carry device numbers, wherever they appear
SWITCH_KEY = re.compile(r'(^|_)(switch|switches|jam|eos|pulse)$')
COIL_KEY = re.compile(r'(^|_)(coil|coils)$')
MOTOR_KEY = re.compile(r'^mech$')
# top-level spec sections that are not parts of the machine (shots, test setup, logging)
NOT_DEVICE_SECTIONS = {'_about', 'table', 'shots', 'test', 'flipper_shots', 'log_coils', 'unplaced'}   # unplaced: no position yet (new_title.py), so not built
# roles that are VPX plumbing rather than a part of the machine
INFRA_ROLES = {'drain', 'trough_exit', 'impulse_plunger', 'flap_in'}
STOP = {'the', 'and', 'of', 'to', 'opto', 'sw', 'switch', 'target', 'lane'}


def ints(v):
    """Numbers in a spec value: an int, or a list of ints. Anything else gives nothing."""
    if isinstance(v, bool):
        return []
    if isinstance(v, int):
        return [v]
    if isinstance(v, list):
        return [x for x in v if isinstance(x, int) and not isinstance(x, bool)]
    return []


def node_of(address):
    m = re.match(r'^(\d+)-', address or '')
    return int(m.group(1)) if m else None


def words(s):
    s = re.sub(r'([a-z])([A-Z])', r'\1 \2', s or '')
    return {w for w in re.findall(r'[a-z]+', s.lower()) if len(w) >= 3 and w not in STOP}


class Refs:
    """Where each device number appears in the spec: kind -> number -> [(owner, how)]."""

    def __init__(self):
        self.by = {'switch': defaultdict(list), 'coil': defaultdict(list), 'motor': defaultdict(list)}
        self.logged = defaultdict(list)          # coil -> logged only (log_coils)
        self.part_devices = defaultdict(list)    # spec part name -> ['switch 7', ...]

    def add(self, kind, n, owner, how, parts=()):
        self.by[kind][n].append((owner, how))
        for p in parts:
            if f'{kind} {n}' not in self.part_devices[p]:
                self.part_devices[p].append(f'{kind} {n}')


def walk_generic(refs, node, owner, parts=()):
    """Unknown sections: any key that names a switch, coil or motor mech."""
    if isinstance(node, dict):
        for k, v in node.items():
            if SWITCH_KEY.search(k):
                for n in ints(v):
                    refs.add('switch', n, owner, k, parts)
            elif COIL_KEY.search(k):
                for n in ints(v):
                    refs.add('coil', n, owner, k, parts)
            elif MOTOR_KEY.search(k):
                for n in ints(v):
                    refs.add('motor', n, owner, k, parts)
            else:
                walk_generic(refs, v, owner, parts)
    elif isinstance(node, list):
        for x in node:
            walk_generic(refs, x, owner, parts)


def collect(spec):
    refs = Refs()
    for p in spec.get('parts', []):
        walk_generic(refs, p, p.get('name', '?'), [p.get('name', '?')])
    for key, val in spec.items():
        if key in NOT_DEVICE_SECTIONS or key == 'parts':
            continue
        if key == 'coils' and isinstance(val, dict):        # role -> coil number(s)
            for role, v in val.items():
                for n in ints(v):
                    refs.add('coil', n, f'coils.{role}', 'coil')
        elif key == 'flipper_eos' and isinstance(val, dict):
            for side, v in val.items():
                for n in ints(v):
                    refs.add('switch', n, f'flipper_eos.{side}', 'eos')
        elif key == 'mechs' and isinstance(val, list):     # coil-driven parts: link the parts they move
            for m in val:
                moved = [m['part']] if 'part' in m else []
                moved += list(m.get('targets', []))
                label = f"mechs[{m.get('kind', '?')}: {', '.join(moved) or '?'}]"
                for n in ints(m.get('coil')):
                    refs.add('coil', n, label, 'coil', moved)
        elif key == 'locks' and isinstance(val, list):
            for lk in val:
                name = lk.get('name', '?')
                linked = [e['part'] for e in lk.get('entries', []) if 'part' in e]
                if 'exit' in lk:
                    linked.append(lk['exit'])
                label = f'locks[{name}]'
                for n in ints(lk.get('switches')):
                    refs.add('switch', n, label, 'lock switch', linked)
                for n in ints(lk.get('coil')):
                    refs.add('coil', n, label, 'lock exit coil', linked)
                for e in lk.get('entries', []):
                    for n in ints(e.get('pulse')):
                        refs.add('switch', n, label, f"pulsed at {e.get('part', '?')}", [e.get('part', '?')])
                    en = e.get('enable', {})
                    for n in ints(en.get('coil')):
                        refs.add('coil', n, label, f"gates entry {e.get('part', '?')}", [e.get('part', '?')])
                    for n in ints(en.get('mech')):
                        refs.add('motor', n, label, f"gates entry {e.get('part', '?')}", [e.get('part', '?')])
                aim = lk.get('aim') or {}
                for n in ints(aim.get('mech')):
                    refs.add('motor', n, label, 'aims the exit kick', linked)
        elif key == 'motors' and isinstance(val, list):
            for m in val:
                acts = m.get('actions', [])
                moved = [a.split(':', 1)[1] for a in acts if ':' in a]
                how = ('moves ' + ', '.join(acts)) if acts else 'position logged only, no part follows it'
                for n in ints(m.get('mech')):
                    refs.add('motor', n, f"motors[{m.get('label', n)}]", how, moved)
        else:
            walk_generic(refs, val, key)
    for n in ints(spec.get('log_coils', [])):
        refs.logged[n].append('log_coils')
    return refs


def read_devices(path):
    rows = []
    with open(path, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            kind = (r.get('kind') or '').strip()
            if kind not in ('switch', 'coil', 'motor'):
                continue
            pm = (r.get('pinmame') or '').strip()
            num = None
            mech = None
            m = re.match(r'^mech\s+(\d+)$', pm)
            if m:
                mech = int(m.group(1))
            elif pm.isdigit():
                num = int(pm)
            rows.append({'kind': kind, 'num': num, 'mech': mech, 'pinmame': pm,
                         'address': (r.get('address') or '').strip(), 'name': (r.get('name') or '').strip(),
                         'details': (r.get('details') or '').strip()})
    return rows


def rule_for(dev, rules):
    for r in rules:
        if r.get('kind') != dev['kind']:
            continue
        if 'numbers' in r and dev['num'] in r['numbers']:
            return r
        if 'address_node' in r and node_of(dev['address']) in r['address_node']:
            return r
        if r.get('no_number') and dev['num'] is None and dev['mech'] is None:
            return r
    return None


def md(s):
    return str(s).replace('|', '/').replace('\n', ' ')


def short(s, n=110):
    s = md(s)
    return s if len(s) <= n else s[:n - 3] + '...'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--spec', required=True)
    ap.add_argument('--devices', required=True)
    ap.add_argument('--assemblies')
    ap.add_argument('--out')
    a = ap.parse_args()

    errors = []
    try:
        with open(a.spec, encoding='utf-8') as f:
            spec = json.load(f)
        devices = read_devices(a.devices)
        asm = None
        if a.assemblies:
            with open(a.assemblies, encoding='utf-8') as f:
                asm = json.load(f)
    except (OSError, ValueError, KeyError) as e:
        print(f'parts_coverage: cannot read input: {e}', file=sys.stderr)
        return 2

    refs = collect(spec)
    parts = spec.get('parts', [])
    part_by_name = {p.get('name'): p for p in parts}
    rules = (asm or {}).get('device_rules', [])
    entries = (asm or {}).get('entries', [])

    # assembly checks and indexes
    asm_by_part = defaultdict(list)
    asm_by_dev = defaultdict(list)
    for e in entries:
        eid = e.get('id', '?')
        st = e.get('status')
        if st not in STATUSES:
            errors.append(f'assembly {eid}: status {st!r} is not one of {", ".join(STATUSES)}')
        sp = e.get('spec_part')
        names = sp if isinstance(sp, list) else ([sp] if sp else [])
        if st == 'built' and not names:
            errors.append(f'assembly {eid}: status built but spec_part is empty')
        for n in names:
            if n.startswith('@'):
                if n[1:] not in spec:
                    errors.append(f'assembly {eid}: spec_part {n} names no spec section')
            elif n not in part_by_name:
                errors.append(f'assembly {eid}: spec_part {n!r} names no spec part')
            asm_by_part[n].append(eid)
        for c in e.get('candidates', []) or []:
            if c not in part_by_name:
                errors.append(f'assembly {eid}: candidate {c!r} names no spec part')
        if not e.get('page'):
            errors.append(f'assembly {eid}: no page cited')
        for k in ('switch', 'coil'):
            for n in e.get(k + 'es' if k == 'switch' else k + 's', []) or []:
                asm_by_dev[(k, n)].append(eid)
        for n in e.get('motors', []) or []:
            asm_by_dev[('motor', n)].append(eid)

    out = []
    w = out.append
    title = spec.get('table', {}).get('table_name', a.spec)
    w(f'# Parts coverage: {title}')
    w('')
    w('Generated by `scripts/parts_coverage.py` (do not edit by hand; re-run it).')
    w('')
    w('| Input | Path |')
    w('|:--|:--|')
    w(f'| Spec | `{a.spec}` |')
    w(f'| Device list | `{a.devices}` |')
    w(f'| Manual assemblies | `{a.assemblies}` |' if a.assemblies else '| Manual assemblies | (not given) |')
    w('')

    # ---------------- devices ----------------
    dev_rows = {'switch': [], 'coil': [], 'motor': []}
    counts = defaultdict(lambda: defaultdict(int))
    missing_devs = []
    for d in devices:
        kind = d['kind']
        key = d['mech'] if d['mech'] is not None else d['num']
        hits = []
        status = None
        if kind == 'motor' and d['mech'] is not None:
            hits = refs.by['motor'].get(d['mech'], [])
        elif kind == 'motor' and d['num'] is not None:    # a motor driven like a solenoid (its level)
            hits = refs.by['coil'].get(d['num'], [])
        elif d['num'] is not None:
            hits = refs.by[kind].get(d['num'], [])
        vpmu = None
        if kind == 'switch' and d['num'] is not None:
            for m in devices:
                if m['kind'] == 'motor' and m['mech'] is not None and re.search(r'switch %d\b' % d['num'], m['details']):
                    vpmu = m
        rule = rule_for(d, rules)
        if hits:
            only_log = kind == 'motor' and all('logged only' in h[1] for h in hits)
            status = 'LOGGED ONLY' if only_log else 'covered'
        elif vpmu:
            status = 'VPMU'
        elif rule:
            status = 'rule'
        elif kind == 'coil' and d['num'] in refs.logged:
            status = 'LOGGED ONLY'
        else:
            status = 'MISSING'
        counts[kind][status] += 1
        asm_ids = asm_by_dev.get((kind, d['mech'] if kind == 'motor' and d['mech'] is not None else d['num']), [])
        row = dict(d, key=key, hits=hits, status=status, rule=rule, vpmu=vpmu, asm=asm_ids)
        dev_rows[kind].append(row)
        if status in ('MISSING', 'LOGGED ONLY'):
            missing_devs.append(row)

    # ---------------- spec parts ----------------
    part_rows = []
    pcounts = defaultdict(int)
    devnames = {}
    for d in devices:
        if d['num'] is not None:
            devnames[(d['kind'], d['num'])] = d['name']
    notes = (asm or {}).get('spec_notes', {})
    for p in parts:
        n = p.get('name', '?')
        devs = refs.part_devices.get(n, [])
        unknown = []
        for dv in devs:
            k, num = dv.split(' ')
            if k in ('switch', 'coil') and (k, int(num)) not in devnames:
                unknown.append(dv)
        src = p.get('src', '') or ''
        if p.get('type') == 'timer':
            cat = 'script timer'
        elif devs and not unknown:
            cat = 'device'
        elif unknown:
            cat = 'NOT IN DEVICE LIST'
        elif asm_by_part.get(n):
            cat = 'assembly'
        elif n in notes:
            cat = 'explained'
        elif p.get('role') in INFRA_ROLES:
            cat = 'VPX plumbing'
        elif re.search(r'stand-in', src, re.I):
            cat = 'VPX stand-in'
        elif re.search(r'\bfig\b|\bp\d+\b|path|photo|m\d+[-\w]*\.json|mirror', src, re.I):
            cat = 'drawing only'
        else:
            cat = 'NO SOURCE'
        if devs and asm_by_part.get(n) and cat == 'device':
            cat = 'device'
        pcounts[cat] += 1
        # label against the device name
        mism = []
        label = p.get('label') or n
        for dv in devs:
            k, num = dv.split(' ')
            dn = devnames.get((k, int(num)))
            if dn and k == 'switch' and 'switch' in p and p['switch'] == int(num) and not (words(label) & words(dn)):
                mism.append(f'{dv} is "{dn}"')
        part_rows.append(dict(name=n, type=p.get('type', '?'), devs=devs, asm=asm_by_part.get(n, []), cat=cat,
                              src=src, unknown=unknown, mism=mism, note=notes.get(n)))

    # ---------------- assemblies ----------------
    acounts = defaultdict(int)
    for e in entries:
        acounts[e.get('status')] += 1

    # ---------------- summary ----------------
    w('## Summary')
    w('')
    w('| What | Covered | VPMU sets it | Not a playfield part | Logged only | MISSING | Total |')
    w('|:--|--:|--:|--:|--:|--:|--:|')
    for kind, plural in (('switch', 'Switches'), ('coil', 'Coils'), ('motor', 'Motors')):
        c = counts[kind]
        tot = sum(c.values())
        w(f"| {plural} | {c['covered']} | {c['VPMU']} | {c['rule']} | {c['LOGGED ONLY']} | {c['MISSING']} | {tot} |")
    w('')
    w('Spec parts (%d): ' % len(parts) + ', '.join(f'{k} {v}' for k, v in sorted(pcounts.items(), key=lambda kv: -kv[1])))
    w('')
    if entries:
        w('Manual assemblies (%d entries): ' % len(entries) + ', '.join(f'{s} {acounts[s]}' for s in STATUSES))
        w('')
    if errors:
        w('**Input errors (%d):**' % len(errors))
        w('')
        for e in errors:
            w(f'- {e}')
        w('')

    # ---------------- device tables ----------------
    def dev_table(kind, heading):
        rows = dev_rows[kind]
        w(f'## {heading}')
        w('')
        w('| # | Device name | Address | Spec part(s) | Manual | Status |')
        w('|--:|:--|:--|:--|:--|:--|')
        ruled = defaultdict(list)
        for r in rows:
            if r['status'] == 'rule':
                ruled[id(r['rule'])].append(r)
                continue
            if r['hits']:
                sp = '; '.join(f'{o} ({h})' if h not in ('switch', 'coil', 'mech') else o for o, h in r['hits'])
            elif r['vpmu']:
                sp = f"VPMU closes it: {r['vpmu']['name']} (mech {r['vpmu']['mech']})"
            elif r['status'] == 'LOGGED ONLY':
                sp = 'log_coils only (no part reacts)'
            else:
                sp = '-'
            label = r['pinmame'] or '-'
            st = {'covered': 'ok', 'VPMU': 'ok (VPMU)'}.get(r['status'], f"**{r['status']}**")
            if r['status'] == 'MISSING' and r['rule'] is None and r['details']:
                sp += f" ({short(r['details'], 60)})"
            w(f"| {label} | {md(r['name'])} | {r['address'] or '-'} | {md(sp)} | {', '.join(r['asm']) or '-'} | {st} |")
        w('')
        for rid, rs in ruled.items():
            rule = rs[0]['rule']
            nums = ', '.join(r['pinmame'] or r['address'] for r in rs)
            w(f"- **{rule.get('status', 'not a playfield part')}** ({len(rs)}): {nums}. {md(rule.get('why', ''))} "
              f"[{md(rule.get('cite', 'no cite'))}]")
        if ruled:
            w('')

    dev_table('switch', 'Switches')
    dev_table('coil', 'Coils')
    dev_table('motor', 'Motors')

    # ---------------- spec parts ----------------
    w('## Spec parts')
    w('')
    w('Each part with what ties it to the real machine: a device number from the device list, a manual assembly '
      '(`assemblies.json`), or only its `src`.')
    w('')
    flagged = [r for r in part_rows if r['cat'] in ('NO SOURCE', 'NOT IN DEVICE LIST', 'VPX stand-in', 'drawing only')
               or r['mism']]
    w('### Parts with no device and no assembly link, or a number problem')
    w('')
    if flagged:
        w('| Part | Type | Why flagged | Its src |')
        w('|:--|:--|:--|:--|')
        for r in flagged:
            why = r['cat']
            if r['unknown']:
                why += ': ' + ', '.join(r['unknown'])
            if r['mism']:
                why = (why + '; ' if r['cat'] in ('NO SOURCE', 'NOT IN DEVICE LIST', 'VPX stand-in', 'drawing only')
                       else '') + 'label differs: ' + '; '.join(r['mism'])
            w(f"| {r['name']} | {r['type']} | {md(why)} | {short(r['src'])} |")
    else:
        w('None.')
    w('')
    w('### All parts')
    w('')
    w('| Part | Type | Devices | Manual entries | Link |')
    w('|:--|:--|:--|:--|:--|')
    for r in part_rows:
        link = r['cat'] + (f": {md(r['note'])}" if r['note'] else '')
        w(f"| {r['name']} | {r['type']} | {', '.join(r['devs']) or '-'} | {', '.join(r['asm']) or '-'} | {link} |")
    w('')

    # ---------------- assemblies ----------------
    if entries:
        w('## Manual assemblies and playfield parts')
        w('')
        w('From `%s`. Status: built / not built / not a ball-path part / unsure.' % a.assemblies)
        w('')
        for st in STATUSES:
            es = [e for e in entries if e.get('status') == st]
            if not es:
                continue
            w(f'### {st} ({len(es)})')
            w('')
            w('| Id | Page | Section / item | Part number | Description | Spec part | Note |')
            w('|:--|--:|:--|:--|:--|:--|:--|')
            for e in es:
                sp = e.get('spec_part')
                sp = ', '.join(sp) if isinstance(sp, list) else (sp or '-')
                if e.get('candidates'):
                    sp += ' (candidates: ' + ', '.join(e['candidates']) + ')'
                qty = e.get('qty')
                note = e.get('note', '')
                linked = e.get('spec_part') if isinstance(e.get('spec_part'), list) else ([e['spec_part']] if e.get('spec_part') else [])
                if st == 'built' and isinstance(qty, int) and len(linked) < qty and not any(x.startswith('@') for x in linked) \
                        and e.get('qty_per_part', 1) == 1:
                    note = f'**qty {qty}, {len(linked)} in the spec.** ' + note
                sec = f"{e.get('section', '')} / {e.get('item', '-')}"
                w(f"| {e.get('id', '?')} | {e.get('page', '?')} | {md(sec)} | {md(e.get('part_number', '-'))} | "
                  f"{md(e.get('description', ''))} | {md(sp)} | {md(note)} |")
            w('')

    # ---------------- what's missing ----------------
    w('## Missing on the ball path')
    w('')
    nb = [e for e in entries if e.get('status') == 'not built']
    if nb:
        w('Manual parts marked not built:')
        w('')
        for e in nb:
            w(f"- **{md(e.get('description', e.get('id')))}** ({e.get('section', '')}, p{e.get('page', '?')}): {md(e.get('note', ''))}")
        w('')
    if missing_devs:
        w('Devices with no spec part:')
        w('')
        est = {e.get('id'): e.get('status') for e in entries}
        for r in missing_devs:
            tied = ', '.join(f'{i}: {est.get(i)}' for i in r['asm'])
            w(f"- {r['kind']} {r['pinmame']} {md(r['name'])} ({r['status']})" + (f'; manual {tied}' if tied else ''))
        w('')
    un = [e for e in entries if e.get('status') == 'unsure']
    if un:
        w('Unsure (needs a source or Gary): ' + ', '.join(f"{e.get('id')}" for e in un) + '.')
        w('')

    text = '\n'.join(out) + '\n'
    if a.out:
        with open(a.out, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
    else:
        sys.stdout.write(text)
    for e in errors:
        print('parts_coverage: ' + e, file=sys.stderr)
    tot = {k: sum(v.values()) for k, v in counts.items()}
    print('parts_coverage: switches %d/%d covered or explained, coils %d/%d, motors %d/%d; spec parts %d; '
          'assemblies %s; %d input errors' % (
              tot['switch'] - counts['switch']['MISSING'], tot['switch'],
              tot['coil'] - counts['coil']['MISSING'] - counts['coil']['LOGGED ONLY'], tot['coil'],
              tot['motor'] - counts['motor']['MISSING'] - counts['motor']['LOGGED ONLY'], tot['motor'],
              len(parts), dict((s, acounts[s]) for s in STATUSES), len(errors)), file=sys.stderr)
    return 2 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
