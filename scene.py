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
M_SKIN2 = clay('skin_girl', '#e8aa94', rough=0.5, sss=0.09, bump=0.38, scale=9.0, var=0.045)
M_BLUSH = clay('blush', '#de8894', rough=0.55, sss=0.05, bump=0.3, scale=9.0, var=0.04)
M_NOSE = clay('nose', '#dd9d9f', rough=0.5, sss=0.08, bump=0.35, scale=9.0, var=0.04)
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
M_BROW = clay('brow', '#6f4330', rough=0.50, sss=0.02, bump=0.35, scale=10.0, var=0.05, spec=0.28)
M_GIRLBROW = clay('girl_brow', '#9c4a35', rough=0.5, sss=0.03, bump=0.25, scale=10.0, var=0.05)
M_MOUTH = clay('mouth', '#9a5562', rough=0.5, bump=0.2, var=0.05)
M_MOUTHD = mat('mouth_dark', '#57222d', rough=0.55, spec=0.2)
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
M_GIRLHAIR = clay('girlhair', '#c94a30', rough=0.44, sss=0.03, bump=0.5, scale=12.0, var=0.08)
M_GIRLHAIR2 = clay('girlhair2', '#b23c28', rough=0.44, sss=0.03, bump=0.5, scale=12.0, var=0.08)
M_GIRLHAIR3 = clay('girlhair3', '#d65a3c', rough=0.44, sss=0.03, bump=0.5, scale=12.0, var=0.08)
M_GIRLHAT = clay('girlhat', '#c2182f', rough=0.36, sss=0.03, bump=0.3, scale=9.0, var=0.05)
M_YELLOW = clay('yellow_cloth', '#cd8740', rough=0.5, sss=0.04, bump=0.45, scale=9.0, var=0.07)
M_GIRL_IRIS = mat('girl_iris', '#0f4058', rough=0.35, spec=0.4)
M_GIRL_PUP = mat('girl_pupil', '#070d14', rough=0.12, coat=0.7)
M_FRAME = clay('frame_white', '#e4d8c6', rough=0.5, bump=0.25, scale=5.0, var=0.04)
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
M_EAR = clay('ear', '#dfa3a3', rough=0.52, sss=0.06, bump=0.35, scale=9.0, var=0.04)
M_EAR_IN = clay('ear_in', '#c4828c', rough=0.55, sss=0.05, bump=0.30, scale=9.0, var=0.04)
# soft round ears sticking out at eye-bottom level (measured on the 5x ear crop)
sph('earL', (-0.885, 0.05, 2.285), (0.085, 0.105, 0.090), M_EAR, rot=(0, math.radians(10), 0))
sph('earLi', (-0.918, -0.020, 2.285), (0.050, 0.065, 0.058), M_EAR_IN, rot=(0, math.radians(10), 0))
sph('earR', (1.045, 0.05, 2.235), (0.085, 0.105, 0.090), M_EAR, rot=(0, math.radians(-10), 0))
sph('earRi', (1.078, -0.020, 2.235), (0.050, 0.065, 0.058), M_EAR_IN, rot=(0, math.radians(-10), 0))

# ---------------------------------------------------------------- eyes
# Big bulging clay eyeballs measured on the 6x reference eye crop (t_0.5, px/unit 193.5):
# sclera L spans px 142..296 x 394..526; sclera R spans px 290..430 x 398..530; irises measured separately.
EYES = [(-0.346, -0.760, 2.258, 0.390, 0.340, 0.352),
        ( 0.372, -0.750, 2.232, 0.360, 0.330, 0.350)]
# iris centre offset (world x, z) from the eyeball centre and OUTER (dark limbal ring) radius
IRIS_OFF = [(0.041, -0.092), (0.088, -0.092)]
IRIS_R = [0.207, 0.196]
GLINT_OFF = [(-0.039, 0.059), (-0.021, 0.072)]   # ONE big white glint per eye (upper-left on the pupil)
GLINT_R = [0.044, 0.041]
M_EYE_PLAIN = mat('eyewhite_plain', '#e4e0ea', rough=0.06, coat=1.0, coat_r=0.015, spec=0.6)

