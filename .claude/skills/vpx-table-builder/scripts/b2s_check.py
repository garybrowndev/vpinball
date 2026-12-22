"""A table's .directb2s in B2S Server's own program, without a table and without the cabinet: is every picture where backglass.py put it?

    python -X utf8 b2s_check.py <backglass.json> <table file name without .vpx> <work folder> [lamps.npz ...]

Copies B2SBackglassServerEXE.exe from the cabinet (Z:, only read; the version that will show it) into <work folder>, with the cabinet's
ScreenRes.txt set to this machine's first screen, and starts it there on the file under the table's name. Then, through the registry string
that B2S.Server's B2SSetData writes: every spot on every number, compared with the pictures in the file; and ROM recordings (45 s each) at
their real speed, with the program's share of a processor core. Leaves <out>-in-b2s.png, what it showed.
Needs HKCU\\Software\\B2S: a machine without B2S Server doesn't have it; it is made, and removed at the end. Where it exists (B2S Server is
installed), or while a VPX or B2S program runs, nothing is started: B2S gives a running VPX's window the focus.
Not tested by this: the table's script, B2S.Server's start by VPMU, and what the cabinet's frame time does."""
import base64
import ctypes as C
import ctypes.wintypes as W
import io
import os
import shutil
import subprocess
import sys
import time
import winreg
import xml.etree.ElementTree as E

import numpy as np
from PIL import Image

import backglass as B

CAB = r'Z:\Visual Pinball\B2SBackglassServer'
KEY = r'Software\B2S'
u, g, a = C.WinDLL('user32', use_last_error=True), C.WinDLL('gdi32', use_last_error=True), C.WinDLL('advapi32')
u.SetProcessDPIAware()
for f, r in ((u.GetWindowDC, W.HDC), (g.CreateCompatibleDC, W.HDC), (g.CreateDIBSection, W.HBITMAP), (g.SelectObject, W.HGDIOBJ)):
    f.restype = r
u.GetDC.restype = W.HDC
u.GetDC.argtypes = [W.HWND]
u.ReleaseDC.argtypes = [W.HWND, W.HDC]
g.BitBlt.argtypes = [W.HDC, C.c_int, C.c_int, C.c_int, C.c_int, W.HDC, C.c_int, C.c_int, W.DWORD]
u.PrintWindow.argtypes = [W.HWND, W.HDC, W.UINT]
u.IsWindow.argtypes = [W.HWND]
g.SelectObject.argtypes = [W.HDC, W.HGDIOBJ]
g.CreateCompatibleDC.argtypes = [W.HDC]
g.DeleteDC.argtypes = [W.HDC]
g.DeleteObject.argtypes = [W.HGDIOBJ]
g.CreateDIBSection.argtypes = [W.HDC, C.c_void_p, W.UINT, C.POINTER(C.c_void_p), W.HANDLE, W.DWORD]


def windows(pid):
    out = []

    @C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def each(h, _):
        p = W.DWORD()
        u.GetWindowThreadProcessId(h, C.byref(p))
        if p.value == pid:
            t, c, r = C.create_unicode_buffer(300), C.create_unicode_buffer(300), W.RECT()
            u.GetWindowTextW(h, t, 300), u.GetClassNameW(h, c, 300), u.GetWindowRect(h, C.byref(r))
            out.append((h, t.value, c.value, (r.left, r.top, r.right - r.left, r.bottom - r.top), bool(u.IsWindowVisible(h))))
        return True
    u.EnumWindows(each, 0)
    return out


