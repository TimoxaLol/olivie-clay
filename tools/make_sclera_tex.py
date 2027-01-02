#!/usr/bin/env python3
"""Bakes the equirectangular bloodshot-sclera TEXTURE for the clay-copy eyeballs.

Output: tex/sclera.png  (1024x512 RGBA, PIL top row = north pole)
  RGB  = colour (clean clay white -> delicate rose blush -> fine pink capillaries)
  A    = redness mask (0 = clean white, 1 = full red)
Mapping used by scene.py (Object coords of the unit eyeball sphere):
  lon = atan2(sgn*x, -y)   (0 = looking straight ahead, +-90 deg = eye corners, 180 = back)
  lat = asin(z)            (+90 = top of eyeball)
  u = 0.5 + lon/2pi ;  v = 0.5 + lat/pi
The shader mixes a clean white base with this texture by  A * k(REDNESS).
"""
import math, random, os
import numpy as np
from PIL import Image

W, H = 1024, 512
rng = random.Random(20270102)


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


cols = np.arange(W) + 0.5
rows = np.arange(H) + 0.5
lon = ((cols / W) - 0.5) * 360.0          # degrees, -180..180
lat = (0.5 - (rows / H)) * 180.0          # degrees, +90..-90 (row 0 = top)
LON, LAT = np.meshgrid(lon, lat)
lr = np.radians(LON); br = np.radians(LAT)
COSANG = np.cos(br) * np.cos(lr)
ANG = np.degrees(np.arccos(np.clip(COSANG, -1.0, 1.0)))   # angle from the front (-y) axis


def fbm_lonlat(seed, k_max=5, n=10):
    r = random.Random(seed)
    out = np.zeros_like(LON)
    for i in range(n):
        k1 = r.randint(1, k_max); k2 = r.randint(0, 3)
        a = r.uniform(0.4, 1.0) / (1.0 + 0.35 * (k1 + k2))
        p1 = r.uniform(0, 2 * math.pi); p2 = r.uniform(0, 2 * math.pi)
        out += a * np.cos(k1 * lr + p1) * np.cos(k2 * br + p2)
    return out / (np.abs(out).max() + 1e-9)


# ----------------------------------------------------------------- blush fields
# 1) rose creeping in from the limbus all around (stronger low & at the corners)
per = smooth(ANG, 52.0, 86.0)
# 2) the two eye corners: |lon| 55..95 deg, lat around the horizontal axis (-42..+22)
corn = smooth(np.abs(LON), 56.0, 92.0) * (1.0 - smooth(np.abs(LAT + 10.0), 26.0, 52.0))
# 3) a soft rose pool in the lower sclera (where the lower lid meets the eye)
low = (1.0 - smooth(ANG, 50.0, 82.0)) * smooth(-LAT, 18.0, 46.0) * (1.0 - smooth(np.abs(LON), 30.0, 62.0))
blot = 0.5 + 0.5 * fbm_lonlat(11, 4, 9)
pink = 0.42 * per + 0.70 * corn * (0.50 + 0.50 * blot) + 0.34 * low
pink *= smooth(ANG, 30.0, 44.0)          # keep the area right around the iris clean
pink *= np.clip(0.88 + 0.20 * fbm_lonlat(12, 9, 12), 0.65, 1.08)
pink = np.clip(pink, 0.0, 1.0)

# ----------------------------------------------------------------- capillary painting
V = np.zeros((H, W), dtype=np.float64)


def stamp(lon_d, lat_d, sig, amp):
    c = (lon_d / 360.0 + 0.5) * W - 0.5
    r = (0.5 - lat_d / 180.0) * H - 0.5
    rad = int(max(1, math.ceil(sig * 2.5)))
    c0 = int(round(c)); r0 = int(round(r))
    for rr in range(max(0, r0 - rad), min(H, r0 + rad + 1)):
        for cc in range(c0 - rad, c0 + rad + 1):
            if cc < 0 or cc >= W: continue
            d2 = (cc - c) ** 2 + (rr - r) ** 2
            V[rr, cc] += amp * math.exp(-d2 / (2.0 * sig * sig))


