"""Clay-style copy of the reference frame (mom holding Olivier bowl on a New-Year veranda).
Run: blender -b --python scene.py -- --out out/copy.png --size 864x1536 --samples 44

Style: matte polymer-clay characters (huge glossy eyes, purple heart-shaped eyelid rims,
pink Santa hat with white fur trim, blonde clay hair), deep wooden veranda, glowing garland,
warm room with tree and gifts, night, snowfall, 50mm lens with shallow DOF.

World units: character head radius ~1.0. Camera at (0,-8.25,1.99) looking +Y, 50mm/36mm.
Mapping of the 576x1024 reference frame to world at depth y (scale s = 1422/(8.25+y) px per unit):
  x = px/ s ... x = (px - 288)/s ; z = 1.99 + (512 - py)/s
  character plane y=0: s=172.4 ; bowl plane y=-0.7: s=188.3 ; wall y=7.2: s=92.04 ; girl y=8.1: s=87.0
"""
import sys, os, math, random, argparse, time
_T0 = time.time()
def log(m): print('[T %6.1fs] %s' % (time.time() - _T0, m), flush=True)

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--out', default='out/copy.png')
ap.add_argument('--size', default='864x1536')
ap.add_argument('--samples', type=int, default=64)
ap.add_argument('--exposure', type=float, default=0.84)
ap.add_argument('--redness', type=float, default=0.6, help='eye redness 0..2')
ap.add_argument('--roll', type=float, default=0.0, help='camera dutch tilt, degrees')
ap.add_argument('--pitch', type=float, default=0.0)
ap.add_argument('--yaw', type=float, default=0.0)
args = ap.parse_args(argv)
REDNESS = max(0.0, float(args.redness))

import bpy, bmesh
from mathutils import Vector, Euler, Quaternion
log('start')
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
RND = random.Random(20270101)

