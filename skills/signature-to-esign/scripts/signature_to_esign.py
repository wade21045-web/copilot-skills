#!/usr/bin/env python3
"""
signature_to_esign.py - turn scanned handwritten signatures into clean e-signatures.

- black ink (#000000) with smooth anti-aliased alpha taken from darkness
- transparent background (PNG RGBA) plus a white-background copy
- detects and removes near-horizontal ruled lines / underlines, and rebuilds
  signature strokes where they cross the line (directional reconstruction, or
  endpoint-to-endpoint Bézier connectors)
- removes tiny stray specks (small connected components)
- crops tightly with a fixed margin (padding if the scan edge is too close)
- upscales small scans so they print sharply

Usage:
  python3 signature_to_esign.py IN1.png [IN2.png ...] --outdir OUT [--method auto|directional|connect]
        [--scale 2] [--margin 10] [--keep X0,Y0,X1,Y1 ...] [--drop X,Y ...]

--keep protects a small mark (a dot, a dash) that sits away from the main strokes.
--drop removes a specific small mark (original-image pixel coordinates).
Only reads the inputs and writes into --outdir. No network access.
Requires: numpy, opencv-python, Pillow, scikit-image.
"""
import argparse, os
import cv2
import numpy as np
from PIL import Image
from skimage.morphology import skeletonize

PROC = 4  # internal processing scale (relative to the original scan)


# ---------------------------------------------------------------- loading / ink
def load_gray(path):
    im = Image.open(path)
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA')
        bg = Image.new('RGBA', im.size, (255, 255, 255, 255))
        bg.alpha_composite(im)
        im = bg
    return np.array(im.convert('L')).astype(np.float32)


def ink_map(g, white=235.0, black=60.0):
    """0 = paper, 1 = solid ink. Keeps anti-aliased edge values."""
    return np.clip((white - g) / (white - black), 0, 1).astype(np.float32)


def sample_v(img, xs, ys):
    return cv2.remap(img.astype(np.float32), xs.astype(np.float32), ys.astype(np.float32),
                     cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)


# ---------------------------------------------------------------- ruled lines
def detect_lines(g, min_len_frac=0.2, max_slope=0.08):
    b = (g < 170).astype(np.uint8) * 255
    h, w = g.shape
    l = cv2.HoughLinesP(b, 1, np.pi / 1440, threshold=50,
                        minLineLength=int(w * min_len_frac), maxLineGap=15)
    if l is None:
        return []
    clusters = []
    for x1, y1, x2, y2 in l.reshape(-1, 4).tolist():
        if x2 == x1:
            continue
        s = (y2 - y1) / (x2 - x1)
        if abs(s) > max_slope or abs(x2 - x1) < w * min_len_frac:
            continue
        ic = y1 + s * (w / 2 - x1)
        for c in clusters:
            if abs(c['ic'] - ic) < 6:
                c['pts'] += [(x1, y1), (x2, y2)]
                break
        else:
            clusters.append({'ic': ic, 'pts': [(x1, y1), (x2, y2)]})
    out = []
    for c in clusters:
        pts = np.array(c['pts'], float)
        a, b0 = np.polyfit(pts[:, 0], pts[:, 1], 1)
        out.append((a, b0))
    return out


def line_coverage(g, a, b, half=2.0, thr=170):
    h, w = g.shape
    xs = np.arange(w)
    ys = a * xs + b
    cov = np.zeros(w, bool)
    for dy in np.arange(-half, half + 0.5, 0.5):
        yy = np.clip(np.round(ys + dy).astype(int), 0, h - 1)
        cov |= g[yy, xs] < thr
    return cov.mean()


def detect_ruled(g, min_cov=0.55):
    """Near-horizontal lines that run across most of the width (ruled line / underline)."""
    return [(a, b) for a, b in detect_lines(g) if line_coverage(g, a, b) >= min_cov]