def shot(h, w, hh, ask=True):
    """the window's picture: ask = it draws itself once more for this (PrintWindow); else what it has painted by itself so far"""
    bi = (C.c_uint32 * 10)(40, w, 0x100000000 - hh, 1 | 32 << 16, 0, 0, 0, 0, 0, 0)
    dc = g.CreateCompatibleDC(None)
    p = C.c_void_p()
    bm = g.CreateDIBSection(dc, bi, 0, C.byref(p), None, 0)
    o = g.SelectObject(dc, bm)
    for _ in range(12):                                  # Windows refuses both now and then on a busy machine
        C.set_last_error(0)
        if ask:
            ok = u.PrintWindow(h, dc, 0)
        else:
            own = u.GetDC(h)
            ok = g.BitBlt(dc, 0, 0, w, hh, own, 0, 0, 0xCC0020)
        why = C.get_last_error()
        if not ask:
            g.GdiFlush()
            u.ReleaseDC(h, own)
        if ok:
            break
        time.sleep(1)
    else:
        print('%s refused 12 times, Windows error %d, window %s' % ('PrintWindow' if ask else 'BitBlt', why, 'still there' if u.IsWindow(h) else 'gone'), flush=True)
    x = np.frombuffer(C.string_at(p, w * hh * 4), np.uint8).reshape(hh, w, 4)[..., 2::-1].copy()
    g.SelectObject(dc, o), g.DeleteObject(bm), g.DeleteDC(dc)
    return x if ok else None


def cpu(h):
    t = [W.FILETIME() for _ in range(4)]
    C.WinDLL('kernel32').GetProcessTimes(W.HANDLE(int(h)), *[C.byref(q) for q in t])
    return sum(q.dwHighDateTime * 2 ** 32 + q.dwLowDateTime for q in t[2:]) / 1e7


class Sets:
    """the registry string of Server.vb's MyB2SSetData"""
    def __init__(self, k):
        self.k, self.s = k, ['\0'] * 251
        self.write()

    def write(self):
        b = (''.join(self.s) + '\0').encode('utf-16-le')
        a.RegSetValueExW(W.HKEY(int(self.k)), 'B2SSetData', 0, 1, b, len(b))

    def set(self, i, v):
        self.s[i] = chr(v)
        self.write()


def busy():
    r = subprocess.run(['tasklist', '/fo', 'csv', '/nh'], capture_output=True, text=True).stdout
    return [q.split('"')[1] for q in r.split('\n') if q.lower().startswith(('"vpinball', '"b2s'))]


