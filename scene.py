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
def vary_tube(name, pts, material, cyclic=False, res=5):
    """Smooth clay sausage with per-point radius: pts = [(x, y, z, r), ...] (Blender curve bevel)."""
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'
    cu.bevel_depth = 1.0; cu.bevel_resolution = res; cu.use_fill_caps = True
    sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        sp.points[i].co = (p[0], p[1], p[2], 1.0); sp.points[i].radius = p[3]
    sp.use_cyclic_u = cyclic
    o = bpy.data.objects.new(name, cu); sc.collection.objects.link(o)
    cu.materials.append(material)
    # round caps
    for p in (pts[0], pts[-1]):
        sph(name + '_c%d' % (0 if p is pts[0] else 1), p[:3], p[3], material)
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
M_EYE = mat('eyewhite', '#e3dfe9', rough=0.06, coat=1.0, coat_r=0.015, spec=0.6)
M_IRIS_D = mat('iris_dark', '#122c0c', rough=0.45, spec=0.35)
M_IRIS_B = mat('iris_bright', '#86b93c', rough=0.45, spec=0.35)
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
M_BROW = clay('brow', '#7e4628', rough=0.46, sss=0.03, bump=0.35, scale=10.0, var=0.06, spec=0.42)
M_GIRLBROW = clay('girl_brow', '#9a4a2c', rough=0.5, sss=0.03, bump=0.25, scale=10.0, var=0.05)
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
M_GIRLHAIR = clay('girlhair', '#c8392f', rough=0.44, sss=0.04, bump=0.5, scale=12.0, var=0.08)
M_GIRLHAIR2 = clay('girlhair2', '#b62c2d', rough=0.44, sss=0.04, bump=0.5, scale=12.0, var=0.08)
M_GIRLHAIR3 = clay('girlhair3', '#d8523f', rough=0.44, sss=0.04, bump=0.5, scale=12.0, var=0.08)
M_GIRLHAT = clay('girlhat', '#d21f36', rough=0.40, sss=0.05, bump=0.3, scale=9.0, var=0.06)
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
# Big glossy clay eyeballs (asymmetric like the sculpt: the screen-left one is wider).
# (ex, ey, ez, Rx, Ry, Rz) -- fitted numerically so the visible white matches the reference px
EYES = [(-0.346, -0.760, 2.258, 0.385, 0.340, 0.335),
        ( 0.372, -0.750, 2.225, 0.320, 0.320, 0.320)]
# iris centre offset (world x, z) from the eyeball centre and outer iris radius (measured from ref)
IRIS_OFF = [(0.041, -0.105), (0.083, -0.108)]
IRIS_R = [0.176, 0.168]
GLINT_OFF = [(-0.030, 0.049), (-0.007, 0.044)]   # ONE big white glint on the pupil (upper-left)
GLINT_R = 0.029
M_EYE_PLAIN = mat('eyewhite_plain', '#e4e0ea', rough=0.06, coat=1.0, coat_r=0.015, spec=0.6)

