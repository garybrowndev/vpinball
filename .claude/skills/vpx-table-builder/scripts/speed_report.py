"""Speed report of one Measure-Speed.ps1 run: GPU ms per frame, frame rate and missed frames per scene.

    python -X utf8 speed_report.py <build>/<rev>/speed-<tag> [--limit 6.1]
    python -X utf8 speed_report.py --csv <presentmon.csv>          one table over a whole PresentMon file (no scenes)
    python -X utf8 speed_report.py <folder> --phases               runs of Measure-Speed.ps1 -Plan: what each part of the picture costs

--phases: every "SPD phase" of a speed_pack.py copy against the base phases before and after it (drawn as a line between them,
so a drift is taken out). Frames without the LCD and frames with it apart: their medians hold still to about 0.02 ms.

GPU ms per frame = PresentMon's MsGPUBusy of the playfield's present PLUS that of the LCD window's present in the same frame.
On a frame where the LCD is drawn too (60 of 144), Windows books the whole frame's GPU work under the LCD's present and
leaves about 0.06 ms for the playfield, so the playfield rows alone (pm-audit.ps1) leave out four frames in ten.
Scenes are cut out by the clock of vpinball.log: "lamp show" lines, the first ball of the game, attract = the last part.
Writes report.md and report.json beside the data. Exit 1 when a V-Sync scene has 99 % of frames above --limit.
"""
import argparse, bisect, csv, datetime as dt, json, os, re, sys


def pct(a, p):
    a = sorted(a)
    return a[min(len(a) - 1, int(len(a) * p))] if a else float('nan')


def num(row, *names):
    for n in names:
        v = row.get(n)
        if v not in (None, '', 'NA'):
            return float(v)
    return None


STAMP = re.compile(r'^(\d{4}-\d+-\d+)[T ](\d+):(\d+):(\d+)\.(\d+)')


def load(path):
    """rows of a PresentMon csv, each with 't' in seconds (local clock when the file has date_time stamps, else from 0)"""
    rows = list(csv.DictReader(open(path, encoding='utf-8-sig')))
    if not rows:
        return [], False
    col = next((k for k, v in rows[0].items() if v and STAMP.match(v)), None)
    for r in rows:
        if col:
            m = STAMP.match(r[col])
            y, mo, d = map(int, m.group(1).split('-'))
            r['t'] = dt.datetime(y, mo, d, int(m.group(2)), int(m.group(3)), int(m.group(4))).timestamp() + float('0.' + m.group(5))
        else:
            r['t'] = num(r, 'TimeInMs') / 1000
    return rows, bool(col)


def frames(rows):
    """one entry per playfield present: t, gpu (playfield + LCD of that frame), display change, dropped"""
    by = {}
    for r in rows:
        by.setdefault(r['SwapChainAddress'], []).append(r)
    chains = sorted(by.values(), key=len, reverse=True)
    pf = sorted(chains[0], key=lambda r: r['t'])
    ts = [r['t'] for r in pf]
    f = [dict(t=r['t'], pf=num(r, 'MsGPUBusy') or 0.0, lcd=0.0, disp=num(r, 'MsBetweenDisplayChange'),
              gap=num(r, 'MsBetweenPresents', 'MsBetweenAppStart'), cpu=num(r, 'MsCPUBusy'), drop=r.get('MsUntilDisplayed') == 'NA', mode=r['PresentMode']) for r in pf]
    for other in chains[1:]:
        for r in other:   # the LCD's present belongs to the playfield present nearest in time
            i = bisect.bisect_left(ts, r['t'])
            i = min((j for j in (i - 1, i) if 0 <= j < len(ts)), key=lambda j: abs(ts[j] - r['t']))
            f[i]['lcd'] += num(r, 'MsGPUBusy') or 0.0
    for x in f:
        x['gpu'] = x['pf'] + x['lcd']
    return f, len(chains)