SCLERA_IMG = None
_sc_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tex', 'sclera.png')
if os.path.exists(_sc_path):
    SCLERA_IMG = bpy.data.images.load(_sc_path)
    try: SCLERA_IMG.colorspace_settings.name = 'sRGB'
    except Exception: pass

def sclera_mat(name, sgn):
    """Wet glossy eyeball painted with the baked blood-vessel TEXTURE (tex/sclera.png):
    clean off-white clay in front, rose blush + fine branching capillaries toward the corners/limbus.
    The redness is one real image texture (RGB colour + A mask), mixed over clean white by --redness.
    Texture baked by tools/make_sclera_tex.py (equirectangular: lon=atan2(sgn*x,-y), lat=asin(z))."""
    if name in _MATS: return _MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes.get('Principled BSDF')
    b.inputs['Roughness'].default_value = 0.05
    try:
        b.inputs['Coat Weight'].default_value = 1.0; b.inputs['Coat Roughness'].default_value = 0.02
        b.inputs['Specular IOR Level'].default_value = 0.55
    except Exception: pass
    Rr = min(REDNESS, 2.2)
    if SCLERA_IMG is None or not SCLERA_IMG.has_data:
        b.inputs['Base Color'].default_value = hx('#e6e4ec')
        _MATS[name] = m
        return m
    obj = nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(obj, sep.inputs[0])
    def mth(op, a, b_=None, clamp=False):
        n = nt.nodes.new('ShaderNodeMath'); n.operation = op; n.use_clamp = clamp
        for idx, v in enumerate((a, b_)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[idx].default_value = v
            else: nt.links.new(v, n.inputs[idx])
        return n.outputs[0]
    # spherical lookup: lon = atan2(sgn*x, -y), lat = asin(z)
    lon = mth('ARCTAN2', mth('MULTIPLY', sep.outputs['X'], float(sgn)), mth('MULTIPLY', sep.outputs['Y'], -1.0))
    lat = mth('ARCSINE', sep.outputs['Z'])
    u = mth('ADD', mth('MULTIPLY', lon, 1.0 / (2.0 * math.pi)), 0.5)
    v = mth('ADD', mth('MULTIPLY', lat, 1.0 / math.pi), 0.5)
    cmb = nt.nodes.new('ShaderNodeCombineXYZ')
    nt.links.new(u, cmb.inputs['X']); nt.links.new(v, cmb.inputs['Y']); cmb.inputs['Z'].default_value = 0.0
    tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = SCLERA_IMG
    tex.interpolation = 'Cubic'; tex.extension = 'REPEAT'
    nt.links.new(cmb.outputs[0], tex.inputs['Vector'])
    k = min(0.34 + 0.55 * Rr, 1.0)
    fac = mth('MULTIPLY', tex.outputs['Alpha'], k, clamp=True)
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'
    sa = sb = sr = None
    for s in mx.inputs:
        if s.name == 'A' and s.type == 'RGBA': sa = s
        if s.name == 'B' and s.type == 'RGBA': sb = s
    for s in mx.outputs:
        if s.name == 'Result' and s.type == 'RGBA': sr = s
    sa.default_value = hx('#ebebf2')
    nt.links.new(tex.outputs['Color'], sb)
    nt.links.new(fac, mx.inputs[0])
    nt.links.new(sr, b.inputs['Base Color'])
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
    sph('eyeball%d' % i, ec, (Rx, Ry, Rz), sclera_mat('sclera%d' % i, -1.0 if ex < 0 else 1.0))
    Ps = ec + Vector((Rx * u.x, Ry * u.y, Rz * u.z))
    Ns = Vector((u.x / Rx, u.y / Ry, u.z / Rz)).normalized()
    rs = IRIS_R[i] / 0.207
    # concentric clay lenses: dark forest limbal ring, bright yellow-green iris, big black pupil
    for nm, rr, th, off, mm in (('irisd%d' % i, 1.000 * rs, 0.040, -0.006, M_IRIS_D),
                                ('irisb%d' % i, 0.850 * rs, 0.046, 0.000, M_IRIS_B),
                                ('pup%d' % i, 0.615 * rs, 0.054, 0.005, M_PUPIL)):
        sph(nm, Ps + Ns * off, (rr, rr, th), mm, orient(Ns))
    # ONE big white glint, upper-left on the pupil (as in the reference)
    gx0, gz0 = GLINT_OFF[i]
    sph('glint%d' % i, Ps + Vector((gx0, 0.0, gz0)) + Ns * 0.055, (GLINT_R[i], GLINT_R[i], 0.014), M_GLINT, orient(Ns))

# ---------------------------------------------------------------- brows: thick caramel clay sausages (measured px)
log('brows')
brow_ctrl = [([(162, 370), (178, 359), (197, 351), (219, 350), (241, 357), (258, 370)], 0.043),
             ([(322, 382), (342, 371), (365, 363), (391, 364), (409, 373), (418, 382)], 0.039)]
for bi, (bpx, br) in enumerate(brow_ctrl):
    pts = []
    for (px, py) in bpx:
        x = (px - 288.0) / 193.47; z = 1.99 + (512.0 - py) / 193.47
        pts.append((x, face_y(x, z) - 0.024, z))
    sm = smooth_pts(pts, 22)
    ctrl = []
    for k, p in enumerate(sm):
        t = k / (len(sm) - 1.0)
        taper = 0.84 + 0.16 * math.sin(math.pi * t) ** 0.35
        ctrl.append((p[0], p[1], p[2], br * taper))
    vary_tube('brow%d' % bi, ctrl, M_BROW, res=5)

# ---------------------------------------------------------------- eyelid rims: THIN plum eyeliner hugging the eyeballs + pointed V on the bridge
log('rims')
M_LID = clay('eyelid_rim3d', '#4d2434', rough=0.40, sss=0.015, bump=0.16, scale=10.0, var=0.04, spec=0.38)
M_LIDFOLD = clay('eyelid_fold', '#cf9dab', rough=0.52, sss=0.06, bump=0.28, scale=9.0, var=0.04, spec=0.30)
def blob_curve(name, ctrl, mm, n=72):
    """ctrl = [(x, y, z, r), ...]: smooth clay sausage built from overlapping spheres (for soft rolls)."""
    sm = smooth_pts([c[:3] for c in ctrl], n)
    rr = smooth_pts([(c[3], 0.0, 0.0) for c in ctrl], n)
    for k, p in enumerate(sm):
        sph('%s_%d' % (name, k), p, rr[k][0], mm)

# V point on the nose bridge between the eyes (ref px 290, 440)
vx, vz = 0.010, 2.362
vy = face_y(vx, vz) - 0.045
def rim_arc(i, lst, inner_phi, s=0.975):
    """Build [(x,y,z,r)] along an eyeball rim arc hugging the eye surface."""
    out = []
    for (phi, r) in lst:
        x, y, z = eye_surf(i, s, phi, out=r * 0.30)
        out.append((x, y, z, r))
    return out

def rim_arm(i, inner_phi, s=0.975):
    """Points from inner rim end down to the bridge V tip (V first, then 0.7, 0.35)."""
    xi, yi, zi = eye_surf(i, s, inner_phi, out=0.005)
    out = []
    for tkk, rr in ((1.0, 0.019), (0.68, 0.020), (0.34, 0.021)):
        x = xi * (1 - tkk) + vx * tkk
        z = zi * (1 - tkk) + vz * tkk
        y = yi * (1 - tkk) + vy * tkk
        out.append((x, y, z, rr))
    return out

# left rim: from the V tip up the inner arm, thin over the top, fat blob on the outer corner + thin tail
rimL = [(-12, 0.019), (-4, 0.023), (8, 0.036), (20, 0.031), (36, 0.027), (54, 0.025),
        (72, 0.024), (92, 0.024), (112, 0.024), (132, 0.025), (150, 0.026), (165, 0.028),
        (178, 0.032), (190, 0.040), (199, 0.040), (208, 0.027), (216, 0.018)]
ctrlL = rim_arm(0, -12) + rim_arc(0, rimL, -12)
ctrlL = [(p[0], p[1], p[2], p[3]) for p in smooth_pts(ctrlL, 120)]
vary_tube('rimL', ctrlL, M_LID, res=6)
# right rim: V tip -> inner arm -> thin over the top -> outer blob + tail
rimR = [(186, 0.018), (174, 0.022), (162, 0.027), (150, 0.028), (136, 0.026), (120, 0.025),
        (102, 0.024), (84, 0.024), (66, 0.025), (48, 0.027), (32, 0.031), (18, 0.036),
        (6, 0.041), (-5, 0.040), (-14, 0.027), (-20, 0.018)]
ctrlR = rim_arm(1, 186) + rim_arc(1, rimR, 186)
ctrlR = [(p[0], p[1], p[2], p[3]) for p in smooth_pts(ctrlR, 120)]
vary_tube('rimR', ctrlR, M_LID, res=6)

# ---------------------------------------------------------------- puffy upper eyelids: skin-coloured hood arcing over each eyeball (in front of its top)
log('upper lids')
for i, (pa0, pa1) in enumerate(((196.0, 4.0), (-6.0, 176.0))):
    ex, ey, ez, Rx, Ry, Rz = EYES[i]
    ctrl = []
    n = 16
    for k in range(n + 1):
        t = k / n
        phi = math.radians(pa0 + (pa1 - pa0) * t)
        sna = math.sin(math.pi * t) ** 0.75
        r = 0.028 + 0.062 * sna
        x = ex + Rx * 1.005 * math.cos(phi)
        z = ez + Rz * 1.005 * math.sin(phi) + 0.015 * sna
        y = ey - Ry * (0.26 + 0.34 * sna)
        ctrl.append((x, y, z, r))
    ctrl = [(p[0], p[1], p[2], p[3]) for p in smooth_pts(ctrl, 40)]
    vary_tube('lidhood%d' % i, ctrl, M_LIDFOLD, res=6)
    # thin darker crease above the hood (edge of the lid fold against the brow bone)
    pts = []
    for k in range(11):
        t = k / 10.0
        phi = math.radians((pa0 + 26.0) + ((pa1 - 26.0) - (pa0 + 26.0)) * t)
        sna = math.sin(math.pi * t) ** 0.8
        x = ex + Rx * 1.08 * math.cos(phi)
        z = ez + Rz * 1.08 * math.sin(phi) + 0.060 * sna + 0.012
        pts.append((x, face_y(x, z) - 0.008, z))
    tube('lidcreaseU%d' % i, smooth_pts(pts, 24), 0.0065, M_WRINK, res=2)

# ---------------------------------------------------------------- lower lids: fat 3D flesh rolls hugging the eyeballs + creases + second bag fold
log('lids')
M_ROLL = clay('lid_roll', '#d79aa2' if REDNESS < 1.2 else '#cb7880', rough=0.5, sss=0.07, bump=0.30, scale=9.0, var=0.04)
M_LIDLINE = clay('lid_line', '#cf7180' if REDNESS < 1.2 else '#b84454', rough=0.42, sss=0.05, bump=0.12, scale=12.0, var=0.04)
M_EYESH = clay('eyeshadow', '#d7a3b2', rough=0.56, sss=0.05, bump=0.18, scale=9.0, var=0.03)
M_BAG2R = clay('bag_soft', '#d49ea6' if REDNESS < 1.2 else '#c0707c', rough=0.52, sss=0.06, bump=0.25, scale=10.0, var=0.04)
def roll_r(t, outer=0.0):
    # thick plump bag under the eye, slightly fatter toward the outer half
    return 0.044 + 0.038 * (math.sin(math.pi * t) ** 0.62) * (1.0 + outer * (t - 0.42))
for i, (a0, a1, outer) in enumerate(((188.0, 350.0, 0.22), (190.0, 351.0, 0.20))):
    n = 44
    ctrl = []
    for k in range(n + 1):
        t = k / n
        phi = a0 + (a1 - a0) * t
        r = roll_r(t, outer)
        x, y, z = eye_surf(i, 0.925, phi, out=r * 0.36 + 0.004)
        ctrl.append((x, y, z, r))
    ctrl = [(p[0], p[1], p[2], p[3]) for p in smooth_pts(ctrl, 96)]
    vary_tube('roll%d' % i, ctrl, M_ROLL, res=6)
    # waterline: thin rose-pink margin where the sclera meets the roll (thickens with --redness)
    pts = []
    for k in range(29):
        t = k / 28.0
        phi = (a0 + 8.0) + (a1 - a0 - 16.0) * t
        pts.append(eye_surf(i, 0.972, phi, out=roll_r(t, outer) * 0.10))
    tube('waterline%d' % i, smooth_pts(pts, 34), 0.0075 + 0.005 * min(REDNESS, 2.0), M_BAGRED, res=3)
    # two fine crease lines under the roll (layered bag like the sculpt)
    for cj, (ph0, ph1, offk, rr) in enumerate(((214.0, 336.0, 1.02, 0.0065), (222.0, 330.0, 1.22, 0.0055))):
        pts = []
        for k in range(21):
            t = k / 20.0
            phi = ph0 + (ph1 - ph0) * t
            tm = min(max((phi - a0) / (a1 - a0), 0.0), 1.0)
            r = roll_r(tm, outer)
            pts.append(eye_surf(i, 0.925, phi, out=r * 0.36 + r * offk))
        tube('lidcrease%d_%d' % (i, cj), smooth_pts(pts, 26), rr, M_WRINK, res=2)
    # second, softer bag fold below the creases (puffy under-eye volume on the cheek)
    ctrl2 = []
    for k in range(25):
        t = k / 24.0
        phi = 206.0 + 132.0 * t
        tm = min(max((phi - a0) / (a1 - a0), 0.0), 1.0)
        r = roll_r(tm, outer)
        r2 = 0.016 + 0.040 * (math.sin(math.pi * t) ** 0.8)
        x, y, z = eye_surf(i, 0.925, phi, out=r * 0.36 + r * 0.95 + r2 * 0.25)
        ctrl2.append((x, y, z, r2))
    ctrl2 = [(p[0], p[1], p[2], p[3]) for p in smooth_pts(ctrl2, 60)]
    vary_tube('bagfold%d' % i, ctrl2, M_BAG2R, res=5)

# soft rosy eyeshadow band on the face just above each lid fold
for i, (a0, a1) in enumerate(((44.0, 142.0), (40.0, 140.0))):
    ex, ey, ez, Rx, Ry, Rz = EYES[i]
    ctrl = []
    for k in range(13):
        t = k / 12.0
        phi = math.radians(a0 + (a1 - a0) * t)
        x = ex + Rx * 1.18 * math.cos(phi); z = ez + Rz * 1.18 * math.sin(phi) + 0.075
        y = face_y(x, z) - 0.004
        r = 0.020 + 0.034 * math.sin(math.pi * t) ** 0.8
        ctrl.append((x, y, z, r))
    ctrl = [(p[0], p[1], p[2], p[3]) for p in smooth_pts(ctrl, 30)]
    vary_tube('eshadow%d' % i, ctrl, M_EYESH, res=5)

# tiny wrinkle squiggles on the nose bridge / inner eye corners (as on the sculpt)
for j, (bx, bz, sx_, dz) in enumerate(((-0.105, 2.415, 0.8, 0.060), (0.135, 2.395, -0.7, 0.050), (-0.075, 2.320, 0.6, 0.040), (0.095, 2.300, -0.5, 0.035))):
    pts = []
    for k in range(7):
        t = k / 6.0
        x = bx + sx_ * 0.070 * t; z = bz + dz * math.sin(t * 3.2) + 0.014 * t
        z = min(z, 2.46)
        pts.append((x, face_y(x, z) - 0.012, z))
    tube('bridge%d' % j, pts, 0.0048, M_WRINK, res=2)

# nose (soft pink ball, ref centre px 301, 538 r~25px)
nx, nz = 0.070, 1.842
sph('nose', (nx, face_y(nx, nz) - 0.078, nz), (0.136, 0.112, 0.122), M_NOSE)
# mouth: two soft mauve lips (ref px 255..338, py 573..592) with a darker crease between them
mx, mz = P(296, 583, -0.70)
sph('lipU', (mx, face_y(mx, mz + 0.024) - 0.014, mz + 0.024), (0.220, 0.038, 0.027), M_MOUTH)
sph('lipD', (mx, face_y(mx, mz - 0.022) - 0.012, mz - 0.022), (0.196, 0.044, 0.034), M_MOUTH)
mc = [(258, 580), (275, 582), (296, 583), (317, 582), (334, 580)]
tube('mouth_crease', smooth_pts([(P(px, py, -0.70)[0], face_y(P(px, py, -0.70)[0], P(px, py, -0.70)[1]) - 0.032, P(px, py, -0.70)[1]) for (px, py) in mc], 18), 0.006, M_MOUTHD, res=3)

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
wbox('postB', 1.44, 1.98, 0.0, 7.03, Y0 - 0.01, Y1, M_FRAME)
wbox('postL', -4.6, -4.25, 0.0, 7.03, Y0, Y1, M_FRAME)
wbox('postR', 4.45, 4.80, 0.0, 7.03, Y0, Y1, M_FRAME)
# gold strips on the outer parts of the posts
wbox('goldA', -2.645, -2.50, 0.0, 7.03, Y0 - 0.028, Y0 + 0.01, M_GOLDTRIM)
wbox('goldB', 1.75, 1.955, 0.0, 7.03, Y0 - 0.028, Y0 + 0.01, M_GOLDTRIM)
# sills
wbox('sillL', -4.25, -2.73, 1.35, 1.90, 6.82, 7.45, M_FRAME)
M_SILL = clay('sill_white', '#f1e7d6', rough=0.45, sss=0.03, bump=0.20, scale=6.0, var=0.025, spec=0.42)
wbox('sillR', 1.99, 4.45, 1.30, 1.92, 6.80, 7.45, M_SILL)
# teal wainscot below sills
wbox('tealL', -4.25, -2.73, 0.0, 1.35, 7.02, 7.42, M_TEAL)
wbox('tealR', 1.99, 4.45, 0.0, 1.30, 7.02, 7.42, M_TEAL)
for i in range(7):
    xx = 2.10 + i * 0.38
    if xx < 4.4:
        wbox('tealR_g%d' % i, xx - 0.016, xx + 0.016, 0.0, 1.30, 6.995, 7.02, M_TEAL_D)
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

# ---------------------------------------------------------------- little red-haired kid in the right window
log('kid')
# Measured on the 9x grid of ref t_0.5 (window depth y~8.05, 87.2 px/unit):
#   x = (px - 288) / 87.2 ;  z = 1.99 + (512 - py) / 87.2
def gx(px): return (px - 288.0) / 87.2
def gz(py): return 1.99 + (512.0 - py) / 87.2
GX, GY, GZ = gx(525.0), 8.05, gz(428.5)          # 2.718, 2.948
GR = Vector((0.640, 0.520, 0.490))
GH = Vector((GX, GY, GZ))
sph('g_head', GH, GR, M_SKIN2)
def gface_y(x, z, out=0.0):
    q = 1.0 - ((x - GX) / GR.x) ** 2 - ((z - GZ) / GR.z) ** 2
    return GY - GR.y * math.sqrt(max(q, 0.02)) - out

# warm cream-pink eye whites (not bluish white!), big dark slate-blue irises with a lighter steel rim,
# one round glint each, irises turned slightly to their left (as in the reference)
M_G_WHITE = mat('kid_eyewhite', '#f0dcd3', rough=0.10, coat=0.85, coat_r=0.025, spec=0.5)
M_G_RING = mat('kid_iris_rim', '#46626a', rough=0.38, spec=0.4)
M_G_IRIS = mat('kid_iris', '#2b3e47', rough=0.32, spec=0.42)
M_G_PUP = mat('kid_pupil', '#121a1f', rough=0.16, coat=0.6)
M_G_NOSE = clay('kid_nose', '#de886c', rough=0.5, sss=0.07, bump=0.3, scale=10.0, var=0.04)
M_G_MOUTH = clay('kid_mouth', '#7a2c1c', rough=0.5, bump=0.15, var=0.04)
M_G_BLUSH = clay('kid_blush', '#e28e72', rough=0.55, sss=0.05, bump=0.25, scale=10.0, var=0.04)
M_G_FUR = clay('kid_fur', '#f4e3cb', rough=0.55, sss=0.06, bump=0.45, scale=10.0, var=0.04)
# (centre px, eye radius, iris offset (world dx,dz) from eye centre, iris outer radius, glint offset + radius)
g_eyes = [((514.0, 425.5), 0.275, (0.092, -0.006), 0.153, (0.086, 0.057), 0.046),
          ((567.0, 420.0), 0.260, (0.057, 0.000), 0.140, (0.023, 0.092), 0.040)]
for i, ((cpx, cpy), er, (idx, idz), ir, (odx, odz), gr_) in enumerate(g_eyes):
    ex, ez = gx(cpx), gz(cpy)
    ec = Vector((ex, gface_y(ex, ez) + 0.075, ez))
    sph('g_eye%d' % i, ec, (er, er * 0.96, er), M_G_WHITE)
    def gdir(dx, dz):
        v = Vector((dx / er, 0.0, dz / er)); v.y = -math.sqrt(max(1.0 - v.x * v.x - v.z * v.z, 0.02)); return v.normalized()
    w = gdir(idx, idz)
    Ps = ec + Vector((w.x * er, w.y * er * 0.96, w.z * er))
    Ns = Vector((w.x / er, w.y / (er * 0.96), w.z / er)).normalized()
    for nm, rr, th, off, mm in (('g_id%d' % i, 1.00 * ir, 0.040, -0.004, M_G_RING),
                                ('g_ic%d' % i, 0.86 * ir, 0.046, 0.002, M_G_IRIS),
                                ('g_ip%d' % i, 0.50 * ir, 0.054, 0.006, M_G_PUP)):
        sph(nm, Ps + Ns * off, (rr, rr, th), mm, orient(Ns))
    wg = gdir(odx, odz)
    sph('g_glint%d' % i, ec + Vector((wg.x * er, wg.y * er * 0.96, wg.z * er)) + wg * 0.036, (gr_, gr_, 0.014), M_GLINT, orient(wg))
# thin reddish-brown brow arcs right under the fringe
for i, bpx in enumerate((
        [(504.0, 405.0), (513.0, 400.5), (523.0, 399.0), (535.0, 402.0)],
        [(553.0, 401.5), (562.0, 398.5), (571.0, 397.5), (580.0, 401.0)])):
    pts = [(gx(px), 0.0, gz(py)) for (px, py) in bpx]
    pts = [(x, gface_y(x, z, out=0.010), z) for (x, _, z) in pts]
    sm = smooth_pts(pts, 14)
    ctrl = [(p[0], p[1], p[2], 0.017 + 0.008 * math.sin(math.pi * k / 14.0) ** 0.5) for k, p in enumerate(sm)]
    vary_tube('g_brow%d' % i, ctrl, M_GIRLBROW, res=4)
# coral round nose, simple happy smile arc, soft flat cheek blushes
nx_, nz_ = gx(547.0), gz(440.0)
sph('g_nose', (nx_, gface_y(nx_, nz_) - 0.048, nz_), (0.094, 0.082, 0.082), M_G_NOSE)
smp = [(532.0, 450.0), (538.0, 454.0), (545.5, 456.0), (553.0, 454.0), (560.0, 448.5)]
tube('g_smile', smooth_pts([(gx(px), gface_y(gx(px), gz(py)) - 0.009, gz(py)) for (px, py) in smp], 18), 0.0165, M_G_MOUTH, res=4)
for nm, (bpx, bpy_) in (('g_blushL', (498.0, 455.0)), ('g_blushR', (566.0, 451.0))):
    x = gx(bpx); z = gz(bpy_); y = gface_y(x, z, out=-0.006)
    nrm = Vector(((x - GX) / GR.x ** 2, (y - GY) / GR.y ** 2, (z - GZ) / GR.z ** 2)).normalized()
    sph(nm, (x, y, z), (0.088, 0.074, 0.010), M_G_BLUSH, orient(nrm))

# coral bubble curls: one fat row at the brow line + one above it, plus side curls coming down the cheeks
rsg = random.Random(21)
curl_cols = (M_GIRLHAIR, M_GIRLHAIR2, M_GIRLHAIR3)
sph('g_hair_cap', (gx(527.0), 8.24, 3.40), (0.70, 0.38, 0.28), M_GIRLHAIR2)
for row, (pxs, zc, yc, rr0) in enumerate((
        ([483.0, 507.5, 532.0, 558.0, 584.0], gz(382.0), 8.00, 0.146),
        ([477.0, 503.0, 529.0, 556.0, 583.0], gz(399.0), 7.93, 0.152))):
    for k, px_ in enumerate(pxs):
        bx = gx(px_); bz = zc + 0.018 * math.sin(k * 1.7 + row * 2.1)
        by = yc + 0.025 * math.cos(k * 2.3 + row * 1.3)
        rr = rr0 + 0.010 * math.sin(k * 2.1 + row)
        sph('g_curl%d_%d' % (row, k), (bx, by, bz), (rr, rr * 0.93, rr * 0.97), curl_cols[(k + row) % 3])
# curls coming down the sides of the face (left pair clear, right pair mostly cut by the frame edge)
for k, (px_, py_, rr) in enumerate(((478.0, 411.0, 0.090), (474.0, 423.0, 0.070),
                                    (584.0, 412.0, 0.110), (586.0, 426.0, 0.098))):
    sph('g_sl%d' % k, (gx(px_), 8.00 - 0.02 * k, gz(py_)), (rr, rr * 0.93, rr * 0.97), curl_cols[(k + 1) % 3])
# tiny gold star clip in the fringe
add('g_hair_star', star_mesh(), (gx(515.0), 7.875, gz(375.0)), (math.pi / 2, 0, 0), (0.042, 0.042, 0.16), M_GOLD)

# red pointed party hat leaning left: base centre px (520, 357), base radius 0.43, height 0.55, apex -> px (501, 311)
hb = Vector((gx(520.0), 8.04, gz(357.0)))
add('g_hat', cone_mesh(0.0, 36), hb, (math.radians(-3), math.radians(-23), 0), (0.43, 0.40, 0.55), M_GIRLHAT)
apex = hb + Vector((-0.55 * math.sin(math.radians(23)), 0.0, 0.55 * math.cos(math.radians(23))))
sph('g_bell', apex + Vector((0.0, -0.02, 0.055)), 0.055, M_GOLD)
# big cream fur / white cap mass behind the red hat on the right (px 512.. beyond frame, py 300..357)
for nm, (cx, cy, cz, rx_, ry_, rz_) in enumerate((
        (3.26, 8.26, 4.04, 0.42, 0.34, 0.35),
        (3.68, 8.28, 4.02, 0.40, 0.34, 0.36),
        (4.06, 8.30, 4.04, 0.38, 0.34, 0.35),
        (3.50, 8.24, 4.30, 0.34, 0.30, 0.27),
        (3.86, 8.25, 4.27, 0.28, 0.26, 0.24),
        (3.08, 8.23, 4.20, 0.26, 0.24, 0.23))):
    sph('g_fur%d' % nm, (cx, cy, cz), (rx_, ry_, rz_), M_G_FUR)

# mustard-yellow clay outfit with round shoulders, gold chest star, two-bone raised arm waving at the jamb
sph('g_body', (GX, 8.14, 1.98), (0.72, 0.46, 0.52), M_YELLOW)
sh_p, el_p, wr_p, ha_p = (2.42, 7.98, 2.08), (2.13, 7.86, 2.16), (2.16, 7.74, 2.36), (2.19, 7.70, 2.47)
tube('g_uparm', smooth_pts([sh_p, (2.27, 7.92, 2.12), el_p], 10), 0.102, M_YELLOW, res=5)
tube('g_forearm', smooth_pts([el_p, (2.14, 7.81, 2.26), wr_p], 10), 0.094, M_YELLOW, res=5)
sph('g_elbow', el_p, 0.102, M_YELLOW)
sph('g_handL', ha_p, (0.110, 0.100, 0.116), M_SKIN2)
sph('g_thumbL', (2.29, 7.68, 2.49), (0.055, 0.048, 0.060), M_SKIN2)
# her left arm (screen-right, mostly cut by the frame): hanging down along the body
tube('g_uparmR', smooth_pts([(3.26, 7.96, 2.06), (3.40, 7.90, 1.90), (3.44, 7.87, 1.78)], 8), 0.100, M_YELLOW, res=5)
sph('g_handR', (3.45, 7.85, 1.69), 0.100, M_SKIN2)
# gold star on the chest (ref px 533, 490)
stx, stz = gx(533.0), gz(490.0)
sty = 8.14 - 0.46 * math.sqrt(max(1.0 - ((stx - GX) / 0.72) ** 2 - ((stz - 1.98) / 0.52) ** 2, 0.05))
add('g_chest_star', star_mesh(), (stx, sty - 0.015, stz), (math.pi / 2, 0, 0.15), (0.070, 0.070, 0.16), M_GOLD)
# glowing star + little tree behind the kid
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