def sclera_mat(name, wloc, sgn):
    """Wet glossy eyeball: mostly clean off-white clay with only a soft rose tint bleeding in
    from the periphery/corners plus a few faint marbled capillaries near the canthi (the whole
    thing scales with --redness: at the default it is barely there, at 1.5+ it turns bloodshot)."""
    if name in _MATS: return _MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes.get('Principled BSDF')
    b.inputs['Roughness'].default_value = 0.05
    try:
        b.inputs['Coat Weight'].default_value = 1.0; b.inputs['Coat Roughness'].default_value = 0.02
        b.inputs['Specular IOR Level'].default_value = 0.55
    except Exception: pass
    obj = nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    def mth(op, a, b_=None, clamp=False):
        n = nt.nodes.new('ShaderNodeMath'); n.operation = op; n.use_clamp = clamp
        for idx, v in enumerate((a, b_)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[idx].default_value = v
            else: nt.links.new(v, n.inputs[idx])
        return n.outputs[0]
    def vdot(vec):
        n = nt.nodes.new('ShaderNodeVectorMath'); n.operation = 'DOT_PRODUCT'
        n.inputs[1].default_value = vec; nt.links.new(obj, n.inputs[0]); return n.outputs['Value']
    def smooth(v, a, b_):
        n = nt.nodes.new('ShaderNodeMapRange'); n.interpolation_type = 'SMOOTHSTEP'
        n.inputs['From Min'].default_value = a; n.inputs['From Max'].default_value = b_
        n.inputs['To Min'].default_value = 0.0; n.inputs['To Max'].default_value = 1.0
        nt.links.new(v, n.inputs['Value']); return n.outputs[0]
    def fnoise(scale, detail, rough, dist):
        n = nt.nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail
        try:
            n.inputs['Roughness'].default_value = rough; n.inputs['Distortion'].default_value = dist
        except Exception: pass
        nt.links.new(obj, n.inputs['Vector']); return n.outputs['Fac']
    Rr = min(REDNESS, 2.2)
    dotg = vdot(wloc)
    r = mth('SQRT', mth('SUBTRACT', 1.0, mth('MULTIPLY', dotg, dotg), clamp=True), clamp=True)
    # radial rose wash creeping in from the limbus (mostly at the very edge)
    per = smooth(r, 0.80 - 0.07 * Rr, 0.97)
    # corners of the eye (inner + outer canthus, slightly below the horizontal axis)
    lat = mth('ABSOLUTE', vdot((sgn * 0.95, 0.0, -0.30)))
    cor = mth('MULTIPLY', smooth(lat, 0.68 - 0.10 * Rr, 0.990), smooth(r, 0.56, 0.86))
    reg = mth('ADD', mth('MULTIPLY', per, 0.55, clamp=True), mth('MULTIPLY', cor, 0.90, clamp=True), clamp=True)
    # faint capillary filigree = iso-contour lines of a gently distorted noise
    n1 = fnoise(3.6, 6.0, 0.60, 1.15)
    ramp = nt.nodes.new('ShaderNodeValToRGB'); cr = ramp.color_ramp
    cr.elements[0].position = 0.470; cr.elements[0].color = (0, 0, 0, 1)
    cr.elements[1].position = 0.497; cr.elements[1].color = (1, 1, 1, 1)
    ee = cr.elements.new(0.515); ee.color = (1, 1, 1, 1)
    ee = cr.elements.new(0.542); ee.color = (0, 0, 0, 1)
    nt.links.new(n1, ramp.inputs['Fac'])
    lines = ramp.outputs['Color']
    n2 = fnoise(2.4, 3.0, 0.55, 0.35)
    wash = smooth(n2, 0.36, 0.70)
    washv = mth('MULTIPLY', mth('MULTIPLY', reg, mth('ADD', 0.30, mth('MULTIPLY', wash, 0.55), clamp=True), clamp=True), 0.50 + 0.34 * Rr, clamp=True)
    vein = mth('MULTIPLY', mth('MULTIPLY', reg, lines, clamp=True), 0.34 + 0.45 * Rr, clamp=True)
    tot = mth('ADD', washv, vein, clamp=True)
    cr2 = nt.nodes.new('ShaderNodeValToRGB'); c2 = cr2.color_ramp
    c2.elements[0].position = 0.0; c2.elements[0].color = hx('#e2e0e9')
    c2.elements[1].position = 1.0; c2.elements[1].color = hx('#b9636f')
    e = c2.elements.new(0.28); e.color = hx('#d8c5cb')
    e = c2.elements.new(0.60); e.color = hx('#cb9da7')
    nt.links.new(tot, cr2.inputs['Fac'])
    nt.links.new(cr2.outputs['Color'], b.inputs['Base Color'])
    _MATS[name] = m
    return m

def eye_surf(i, s, phi_deg, out=0.0):
    """Point on eyeball i on radial fraction s of its silhouette ellipse (angle phi: 0=+x, 90=up),
    pushed outward by `out` along the ellipse normal."""
    ex, ey, ez, Rx, Ry, Rz = EYES[i]
    a = math.radians(phi_deg)
    yl = -math.sqrt(max(1.0 - s * s, 0.0))
    nx, nz = math.cos(a) / Rx, math.sin(a) / Rz
    nl = math.hypot(nx, nz)
    return (ex + Rx * s * math.cos(a) + out * nx / nl, ey + Ry * yl, ez + Rz * s * math.sin(a) + out * nz / nl)

log('eyes')
for i, (ex, ey, ez, Rx, Ry, Rz) in enumerate(EYES):
    ec = Vector((ex, ey, ez))
    gx, gz = IRIS_OFF[i]
    u = Vector((gx / Rx, 0.0, gz / Rz)); u.y = -math.sqrt(max(1.0 - u.length_squared, 0.01)); u.normalize()
    wloc = (u.x, u.y, u.z)
    sph('eyeball%d' % i, ec, (Rx, Ry, Rz), sclera_mat('sclera%d' % i, wloc, -1.0 if ex < 0 else 1.0))
    Ps = ec + Vector((Rx * u.x, Ry * u.y, Rz * u.z))
    Ns = Vector((u.x / Rx, u.y / Ry, u.z / Rz)).normalized()
    rs = IRIS_R[i] / 0.176
    # concentric clay lenses: thin dark limbal ring, bright green iris, huge glossy black pupil
    for nm, rr, th, off, mm in (('irisd%d' % i, 0.195 * rs, 0.046, -0.006, M_IRIS_D),
                                ('irisb%d' % i, 0.175 * rs, 0.050, 0.000, M_IRIS_B),
                                ('pup%d' % i, 0.128 * rs, 0.056, 0.004, M_PUPIL)):
        sph(nm, Ps + Ns * off, (rr, rr, th), mm, orient(Ns))
    # ONE big white glint, upper-left on the pupil (as in the reference)
    gx0, gz0 = GLINT_OFF[i]
    sph('glint%d' % i, Ps + Vector((gx0, 0.0, gz0)) + Ns * 0.055, (GLINT_R * rs, GLINT_R * rs, 0.014), M_GLINT, orient(Ns))

# ---------------------------------------------------------------- brows: thick caramel clay sausages (measured px)
log('brows')
brow_ctrl = [([(163, 369), (178, 359), (197, 352), (220, 351), (241, 357), (257, 370)], 0.037),
             ([(323, 382), (342, 371), (365, 364), (391, 365), (409, 373), (417, 381)], 0.033)]
for bi, (bpx, br) in enumerate(brow_ctrl):
    pts = []
    for (px, py) in bpx:
        x = (px - 288.0) / 193.47; z = 1.99 + (512.0 - py) / 193.47
        pts.append((x, face_y(x, z) - 0.022, z))
    sm = smooth_pts(pts, 22)
    ctrl = []
    for k, p in enumerate(sm):
        t = k / (len(sm) - 1.0)
        taper = 0.86 + 0.14 * math.sin(math.pi * t) ** 0.35
        ctrl.append((p[0], p[1], p[2], br * taper))
    vary_tube('brow%d' % bi, ctrl, M_BROW, res=5)

# ---------------------------------------------------------------- eyelid rims: smooth dark-plum 3D bands seated ON the eyeballs
log('rims')
M_LID = clay('eyelid_rim3d', '#22121a', rough=0.38, sss=0.01, bump=0.20, scale=10.0, var=0.05, spec=0.55)
def blob_curve(name, ctrl, mm, n=72):
    """ctrl = [(x, y, z, r), ...]: smooth clay sausage built from overlapping spheres (for soft rolls)."""
    sm = smooth_pts([c[:3] for c in ctrl], n)
    rr = smooth_pts([(c[3], 0.0, 0.0) for c in ctrl], n)
    for k, p in enumerate(sm):
        sph('%s_%d' % (name, k), p, rr[k][0], mm)

dip_y = face_y(0.030, 2.352) - 0.028
dip = (0.030, dip_y, 2.352)
# left eye rim: fat blob hanging down the outer side, sweeps over the top, dives into the centre V
rimL = [(205, 0.049), (197, 0.053), (187, 0.052), (176, 0.046), (164, 0.040), (149, 0.036),
        (132, 0.034), (114, 0.033), (96, 0.032), (78, 0.031), (61, 0.030), (46, 0.029),
        (33, 0.028), (22, 0.026)]
ctrlL = []
for (phi, r) in rimL:
    x, y, z = eye_surf(0, 0.945, phi, out=r * 0.50 + 0.006)
    ctrlL.append((x, y, z, r))
ctrlL += [(-0.014, dip_y + 0.022, 2.350, 0.026), (0.008, dip_y + 0.010, 2.354, 0.022), dip + (0.019,)]
ctrlL = [(p[0], p[1], p[2], p[3]) for p in smooth_pts(ctrlL, 90)]
vary_tube('rimL', ctrlL, M_LID, res=6)
# right eye rim: blob at the outer right, over the top, long tail reaching the centre V on the bridge
rimR = [(-27, 0.045), (-20, 0.049), (-11, 0.048), (-1, 0.044), (10, 0.038), (23, 0.035),
        (38, 0.033), (56, 0.031), (76, 0.031), (96, 0.030), (112, 0.029), (126, 0.028),
        (138, 0.026), (147, 0.025)]
ctrlR = []
for (phi, r) in rimR:
    x, y, z = eye_surf(1, 0.945, phi, out=r * 0.50 + 0.006)
    ctrlR.append((x, y, z, r))
ctrlR += [(0.100, dip_y + 0.018, 2.350, 0.025), (0.062, dip_y + 0.008, 2.352, 0.022), dip + (0.019,)]
ctrlR = [(p[0], p[1], p[2], p[3]) for p in smooth_pts(ctrlR, 90)]
vary_tube('rimR', ctrlR, M_LID, res=6)

# ---------------------------------------------------------------- lower lids: thick 3D flesh rolls hugging the eyeballs
log('lids')
M_ROLL = clay('lid_roll', '#d79a9e' if REDNESS < 1.2 else '#cb7880', rough=0.5, sss=0.06, bump=0.3, scale=9.0, var=0.04)
M_LIDLINE = clay('lid_line', '#cf7180' if REDNESS < 1.2 else '#b84454', rough=0.42, sss=0.05, bump=0.12, scale=12.0, var=0.04)
M_EYESH = clay('eyeshadow', '#d6a1a8', rough=0.56, sss=0.04, bump=0.18, scale=9.0, var=0.03)
for i, (a0, a1) in enumerate(((198.0, 344.0), (200.0, 345.0))):
    n = 34
    ctrl = []
    for k in range(n + 1):
        t = k / n
        phi = a0 + (a1 - a0) * t
        r = 0.026 + 0.027 * (math.sin(math.pi * t) ** 0.65)
        x, y, z = eye_surf(i, 0.94, phi, out=r * 0.50 + 0.002)
        ctrl.append((x, y, z, r))
    blob_curve('roll%d' % i, ctrl, M_ROLL, n=84)
    # waterline: thin pink/red margin where the sclera meets the roll (thickens with --redness)
    pts = []
    for k in range(25):
        t = k / 24.0
        phi = (a0 + 7.0) + (a1 - a0 - 14.0) * t
        pts.append(eye_surf(i, 0.965, phi, out=0.0))
    tube('waterline%d' % i, smooth_pts(pts, 28), 0.0075 + 0.006 * min(REDNESS, 2.0), M_BAGRED, res=3)
    # soft crease under the roll
    pts = []
    for k in range(17):
        t = k / 16.0
        phi = 232.0 + 80.0 * t
        r = 0.026 + 0.027 * (math.sin(math.pi * (phi - a0) / (a1 - a0)) ** 0.65)
        pts.append(eye_surf(i, 0.94, phi, out=r * 0.50 + 0.034))
    tube('lidcrease%d' % i, smooth_pts(pts, 22), 0.0065, M_WRINK, res=2)

# soft rosy eyeshadow band on the face just above each rim
for i, (a0, a1) in enumerate(((40.0, 145.0), (38.0, 143.0))):
    ex, ey, ez, Rx, Ry, Rz = EYES[i]
    ctrl = []
    for k in range(13):
        t = k / 12.0
        phi = math.radians(a0 + (a1 - a0) * t)
        x = ex + Rx * 1.145 * math.cos(phi); z = ez + Rz * 1.145 * math.sin(phi) + 0.004
        y = face_y(x, z) - 0.006
        r = 0.016 + 0.026 * math.sin(math.pi * t) ** 0.8
        ctrl.append((x, y, z, r))
    blob_curve('eshadow%d' % i, ctrl, M_EYESH, n=40)

# tiny squiggles on the nose bridge between the eyes
for j, (bx, bz, sx_, dz) in enumerate(((-0.075, 2.40, 0.7, 0.05), (0.115, 2.36, -0.6, 0.04), (-0.045, 2.46, 0.5, 0.035))):
    pts = []
    for k in range(7):
        t = k / 6.0
        x = bx + sx_ * 0.075 * t; z = bz + dz * math.sin(t * 3.2) + 0.015 * t
        pts.append((x, face_y(x, z) - 0.010, z))
    tube('bridge%d' % j, pts, 0.0045, M_WRINK, res=2)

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
wbox('sillR', 2.06, 4.45, 1.22, 1.72, 6.80, 7.45, M_FRAME)
# teal wainscot below sills
wbox('tealL', -4.25, -2.73, 0.0, 1.35, 7.02, 7.42, M_TEAL)
wbox('tealR', 2.06, 4.45, 0.0, 1.22, 7.02, 7.42, M_TEAL)
for i in range(7):
    xx = 2.10 + i * 0.38
    if xx < 4.4:
        wbox('tealR_g%d' % i, xx - 0.016, xx + 0.016, 0.0, 1.22, 6.995, 7.02, M_TEAL_D)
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
# measured from the reference (px/unit ~ 89 at her depth)
GX, GY, GZ = 2.90, 8.10, 2.73
GH = Vector((GX, GY, GZ)); GR = Vector((0.65, 0.55, 0.62))
sph('g_head', GH, GR, M_SKIN2)
def gface_y(x, z, out=0.0):
    q = 1.0 - ((x - GX) / GR.x) ** 2 - ((z - GZ) / GR.z) ** 2
    return GY - GR.y * math.sqrt(max(q, 0.02)) - out
# huge round white googly eyes with a smaller dark slate-teal iris, ONE white glint each
M_GIRL_RING = mat('girl_ring', '#274852', rough=0.35, coat=0.4, spec=0.45)
M_GIRL_IRIS = mat('girl_iris2', '#14303c', rough=0.30, coat=0.45, spec=0.45)
M_GIRL_PUP = mat('girl_pupil2', '#081218', rough=0.14, coat=0.7)
G_R = 0.305
g_eyes = [((2.515, 2.955), (0.068, -0.020), (-0.105, 0.135), 0.060),
          ((3.165, 2.970), (-0.052, 0.005), (-0.088, 0.110), 0.050)]
for i, ((ex, ez), (idx, idz), (odx, odz), gr) in enumerate(g_eyes):
    ey = gface_y(ex, ez) + 0.040
    ec = Vector((ex, ey, ez))
    sph('g_eye%d' % i, ec, G_R, M_EYE_PLAIN)
    def gdir(dx, dz):
        v = Vector((dx / G_R, 0.0, dz / G_R)); v.y = -math.sqrt(max(1.0 - v.x * v.x - v.z * v.z, 0.02)); return v.normalized()
    w = gdir(idx, idz)
    Ps = ec + w * G_R
    for nm, rr, th, off, mm in (('g_id%d' % i, 0.154, 0.044, -0.004, M_GIRL_RING),
                                ('g_ic%d' % i, 0.142, 0.050, 0.002, M_GIRL_IRIS),
                                ('g_ip%d' % i, 0.092, 0.058, 0.006, M_GIRL_PUP)):
        sph(nm, Ps + w * off, (rr, rr, th), mm, orient(w))
    wg = gdir(idx + odx, idz + odz)
    sph('g_glint%d' % i, ec + wg * (G_R + 0.030), (gr, gr, 0.016), M_GLINT, orient(wg))
    # thin reddish-brown brow arc peeking from under the fringe
    pts = []
    for k in range(7):
        t = k / 6.0
        bx = ex - 0.10 + 0.20 * t; bz = ez + 0.345 + 0.030 * math.sin(t * math.pi) - 0.012 * (t - 0.5)
        pts.append((bx, gface_y(bx, min(bz, 3.30)) - 0.012, bz))
    tube('g_brow%d' % i, smooth_pts(pts, 14), 0.019, M_GIRLBROW, res=3)
# nose + little w-smile + subtle flat blush
sph('g_nose', (2.92, gface_y(2.92, 2.63) - 0.045, 2.63), (0.085, 0.075, 0.072), M_NOSE)
smp = [(2.62, 2.515), (2.70, 2.468), (2.78, 2.458), (2.86, 2.492), (2.93, 2.462), (3.00, 2.472), (3.05, 2.515)]
tube('g_smile', smooth_pts([(x, gface_y(x, z) - 0.010, z) for (x, z) in smp], 18), 0.016, M_MOUTH, res=4)
for nm, bx, bz in (('g_blushL', 2.36, 2.66), ('g_blushR', 3.10, 2.66)):
    x = bx; z = bz; y = gface_y(x, z, out=-0.004)
    nrm = Vector(((x - GX) / GR.x ** 2, (y - GY) / GR.y ** 2, (z - GZ) / GR.z ** 2)).normalized()
    sph(nm, (x, y, z), (0.062, 0.050, 0.010), M_BLUSH, orient(nrm))
# red-coral bubble curls: back cap + two fat rows of plump curls right down to the brows + side columns
rsg = random.Random(21)
curl_cols = (M_GIRLHAIR, M_GIRLHAIR2, M_GIRLHAIR3)
HC = Vector((2.92, GY + 0.20, 3.58)); HR = Vector((0.74, 0.48, 0.40))
sph('g_hair_cap', HC, HR, M_GIRLHAIR)
for k in range(44):
    ph = rsg.uniform(0, 2 * math.pi); ct = rsg.uniform(0.1, 1.0)
    st = math.sqrt(1 - ct * ct)
    d = Vector((st * math.cos(ph), st * math.sin(ph) * 0.9, ct))
    if d.y < -0.35 and d.z < 0.45:
        continue
    p = HC + Vector((d.x * HR.x, d.y * HR.y, d.z * HR.z))
    rr = rsg.uniform(0.12, 0.155)
    sph('g_curl%d' % k, p, (rr, rr, rr * 0.95), curl_cols[k % 3])
for k, bx in enumerate((2.08, 2.34, 2.60, 2.86, 3.12, 3.38)):
    bz = 3.68 + 0.022 * math.sin(k * 1.7)
    by = 7.93 + 0.020 * math.cos(k * 2.3)
    rr = 0.158 + 0.014 * math.sin(k * 2.1)
    sph('g_fr%d' % k, (bx, by, bz), (rr, rr * 0.95, rr * 0.96), curl_cols[k % 3])
for k, bx in enumerate((2.21, 2.46, 2.72, 2.98, 3.24, 3.50)):
    bz = 3.45 + 0.022 * math.sin(k * 1.4 + 1.0)
    by = 7.81 + 0.020 * math.sin(k * 2.6)
    rr = 0.152 + 0.012 * math.cos(k * 1.9)
    sph('g_fr2_%d' % k, (bx, by, bz), (rr, rr * 0.95, rr * 0.95), curl_cols[(k + 1) % 3])
for k in range(3):
    sph('g_sl%d' % k, (2.08 - 0.01 * k, 8.04 + 0.02 * k, 3.24 - 0.14 * k), 0.125 - 0.006 * k, curl_cols[k % 3])
    sph('g_sr%d' % k, (3.50 + 0.01 * k, 8.06 + 0.02 * k, 3.40 - 0.13 * k), 0.122 - 0.006 * k, curl_cols[(k + 2) % 3])
# small gold star clip in the fringe
add('g_hair_star', star_mesh(), (2.72, 7.64, 3.66), (math.pi / 2, 0, 0), (0.055, 0.055, 0.26), M_GOLD)
# red pointed party hat leaning left, cream fur cloud behind-right, little gold bell on its left
hbt = Vector((2.72, 8.04, 3.86)); hrot = (math.radians(-4), math.radians(-20), 0)
add('g_hat', cone_mesh(0.0, 36), hbt, hrot, (0.34, 0.34, 0.50), M_GIRLHAT)
for (ox, oy, oz, r) in ((3.10, 8.38, 3.92, 0.24), (3.36, 8.34, 3.74, 0.22), (3.22, 8.34, 4.10, 0.18),
                        (3.02, 8.30, 4.06, 0.16), (3.46, 8.30, 3.94, 0.18), (2.96, 8.30, 3.93, 0.14)):
    sph('g_pom', (ox, oy, oz), (r, r * 0.9, r * 0.95), M_TRIM)
sph('g_bell', (2.44, 8.02, 3.92), 0.055, M_GOLD)
# mustard-yellow clay outfit, TWO-BONE arms with round mitten hands, gold chest star
sph('g_body', (2.86, 8.18, 1.80), (0.72, 0.46, 0.50), M_YELLOW)
# her right arm (screen-left): upper bone shoulder->elbow at the window corner, forearm bone rising
# up along the jamb, round mitten hand with thumb resting against her cheek
sh_p, el_p, wr_p, ha_p = (2.56, 7.98, 1.86), (2.13, 7.84, 2.02), (2.20, 7.72, 2.30), (2.21, 7.69, 2.41)
tube('g_uparm', smooth_pts([sh_p, (2.33, 7.91, 1.93), el_p], 10), 0.104, M_YELLOW, res=5)
tube('g_forearm', smooth_pts([el_p, (2.17, 7.79, 2.16), wr_p], 10), 0.094, M_YELLOW, res=5)
sph('g_elbow', el_p, 0.104, M_YELLOW)
sph('g_handL', ha_p, (0.115, 0.104, 0.122), M_SKIN2)
sph('g_thumbL', (2.31, 7.67, 2.43), (0.058, 0.050, 0.062), M_SKIN2)
# her left arm (screen-right, mostly cut by the frame): two bones hanging down
tube('g_uparmR', smooth_pts([(3.22, 7.98, 2.04), (3.38, 7.90, 1.88), (3.42, 7.86, 1.72)], 8), 0.100, M_YELLOW, res=5)
sph('g_handR', (3.43, 7.84, 1.62), 0.105, M_SKIN2)
add('g_chest_star', star_mesh(), (2.93, 7.80, 2.16), (math.pi / 2, 0, 0), (0.100, 0.100, 0.22), M_GOLD)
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
