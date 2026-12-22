// video_ball.js: follow the real ball in a YouTube video, inside the video's own page. Nothing is downloaded.
// How and when to use it: references/how-pinball-plays.md, "Settle it on video".
//
// Open the video in the Browser pane (skip an advert with its own button), run this whole file with javascript_tool,
// then call the functions below and take a screenshot: every result is drawn over the page.
// Seeking is slow (about 1 minute for 10 s of video), and one call may take 45 s at most. So start a job without `await`,
// wait with `computer wait`, and look at VB.busy. Run ONE job at a time: the browser takes CPU from the VPX test copies.
//
// crop = [x, y, width, height] as parts of the video picture (0..1). PF = the playfield, LCD = the game's display.
//   VB.quality(480)                       then reload the page; 480 is enough for paths, 720 or more for speeds
//   VB.sheet(t0, step, count, crop, cols) frames side by side, to find crops and to check by eye
//   VB.scan(t0, t1, 2.5, LCD)             whole game; then VB.flagged() lists and draws the stretches where the display's
//                                         bottom bar is dark (on Elvira: mode intros, endings, bonus). Fast at 144p
//   VB.slice([[t0, seconds], ...], PF, LCD)   time-slice pictures; VB.show(0, 1) draws two of them
//   VB.trail([[t0, frames], ...], PF)     the ball's path in one picture; VB.points = [time, x, y] in video pixels
//   VB.bats([t, ...], [leftBox, rightBox])  the two flipper bats at those times: angle in the picture, and both ends in video
//                                         pixels for video_to_vpx.py. A box holds one bat, resting and raised. Yellow bats;
//                                         for another colour give a test (r, g, b) => true or false as third argument
window.VB = (() => {
	const vid = () => document.querySelector('video');
	const px = (crop) => crop.map((q, i) => q * (i % 2 ? vid().videoHeight : vid().videoWidth));
	const canvas = () => {
		let c = document.getElementById('vb');
		if (!c) {
			c = document.createElement('canvas');
			c.id = 'vb';
			c.style.cssText = 'position:fixed;left:0;top:0;z-index:99999;background:#000';
			document.body.appendChild(c);
		}
		c.width = 1009; c.height = 768;
		const g = c.getContext('2d');
		g.fillStyle = '#000'; g.fillRect(0, 0, 1009, 768);
		return g;
	};
	const label = (g, text, x, y) => { g.fillStyle = '#ff0'; g.font = '12px sans-serif'; g.fillText(text, x, y); };
	const seek = async (t, settle = 20) => {
		const v = vid();
		v.muted = true; v.pause(); v.currentTime = t;
		await Promise.race([
			new Promise((r) => v.addEventListener('seeked', () => setTimeout(r, settle), { once: true })),
			new Promise((r) => setTimeout(r, 6000)),
		]);
	};
	const job = (fn) => async (...a) => { VB.busy = 1; try { return await fn(...a); } finally { VB.busy = 0; } };
	// Brightness of the darkest colour channel: high only for white and silver, so the ball stands out from coloured lamps.
	const grey = (g, w, h) => {
		const d = g.getImageData(0, 0, w, h).data, a = new Uint8Array(w * h);
		for (let k = 0; k < a.length; k++) a[k] = Math.min(d[4 * k], d[4 * k + 1], d[4 * k + 2]);
		return a;
	};

	const VB = { busy: 0, slices: [], points: [], samples: [], stop: 0 };

	VB.quality = (lines) => {
		const s = JSON.stringify({ data: JSON.stringify({ quality: lines, previousQuality: lines }), expiration: Date.now() + 864e5, creation: Date.now() });
		localStorage.setItem('yt-player-quality', s);
		return 'reload the page now';
	};

	VB.sheet = job(async (t0, step, count, crop = [0, 0, 1, 1], cols = 4, bright = 1) => {
		const g = canvas(), rows = Math.ceil(count / cols), cw = 1009 / cols, ch = 768 / rows;
		for (let i = 0; i < count; i++) {
			await seek(t0 + i * step, 60);
			const [x, y, w, h] = px(crop), s = Math.min(cw / w, ch / h), X = (i % cols) * cw, Y = Math.floor(i / cols) * ch;
			g.filter = `brightness(${bright})`;
			g.drawImage(vid(), x, y, w, h, X, Y, w * s, h * s);
			g.filter = 'none';
			label(g, (t0 + i * step).toFixed(2), X + 3, Y + 12);
		}
		return vid().videoWidth;
	});

	VB.scan = job(async (t0, t1, step, LCD) => {
		VB.samples = []; VB.stop = 0;
		for (let t = t0; t < t1 && !VB.stop; t += step) {
			await seek(t);
			const c = new OffscreenCanvas(126, 70), g = c.getContext('2d', { willReadFrequently: true });
			g.drawImage(vid(), ...px(LCD), 0, 0, 126, 70);
			const d = g.getImageData(0, 63, 126, 7).data;
			let sum = 0;
			for (let k = 0; k < d.length; k += 4) sum += d[k] + d[k + 1] + d[k + 2];
			VB.samples.push({ t, bar: sum / (d.length / 4), c });
		}
	});
	VB.flagged = (from = 0, dark = 0.55, rows = 20) => {
		const S = VB.samples, sorted = S.map((s) => s.bar).sort((a, b) => a - b), median = sorted[sorted.length >> 1], runs = [];
		S.forEach((s, i) => {
			if (s.bar >= median * dark) return;
			const last = runs[runs.length - 1];
			if (last && i - last[1] <= 2) last[1] = i; else runs.push([i, i]);
		});
		const g = canvas(), h = 768 / rows, w = h * 1.8;
		runs.slice(from, from + rows).forEach(([a, b], r) => {
			label(g, S[a].t.toFixed(0), 1, r * h + 12); label(g, S[b].t.toFixed(0), 1, r * h + 26);
			for (let i = a - 1, n = 0; i <= b + 2 && n < 13; i++, n++) if (S[i]) g.drawImage(S[i].c, 42 + n * w, r * h, w - 1, h - 1);
		});
		return runs.slice(from, from + rows).map(([a, b]) => `${S[a].t}-${S[b].t}`).join(' ');
	};

	// Five strips, one per band across the playfield; in each, time runs right and the playfield's length runs down.
	// Drawn: only what is brighter than both 2 frames before and 2 frames after. A moving ball = a slanted line,
	// a lamp flash = an upright bar, a blinking insert = a dashed level line.
	VB.slice = job(async (events, PF, LCD, step = 1 / 15) => {
		const bands = [[0, 0.14], [0.14, 0.32], [0.32, 0.5], [0.5, 0.68], [0.68, 1]], w = 200, h = 400;
		for (const [t0, seconds] of events) {
			const n = Math.round(seconds / step), F = [], out = new OffscreenCanvas(1009, 384), o = out.getContext('2d');
			const c = new OffscreenCanvas(w, h), g = c.getContext('2d', { willReadFrequently: true }), lw = 1009 / Math.ceil(seconds);
			for (let i = 0; i < n; i++) {
				await seek(t0 + i * step, 12);
				g.drawImage(vid(), ...px(PF), 0, 0, w, h);
				F.push(grey(g, w, h));
				if (i % Math.round(1 / step) === 0) o.drawImage(vid(), ...px(LCD), Math.round(i * step) * lw, 0, lw - 1, 52);
			}
			bands.forEach(([a, b], bi) => {
				const im = new ImageData(n, h), x0 = Math.round(a * w), x1 = Math.round(b * w), X = bi * 202;
				for (let t = 0; t < n; t++) {
					const before = F[Math.max(0, t - 2)], after = F[Math.min(n - 1, t + 2)], now = F[t];
					for (let y = 0; y < h; y++) {
						let m = 0;
						for (let x = x0; x < x1; x++) { const k = y * w + x; m = Math.max(m, now[k] - Math.max(before[k], after[k])); }
						im.data.set([m * 3, m * 3, m * 3, 255], 4 * (y * n + t));
					}
				}
				const s = new OffscreenCanvas(n, h);
				s.getContext('2d').putImageData(im, 0, 0);
				o.imageSmoothingEnabled = false;
				o.drawImage(s, X, 66, 198, 304);
				label(o, `x ${a}-${b}`, X + 2, 63);
				for (let q = 0; q < seconds; q++) label(o, ((t0 + q) % 1000).toFixed(0), X + (198 * q) / seconds, 383);
			});
			VB.slices.push({ t0, seconds, out });
		}
	});
	VB.show = (...ids) => {
		const g = canvas();
		ids.slice(0, 2).forEach((i, r) => VB.slices[i] && g.drawImage(VB.slices[i].out, 0, r * 384));
		return ids.map((i) => VB.slices[i] && [VB.slices[i].t0, VB.slices[i].seconds]);
	};

	// The path in one picture, early = cyan, late = yellow. Lamps that change in the same moment show too: the ball is the row
	// of blobs that moves on every frame. VB.points holds the biggest moving blob per frame inside `box` (parts of the crop).
	VB.trail = job(async (events, PF, box = [0, 0, 1, 1], step = 1 / 30, limit = 45) => {
		const g = canvas(), cw = 1009 / events.length;
		VB.points = [];
		for (let e = 0; e < events.length; e++) {
			const [t0, n] = events[e], [cx, cy, pw, ph] = px(PF), w = Math.round(pw), h = Math.round(ph), F = [];
			const c = new OffscreenCanvas(w, h), q = c.getContext('2d', { willReadFrequently: true });
			let first;
			for (let i = 0; i < n; i++) {
				await seek(t0 + i * step + 0.004);
				q.drawImage(vid(), cx, cy, pw, ph, 0, 0, w, h);
				if (!i) first = q.getImageData(0, 0, w, h);
				F.push(grey(q, w, h));
			}
			for (let k = 0; k < first.data.length; k++) if (k % 4 < 3) first.data[k] *= 0.45;
			const pts = [];
			for (let i = 2; i < n - 2; i++) {
				const M = new Uint8Array(w * h);
				for (let k = 0; k < M.length; k++) {
					if (F[i][k] - Math.max(F[i - 2][k], F[i + 2][k]) <= limit) continue;
					first.data.set([(255 * i) / n, 255, 255 * (1 - i / n)], 4 * k);
					const x = (k % w) / w, y = Math.floor(k / w) / h;
					if (x > box[0] && y > box[1] && x < box[2] && y < box[3]) M[k] = 1;
				}
				let best = null;
				for (let k = 0; k < M.length; k++) {
					if (!M[k]) continue;
					const todo = [k]; M[k] = 0;
					let s = 0, sx = 0, sy = 0;
					while (todo.length) {
						const p = todo.pop(), x = p % w, y = Math.floor(p / w);
						s++; sx += x; sy += y;
						for (const [a, b] of [[1, 0], [-1, 0], [0, 1], [0, -1], [2, 0], [-2, 0], [0, 2], [0, -2]]) {
							const X = x + a, Y = y + b;
							if (X >= 0 && Y >= 0 && X < w && Y < h && M[Y * w + X]) { M[Y * w + X] = 0; todo.push(Y * w + X); }
						}
					}
					if (!best || s > best[3]) best = [+(t0 + i * step).toFixed(3), +(cx + sx / s).toFixed(1), +(cy + sy / s).toFixed(1), s];
				}
				if (best) pts.push(best);
			}
			q.putImageData(first, 0, 0);
			const s = Math.min(cw / w, 768 / h);
			g.drawImage(c, e * cw, 0, w * s, h * s);
			label(g, `${t0} - ${(t0 + n * step).toFixed(1)}`, e * cw + 3, 14);
			VB.points.push(pts);
		}
		return JSON.stringify(VB.points);
	});

	// The longest thin blob of the bat's colour in each box, and its long axis. Positive degrees = its right end is higher.
	const yellow = (r, g, b) => r > 150 && g > 130 && b < 110 && Math.min(r, g) - b > 70;
	const bat = (box, isBat) => {
		const [bx, by, bw, bh] = px(box).map(Math.round), g = new OffscreenCanvas(bw, bh).getContext('2d', { willReadFrequently: true });
		g.drawImage(vid(), bx, by, bw, bh, 0, 0, bw, bh);
		const d = g.getImageData(0, 0, bw, bh).data, M = new Uint8Array(bw * bh);
		for (let k = 0; k < M.length; k++) M[k] = isBat(d[4 * k], d[4 * k + 1], d[4 * k + 2]) ? 1 : 0;
		let best = null;
		for (let k = 0; k < M.length; k++) {
			if (!M[k]) continue;
			const todo = [k], P = []; M[k] = 0;
			while (todo.length) {
				const p = todo.pop(), x = p % bw, y = Math.floor(p / bw);
				P.push([x, y]);
				for (const [a, b] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
					const X = x + a, Y = y + b;
					if (X >= 0 && Y >= 0 && X < bw && Y < bh && M[Y * bw + X]) { M[Y * bw + X] = 0; todo.push(Y * bw + X); }
				}
			}
			if (P.length < 25) continue;
			const mx = P.reduce((s, p) => s + p[0], 0) / P.length, my = P.reduce((s, p) => s + p[1], 0) / P.length;
			let xx = 0, yy = 0, xy = 0;
			for (const [x, y] of P) { xx += (x - mx) ** 2; yy += (y - my) ** 2; xy += (x - mx) * (y - my); }
			const th = 0.5 * Math.atan2(2 * xy, xx - yy), cs = Math.cos(th), sn = Math.sin(th);
			let lo = 1e9, hi = -1e9, half = 0;
			for (const [x, y] of P) {
				const along = (x - mx) * cs + (y - my) * sn;
				lo = Math.min(lo, along); hi = Math.max(hi, along); half = Math.max(half, Math.abs((y - my) * cs - (x - mx) * sn));
			}
			if (hi - lo < 4 * half || (best && hi - lo <= best.length)) continue;
			const end = (q) => [+(bx + mx + q * cs).toFixed(1), +(by + my + q * sn).toFixed(1)];
			best = { deg: +((-th * 180) / Math.PI).toFixed(1), length: +(hi - lo).toFixed(1), a: end(lo), b: end(hi) };
		}
		return best;
	};
	VB.bats = job(async (times, boxes, isBat = yellow) => {
		VB.batAngles = [];
		for (const t of times) { await seek(t, 50); VB.batAngles.push([t, ...boxes.map((b) => bat(b, isBat))]); }
		return JSON.stringify(VB.batAngles);
	});
	return VB;
})();
'VB ready';