# ------------------------------------------------------------------ colour / materials
def _s2l(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
def hx(h, a=1.0):
    h = h.lstrip('#')
    return (_s2l(int(h[0:2], 16)), _s2l(int(h[2:4], 16)), _s2l(int(h[4:6], 16)), a)

_MATS = {}
def mat(name, col, rough=0.55, metal=0.0, emit=None, es=0.0, coat=0.0, coat_r=0.04, spec=0.45):
    if name in _MATS: return _MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get('Principled BSDF')
    c = hx(col) if isinstance(col, str) else col
    b.inputs['Base Color'].default_value = c
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    try: b.inputs['Specular IOR Level'].default_value = spec
    except Exception: pass
    if coat:
        try:
            b.inputs['Coat Weight'].default_value = coat
            b.inputs['Coat Roughness'].default_value = coat_r
        except Exception: pass
    if emit is not None:
        ec = hx(emit) if isinstance(emit, str) else emit
        b.inputs['Emission Color'].default_value = ec[:3] + (1.0,)
        b.inputs['Emission Strength'].default_value = es
    _MATS[name] = m
    return m

def clay(name, col, rough=0.52, sss=0.07, bump=0.45, scale=14.0, var=0.10, spec=0.35, metal=0.0, emit=None, es=0.0):
    """Matte plasticine: noise bump (fingerprints), slight tone variation, a touch of SSS."""
    if name in _MATS: return _MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes.get('Principled BSDF')
    base = hx(col) if isinstance(col, str) else col
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    try: b.inputs['Specular IOR Level'].default_value = spec
    except Exception: pass
    if sss > 0:
        try:
            b.inputs['Subsurface Weight'].default_value = sss
            b.inputs['Subsurface Radius'].default_value = (0.18, 0.08, 0.05)
            b.inputs['Subsurface Scale'].default_value = 0.12
        except Exception: pass
    if emit is not None:
        ec = hx(emit) if isinstance(emit, str) else emit
        b.inputs['Emission Color'].default_value = ec[:3] + (1.0,)
        b.inputs['Emission Strength'].default_value = es
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = scale * 0.35
    nz.inputs['Detail'].default_value = 2.0
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'
    dark = tuple(c * (1.0 - var) for c in base[:3]) + (1.0,)
    mx.inputs['A'].default_value = base
    mx.inputs['B'].default_value = dark
    nt.links.new(nz.outputs['Fac'], mx.inputs['Factor'])
    nt.links.new(mx.outputs['Result'], b.inputs['Base Color'])
    if bump > 0:
        n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = scale
        n2.inputs['Detail'].default_value = 5.0
        try: n2.inputs['Roughness'].default_value = 0.65
        except Exception: pass
        nt.links.new(tc.outputs['Object'], n2.inputs['Vector'])
        bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump
        bp.inputs['Distance'].default_value = 0.02
        nt.links.new(n2.outputs['Fac'], bp.inputs['Height'])
        nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    _MATS[name] = m
    return m

def wood(name, c1, c2, rough=0.5, scale=2.2, axis='X', bump=0.25, coat=0.0, spec=0.5, tint=None):
    if name in _MATS: return _MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes.get('Principled BSDF')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping'); s = [9.0, 9.0, 0.9]; s['XYZ'.index(axis)] = 0.55
    mp.inputs['Scale'].default_value = s
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    wv = nt.nodes.new('ShaderNodeTexWave'); wv.wave_type = 'BANDS'; wv.bands_direction = axis
    wv.inputs['Scale'].default_value = scale
    try:
        wv.inputs['Distortion'].default_value = 5.0
        wv.inputs['Detail'].default_value = 2.0
        wv.inputs['Detail Scale'].default_value = 1.4
    except Exception: pass
    cr = nt.nodes.new('ShaderNodeValToRGB')
    cr.color_ramp.elements[0].color = hx(c1); cr.color_ramp.elements[1].color = hx(c2)
    nt.links.new(mp.outputs['Vector'], wv.inputs['Vector'])
    nt.links.new(wv.outputs['Fac'], cr.inputs['Fac'])
    nt.links.new(cr.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough
    try: b.inputs['Specular IOR Level'].default_value = spec
    except Exception: pass
    if tint is not None:
        try: b.inputs['Specular Tint'].default_value = hx(tint)
        except Exception: pass
    if coat:
        try:
            b.inputs['Coat Weight'].default_value = coat; b.inputs['Coat Roughness'].default_value = 0.25
        except Exception: pass
    if bump:
        bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump
        bp.inputs['Distance'].default_value = 0.02
        nt.links.new(wv.outputs['Fac'], bp.inputs['Height'])
        nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    _MATS[name] = m
    return m

# ------------------------------------------------------------------ shared meshes
_MESH = {}
def _placeholder():
    m = bpy.data.materials.get('PLACEHOLDER')
    if not m:
        m = bpy.data.materials.new('PLACEHOLDER')
    return m
def _mk(name, build, smooth=True):
    if name in _MESH: return _MESH[name]
    me = bpy.data.meshes.new(name)
    vs, fs = build()
    me.from_pydata(vs, [], fs); me.update()
    me.materials.append(_placeholder())
    if smooth:
        for p in me.polygons: p.use_smooth = True
    _MESH[name] = me
    return me
def sphere_mesh(seg=32, rings=20):
    def build():
        vs, fs = [], []
        vs.append((0, 0, 1))
        for r in range(1, rings):
            th = math.pi * r / rings
            for s in range(seg):
                ph = 2 * math.pi * s / seg
                vs.append((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
        vs.append((0, 0, -1))
        for s in range(seg):
            fs.append((0, 1 + s, 1 + (s + 1) % seg))
        for r in range(rings - 2):
            a = 1 + r * seg; b = a + seg
            for s in range(seg):
                fs.append((a + s, b + s, b + (s + 1) % seg, a + (s + 1) % seg))
        last = len(vs) - 1; a = 1 + (rings - 2) * seg
        for s in range(seg):
            fs.append((last, a + (s + 1) % seg, a + s))
        return vs, fs
    return _mk('sphere', build)
def box_mesh():
    def build():
        v = [(-.5, -.5, -.5), (.5, -.5, -.5), (.5, .5, -.5), (-.5, .5, -.5),
             (-.5, -.5, .5), (.5, -.5, .5), (.5, .5, .5), (-.5, .5, .5)]
        f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        return v, f
    return _mk('box', build, smooth=False)
def claycube_mesh():
    def build():
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.16, segments=2, affect='EDGES', profile=0.5)
        vs = [tuple(v.co) for v in bm.verts]
        bm.verts.index_update()
        fs = [tuple(v.index for v in f.verts) for f in bm.faces]
        bm.free()
        return vs, fs
    return _mk('claycube', build, smooth=True)
def cone_mesh(r_top=0.0, seg=40):
    key = 'cone_%d_%d' % (seg, int(r_top * 100))
    def build():
        vs, fs = [], []
        vs.append((0, 0, 0))
        for s in range(seg):
            ph = 2 * math.pi * s / seg
            vs.append((math.cos(ph), math.sin(ph), 0))
        if r_top > 0:
            for s in range(seg):
                ph = 2 * math.pi * s / seg
                vs.append((math.cos(ph) * r_top, math.sin(ph) * r_top, 1))
            top_c = len(vs); vs.append((0, 0, 1))
            for s in range(seg):
                n = (s + 1) % seg
                fs.append((1 + s, 1 + n, 1 + seg + n, 1 + seg + s))
                fs.append((top_c, 1 + seg + s, 1 + seg + n))
        else:
            vs.append((0, 0, 1)); tc = len(vs) - 1
            for s in range(seg):
                n = (s + 1) % seg
                fs.append((1 + s, 1 + n, tc))
        fs.append(tuple(1 + s for s in range(seg))[::-1])
        return vs, fs
    return _mk(key, build)
def torus_mesh(seg=40, rseg=14, R=1.0, r=0.25):
    key = 'torus_%d_%d_%d_%d' % (seg, rseg, int(R * 100), int(r * 100))
    def build():
        vs, fs = [], []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            for j in range(rseg):
                b = 2 * math.pi * j / rseg
                vs.append(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
        for i in range(seg):
            for j in range(rseg):
                a = i * rseg + j; b = i * rseg + (j + 1) % rseg
                c = ((i + 1) % seg) * rseg + (j + 1) % rseg; d = ((i + 1) % seg) * rseg + j
                fs.append((a, b, c, d))
        return vs, fs
    return _mk(key, build)
def star_mesh():
    def build():
        vs, fs = [], []
        n = 10; R = 1.0; r = 0.45; h = 0.20
        for z in (h, -h):
            for i in range(n):
                a = math.pi / 2 + i * math.pi / 5
                rr = R if i % 2 == 0 else r
                vs.append((rr * math.cos(a), rr * math.sin(a), z))
        fs.append(tuple(range(n)))
        fs.append(tuple(range(2 * n - 1, n - 1, -1)))
        for i in range(n):
            j = (i + 1) % n
            fs.append((i, j, n + j, n + i))
        return vs, fs
    return _mk('star', build, smooth=False)
_CAPM = {}
def cap_mesh2(deg, seg=40, rings=6):
    key = int(round(deg * 10))
    if key in _CAPM: return _CAPM[key]
    tmax = math.radians(deg)
    vs, fs = [], []
    vs.append((0, 0, 1))
    for r in range(1, rings + 1):
        th = tmax * r / rings
        for s in range(seg):
            ph = 2 * math.pi * s / seg
            vs.append((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
    for s in range(seg):
        fs.append((0, 1 + s, 1 + (s + 1) % seg))
    for r in range(rings - 1):
        a = 1 + r * seg; b = a + seg
        for s in range(seg):
            fs.append((a + s, b + s, b + (s + 1) % seg, a + (s + 1) % seg))
    me = bpy.data.meshes.new('cap%d' % key)
    me.from_pydata(vs, [], fs); me.update()
    me.materials.append(_placeholder())
    for p in me.polygons: p.use_smooth = True
    _CAPM[key] = me
    return me
def lathe_mesh(name, profile, seg=64):
    vs, fs = [], []
    for (r, z) in profile:
        for s in range(seg):
            a = 2 * math.pi * s / seg
            vs.append((r * math.cos(a), r * math.sin(a), z))
    n = len(profile)
    for i in range(n - 1):
        a = i * seg; b = a + seg
        for s in range(seg):
            fs.append((a + s, a + (s + 1) % seg, b + (s + 1) % seg, b + s))
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs); me.update()
    me.materials.append(_placeholder())
    for p in me.polygons: p.use_smooth = True
    return me

# ------------------------------------------------------------------ object helpers
def add(name, mesh, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), material=None):
    o = bpy.data.objects.new(name, mesh)
    sc.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = Euler(rot) if not isinstance(rot, Euler) else rot
    o.scale = (scale, scale, scale) if not hasattr(scale, '__len__') else scale
    if material is not None:
        if len(o.material_slots) == 0:
            o.data.materials[0] = material
        else:
            o.material_slots[0].link = 'OBJECT'
            o.material_slots[0].material = material
    return o
def sph(name, loc, scale, material, rot=(0, 0, 0)):
    if not hasattr(scale, '__len__'): scale = (scale, scale, scale)
    return add(name, sphere_mesh(), loc, rot, scale, material)
def box(name, center, size, material, rot=(0, 0, 0)):
    return add(name, box_mesh(), center, rot, size, material)
def tube(name, pts, radius, material, cyclic=False, res=4):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'
    cu.bevel_depth = radius; cu.bevel_resolution = res; cu.resolution_u = 12
    cu.use_fill_caps = True
    sp = cu.splines.new('POLY')
    sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        sp.points[i].co = (p[0], p[1], p[2], 1.0)
    sp.use_cyclic_u = cyclic
    o = bpy.data.objects.new(name, cu); sc.collection.objects.link(o)
    cu.materials.append(material)
    return o
def orient(normal):
    return Vector(normal).normalized().to_track_quat('Z', 'Y').to_euler()
def densify(pts, n=40):
    out = []
    for k in range(n + 1):
        t = k / n * (len(pts) - 1); i0 = min(int(t), len(pts) - 2); f = t - i0
        out.append(tuple(pts[i0][j] * (1 - f) + pts[i0 + 1][j] * f for j in range(len(pts[0]))))
    return out
def smooth_pts(pts, n=40):
    """Catmull-Rom-ish smoothing of a control polyline."""
    out = []
    m = len(pts)
    for k in range(n + 1):
        t = k / n * (m - 1); i = min(int(t), m - 2); f = t - i
        p0 = pts[max(i - 1, 0)]; p1 = pts[i]; p2 = pts[i + 1]; p3 = pts[min(i + 2, m - 1)]
        q = []
        for j in range(len(p1)):
            a = p1[j] * 2.0
            b = (p2[j] - p0[j]) * f
            c = (p0[j] * 2 - p1[j] * 5 + p2[j] * 4 - p3[j]) * f * f
            d = (-p0[j] + p1[j] * 3 - p2[j] * 3 + p3[j]) * f * f * f
            q.append(0.5 * (a + b + c + d))
        out.append(tuple(q))
    return out

# pixel -> world helpers (576x1024 reference frame)
def P(px, py, depth=0.0):
    s = 1422.0 / (8.25 + depth)
    return ((px - 288.0) / s, 1.99 + (512.0 - py) / s)

# ------------------------------------------------------------------ render setup
W, H = [int(x) for x in args.size.split('x')]
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = args.samples
sc.cycles.use_denoising = True
try: sc.cycles.denoiser = 'OPENIMAGEDENOISE'
except Exception: pass
sc.cycles.max_bounces = 5; sc.cycles.diffuse_bounces = 3; sc.cycles.glossy_bounces = 3
sc.cycles.transmission_bounces = 2; sc.cycles.transparent_max_bounces = 4; sc.cycles.volume_bounces = 0
try:
    sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.03
except Exception: pass
sc.render.resolution_x = W; sc.render.resolution_y = H; sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGB'
sc.render.image_settings.compression = 30
sc.render.filepath = args.out

cd = bpy.data.cameras.new('cam'); cd.lens = 50.0; cd.sensor_width = 36.0; cd.sensor_fit = 'AUTO'; cd.clip_end = 200
cam = bpy.data.objects.new('cam', cd); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (0.0, -8.25, 1.99); cam.rotation_euler = Euler((math.pi / 2 + math.radians(args.pitch), math.radians(args.roll), math.radians(args.yaw)))
focus = bpy.data.objects.new('focus', None); sc.collection.objects.link(focus); focus.location = (0.05, -0.65, 2.1)
cd.dof.use_dof = True; cd.dof.focus_object = focus; cd.dof.aperture_fstop = 2.0

w = bpy.data.worlds.new('world'); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes.get('Background')
bg.inputs['Color'].default_value = (0.010, 0.012, 0.026, 1.0); bg.inputs['Strength'].default_value = 1.0

# ------------------------------------------------------------------ materials
M_SKIN = clay('skin', '#db9e9e', rough=0.5, sss=0.05, bump=0.38, scale=9.0, var=0.035)
M_SKIN2 = clay('skin_girl', '#e2a092', rough=0.5, sss=0.09, bump=0.38, scale=9.0, var=0.045)
M_BLUSH = clay('blush', '#de8894', rough=0.55, sss=0.05, bump=0.3, scale=9.0, var=0.04)
M_NOSE = clay('nose', '#dc9c9e', rough=0.5, sss=0.08, bump=0.35, scale=9.0, var=0.04)
M_EYE = mat('eyewhite', '#dedbe4', rough=0.06, coat=1.0, coat_r=0.015, spec=0.6)
M_IRIS_D = mat('iris_dark', '#122c0c', rough=0.45, spec=0.35)
M_IRIS_B = mat('iris_bright', '#78ac2e', rough=0.45, spec=0.35)
M_PUPIL = mat('pupil', '#070605', rough=0.4, spec=0.15)
M_GLINT = mat('glint', '#ffffff', rough=0.3, emit='#ffffff', es=3.2)
M_RIM = clay('eyelid_rim', '#3a1a22', rough=0.5, sss=0.03, bump=0.25, scale=10.0, var=0.06)
M_VEIN = mat('vein', '#ad4454', rough=0.45, spec=0.2)
BAG_COL = '#c05a66' if REDNESS >= 1.2 else ('#dd9398' if REDNESS <= 0.5 else '#d5737e')
BAG2_COL = '#c86070' if REDNESS >= 1.2 else '#d79698'
M_BAGRED = clay('bag_red', BAG_COL, rough=0.55, sss=0.04, bump=0.2, scale=12.0, var=0.06)
M_BAG2 = clay('bag2', BAG2_COL, rough=0.55, sss=0.04, bump=0.2, scale=12.0, var=0.06)
M_BAG = clay('eyebag', BAG_COL if REDNESS >= 1.2 else '#dca3a3', rough=0.55, sss=0.04, bump=0.2, scale=12.0, var=0.06)
M_WRINK = clay('wrinkle', '#c38884', rough=0.55, bump=0.1, var=0.05)
M_BROW = clay('brow', '#9a6238', rough=0.5, sss=0.03, bump=0.35, scale=10.0, var=0.07)
M_MOUTH = clay('mouth', '#6a2430', rough=0.5, bump=0.2, var=0.05)
M_MOUTHD = mat('mouth_dark', '#42141e', rough=0.55, spec=0.2)
M_REDDOT = mat('red_dot', '#b01830', rough=0.35, coat=0.5)
M_WIRE = mat('wire', '#1c2636', rough=0.5, spec=0.2)
M_HAIR = clay('hair_blonde', '#e6cc9c', rough=0.5, sss=0.05, bump=0.35, scale=8.0, var=0.05)
M_HAIR2 = clay('hair_blonde2', '#dec188', rough=0.5, sss=0.05, bump=0.35, scale=8.0, var=0.05)
M_HAT = clay('hat_pink', '#d4526e', rough=0.5, sss=0.07, bump=0.4, scale=7.0, var=0.06)
M_TRIM = clay('trim_white', '#f0e6dc', rough=0.55, sss=0.05, bump=0.5, scale=11.0, var=0.04)
M_GOLD = mat('gold', '#e8b030', rough=0.22, metal=0.92, spec=0.6)
M_LIME = clay('jacket_lime', '#94c946', rough=0.5, sss=0.04, bump=0.45, scale=8.0, var=0.06)
M_FEET = clay('feet_white', '#f2ece2', rough=0.55, sss=0.04, bump=0.4, scale=10.0, var=0.04)
M_BOWL = clay('bowl_red', '#7a0a24', rough=0.24, sss=0.02, bump=0.16, scale=7.0, var=0.05, spec=0.42)
M_BOWLW = clay('bowl_white', '#ece6da', rough=0.42, sss=0.03, bump=0.3, scale=9.0, var=0.03)
M_SALAD_BASE = clay('mayo', '#e9dec6', rough=0.5, bump=0.18, scale=8.0, var=0.03)
M_POTATO = clay('potato', '#e8d6ae', rough=0.5, bump=0.35, scale=14.0, var=0.06)
M_POTATO2 = clay('potato2', '#e6cfa2', rough=0.5, bump=0.35, scale=14.0, var=0.06)
M_CARROT = clay('carrot', '#f05c04', rough=0.5, bump=0.35, scale=14.0, var=0.07)
M_HAM = clay('ham', '#e9666c', rough=0.5, bump=0.35, scale=14.0, var=0.07)
M_PEA = clay('pea', '#4fa61e', rough=0.36, bump=0.3, scale=14.0, var=0.08)
M_PEA2 = clay('pea2', '#3f8f18', rough=0.36, bump=0.3, scale=14.0, var=0.08)
M_CUC = clay('cucumber', '#84ae34', rough=0.5, bump=0.35, scale=14.0, var=0.07)
M_EGG = clay('egg', '#f1bb1d', rough=0.5, bump=0.35, scale=14.0, var=0.05)
M_WHITE = clay('cube_white', '#ece2cc', rough=0.5, bump=0.3, scale=14.0, var=0.03)
M_DILL = clay('dill', '#2c8a24', rough=0.5, bump=0.2, var=0.08)
M_POD = clay('pod', '#3f9430', rough=0.45, bump=0.2, scale=10.0, var=0.08)
M_GIRLHAIR = clay('girlhair', '#c23c12', rough=0.5, sss=0.05, bump=0.5, scale=12.0, var=0.08)
M_GIRLHAIR2 = clay('girlhair2', '#cf5424', rough=0.5, sss=0.05, bump=0.5, scale=12.0, var=0.08)
M_GIRLHAIR3 = clay('girlhair3', '#a83010', rough=0.5, sss=0.05, bump=0.5, scale=12.0, var=0.08)
M_GIRLHAT = clay('girlhat', '#c2122a', rough=0.42, sss=0.05, bump=0.3, scale=9.0, var=0.06)
M_YELLOW = clay('yellow_cloth', '#cf8f33', rough=0.5, sss=0.04, bump=0.45, scale=9.0, var=0.07)
M_GIRL_IRIS = mat('girl_iris', '#0f4058', rough=0.35, spec=0.4)
M_GIRL_PUP = mat('girl_pupil', '#070d14', rough=0.12, coat=0.7)
M_FRAME = clay('frame_white', '#d8c8b4', rough=0.5, bump=0.25, scale=5.0, var=0.04)
M_GOLDTRIM = clay('gold_trim', '#b0802c', rough=0.4, metal=0.7, bump=0.3, scale=22.0, var=0.08, sss=0.0)
M_REDWOOD = wood('redwood', '#8c2f2b', '#5e1e20', rough=0.5, scale=1.6, axis='X', bump=0.2)
M_REDBEAM = clay('red_beam', '#7a1c14', rough=0.5, bump=0.25, scale=6.0, var=0.06)
M_UPPERWALL = clay('upper_wall', '#cfb99e', rough=0.6, bump=0.15, scale=6.0, var=0.04, sss=0.0)
M_DARKMAROON = mat('dark_maroon', '#300807', rough=0.72, spec=0.04)
M_TEAL = clay('teal', '#1b5a5b', rough=0.5, bump=0.3, scale=6.0, var=0.08)
M_TEAL_D = mat('teal_dark', '#0e3b3e', rough=0.6)
M_FLOOR = wood('floor_wood', '#2a0a24', '#0a0212', rough=0.46, scale=2.6, axis='X', bump=0.15, coat=0.12, spec=0.32, tint='#b458b0')
M_FLOOR_ROOM = wood('floor_room', '#7c4020', '#4c2410', rough=0.55, scale=3.0, axis='X', bump=0.15, spec=0.25)
M_BACKWALL = wood('backwall_wood', '#5c3324', '#3a2018', rough=0.65, scale=2.0, axis='Z', bump=0.1, spec=0.2)
M_BATTEN = clay('batten', '#5f2c18', rough=0.55, bump=0.15, var=0.06)
M_PINE = clay('pine', '#124a26', rough=0.6, bump=0.5, scale=10.0, var=0.10)
M_PINE2 = clay('pine2', '#1a5e30', rough=0.6, bump=0.5, scale=12.0, var=0.10)
M_TREE = clay('tree_green', '#1d743c', rough=0.55, bump=0.5, scale=7.0, var=0.10)
M_TREE2 = clay('tree_green2', '#186634', rough=0.55, bump=0.5, scale=7.0, var=0.10)
M_ORNA_RED = mat('orn_red', '#dd1c28', rough=0.14, coat=0.9, coat_r=0.03)
M_ORNA_PINK = mat('orn_pink', '#ee5f96', rough=0.18, coat=0.8)
M_ORNA_GREEN = mat('orn_green', '#2ba75c', rough=0.18, coat=0.8)
M_ORNA_WHITE = mat('orn_white', '#f2ede2', rough=0.22, coat=0.6)
M_GIFT_G = clay('gift_green', '#1f6e46', rough=0.42, bump=0.2, scale=8.0, var=0.05)
M_GIFT_P = clay('gift_purple', '#48227c', rough=0.42, bump=0.2, scale=8.0, var=0.05)
M_GIFT_O = clay('gift_orange', '#c87a24', rough=0.45, bump=0.2, scale=8.0, var=0.05)
M_RIBBON = mat('ribbon_gold', '#e6b437', rough=0.3, metal=0.6)
M_SNOW = mat('snow', '#ffffff', rough=0.4, emit='#ffffff', es=0.9)
M_SHELF = clay('shelf_green', '#1a4f43', rough=0.6, bump=0.2, var=0.06)
M_DARKWOOD = clay('dark_wood', '#3a1616', rough=0.6, bump=0.2, var=0.06)

def bulb_mat(color, es):
    return mat('bulb_' + color + '_' + str(es), color, rough=0.3, emit=color, es=es)

# ================================================================== CHARACTER (mom)
log('head')
HEAD_C = Vector((0.085, 0.02, 2.40)); HEAD_R = Vector((0.98, 0.90, 1.03))
JAW_C = Vector((0.085, 0.0, 1.92)); JAW_R = Vector((0.96, 0.85, 0.60))
def _ey(c, r, x, z):
    q = 1.0 - ((x - c.x) / r.x) ** 2 - ((z - c.z) / r.z) ** 2
    return c.y - r.y * math.sqrt(max(q, 0.02))
def face_y(x, z, out=0.0):
    return min(_ey(HEAD_C, HEAD_R, x, z), _ey(JAW_C, JAW_R, x, z)) - out
sph('head', HEAD_C, HEAD_R, M_SKIN)
sph('jaw', JAW_C, JAW_R, M_SKIN)
M_EAR = clay('ear', '#dda09f', rough=0.52, sss=0.06, bump=0.35, scale=9.0, var=0.04)
sph('earL', (-0.945, 0.06, 2.28), (0.080, 0.110, 0.130), M_EAR, rot=(0, math.radians(10), 0))
sph('earR', (0.965, 0.06, 2.26), (0.080, 0.110, 0.130), M_EAR, rot=(0, math.radians(-10), 0))

# ---------------------------------------------------------------- eyes
# (x, y, z, R): spheres embedded in the face, protruding forward
EYES = [(-0.380, -0.59, 2.130, 0.335), (0.414, -0.60, 2.130, 0.325)]
GAZE = [(0.33, -0.10), (0.30, -0.10)]
def eye_front(x, z, margin=1.0):
    best = 1e9
    for (ex, ey, ez, R) in EYES:
        d2 = (x - ex) ** 2 + (z - ez) ** 2
        if d2 < (R * margin) ** 2:
            best = min(best, ey - math.sqrt(max(R * R - d2, 1e-6)))
    return best
GLINT_REL = ([(-0.022, 0.050, 0.033), (0.100, -0.027, 0.012)],
             [(-0.008, 0.042, 0.032), (0.100, -0.016, 0.012)])
for i, (ex, ey, ez, R) in enumerate(EYES):
    ec = Vector((ex, ey, ez))
    sph('eyeball%d' % i, ec, R, M_EYE)
    w = Vector((GAZE[i][0], -1.0, GAZE[i][1])).normalized()
    rsc = R / 0.335
    for nm, rad, mm, fac in (('irisd%d' % i, 0.190 * rsc, M_IRIS_D, 1.008), ('irisb%d' % i, 0.166 * rsc, M_IRIS_B, 1.017), ('pup%d' % i, 0.142 * rsc, M_PUPIL, 1.027)):
        ang = math.degrees(math.asin(min(1.0, rad / R)))
        add(nm, cap_mesh2(ang), ec, w.to_track_quat('Z', 'Y').to_euler(), (R * fac,) * 3, mm)
    # highlights (white clay dots), positioned relative to the gaze point (measured from ref)
    wx, wz = R * w.x, R * w.z
    for j, (relx, relz, rr) in enumerate(GLINT_REL[i]):
        ox = wx + relx; oz = wz + relz
        dy = -math.sqrt(max(R * R - ox * ox - oz * oz, 0.01))
        d = Vector((ox, dy, oz)).normalized()
        sph('glint%d_%d' % (i, j), ec + d * (R * 1.012), (rr, rr, 0.013), M_GLINT, orient(d))
    # bloodshot capillaries: thin wiggly red threads at the inner corner (+ one at the outer corner)
    rv = random.Random(70 + i)
    inner = 1.0 if ex < 0.0 else -1.0
    nvein = 2 + int(round(2.0 * REDNESS))
    vr = 0.0042 + 0.0030 * min(REDNESS, 2.0)
    for k in range(nvein):
        side = inner if k < nvein - 1 else -inner
        ang0 = (0.0 if side > 0 else math.pi) + side * rv.uniform(-0.75, 0.75) * (1 if side == inner else 0.45)
        r0 = R * rv.uniform(0.82, 0.90); r1 = R * rv.uniform(0.60, 0.64)
        wob = rv.uniform(0.05, 0.11) * rv.choice((-1, 1)); ph0 = rv.uniform(0, 6.28)
        vpts = []
        for j in range(11):
            t = j / 10.0
            rr_ = r0 + (r1 - r0) * t
            aa = ang0 + wob * math.sin(t * 4.2 + ph0)
            dx_ = rr_ * math.cos(aa); dz_ = rr_ * math.sin(aa) * 0.80 - 0.05 * R
            dy_ = -math.sqrt(max(R * R - dx_ * dx_ - dz_ * dz_, 0.01))
            vpts.append((ex + dx_, ey + dy_ - 0.004, ez + dz_))
        vs = smooth_pts(vpts, 22)
        tube('vein%d_%d' % (i, k), vs, vr, M_VEIN, res=3)
        if k % 2 == 0:
            b0 = vs[11]; p0 = Vector(b0)
            tep = 0.09 * rv.choice((-1, 1))
            aa = ang0 + tep; rr_ = r1 + 0.04 * R
            dx_ = rr_ * math.cos(aa); dz_ = rr_ * math.sin(aa) * 0.80 - 0.05 * R
            dy_ = -math.sqrt(max(R * R - dx_ * dx_ - dz_ * dz_, 0.01))
            tube('veinb%d_%d' % (i, k), smooth_pts([b0, tuple(p0 * 0.5 + Vector((ex + dx_, ey + dy_ - 0.004, ez + dz_)) * 0.5), (ex + dx_, ey + dy_ - 0.004, ez + dz_)], 8), vr * 0.75, M_VEIN, res=3)

# eyelid rim: purple heart-shaped line hugging the eyeballs (measured from the reference)
log('rims')
rim_px = [(135, 468), (137, 452), (142, 434), (150, 418), (162, 406), (176, 398), (192, 392), (210, 390),
          (228, 391), (244, 396), (258, 404), (270, 414), (280, 425), (287, 436), (290, 444),
          (294, 440), (302, 429), (314, 419), (328, 412), (344, 407), (362, 403), (380, 403),
          (397, 407), (412, 414), (424, 424), (432, 437), (436, 452), (437, 466)]
rim_pts = []
for (px, py) in rim_px:
    x, z = P(px, py, -0.88)
    z -= 0.015
    y = min(face_y(x, z) - 0.035, eye_front(x, z, 1.05) - 0.020)
    rim_pts.append((x, y, z))
rim_s = smooth_pts(rim_pts, 72)
tube('eyelid_rim', rim_s, 0.027, M_RIM, res=5)
sph('rim_l', rim_s[0], 0.027, M_RIM); sph('rim_r', rim_s[-1], 0.027, M_RIM)

# lower eye bags: soft pouch + lower-lid fold + thin pink crease + redness rim
def on_eye(x, z, yoff):
    yf = face_y(x, z) - 0.02
    ye = eye_front(x, z) - yoff
    return min(yf, ye)
folds = (([(164, 502), (180, 514), (200, 523), (224, 526), (246, 523), (262, 514), (272, 502)],
          [(168, 516), (186, 528), (208, 535), (232, 537), (254, 533), (268, 523)]),
         ([(318, 504), (332, 515), (350, 523), (372, 526), (392, 523), (406, 515), (414, 505)],
          [(324, 518), (340, 529), (360, 535), (382, 537), (400, 532), (412, 522)]))
for i, (upper, lower) in enumerate(folds):
    for j, arc in enumerate((upper, lower)):
        pts = []
        for (px, py) in arc:
            x, z = P(px, py, -0.70); pts.append((x, on_eye(x, z, 0.016 if j == 0 else 0.024), z))
        tube('eyebag%d_%d' % (i, j), smooth_pts(pts, 24), 0.028 if j == 0 else 0.014, M_BAG if j == 0 else M_BAG2, res=4)
# red rim of the lower eyelid (waterline between sclera and fold), grows with --redness
for i, (upper, lower) in enumerate(folds):
    pts = []
    for (px, py) in upper:
        x, z = P(px, py - 3, -0.70); pts.append((x, on_eye(x, z, 0.030), z))
    tube('lowlid%d' % i, smooth_pts(pts, 24), 0.0055 + 0.0055 * min(REDNESS, 2.0), M_BAGRED, res=3)
# crow's feet at the outer corners
for i, sgn in enumerate((-1, 1)):
    ex = -0.735 if sgn < 0 else 0.705
    for j, (dz, ln) in enumerate(((0.05, 0.10), (-0.01, 0.11), (-0.07, 0.09))):
        pts = []
        for k in range(6):
            t = k / 5.0
            x = ex + sgn * (0.02 + ln * t); z = 2.11 + dz - 0.04 * t * (1 if dz > 0 else -1)
            pts.append((x, face_y(x, z) - 0.012, z))
        tube('wink%d_%d' % (i, j), pts, 0.006, M_WRINK, res=2)
# tiny nose-bridge wrinkles
for j, (px, py, dx, dz) in enumerate(((298, 470, 0.05, 0.05), (300, 482, 0.06, 0.03), (296, 494, 0.05, 0.01))):
    x0, z0 = P(px, py)
    pts = []
    for k in range(6):
        t = k / 5.0
        x = x0 + dx * t; z = z0 + dz * t + 0.02 * math.sin(t * 3.0)
        pts.append((x, face_y(x, z) - 0.012, z))
    tube('bridge%d' % j, pts, 0.005, M_WRINK, res=2)

# eyebrows
for nm, bpx in (('browL', [(170, 368), (184, 355), (202, 346), (222, 342), (244, 347), (262, 362)]),
                ('browR', [(320, 380), (336, 369), (354, 358), (376, 354), (398, 357), (414, 366), (422, 378)])):
    pts = []
    for (px, py) in bpx:
        x, z = P(px, py, -0.62); pts.append((x, face_y(x, z) - 0.042, z))
    pts = smooth_pts(pts, 26)
    tube(nm, pts, 0.034, M_BROW, res=4)
    sph(nm + '_e0', pts[0], 0.031, M_BROW); sph(nm + '_e1', pts[-1], 0.031, M_BROW)

# nose (pink ball, ref centre px 301,540 r~26px)
nx, nz = 0.081, 1.818
sph('nose', (nx, face_y(nx, nz) - 0.088, nz), (0.152, 0.125, 0.140), M_NOSE)
# mouth: thin almond-shaped lip (ref px 255..338, py 581..588) with a darker crease
mx, mz = P(296, 584, -0.70)
sph('mouth', (mx, face_y(mx, mz) - 0.016, mz), (0.262, 0.032, 0.026), M_MOUTH)
mc = [(259, 585), (275, 584), (296, 584), (317, 584), (333, 585)]
tube('mouth_crease', smooth_pts([(P(px, py, -0.70)[0], face_y(P(px, py, -0.70)[0], P(px, py, -0.70)[1]) - 0.020, P(px, py, -0.70)[1]) for (px, py) in mc], 18), 0.006, M_MOUTHD, res=3)

# cheeks blush (rosy clay discs, ref L ~ (146,553), R ~ (420,517))
for nm, px, py, sx, sz in (('blushL', 161, 551, 0.140, 0.118), ('blushR', 403, 523, 0.132, 0.112)):
    x, z = P(px, py, -0.62)
    y = face_y(x, z, out=0.0)
    nrm = Vector(((x - HEAD_C.x) / HEAD_R.x ** 2, (y - HEAD_C.y) / HEAD_R.y ** 2, (z - HEAD_C.z) / HEAD_R.z ** 2)).normalized()
    sph(nm, (x, y + 0.004, z), (sx, sz, 0.022), M_BLUSH, orient(nrm))

# ---------------------------------------------------------------- hair
log('hair')
HAIR_C = Vector((0.07, 0.02, 3.14)); HAIR_R = Vector((1.00, 0.88, 0.36))
sph('hair_top', HAIR_C, HAIR_R, M_HAIR2)
def hair_y(x, z, out=0.0):
    return min(face_y(x, z), _ey(HAIR_C, HAIR_R, x, z)) - out
# wavy swag locks across the forehead (thick clay ropes + lumps)
locks = [
    ([(-0.86, 3.045), (-0.68, 2.97), (-0.50, 3.035), (-0.32, 2.96), (-0.12, 3.025), (0.08, 2.955), (0.28, 3.015), (0.46, 2.95), (0.64, 3.015), (0.82, 2.96), (0.93, 3.025)], 0.090, 0),
    ([(-0.80, 3.23), (-0.62, 3.15), (-0.42, 3.19), (-0.22, 3.13), (-0.02, 3.18), (0.18, 3.12), (0.38, 3.16), (0.58, 3.10), (0.76, 3.14), (0.90, 3.20)], 0.082, 1),
    ([(-0.62, 3.33), (-0.40, 3.28), (-0.18, 3.31), (0.06, 3.26), (0.30, 3.29), (0.52, 3.24), (0.70, 3.28)], 0.075, 0),
    ([(0.26, 2.975), (0.42, 2.945), (0.58, 2.97), (0.72, 2.945), (0.86, 2.975)], 0.082, 1),
    ([(0.66, 3.03), (0.78, 2.97), (0.875, 2.90), (0.92, 2.82)], 0.088, 0),
]
for li, (pts, rad, ci) in enumerate(locks):
    p3 = [(x, hair_y(x, z), z) for (x, z) in pts]
    sm = smooth_pts(p3, 44)
    tube('lock%d' % li, sm, rad, M_HAIR if ci == 0 else M_HAIR2, res=4)
    for k, (x, y, z) in enumerate(sm[::6]):
        sph('lockl%d_%d' % (li, k), (x, y - 0.008, z), (rad * 0.97, rad * 0.72, rad * 0.94), M_HAIR if (k + li) % 2 == 0 else M_HAIR2)
# side hair volume + hanging locks
for nm, sx, rad, pts in (('sideR', 0.95, 0.10, [(0.93, 3.06), (0.995, 2.90), (1.00, 2.75), (0.965, 2.64)]),
                         ('sideL', -0.90, 0.086, [(-0.88, 3.06), (-0.935, 2.90), (-0.93, 2.77), (-0.90, 2.68)])):
    sph(nm + '_vol', (sx, 0.06, 2.98), (0.17, 0.24, 0.30), M_HAIR2)
    p3 = [(x, -0.30 - 0.06 * (3.06 - z), z) for (x, z) in pts]
    sm = smooth_pts(p3, 24)
    tube(nm, sm, rad, M_HAIR2, res=4)
    for k, (x, y, z) in enumerate(sm[::3]):
        sph('%sl%d' % (nm, k), (x, y, z), (rad * 0.95, rad * 0.85, rad * 1.0), M_HAIR if k % 2 else M_HAIR2)

# ---------------------------------------------------------------- Santa hat
log('hat')
HAT_C = Vector((-0.02, 0.12, 3.35)); HAT_R = Vector((0.98, 0.92, 0.64))
sph('hat', HAT_C, HAT_R, M_HAT, rot=(math.radians(-3), math.radians(9), 0))
def hat_y(x, z, out=0.0):
    q = 1.0 - ((x - HAT_C.x) / HAT_R.x) ** 2 - ((z - HAT_C.z) / HAT_R.z) ** 2
    q = max(q, 0.03)
    return HAT_C.y - HAT_R.y * math.sqrt(q) - out
# gold star on the hat (px 327,218)
sx, sz = P(327, 218)
sy = hat_y(sx, sz)
sn = Vector(((sx - HAT_C.x) / HAT_R.x ** 2, (sy - HAT_C.y) / HAT_R.y ** 2, (sz - HAT_C.z) / HAT_R.z ** 2)).normalized()
st = add('hat_star', star_mesh(), Vector((sx, sy, sz)) + sn * 0.012, orient(sn), (0.125, 0.125, 0.28), M_GOLD)
st.rotation_euler.rotate_axis('Z', math.radians(8))
# pom-pom at the right top
for (ox, oy, oz, r) in ((0.62, 0.06, 3.84, 0.14), (0.52, 0.05, 3.87, 0.09), (0.71, 0.04, 3.89, 0.09), (0.66, 0.08, 3.77, 0.09)):
    sph('pompom', (ox, oy, oz), r, M_TRIM)
# white fluffy trim band (px path across the forehead)
trim_px = [(150, 300), (172, 286), (200, 275), (232, 266), (264, 261), (296, 262), (328, 268), (360, 274),
           (390, 282), (416, 292), (440, 304), (458, 318)]
tp = []
for (px, py) in trim_px:
    x, z = P(px, py)
    tp.append((x, hat_y(x, z, 0.012), z))
tp_d = smooth_pts(tp, 56)
tube('trim_roll', tp_d, 0.112, M_TRIM, res=5)
for k in range(0, 57, 2):
    p = tp_d[k]
    rr = 0.108 if (k // 2) % 2 == 0 else 0.090
    sph('trim_bump%d' % k, (p[0], p[1] - 0.026, p[2] + 0.006 * math.sin(k * 1.3)), (rr * 0.85, rr, rr * 1.12), M_TRIM, rot=(0.1, 0.3 * math.sin(k), 0))

# ---------------------------------------------------------------- body
log('body')
sph('torso', (0.085, 0.05, 0.80), (0.58, 0.46, 0.55), M_LIME)
sph('sleeveL', (-0.835, -0.30, 0.75), (0.10, 0.21, 0.27), M_LIME, rot=(0, math.radians(-14), 0))
sph('sleeveR', (0.875, -0.30, 0.77), (0.095, 0.20, 0.26), M_LIME, rot=(0, math.radians(14), 0))
for nm, sx in (('L', -0.845), ('R', 0.885)):
    add('snow' + nm, star_mesh(), (sx, -0.512, 0.84), (math.pi / 2, 0, 0), (0.052, 0.052, 0.12), M_TRIM)
sph('footL', (-0.365, -0.30, 0.115), (0.145, 0.160, 0.135), M_FEET)
sph('footR', (0.220, -0.30, 0.115), (0.145, 0.160, 0.135), M_FEET)

# ---------------------------------------------------------------- bowl of Olivier
log('bowl')
BX, BY = 0.073, -0.22
prof = [(0.0, 0.140), (0.19, 0.140), (0.34, 0.165), (0.48, 0.215), (0.60, 0.31), (0.695, 0.44), (0.752, 0.555),
        (0.785, 0.685), (0.800, 0.805), (0.795, 0.870), (0.745, 0.893), (0.700, 0.845), (0.0, 0.805)]
add('bowl', lathe_mesh('bowl_mesh', prof, seg=72), (BX, BY, 0.0), (0, 0, 0), (1, 1, 1), M_BOWL)
add('rim_gold', torus_mesh(72, 12, 1.0, 0.034), (BX, BY, 0.897), (0, 0, 0), (0.798, 0.798, 1.0), M_GOLD)
def bowl_r(z):
    for i in range(len(prof) - 1):
        (r0, z0), (r1, z1) = prof[i], prof[i + 1]
        if z0 <= z <= z1 and r1 >= r0 and (z1 - z0) > 1e-6:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
    return 0.82
# white ruffled lace band hanging under the gold rim: wide ribbon + scalloped lower edge + red dots
band_pts = []; scal_pts = []
for k in range(97):
    a = math.radians(-104 + 208 * k / 96.0)
    band_pts.append((BX + (bowl_r(0.828) + 0.010) * math.sin(a), BY - (bowl_r(0.828) + 0.010) * math.cos(a), 0.828 + 0.004 * math.cos(a * 30.0)))
    scal_pts.append((BX + (bowl_r(0.765) + 0.016) * math.sin(a), BY - (bowl_r(0.765) + 0.016) * math.cos(a), 0.760 + 0.020 * math.cos(a * 22.0)))
tube('lace_band', band_pts, 0.036, M_BOWLW, res=4)
tube('lace_wave', scal_pts, 0.020, M_BOWLW, res=4)
for k in range(23):
    a = math.radians(-90 + 180 * k / 22.0)
    rr = bowl_r(0.846) + 0.036
    sph('lace_dot%d' % k, (BX + rr * math.sin(a), BY - rr * math.cos(a), 0.846 + 0.006 * math.sin(k * 2.3)), (0.015, 0.015, 0.014), M_REDDOT)
# white stars in a neat row around the bowl
for i, (ang_deg, sr) in enumerate(((-64, 0.090), (-40, 0.078), (-17, 0.070), (5, 0.072), (28, 0.078), (52, 0.086), (74, 0.078))):
    a = math.radians(ang_deg)
    sz = 0.505 + 0.010 * math.cos(i * 1.7)
    rr = bowl_r(sz)
    dx = rr * math.sin(a); dy = -rr * math.cos(a)
    sx = BX + dx; yy = BY + dy - 0.008
    nrm = Vector((dx / rr, dy / rr, -0.20)).normalized()
    o = add('bowl_star%d' % i, star_mesh(), (sx, yy, sz), orient(nrm), (sr, sr, 0.10), M_BOWLW)
    o.rotation_euler.rotate_axis('Z', math.radians(-10 * ang_deg / 60.0 + 8 * (1 if i % 2 else -1)))

# salad mound (low, wide, colourful)
log('salad')
SC = Vector((BX, BY + 0.01, 0.893)); SR = Vector((0.84, 0.70, 0.56))
SCX, SCY = 0.84, 0.70
sph('salad_base', SC, SR, M_SALAD_BASE)
CUBE = claycube_mesh()
palette = [M_POTATO] * 26 + [M_WHITE] * 14 + [M_POTATO2] * 14 + [M_CARROT] * 16 + [M_HAM] * 16 + [M_CUC] * 16 + [M_EGG] * 10
rs = random.Random(5)
for k in range(262):
    ct = rs.uniform(math.cos(math.radians(88)), 1.0)
    th = math.acos(ct); ph = rs.uniform(0, 2 * math.pi)
    d = Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
    p = Vector((SC.x + SR.x * d.x * 1.0, SC.y + SR.y * d.y * 1.0, SC.z + SR.z * d.z))
    rd = math.hypot((p.x - BX) / SCX, (p.y - SC.y) / SCY)
    if rd > 1.0:
        p.x = BX + (p.x - BX) / rd; p.y = SC.y + (p.y - SC.y) / rd
    s = rs.uniform(0.088, 0.122)
    add('cube%d' % k, CUBE, p, (rs.uniform(0, 3.1), rs.uniform(0, 3.1), rs.uniform(0, 3.1)),
        (s, s * rs.uniform(0.85, 1.1), s * rs.uniform(0.72, 0.95)), rs.choice(palette))
for k in range(58):
    ct = rs.uniform(math.cos(math.radians(86)), 1.0)
    th = math.acos(ct); ph = rs.uniform(0, 2 * math.pi)
    d = Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
    p = Vector((SC.x + (SR.x + 0.012) * d.x, SC.y + (SR.y + 0.012) * d.y, SC.z + (SR.z + 0.015) * d.z))
    rd = math.hypot((p.x - BX) / (SCX + 0.01), (p.y - SC.y) / (SCY + 0.01))
    if rd > 1.0:
        p.x = BX + (p.x - BX) / rd; p.y = SC.y + (p.y - SC.y) / rd
    rr = rs.uniform(0.046, 0.062)
    sph('pea%d' % k, p, (rr, rr, rr * 0.9), M_PEA if k % 3 else M_PEA2)
for k in range(34):
    a0 = rs.uniform(0, 2 * math.pi); r0 = rs.uniform(0.0, 0.46)
    x0 = BX + r0 * math.cos(a0); y0 = BY + r0 * math.sin(a0) * 0.95
    ln = rs.uniform(0.16, 0.34); ang = rs.uniform(0, math.pi)
    pts = []
    for j in range(8):
        t = j / 7.0 - 0.5
        x = x0 + ln * t * math.cos(ang); y = SC.y + (y0 - SC.y) + ln * t * math.sin(ang) * 0.8
        rr = math.hypot((x - BX) / SCX, (y - SC.y) / SCY)
        if rr > 0.92: rr = 0.92
        zz = SC.z + SR.z * math.sqrt(max(0.05, 1 - rr ** 2)) + 0.070 + 0.015 * math.sin(t * 9 + k)
        pts.append((x, y, zz))
    tube('dill%d' % k, pts, 0.018, M_DILL, res=2)
for k in range(12):
    a0 = rs.uniform(0, 2 * math.pi); r0 = rs.uniform(0.0, 0.34)
    ang = rs.uniform(0, math.pi); L = rs.uniform(0.24, 0.42)
    px_ = BX + r0 * math.cos(a0); py_ = SC.y + r0 * 0.85 * math.sin(a0)
    rr_ = min(0.90, math.hypot((px_ - BX) / SCX, (py_ - SC.y) / SCY))
    zz_ = SC.z + SR.z * math.sqrt(max(0.05, 1 - rr_ * rr_)) + 0.080
    sph('pod%d' % k, (px_, py_, zz_), (L * 0.5, 0.024, 0.019), M_POD, rot=(rs.uniform(-0.2, 0.2), rs.uniform(-0.15, 0.15), ang))

# ================================================================== VERANDA
log('veranda')
WY = 7.2
def wbox(name, x0, x1, z0, z1, y0, y1, mm):
    return box(name, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), mm)
# floor planks (veranda)
plank_w = 0.62
y = -3.47; k = 0
wbox('floor_under', -7, 7, -0.14, -0.025, -3.6, WY + 0.3, mat('floor_dark', '#0c0707', rough=0.85))
while y < WY - 0.05:
    y1 = min(y + plank_w, WY)
    wbox('plank%d' % k, -6.5, 6.5, -0.065, 0.0, y + 0.010, y1 - 0.010, M_FLOOR)
    k += 1; y = y1
# room floor
wbox('room_floor', -5.5, 2.06, -0.06, 0.004, WY, 12.0, M_FLOOR_ROOM)
wbox('room_floor_r', 2.06, 5.5, -0.06, 0.004, WY, 12.0, wood('floor_room_r', '#7a4226', '#4f2614', rough=0.6, scale=3.0, axis='X', bump=0.15))
# interior walls
wbox('backwall', -5.0, 2.10, 0.0, 6.6, 11.6, 11.85, M_BACKWALL)
for i in range(13):
    xb = -4.6 + i * 0.55
    if -4.9 < xb < 2.05:
        wbox('batten%d' % i, xb - 0.035, xb + 0.035, 0.0, 6.6, 11.53, 11.6, M_BATTEN)
wbox('rail', -5.0, 2.10, 2.55, 2.65, 11.5, 11.6, M_BATTEN)
wbox('room_wall_l', -5.2, -5.0, 0.0, 6.6, WY, 11.8, M_BACKWALL)
wbox('room_ceil', -5.5, 2.15, 6.55, 6.7, 7.46, 12.0, clay('room_ceil', '#7a4a2e', rough=0.6, bump=0.1, var=0.05))
wbox('backwall_r', 2.06, 5.5, 0.0, 7.6, 11.0, 11.25, M_DARKWOOD)
wbox('room_ceil_r', 2.06, 5.5, 6.5, 6.7, 7.46, 11.2, M_DARKWOOD)
# dark shelves behind the girl (seen in the gaps around her)
wbox('shelf_r1', 2.25, 2.72, 2.95, 3.5, 9.9, 10.4, M_SHELF)
wbox('shelf_r2', 3.55, 3.95, 2.6, 3.6, 9.9, 10.4, M_SHELF)
wbox('shelf_r3', 2.6, 3.0, 4.0, 4.9, 10.2, 10.5, clay('teal_mid', '#1a4c46', rough=0.6, bump=0.2, var=0.06))

# window wall (front face y=7.05, thickness to 7.33)
Y0, Y1 = 7.05, 7.33
wbox('top_beam', -4.5, 4.7, 6.725, 7.155, Y0 - 0.03, Y1 + 0.02, M_FRAME)
wbox('mid_beam', -4.5, 4.7, 5.74, 5.90, Y0 - 0.02, Y1 + 0.02, M_FRAME)
wbox('red_band', -4.5, 4.7, 7.155, 7.348, Y0 - 0.02, Y0 + 0.34, M_REDBEAM)
wbox('upper_wall', -4.7, 4.9, 7.348, 9.6, Y0 + 0.02, Y0 + 0.30, M_UPPERWALL)
wbox('transom_dark', -4.5, 4.7, 5.90, 6.725, 7.10, 7.22, M_DARKMAROON)
# posts
wbox('postA', -2.72, -2.14, 0.0, 7.03, Y0, Y1, M_FRAME)
wbox('postB', 1.51, 2.05, 0.0, 7.03, Y0 - 0.01, Y1, M_FRAME)
wbox('postL', -4.6, -4.25, 0.0, 7.03, Y0, Y1, M_FRAME)
wbox('postR', 4.45, 4.80, 0.0, 7.03, Y0, Y1, M_FRAME)
# gold strips on the outer parts of the posts
wbox('goldA', -2.645, -2.50, 0.0, 7.03, Y0 - 0.028, Y0 + 0.01, M_GOLDTRIM)
wbox('goldB', 1.82, 2.005, 0.0, 7.03, Y0 - 0.028, Y0 + 0.01, M_GOLDTRIM)
# sills
wbox('sillL', -4.25, -2.73, 1.35, 1.90, 6.82, 7.45, M_FRAME)
wbox('sillR', 2.06, 4.45, 1.33, 1.96, 6.82, 7.45, M_FRAME)
# teal wainscot below sills
wbox('tealL', -4.25, -2.73, 0.0, 1.35, 7.02, 7.42, M_TEAL)
wbox('tealR', 2.06, 4.45, 0.0, 1.33, 7.02, 7.42, M_TEAL)
for i in range(7):
    xx = 2.10 + i * 0.38
    if xx < 4.4:
        wbox('tealR_g%d' % i, xx - 0.016, xx + 0.016, 0.0, 1.33, 6.995, 7.02, M_TEAL_D)
for i in range(4):
    xx = -4.2 + i * 0.38
    wbox('tealL_g%d' % i, xx - 0.016, xx + 0.016, 0.0, 1.35, 6.995, 7.02, M_TEAL_D)
# wooden lining around the central opening (depth)
wbox('inner_top', -2.14, 1.51, 5.70, 5.77, Y1, 7.95, M_BATTEN)
wbox('inner_sideL', -2.20, -2.13, 0.0, 5.77, Y1, 7.95, M_BATTEN)
wbox('inner_sideR', 1.50, 1.57, 0.0, 5.77, Y1, 7.95, M_BATTEN)

# ---------------------------------------------------------------- interior: tree, gifts
log('tree')
TX, TY = -2.98, 9.30
add('trunk', cone_mesh(0.0, 24), (TX, TY, 0.0), (0, 0, 0), (0.22, 0.22, 2.6), clay('trunk', '#5a3418', rough=0.6, bump=0.2, var=0.08))
layers = [(1.62, 1.95, 3.15), (1.44, 2.80, 3.95), (1.22, 3.65, 4.65), (0.94, 4.35, 5.25), (0.62, 4.9, 5.85)]
for i, (r, z0, z1) in enumerate(layers):
    add('tree_l%d' % i, cone_mesh(0.0, 36), (TX, TY, z0), (0, 0, i * 0.4), (r, r, z1 - z0), M_TREE if i % 2 == 0 else M_TREE2)
rt = random.Random(11)
for k in range(70):
    li = rt.randrange(len(layers)); r, z0, z1 = layers[li]
    tt = rt.uniform(0.1, 0.9)
    zz = z0 + (z1 - z0) * tt
    rr = r * (1.0 - 0.93 * tt) * 0.97
    ang = rt.uniform(-1.2, 1.3)
    px_ = TX + rr * math.sin(ang)
    py_ = TY - rr * math.cos(ang) - 0.03
    if k % 3 == 2:
        sph('tlight%d' % k, (px_, py_, zz), 0.06, bulb_mat('#ffdc94', 15))
    else:
        mm = (M_ORNA_RED, M_ORNA_RED, M_ORNA_WHITE, M_ORNA_RED, M_ORNA_GREEN)[k % 5]
        sph('torn%d' % k, (px_, py_, zz), rt.uniform(0.15, 0.21), mm)
add('tree_star', star_mesh(), (TX, TY, 5.95), (math.pi / 2, 0, 0), (0.24, 0.24, 0.3), mat('star_gold', '#ffcf4a', rough=0.3, metal=0.6, emit='#ffc23a', es=3.5))
def gift(name, c, size, mm, ribbon=True):
    box(name, (c[0], c[1], c[2] + size[2] / 2), size, mm)
    if ribbon:
        box(name + '_rb1', (c[0], c[1], c[2] + size[2] / 2), (size[0] * 0.15, size[1] * 1.035, size[2] * 1.02), M_RIBBON)
        box(name + '_rb2', (c[0], c[1], c[2] + size[2] / 2), (size[0] * 1.035, size[1] * 0.15, size[2] * 1.02), M_RIBBON)
gift('gift_p', (-1.72, 8.85, 0.0), (0.62, 0.54, 1.08), M_GIFT_P)
gift('gift_g', (-2.10, 8.95, 0.0), (0.50, 0.44, 0.86), M_GIFT_G)
gift('gift_g2', (-1.88, 8.45, 0.0), (0.38, 0.36, 0.48), M_GIFT_G, ribbon=True)
gift('gift_o', (-1.32, 8.55, 0.0), (0.34, 0.30, 0.40), M_GIFT_O, ribbon=False)

# ---------------------------------------------------------------- little girl in the right window
log('girl')
GX, GY, GZ = 2.77, 8.10, 2.82
GH = Vector((GX, GY, GZ)); GR = Vector((0.62, 0.56, 0.55))
sph('g_head', GH, GR, M_SKIN2)
def gface_y(x, z, out=0.0):
    q = 1.0 - ((x - GX) / GR.x) ** 2 - ((z - GZ) / GR.z) ** 2
    return GY - GR.y * math.sqrt(max(q, 0.02)) - out
for i, (ex, ez) in enumerate(((2.55, 3.02), (3.15, 3.055))):
    R = 0.200
    ey = gface_y(ex, ez) + 0.06
    ec = Vector((ex, ey, ez))
    sph('g_eye%d' % i, ec, R, M_EYE)
    w = Vector((-0.10, -1.0, -0.03)).normalized()
    for nm, rad, mm, fac in (('g_id%d' % i, 0.162, M_GIRL_IRIS, 1.012), ('g_ip%d' % i, 0.100, M_GIRL_PUP, 1.040)):
        ang = math.degrees(math.asin(min(1.0, rad / R)))
        add(nm, cap_mesh2(ang), ec, w.to_track_quat('Z', 'Y').to_euler(), (R * fac,) * 3, mm)
    for j, (ox, oz, rr) in enumerate(((-0.036, 0.060, 0.046), (0.048, -0.042, 0.021))):
        dy = -math.sqrt(max(R * R - ox * ox - oz * oz, 0.01))
        d = Vector((ox, dy, oz)).normalized()
        sph('g_glint%d_%d' % (i, j), ec + d * (R * 1.012), (rr, rr, 0.010), M_GLINT, orient(d))
    # brows
    pts = []
    for k in range(7):
        t = k / 6.0
        bx = ex - 0.085 + 0.17 * t; bz = ez + 0.185 + 0.025 * math.sin(t * math.pi) - 0.015 * (t - 0.5)
        pts.append((bx, gface_y(bx, bz) - 0.018, bz))
    tube('g_brow%d' % i, smooth_pts(pts, 14), 0.014, M_BROW, res=3)
# nose + smile + blush
sph('g_nose', (2.92, gface_y(2.92, 2.78) - 0.055, 2.78), (0.070, 0.070, 0.062), M_NOSE)
smp = [(2.72, 2.695), (2.78, 2.665), (2.86, 2.655), (2.94, 2.66), (3.00, 2.675), (3.06, 2.70)]
tube('g_smile', smooth_pts([(x, gface_y(x, z) - 0.015, z) for (x, z) in smp], 18), 0.016, M_MOUTH, res=4)
for nm, bx, bz in (('g_blushL', 2.34, 2.83), ('g_blushR', 3.16, 2.80)):
    x = bx; z = bz; y = gface_y(x, z, out=-0.02)
    nrm = Vector(((x - GX) / GR.x ** 2, (y - GY) / GR.y ** 2, (z - GZ) / GR.z ** 2)).normalized()
    sph(nm, (x, y, z), (0.075, 0.03, 0.055), M_BLUSH, orient(nrm))
# orange curls: cap + fringe roll + side curls
rsg = random.Random(21)
curl_cols = (M_GIRLHAIR, M_GIRLHAIR2, M_GIRLHAIR3)
HC = Vector((GX, GY + 0.04, 3.24)); HR = Vector((0.66, 0.60, 0.40))
sph('g_hair_cap', HC, HR, M_GIRLHAIR)
for k in range(48):
    ph = rsg.uniform(0, 2 * math.pi); ct = rsg.uniform(0.15, 1.0)
    st = math.sqrt(1 - ct * ct)
    d = Vector((st * math.cos(ph), st * math.sin(ph) * 0.9, ct))
    if d.y < -0.25 and d.z < 0.55:
        continue
    p = HC + Vector((d.x * HR.x, d.y * HR.y, d.z * HR.z))
    rr = rsg.uniform(0.115, 0.155)
    sph('g_curl%d' % k, p, (rr, rr, rr * 0.95), curl_cols[k % 3])
for k in range(12):
    t = k / 11.0
    bx = 2.13 + 1.24 * t
    bz = 3.40 + 0.03 * math.sin(t * 9.0) - 0.06 * abs(t - 0.5)
    by = gface_y(bx, min(bz, 3.30)) - 0.015
    rr = 0.135 + 0.02 * math.sin(k * 1.9)
    sph('g_fr%d' % k, (bx, by, bz), (rr, rr, rr * 0.95), curl_cols[(k + 1) % 3])
for k in range(7):
    t = (k + 0.5) / 7.0
    bx = 2.28 + 0.98 * t
    bz = 3.30 + 0.025 * math.sin(t * 7.0) - 0.03 * abs(t - 0.5)
    by = gface_y(bx, 3.22) - 0.025
    sph('g_fr2_%d' % k, (bx, by, bz), (0.115, 0.115, 0.10), curl_cols[(k + 2) % 3])
for k in range(5):
    sph('g_sl%d' % k, (2.13 - 0.02 * k, 8.12 + 0.03 * k, 3.12 - 0.13 * k), 0.125, curl_cols[k % 3])
    sph('g_sr%d' % k, (3.40 + 0.015 * k, 8.14 + 0.03 * k, 3.20 - 0.12 * k), 0.12, curl_cols[(k + 2) % 3])
# gold star hair clip
add('g_hair_star', star_mesh(), (2.72, 7.54, 3.60), (math.pi / 2, 0, 0), (0.065, 0.065, 0.3), M_GOLD)
# red pointed hat tilted left with white base trim, cream pom tail and gold bell
hbt = Vector((2.66, 7.96, 3.80)); hrot = (math.radians(-4), math.radians(-20), 0)
add('g_hat', cone_mesh(0.0, 36), hbt, hrot, (0.36, 0.36, 0.52), M_GIRLHAT)
add('g_trim', torus_mesh(40, 12, 1.0, 0.15), hbt + Vector((0.0, 0.0, -0.03)), hrot, (0.34, 0.34, 0.55), M_TRIM)
for (ox, oy, oz, r) in ((3.02, 8.14, 4.14, 0.22), (3.22, 8.18, 4.02, 0.18), (3.26, 8.20, 3.82, 0.16), (2.88, 8.10, 4.26, 0.15)):
    sph('g_pom', (ox, oy, oz), r, M_TRIM)
sph('g_bell', (2.44, 7.94, 4.38), 0.058, M_GOLD)
# body (mustard-yellow clay outfit) + raised hand + chest star
sph('g_body', (2.82, 8.20, 2.10), (0.56, 0.44, 0.44), M_YELLOW)
sph('g_armL', (2.27, 7.95, 2.42), (0.11, 0.115, 0.20), M_YELLOW, rot=(0, math.radians(-18), 0))
sph('g_handL', (2.18, 7.72, 2.66), 0.105, M_SKIN2)
add('g_chest_star', star_mesh(), (2.84, 7.74, 2.22), (math.pi / 2, 0, 0), (0.090, 0.090, 0.25), M_GOLD)
# glowing star + little tree behind her
add('g_minitree', cone_mesh(0.0, 24), (2.90, 8.95, 4.05), (0, 0, 0), (0.28, 0.28, 0.68), M_TREE2)
add('g_ministar', star_mesh(), (2.80, 8.60, 4.75), (math.pi / 2, 0, 0), (0.16, 0.16, 0.3), mat('ministar', '#fff0c0', rough=0.3, emit='#ffe2a0', es=9.0))

# ---------------------------------------------------------------- garland
log('garland')
GY_ = 6.86
def wp(px, py):
    return ((px - 288.0) / 92.94, GY_, 1.99 + (512.0 - py) / 92.94)
wire_ctrl = [wp(-30, 26), wp(75, 2), wp(150, 27), wp(220, 2), wp(325, 29), wp(435, 2), wp(560, 42), wp(610, 30)]
wire_pts = smooth_pts(wire_ctrl, 160)
tube('wire', wire_pts, 0.016, M_WIRE, res=4)
# bulbs hung every ~0.33 world units along the wire
bulb_cols = ['#f2d9a8', '#dbe9f5', '#ee9fb8', '#f2d9a8', '#dbe9f5', '#ee9fb8', '#f2d9a8', '#ee9fb8']
bulb_mats = [bulb_mat(c, 3.6) for c in bulb_cols]
acc = 0.0; nxt = 0.180; bcount = 0
for k in range(1, len(wire_pts)):
    x0, _, z0 = wire_pts[k - 1]; x1, _, z1 = wire_pts[k]
    seg = math.hypot(x1 - x0, z1 - z0)
    while nxt <= acc + seg:
        t = (nxt - acc) / max(seg, 1e-6)
        x = x0 + (x1 - x0) * t; z = z0 + (z1 - z0) * t
        mm = bulb_mats[bcount % len(bulb_mats)]
        sph('bulb%d' % bcount, (x, GY_ - 0.07, z - 0.118), (0.076, 0.070, 0.112), mm)
        sph('bulbcap%d' % bcount, (x, GY_ - 0.07, z - 0.014), (0.034, 0.034, 0.030), mat('bulbcap', '#e8dcc0', rough=0.5))
        bcount += 1; nxt += 0.33
    acc += seg
# fluffy dark-pine clusters with baubles ONLY at the corners (ref px 0..75 and 430..576)
rs4 = random.Random(404)
clumps = [(-2.80, 7.22, 0.13), (-2.98, 7.12, 0.15), (-3.18, 7.22, 0.14), (-3.36, 7.10, 0.15), (-3.55, 7.22, 0.14), (-2.66, 7.06, 0.11),
          (2.02, 7.14, 0.14), (2.20, 6.98, 0.16), (2.42, 7.12, 0.14), (2.66, 7.00, 0.13), (2.90, 7.14, 0.15), (3.14, 7.04, 0.15), (3.36, 7.16, 0.14)]
for ci, (cx, cz, cr) in enumerate(clumps):
    sph('clump%d' % ci, (cx, GY_ + 0.02, cz), (cr, cr * 0.8, cr * 0.95), M_PINE if ci % 3 else M_PINE2, rot=(rs4.uniform(0, 3), rs4.uniform(0, 3), rs4.uniform(0, 3)))
    for k in range(6):
        rr = rs4.uniform(0.055, 0.090)
        sph('tuft%d_%d' % (ci, k), (cx + rs4.uniform(-cr, cr), GY_ - rs4.uniform(0.08, 0.20), cz + rs4.uniform(-cr, cr) * 0.9), (rr, rr, rr * 1.1),
            M_PINE2 if k % 2 else M_PINE, rot=(rs4.uniform(0, 3), rs4.uniform(0, 3), rs4.uniform(0, 3)))
for nm, gx, gz, r, mm in (('cbaub_pL', -2.76, 7.24, 0.080, M_ORNA_PINK), ('cbaub_gL', -2.96, 7.13, 0.095, M_GOLD),
                          ('cbaub_pR', 2.12, 7.13, 0.095, M_ORNA_PINK), ('cbaub_rR', 2.42, 7.03, 0.100, M_ORNA_RED),
                          ('cbaub_gR', 2.72, 7.00, 0.070, M_GOLD), ('cbaub_wL', -3.42, 7.08, 0.075, M_ORNA_WHITE)):
    sph(nm, (gx, GY_ - 0.16, gz), r, mm)
# gold bauble hanging on the right post
tube('thread_gold', [(1.93, 6.98, 5.76), (1.93, 6.98, 3.42)], 0.010, mat('thread', '#caa25a', rough=0.5))
sph('hang_gold', (1.93, 6.98, 3.30), 0.12, M_GOLD)

# ---------------------------------------------------------------- snow
log('snow')
rs3 = random.Random(99)
for k in range(48):
    x = rs3.uniform(-1.65, 1.65); y = rs3.uniform(-3.0, 6.2); z = rs3.uniform(0.3, 4.8)
    rr = rs3.uniform(0.007, 0.016)
    sph('snow%d' % k, (x, y, z), rr, M_SNOW)

# ---------------------------------------------------------------- lights
log('lights')
def area(name, loc, target, energy, size, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, 'AREA'); ld.energy = energy; ld.size = size; ld.color = color
    try: ld.shape = 'DISK'
    except Exception: pass
    o = bpy.data.objects.new(name, ld); sc.collection.objects.link(o)
    o.location = loc
    d = Vector(target) - Vector(loc)
    o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return o
def point(name, loc, energy, color, radius=0.2):
    ld = bpy.data.lights.new(name, 'POINT'); ld.energy = energy; ld.color = color; ld.shadow_soft_size = radius
    o = bpy.data.objects.new(name, ld); sc.collection.objects.link(o); o.location = loc
    return o
area('key', (-3.2, -5.2, 5.8), (0.08, 0.0, 2.0), 1150.0, 5.0, (1.0, 0.92, 0.86))
area('fill', (3.8, -4.6, 2.8), (0.1, 0.0, 1.7), 320.0, 4.0, (1.0, 0.93, 0.94))
area('rimR', (2.7, 1.2, 3.2), (0.9, 0.0, 2.2), 190.0, 1.6, (1.0, 0.72, 0.45))
area('rim', (0.8, 1.6, 6.4), (0.08, 0.0, 2.4), 360.0, 3.0, (1.0, 0.88, 0.76))
area('front_low', (0.1, -5.5, 0.5), (0.1, -0.7, 0.9), 95.0, 3.0, (1.0, 0.90, 0.82))
area('back_l', (-1.6, 1.1, 4.6), (-0.3, 0.0, 2.6), 140.0, 2.0, (1.0, 0.88, 0.80))
point('room_light', (-1.5, 9.3, 4.3), 640.0, (1.0, 0.70, 0.42), 0.35)
point('room_light2', (-2.3, 8.8, 1.5), 160.0, (1.0, 0.68, 0.38), 0.3)
point('room_light3', (0.4, 9.8, 2.8), 320.0, (1.0, 0.72, 0.45), 0.3)
point('room_light4', (-0.6, 10.6, 4.6), 320.0, (1.0, 0.72, 0.46), 0.35)
point('girl_light', (2.55, 7.45, 3.35), 78.0, (1.0, 0.82, 0.62), 0.22)
point('girl_light2', (2.45, 6.9, 2.7), 18.0, (1.0, 0.85, 0.7), 0.22)
point('garland_glow', (0.0, 6.2, 7.0), 60.0, (1.0, 0.72, 0.55), 0.5)
point('garland_glow2', (-2.5, 6.2, 7.0), 55.0, (1.0, 0.72, 0.55), 0.5)
point('garland_glow3', (2.5, 6.2, 7.0), 55.0, (1.0, 0.72, 0.55), 0.5)

# ---------------------------------------------------------------- colour management + render
try:
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Punchy'
except Exception as e:
    log('view settings: %s' % e)
sc.view_settings.exposure = args.exposure
log('render %dx%d samples=%d objects=%d' % (W, H, args.samples, len(sc.collection.objects)))
bpy.ops.render.render(write_still=True)
log('done -> %s' % args.out)