def grow(lon_d, lat_d, heading, width, steps, depth=0):
    """Thin branching capillary; heading in the (lon, lat) degree plane."""
    c = lon_d; b = lat_d
    drift = 0.0
    for s in range(steps):
        ang_now = math.degrees(math.acos(max(-1.0, min(1.0, math.cos(math.radians(b)) * math.cos(math.radians(c))))))
        if ang_now < 36.0 or abs(b) > 62.0:
            break
        drift = 0.88 * drift + rng.gauss(0.0, 6.0)
        h = heading + drift
        step = 0.46
        c += step * math.cos(math.radians(h)) / max(0.35, math.cos(math.radians(b)))
        b += step * math.sin(math.radians(h))
        t = s / max(1, steps - 1)
        ww = width * (1.0 - 0.55 * t)
        sig = max(0.30, ww * 0.50)
        stamp(c, b, sig, min(1.0, 0.42 + 0.40 * ww))
        # short side twigs
        if depth < 2 and s > 2 and rng.random() < 0.055 * (1.0 - 0.45 * t):
            br_ang = h + rng.choice((-1, 1)) * rng.uniform(20.0, 48.0)
            grow(c, b, br_ang, max(0.30, ww * 0.66), int(steps * rng.uniform(0.22, 0.5)), depth + 1)
    return c, b


for side in (-1, 1):
    # trunks rooted at the canthus, fanning toward the front along the horizontal midline
    for i in range(5):
        l0 = side * rng.uniform(78.0, 96.0)
        b0 = rng.uniform(-26.0, 10.0)
        base = math.degrees(math.atan2(rng.uniform(-0.35, 0.20), -side))
        grow(l0, b0, base + rng.uniform(-24.0, 24.0), rng.uniform(0.85, 1.25), rng.randint(52, 96), 0)
    # hair-thin capillaries right in the corner
    for i in range(9):
        l0 = side * rng.uniform(80.0, 99.0)
        b0 = rng.uniform(-34.0, 16.0)
        base = math.degrees(math.atan2(rng.uniform(-0.55, 0.35), -side))
        grow(l0, b0, base + rng.uniform(-40.0, 40.0), rng.uniform(0.45, 0.72), rng.randint(20, 48), 1)
    # 2-3 lazily wandering ones in the lower sclera under the iris
    for i in range(3):
        l0 = side * rng.uniform(40.0, 62.0)
        b0 = rng.uniform(-52.0, -38.0)
        grow(l0, b0, rng.uniform(-150.0, -30.0), rng.uniform(0.40, 0.62), rng.randint(16, 34), 1)


def gblur(a, sigma):
    f = np.fft.rfft2(a)
    ky = np.fft.fftfreq(a.shape[0])[:, None]
    kx = np.fft.rfftfreq(a.shape[1])[None, :]
    f *= np.exp(-2.0 * (math.pi ** 2) * (sigma ** 2) * (kx * kx + ky * ky))
    return np.fft.irfft2(f, s=a.shape)


Vsharp = gblur(V, 0.55)
Vhalo = gblur(V, 2.6)
iris_guard = smooth(ANG, 33.0, 43.0)
Vein = np.clip((Vsharp * 1.30 + Vhalo * 0.30) * iris_guard, 0.0, 1.25)
VeinN = np.clip(Vein, 0.0, 1.0)
halo_soft = np.clip(Vhalo * 0.34 * iris_guard, 0.0, 1.0)

# ----------------------------------------------------------------- compose RGBA
C0 = np.array([0.895, 0.866, 0.910])    # clean clay white, a hair cool/lilac
C1 = np.array([0.820, 0.600, 0.650])    # rose blush
C2 = np.array([0.700, 0.310, 0.370])    # capillary pink-red
pink_amt = np.clip(pink * 0.72 + halo_soft * 0.70, 0.0, 1.0)
rgb = C0[None, None, :] + (C1 - C0)[None, None, :] * pink_amt[..., None]
rgb = rgb + (C2[None, None, :] - rgb) * VeinN[..., None]
alpha = np.clip(pink_amt * 0.72 + VeinN * 0.90 + halo_soft * 0.22, 0.0, 1.0)

out = np.zeros((H, W, 4), dtype=np.float64)
out[..., :3] = np.clip(rgb, 0.0, 1.0)
out[..., 3] = alpha
img = Image.fromarray((out * 255.0 + 0.5).astype(np.uint8), 'RGBA')
dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tex', 'sclera.png')
os.makedirs(os.path.dirname(dst), exist_ok=True)
img.save(dst)

# preview: top = composited over the clean white (as seen in Blender), bottom = raw RGB + alpha
prev = Image.new('RGB', (W, H * 2 + 8), (90, 80, 84))
white = Image.new('RGBA', (W, H), (236, 234, 240, 255))
comp = Image.alpha_composite(white, img).convert('RGB')
prev.paste(comp, (0, 0))
prev.paste(img.convert('RGB'), (0, H + 8))
prev.save('/tmp/sclera_preview.png')
print('saved', os.path.normpath(dst), 'alpha max %.2f mean %.3f' % (alpha.max(), alpha.mean()))