def refine_line(g, a, b, half=4, iters=3):
    """Sub-pixel line fit using columns where no signature stroke is nearby."""
    h, w = g.shape
    for _ in range(iters):
        pts = []
        for x in range(w):
            y0 = int(round(a * x + b))
            lo, hi = max(0, y0 - half), min(h, y0 + half + 1)
            dk = np.clip(200 - g[lo:hi, x], 0, None)
            if dk.sum() < 50:
                continue
            up, dn = g[max(0, lo - 6):lo, x], g[hi:min(h, hi + 6), x]
            if (up < 170).any() or (dn < 170).any():
                continue
            pts.append((x, (dk * np.arange(lo, hi)).sum() / dk.sum()))
        if len(pts) < 2:
            break
        a, b = np.polyfit(*np.array(pts).T, 1)
    return a, b


def signed_distance(shape, a, b):
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    return (yy - (a * xx + b)) / np.sqrt(1 + a * a)


# ---------------------------------------------------------------- method A: directional
def reconstruct_directional(ink, a, b, band, probe, lat, depth, ang_max=70, ang_step=2.5,
                            center_margin=0.15):
    """For band pixels: look outside the band on both sides along directions near the
    line normal (up to +-ang_max). If both sides show a stroke CENTERED on that direction,
    the pixel belongs to a crossing stroke and is filled; otherwise it is cleared."""
    h, w = ink.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    norm = np.sqrt(1 + a * a)
    sd = (yy - (a * xx + b)) / norm
    inband = np.abs(sd) <= band
    nx, ny = -a / norm, 1 / norm
    best = np.zeros_like(ink)
    for ang in np.arange(-ang_max, ang_max + 0.1, ang_step):
        t = np.deg2rad(ang)
        dx = nx * np.cos(t) - ny * np.sin(t)
        dy = nx * np.sin(t) + ny * np.cos(t)
        tx, ty = -dy, dx
        side = []
        for sgn in (1, -1):
            de = ((band - sd) if sgn > 0 else (band + sd)) / np.cos(t)
            samp = lambda along, lateral: sample_v(ink, xx + sgn * dx * along + tx * lateral,
                                                   yy + sgn * dy * along + ty * lateral)
            center = np.zeros_like(ink); sl = np.zeros_like(ink); sr = np.zeros_like(ink)
            for e in depth:
                center = np.maximum(center, samp(de + probe + e, 0))
                sl = np.maximum(sl, samp(de + probe + e, lat))
                sr = np.maximum(sr, samp(de + probe + e, -lat))
            ok = (center >= np.maximum(sl, sr) - center_margin) & (center > 0.3)
            side.append(np.where(ok, center, 0))
        best = np.maximum(best, np.minimum(side[0], side[1]))
    out = ink.copy()
    out[inband] = best[inband]
    return out


# ---------------------------------------------------------------- method B: endpoint connectors
def _endpoints(ink, sd, band, reach, S):
    outside = (np.abs(sd) > band)
    sk = skeletonize((ink > 0.4) & outside)
    eps = []
    ys, xs = np.nonzero(sk)
    for y, x in zip(ys, xs):
        nb = sk[max(0, y - 1):y + 2, max(0, x - 1):x + 2].sum() - 1
        if nb != 1 or abs(sd[y, x]) > band + reach:
            continue
        # walk back along skeleton to estimate tangent pointing toward the band
        py, px, cy, cx = y, x, y, x
        for _ in range(int(2.5 * S) + 4):
            cand = [(cy + dy, cx + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)
                    if (dy or dx) and 0 <= cy + dy < sk.shape[0] and 0 <= cx + dx < sk.shape[1]
                    and sk[cy + dy, cx + dx] and (cy + dy, cx + dx) != (py, px)]
            if not cand:
                break
            py, px = cy, cx
            cy, cx = cand[0]
        d = np.array([y - cy, x - cx], float)
        n = np.linalg.norm(d)
        eps.append({'y': y, 'x': x, 'side': np.sign(sd[y, x]), 'dir': d / n if n else np.array([0., 1.])})
    return eps


def _cluster(eps, rad):
    clusters = []
    for e in eps:
        for c in clusters:
            if c[0]['side'] == e['side'] and np.hypot(c[0]['y'] - e['y'], c[0]['x'] - e['x']) < rad:
                c.append(e); break
        else:
            clusters.append([e])
    out = []
    for c in clusters:
        d = np.mean([e['dir'] for e in c], 0)
        out.append({'y': np.mean([e['y'] for e in c]), 'x': np.mean([e['x'] for e in c]),
                    'side': c[0]['side'], 'dir': d / (np.linalg.norm(d) + 1e-9)})
    return out