def summary(f):
    if len(f) < 100:
        return None
    sec = f[-1]['t'] - f[0]['t']
    g = [x['gpu'] for x in f]
    disp = [x['disp'] for x in f if x['disp'] is not None]
    both = [x['gpu'] for x in f if x['lcd'] > 0.5]
    alone = [x['gpu'] for x in f if x['lcd'] <= 0.5]
    return dict(seconds=round(sec, 1), frames=len(f), fps=round((len(f) - 1) / sec, 1),
                gpu_median=round(pct(g, .5), 2), gpu_p99=round(pct(g, .99), 2), gpu_max=round(max(g), 2), gpu_mean=round(sum(g) / len(g), 2),
                over_6_1_pct=round(100 * sum(x > 6.1 for x in g) / len(g), 2),
                lcd_frames=len(both), gpu_median_with_lcd=round(pct(both, .5), 2) if both else None, gpu_median_no_lcd=round(pct(alone, .5), 2) if alone else None,
                frame_ms_median=round(pct([x['gap'] for x in f if x['gap']], .5), 2), frame_ms_p99=round(pct([x['gap'] for x in f if x['gap']], .99), 2),
                display_p99=round(pct(disp, .99), 2) if disp else None, late_frames=sum(d > 10.4 for d in disp), dropped=sum(x['drop'] for x in f), present_mode=f[len(f) // 2]['mode'])


LOG = re.compile(r'^(\d{4})-(\d\d)-(\d\d) (\d\d):(\d\d):(\d\d)\.(\d{3}) (.*)$')


def marks(path):
    """wall-clock seconds of the scene limits in vpinball.log, and what VPX says about its windows and sync"""
    m = {'info': []}
    for line in open(path, encoding='utf-8', errors='replace'):
        g = LOG.match(line)
        if not g:
            continue
        t = dt.datetime(*map(int, g.groups()[:6])).timestamp() + int(g.group(7)) / 1000
        x = g.group(8)
        m.setdefault('first', t); m['last'] = t
        if 'lamp show: off' in x: m.setdefault('lamps_off', t)
        elif 'lamp show:' in x: m.setdefault('lamps_on', t)
        if 'ball placed on' in x: m.setdefault('game', t)
        if 'Startup done' in x: m.setdefault('started', t)
        if re.search(r'was created on display|Synchronization mode|BGFX initialized', x):
            m['info'].append(x.split('] ')[-1].strip())
        if re.search(r'script error|Compile error|Runtime error', x, re.I): m['script_error'] = x.strip()
    return m


def gpu_clock(path, t0, t1):
    v = []
    if os.path.exists(path):
        for r in csv.reader(open(path, encoding='utf-8', errors='replace')):
            g = re.match(r'(\d{4})/(\d\d)/(\d\d) (\d\d):(\d\d):(\d\d)', r[0]) if len(r) >= 7 else None   # the last line can be cut off
            if g and t0 <= dt.datetime(*map(int, g.groups())).timestamp() <= t1:
                v.append([x.strip() for x in r])
    if not v:
        return None
    mid = lambda i: pct([float(x[i]) for x in v if re.match(r'^[\d.]+$', x[i])], .5)
    return dict(pstate=max({x[1] for x in v}, key=[x[1] for x in v].count), clock_mhz=mid(2), mem_mhz=mid(3), load_pct=mid(4), watt=mid(5), temp_c=mid(6))


def split(f):
    """medians of the frames without and with the LCD, and the 99 % of all"""
    a = [x['gpu'] for x in f if x['lcd'] <= 0.5]; b = [x['gpu'] for x in f if x['lcd'] > 0.5]
    return dict(n=len(f), n_lcd=len(b), mean=sum(x['gpu'] for x in f) / len(f), alone=pct(a, .5) if len(a) > 30 else None, lcd=pct(b, .5) if len(b) > 30 else None, p99=pct([x['gpu'] for x in f], .99))


def phases(root, settle=0.6):
    """one table per run with phases, and one that compares the runs over their first base"""
    first, out, js = [], [], {}
    for run in sorted(os.listdir(root), key=lambda d: os.path.getmtime(os.path.join(root, d))):
        d = os.path.join(root, run); p = os.path.join(d, 'presentmon.csv')
        if not os.path.exists(p): continue
        rows, dated = load(p); f, n = frames(rows); lg = os.path.join(d, 'vpinball.log'); m = marks(lg)
        for x in f: x['t'] += round((m['last'] - f[-1]['t']) / 3600) * 3600
        ph, err = [], []
        for line in open(lg, encoding='utf-8', errors='replace'):
            g = LOG.match(line)
            if g and 'SPD ' in g.group(8):
                t = dt.datetime(*map(int, g.groups()[:6])).timestamp() + int(g.group(7)) / 1000
                q = g.group(8).split('SPD phase ')
                if len(q) > 1: ph.append((q[1].strip(' \'"'), t))
                elif 'SPD error' in line: err.append(g.group(8).strip())
        ph.append(('', f[-1]['t'] - 0.2))
        if len(ph) < 2 and 'game' in m:
            ph = [('all lamps lit', m.get('lamps_on', 0)), ('boot', m.get('lamps_off', 0)), ('game', m['game']), ('', f[-1]['t'])]
        seg = []
        for (a, t0), (_, t1) in zip(ph, ph[1:]):
            w = [x for x in f if t0 + settle <= x['t'] <= t1 - 0.05]
            if a and a != 'end' and len(w) > 60: seg.append((a, (t0 + t1) / 2, split(w), w))
        js[run] = dict(errors=err, windows=n, gpu=gpu_clock(os.path.join(d, 'gpu.csv'), ph[0][1], ph[-1][1]), late=sum((x['disp'] or 0) > 10.4 for s in seg for x in s[3]), phases=[(a, z) for a, _, z, _ in seg])
        if err: out.append(f'**{run}: {len(err)} script errors**, first: {err[0]}')
        if m.get('script_error'): out.append(f'**{run}: {m["script_error"]}**')
        if seg: first.append((run, seg[0][0], seg[0][2]))
        base = [s for s in seg if s[0].endswith('base')]
        if len(base) < 2: continue
        def line_at(t, k):
            lo = [b for b in base if b[1] <= t]; hi = [b for b in base if b[1] > t]
            if not lo or not hi: return (lo or hi)[-1 if lo else 0][2][k]
            (ta, va), (tb, vb) = (lo[-1][1], lo[-1][2][k]), (hi[0][1], hi[0][2][k])
            return None if va is None or vb is None else va + (vb - va) * (t - ta) / (tb - ta)
        out += [f'\n**{run}** ({js[run]["gpu"] and js[run]["gpu"]["clock_mhz"]} MHz, {js[run]["late"]} late frames)', '',
                '| Step | Median, frames without the LCD | Change | Median, frames with it | Change | Mean of all | Change | 99 % | Frames |', '|:--|--:|--:|--:|--:|--:|--:|--:|--:|']
        s2 = lambda v, sign=False: '-' if v is None else f'{v:+.2f}' if sign else f'{v:.2f}'
        for a, t, z, _ in seg:
            c = [None if a.endswith('base') or z[k] is None or line_at(t, k) is None else z[k] - line_at(t, k) for k in ('alone', 'lcd', 'mean')]
            out.append(f'| {a} | {s2(z["alone"])} | {s2(c[0], True)} | {s2(z["lcd"])} | {s2(c[1], True)} | {s2(z["mean"])} | {s2(c[2], True)} | {s2(z["p99"])} | {z["n"]} |')
        for k in ('alone', 'lcd'):
            v = [b[2][k] for b in base if b[2][k] is not None]
            if v: out.append(f'\nbase, {"without" if k == "alone" else "with"} the LCD: {min(v):.2f} to {max(v):.2f} over {len(v)} base phases')
    out += ['\n**First scene of every run**', '', '| Run | Scene | Median without the LCD | Median with it | Mean | 99 % | Frames | with LCD |', '|:--|:--|--:|--:|--:|--:|--:|--:|']
    for run, a, z in first:
        out.append('| ' + ' | '.join([run, a] + ['-' if z[k] is None else f'{z[k]:.2f}' for k in ('alone', 'lcd', 'mean', 'p99')] + [str(z['n']), str(z['n_lcd'])]) + ' |')
    txt = '\n'.join(out); print(txt)
    open(os.path.join(root, 'phases.md'), 'w', encoding='utf-8').write(txt + '\n')
    json.dump(js, open(os.path.join(root, 'phases.json'), 'w', encoding='utf-8'), indent=1)
    return int(any(x['errors'] for x in js.values()))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('dir', nargs='?'); ap.add_argument('--csv'); ap.add_argument('--limit', type=float, default=6.1); ap.add_argument('--phases', action='store_true')
    a = ap.parse_args()
    if a.csv:
        f, n = frames(load(a.csv)[0]); print(n, 'window(s)', json.dumps(summary(f))); return 0
    if a.phases:
        return phases(a.dir)
    res = {}
    for run in ('attract', 'play', 'uncapped'):
        d = os.path.join(a.dir, run); p = os.path.join(d, 'presentmon.csv')
        if not os.path.exists(p):
            continue
        rows, dated = load(p); f, n = frames(rows); m = marks(os.path.join(d, 'vpinball.log'))
        shift = 0
        if dated and f:   # PresentMon's stamps may be UTC: whole hours off the log's local clock
            shift = round((m['last'] - f[-1]['t']) / 3600) * 3600
            for x in f: x['t'] += shift
        end = f[-1]['t'] if f else 0
        scenes = {'attract': [('attract', max(m.get('started', m['first']), end - 35), end)]}.get(run) or [
            ('all lamps lit', m.get('lamps_on', 0) + 1.5, m.get('lamps_off', 0) - 0.2), ('game, one ball', m.get('game', end) + 1, end)]
        for name, t0, t1 in scenes:
            z = summary([x for x in f if t0 <= x['t'] <= t1])
            if z:
                z['gpu_state'] = gpu_clock(os.path.join(d, 'gpu.csv'), t0, t1); z['vsync'] = run != 'uncapped'
            res[f'{name}{" (no V-Sync)" if run == "uncapped" else ""}'] = z
        res.setdefault('_log', {})[run] = {k: v for k, v in m.items() if k in ('info', 'script_error')}
        res['_log'][run]['windows'] = n; res['_log'][run]['clock_shift_h'] = shift / 3600
    out = ['| Scene | GPU ms per frame: median | 99 % | highest | fps | Late frames | GPU clock MHz | GPU load | Frames |', '|:--|--:|--:|--:|--:|--:|--:|--:|--:|']
    bad = False
    for k, z in res.items():
        if k == '_log': continue
        if not z: out.append(f'| {k} | no data | | | | | | | |'); continue
        g = z['gpu_state'] or {}
        out.append(f"| {k} | {z['gpu_median']} | {z['gpu_p99']} | {z['gpu_max']} | {z['fps']} | {z['late_frames'] if z['vsync'] else '-'} | {g.get('clock_mhz', '?')} | {g.get('load_pct', '?')} % | {z['frames']} |")
        bad |= z['vsync'] and z['gpu_p99'] > a.limit
    txt = '\n'.join(out)
    print(txt); print(json.dumps(res['_log'], indent=1))
    open(os.path.join(a.dir, 'report.md'), 'w', encoding='utf-8').write(txt + '\n')
    json.dump(res, open(os.path.join(a.dir, 'report.json'), 'w', encoding='utf-8'), indent=1)
    return int(bad)


if __name__ == '__main__':
    sys.exit(main())
