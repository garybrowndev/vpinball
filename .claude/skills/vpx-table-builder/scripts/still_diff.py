"""How much of the look goes when one effect goes: stills of one scene, each compared with the first.

    python -X utf8 still_diff.py --base <still.png> [--again <the same scene taken twice>] --also "name=<still.png>" ... [--out <folder>]

Take the stills as PNG. With WebP (VPX packs it with loss) the packing alone changes a third of the picture by more than 2.3 and
1 % by more than 10; "the same again" does not show it, because the same picture is packed the same way.

Difference per pixel as Delta E (CIE76, Lab): about 2.3 is the smallest one an eye sees side by side. Prints the mean, the share of
the picture above 2.3, 5 and 10, the 99 % value, and where it is (upper, middle, lower third of the table). --again gives
the noise: what differs between two takes with nothing changed (lamps that blink, compression). --out saves a map per still (white =
Delta E 20 or more). The maps show the table's art: they stay out of the repo.
"""
import argparse, os
import numpy as np
from PIL import Image


def lab(path):
    im = np.asarray(Image.open(path).convert('RGB').reduce(2), np.float32) / 255   # 2 x 2 pixels as one: single-pixel noise is not a look
    c = np.where(im <= .04045, im / 12.92, ((im + .055) / 1.055) ** 2.4)
    x = c @ np.array([[.4124564, .3575761, .1804375], [.2126729, .7151522, .0721750], [.0193339, .1191920, .9503041]], np.float32).T / np.array([.95047, 1, 1.08883], np.float32)
    f = np.where(x > .008856, np.cbrt(x), 7.787 * x + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def main():
    p = argparse.ArgumentParser(); p.add_argument('--base', required=True); p.add_argument('--again'); p.add_argument('--also', action='append', default=[]); p.add_argument('--out')
    a = p.parse_args(); base = lab(a.base); jobs = ([('the same again', a.again)] if a.again else []) + [x.split('=', 1) for x in a.also]
    print('| Still | Mean difference | Above 2.3 | Above 5 | Above 10 | 99 % | Mean: upper / middle / lower third |\n|:--|--:|--:|--:|--:|--:|:--|')
    for name, f in jobs:
        d = np.sqrt(((lab(f) - base) ** 2).sum(-1)); t = [x.mean() for x in np.array_split(d, 3)]
        print(f'| {name} | {d.mean():.2f} | {100 * (d > 2.3).mean():.1f} % | {100 * (d > 5).mean():.1f} % | {100 * (d > 10).mean():.1f} % | {np.percentile(d, 99):.1f} | {t[0]:.2f} / {t[1]:.2f} / {t[2]:.2f} |')
        if a.out:
            os.makedirs(a.out, exist_ok=True); Image.fromarray((np.clip(d / 20, 0, 1) * 255).astype(np.uint8)).save(os.path.join(a.out, f'diff-{name.replace(" ", "-")}.png'))


if __name__ == '__main__':
    main()