def _pair(cls, max_dist):
    pairs, used = [], set()
    for i, A in enumerate(cls):
        best = None
        for j, B in enumerate(cls):
            if i == j or j in used or A['side'] == B['side']:
                continue
            v = np.array([B['y'] - A['y'], B['x'] - A['x']]); dist = np.linalg.norm(v)
            if dist > max_dist or dist == 0:
                continue
            v /= dist
            ca, cb = float(A['dir'] @ v), float(-B['dir'] @ v)
            if max(ca, cb) < 0.5 or min(ca, cb) < -0.2:
                continue
            if best is None or dist < best[2]:
                best = (j, B, dist, ca, cb)
        if best and i not in used:
            used |= {i, best[0]}
            pairs.append((A, best[1], best[2], best[3], best[4]))
    return pairs


def _halfwidth(ink, sd, band, S, y, x):
    m = ((ink > 0.4) & (np.abs(sd) > band)).astype(np.uint8)
    dt = cv2.distanceTransform(m, cv2.DIST_L2, 5)
    r = int(3 * S)
    y0, y1 = max(0, int(y) - r), int(y) + r + 1
    x0, x1 = max(0, int(x) - r), int(x) + r + 1
    return float(dt[y0:y1, x0:x1].max()) if dt[y0:y1, x0:x1].size else 1.0


def connect_endpoints(ink, sd, S, band, ext=1.0, curve_gain=0.35, margin=0.1):
    """Clear the band, then join stroke ends on opposite sides of the line with a
    cubic Bézier of the local stroke width. Keeps loops that run along the line."""
    out = ink.copy()
    out[np.abs(sd) <= band] = 0
    cls = _cluster(_endpoints(ink, sd, band, 3 * S, S), 3.5 * S)
    for A, B, dist, ca, cb in _pair(cls, 14 * S):
        pA, pB = np.array([A['y'], A['x']]), np.array([B['y'], B['x']])
        v = (pB - pA) / np.linalg.norm(pB - pA)
        tA = A['dir'] if ca > 0.5 else v
        tB = -B['dir'] if cb > 0.5 else v
        tA = tA * curve_gain + v * (1 - curve_gain); tA /= np.linalg.norm(tA)
        tB = tB * curve_gain + v * (1 - curve_gain); tB /= np.linalg.norm(tB)
        rA = _halfwidth(ink, sd, band, S, *pA) + margin * S
        rB = _halfwidth(ink, sd, band, S, *pB) + margin * S
        s, e = pA - tA * ext * S, pB + tB * ext * S
        L = np.linalg.norm(e - s)
        c0, c1 = s + tA * L * 0.4, e - tB * L * 0.4
        ts = np.linspace(0, 1, 60)[:, None]
        curve = (1 - ts) ** 3 * s + 3 * (1 - ts) ** 2 * ts * c0 + 3 * (1 - ts) * ts ** 2 * c1 + ts ** 3 * e
        for i, (y, x) in enumerate(curve):
            r = rA + (rB - rA) * i / (len(curve) - 1)
            cv2.circle(out, (int(round(x)), int(round(y))), max(1, int(round(r))), 1.0, -1)
    return out


# ---------------------------------------------------------------- specks
def components(ink, thr=0.25):
    n, lab, st, cen = cv2.connectedComponentsWithStats((ink > thr).astype(np.uint8), 8)
    return n, lab, st