def main(conf, STEM, T, recordings):
    if busy():
        raise SystemExit('not now, running here: %s' % busy())
    try:
        winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY)
        raise SystemExit('HKCU\\%s exists: not mine, not touched' % KEY)
    except FileNotFoundError:
        pass
    os.makedirs(T + r'\bin', exist_ok=True), os.makedirs(T + r'\tables', exist_ok=True)
    for n in ('B2SBackglassServerEXE.exe', 'B2SBackglassServerEXE.exe.config', 'B2SServerPluginInterface.dll'):
        shutil.copyfile(os.path.join(CAB, n), T + '\\bin\\' + n)
    glass = B.Glass(conf)
    src = glass.file('.directb2s')
    shutil.copyfile(src, T + '\\tables\\' + STEM + '.directb2s')
    L = open(CAB + r'\ScreenRes.txt', encoding='utf-8-sig').read().split('\n')
    L[4] = '@0'
    open(T + r'\tables\ScreenRes.txt', 'w').write('\n'.join(L))
    r = E.parse(src).getroot()
    pic = lambda s: Image.open(io.BytesIO(base64.b64decode(s))).convert('RGB')
    base = pic(r.find('Images/BackglassImage').attrib['Value'])
    bulbs = {}
    for q in r.iter('Bulb'):
        q = q.attrib
        bulbs[int(q['B2SID']), int(q['B2SValue'])] = (pic(q['Image']), int(q['LocX']), int(q['LocY']))

    def want(v):
        im = base.copy()
        for i, n in v.items():
            if n:
                im.paste(bulbs[i, n][0], bulbs[i, n][1:])
        return np.asarray(im, int)
    ids = [z['id'] for z in glass.zones]
    k = winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY)
    p = None
    try:
        winreg.SetValueEx(k, 'B2SGameName', 0, winreg.REG_SZ, 'ehoh_113h'), winreg.SetValueEx(k, 'B2SB2SName', 0, winreg.REG_SZ, 'ehoh_113h')
        S = Sets(k)
        p = subprocess.Popen([T + r'\bin\B2SBackglassServerEXE.exe', STEM, '0'], cwd=T + r'\tables')
        h, t0 = None, time.time()
        while time.time() - t0 < 40 and not h:
            time.sleep(.5)
            if p.poll() is not None:
                raise SystemExit('the program ended by itself: %s' % p.returncode)
            for q in windows(p.pid):
                if q[2] == '#32770':
                    texts = []

                    @C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
                    def each(c, _):
                        b = C.create_unicode_buffer(2000)
                        u.GetWindowTextW(c, b, 2000)
                        texts.append(b.value)
                        return True
                    u.EnumChildWindows(q[0], each, 0)
                    raise SystemExit('message box: %s | %s' % (q[1], texts))
                if q[4] and q[3][2] > 1000:
                    h = q
        if not h:
            raise SystemExit('no window: %s' % windows(p.pid))
        print('window after %.1f s: "%s" at %s' % (time.time() - t0, h[1], h[3]), flush=True)
        for q in windows(p.pid):
            if q[4]:
                print('   visible window:', q[1:4])
        time.sleep(4)
        w, hh = h[3][2:]
        worst = []
        for n in range(glass.values + 1):
            for i in ids:
                S.s[i] = chr(n)
            S.write()
            time.sleep(.35)
            x = shot(h[0], w, hh)
            if x is None:
                raise SystemExit('no picture from PrintWindow')
            d = np.abs(x.astype(int) - want({i: n for i in ids})).max(2)
            worst.append((d.mean(), int(np.percentile(d, 99.9)), (d > 40).sum(), n))
        print('all 12 spots on each of %d values, B2S\'s picture against the file: mean difference at most %.2f, 99.9 %% within %d, pixels off by more than 40: at most %d' % (
            len(worst), max(q[0] for q in worst), max(q[1] for q in worst), max(q[2] for q in worst)), flush=True)
        mix = {i: (j * 7) % glass.values + 1 if j % 5 else 0 for j, i in enumerate(ids)}
        for i, n in mix.items():
            S.set(i, n)
        time.sleep(.5)
        x = shot(h[0], w, hh, False)                      # before anybody asks it to draw
        d = np.abs(x.astype(int) - want(mix)).max(2) if x is not None else np.full((hh, w), 255)
        paints = (d > 40).mean() < .001
        print('it paints by itself: %s' % ('yes' if paints else 'NO (%.0f %% of its own surface is another picture): the processor shares below leave the painting out' % (100 * (d > 40).mean())), flush=True)
        x = shot(h[0], w, hh)
        if x is None:
            raise SystemExit('no picture from PrintWindow')
        d = np.abs(x.astype(int) - want(mix)).max(2)
        print('every spot another value: mean difference %.2f, pixels off by more than 40: %d' % (d.mean(), (d > 40).sum()), flush=True)
        Image.fromarray(x).save(glass.file('-in-b2s.png'))
        for i in ids:
            S.s[i] = '\0'
        S.write()
        time.sleep(2)
        c, t = cpu(p._handle), time.time()
        time.sleep(15)
        print('dark and still: %.1f %% of one core' % (100 * (cpu(p._handle) - c) / (time.time() - t)), flush=True)
        for f in recordings:
            name = os.path.basename(f)
            calls = B.calls(glass, f, glass.d.get('every_ms', 200))[0]
            calls = [q for q in calls if q[0] - calls[0][0] < 45]
            c, t, late = cpu(p._handle), time.time(), 0
            for s, i, v in calls:
                dt = s - calls[0][0] - (time.time() - t)
                if dt > 0:
                    time.sleep(dt)
                else:
                    late = max(late, -dt)
                S.set(i, v)
            sec = time.time() - t
            print('%s played back: %d calls in %.0f s (up to %.0f ms late), %.1f %% of one core' % (name, len(calls), sec, late * 1000, 100 * (cpu(p._handle) - c) / sec), flush=True)
            time.sleep(.5)
            last = {}
            for _, i, v in calls:
                last[i] = v
            x = shot(h[0], w, hh, not paints)
            if x is None:
                print('   NOT CHECKED: the picture after it', flush=True)
                continue
            d = np.abs(x.astype(int) - want(last)).max(2)
            print('   and after it the picture is the right one: mean difference %.2f, pixels off by more than 40: %d' % (d.mean(), (d > 40).sum()), flush=True)
    finally:
        if p and p.poll() is None:
            p.kill()
            p.wait(10)
        winreg.CloseKey(k)
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, KEY)
        print('cleaned up: program running: %s' % (busy() or 'no'))


if __name__ == '__main__':
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:])