def despeckle(ink, S, min_area_orig=3.0, keep_boxes=(), drop_points=()):
    """Remove connected components smaller than min_area_orig (original px^2),
    unless inside a --keep box. --drop removes whatever small component is at a point."""
    n, lab, st = components(ink)
    removed = []
    for i in range(1, n):
        x, y, w, h, area = st[i]
        cx, cy = (x + w / 2) / S, (y + h / 2) / S
        drop = area / (S * S) < min_area_orig
        if any(bx0 <= cx <= bx1 and by0 <= cy <= by1 for bx0, by0, bx1, by1 in keep_boxes):
            drop = False
        if any(x / S - 1 <= px <= (x + w) / S + 1 and y / S - 1 <= py <= (y + h) / S + 1 and area / (S * S) < 40
               for px, py in drop_points):
            drop = True
        if drop:
            m = cv2.dilate((lab == i).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
            ink[m] = 0
            removed.append((round(x / S, 1), round(y / S, 1), round(area / (S * S), 1)))
    return ink, removed


# ---------------------------------------------------------------- output
def export(ink, outdir, name, scale, margin):
    d = cv2.resize(ink, None, fx=scale / PROC, fy=scale / PROC, interpolation=cv2.INTER_AREA)
    d = np.clip(d, 0, 1)
    ys, xs = np.nonzero(d > 0.05)
    y0, y1 = ys.min(), ys.max() + 1
    x0, x1 = xs.min(), xs.max() + 1
    c = np.pad(d[y0:y1, x0:x1], margin)
    alpha = (c * 255).round().astype(np.uint8)
    rgba = np.zeros(c.shape + (4,), np.uint8)   # pure black ink
    rgba[..., 3] = alpha
    p_t = os.path.join(outdir, f'{name}_透明.png')
    p_w = os.path.join(outdir, f'{name}_白底.png')
    Image.fromarray(rgba, 'RGBA').save(p_t)
    Image.fromarray(np.dstack([255 - alpha] * 3), 'RGB').save(p_w)
    return p_t, p_w


def preview(transparent_paths, out_path, H=320, bg=235):
    tiles = []
    for p in transparent_paths:
        im = np.array(Image.open(p).convert('RGBA')).astype(np.float32)
        comp = im[..., :3] * (im[..., 3:4] / 255) + bg * (1 - im[..., 3:4] / 255)
        sc = (H - 40) / comp.shape[0]
        c = cv2.resize(comp, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)
        canvas = np.full((H, c.shape[1] + 40, 3), bg, np.float32)
        canvas[20:20 + c.shape[0], 20:20 + c.shape[1]] = c
        tiles.append(canvas)
    Image.fromarray(np.hstack(tiles).clip(0, 255).astype(np.uint8)).save(out_path)


def process(path, outdir, method, scale, margin, keep_boxes, drop_points):
    g = load_gray(path)
    lines = detect_ruled(g)
    gs = cv2.resize(g, None, fx=PROC, fy=PROC, interpolation=cv2.INTER_CUBIC)
    ink = ink_map(gs)
    info = []
    for a, b in lines:
        a, b = refine_line(g, a, b)
        a4, b4 = a, b * PROC
        sd = signed_distance(ink.shape, a4, b4)
        m = method
        if m == 'auto':
            m = 'directional'
        if m == 'directional':
            ink = reconstruct_directional(ink, a4, b4, band=2.0 * PROC, probe=1.0 * PROC,
                                          lat=2.0 * PROC, depth=(0.0, 0.8 * PROC, 1.6 * PROC))
        else:
            ink = connect_endpoints(ink, sd, PROC, band=2.0 * PROC)
        info.append(f'ruled line y={a:.4f}x+{b:.1f} removed with {m}')
    ink, removed = despeckle(ink, PROC, keep_boxes=keep_boxes, drop_points=drop_points)
    name = os.path.splitext(os.path.basename(path))[0]
    paths = export(ink, outdir, name, scale, margin)
    return paths, info, removed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('inputs', nargs='+')
    ap.add_argument('--outdir', required=True)
    ap.add_argument('--method', choices=['auto', 'directional', 'connect'], default='auto')
    ap.add_argument('--scale', type=float, default=2.0)
    ap.add_argument('--margin', type=int, default=10)
    ap.add_argument('--keep', action='append', default=[], help='x0,y0,x1,y1 in original px')
    ap.add_argument('--drop', action='append', default=[], help='x,y in original px')
    ap.add_argument('--preview', default='预览.png')
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)
    keep = [tuple(map(float, k.split(','))) for k in args.keep]
    drop = [tuple(map(float, d.split(','))) for d in args.drop]
    tpaths = []
    for p in args.inputs:
        (pt, pw), info, removed = process(p, args.outdir, args.method, args.scale, args.margin, keep, drop)
        tpaths.append(pt)
        print(os.path.basename(p), '->', pt, pw)
        for s in info:
            print('   ', s)
        print('    specks removed (orig px, area):', removed)
    preview(tpaths, os.path.join(args.outdir, args.preview))


if __name__ == '__main__':
    main()
