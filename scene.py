"""Clay-style copy of the reference frame (mom holding Olivier bowl on a New-Year veranda).
Run: blender -b --python scene.py -- --out out/copy.png --size 864x1536 --samples 64
Style: matte polymer-clay characters (huge glossy eyes, dark eyelid rims, pink Santa hat,
blonde clay hair), deep wooden veranda, glowing garland, warm room with tree and gifts,
night, snowfall, 50mm lens with shallow DOF.
World units: character head radius = 1.0. Camera at (0,-8.25,1.99) looking +Y, 50mm/36mm.
At the character plane (y=0): 1 px of the 576x1024 reference = 0.0058 units, py 512 = z 1.99,
z = (855 - py) * 0.0058. At the window wall (y=7.2): 1 px = 0.01087 units.
"""
import sys, os, math, random, argparse, time
_T0 = time.time()
def log(m): print('[T %6.1fs] %s' % (time.time() - _T0, m), flush=True)

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--out', default='out/copy.png')
ap.add_argument('--size', default='864x1536')
ap.add_argument('--samples', type=int, default=64)
ap.add_argument('--exposure', type=float, default=0.78)
args = ap.parse_args(argv)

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
    # colour variation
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
    # bump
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

def wood(name, c1, c2, rough=0.5, scale=2.2, axis='X', bump=0.25, coat=0.0):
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
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.14, segments=2, affect='EDGES', profile=0.5)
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
        vs.append((0, 0, 0.0)); vs[0] = (0, 0, 0)
        # bottom ring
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
        # bottom center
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
        n = 10; R = 1.0; r = 0.45; h = 0.18
        for z in (h, -h):
            for i in range(n):
                a = math.pi / 2 + i * math.pi / 5
                rr = R if i % 2 == 0 else r
                vs.append((rr * math.cos(a), rr * math.sin(a), z))
        fs.append(tuple(range(n)))                       # top (+Z)
        fs.append(tuple(range(2 * n - 1, n - 1, -1)))    # bottom
        for i in range(n):
            j = (i + 1) % n
            fs.append((i, j, n + j, n + i))
        return vs, fs
    return _mk('star', build, smooth=False)
def cap_mesh(seg=32, rings=7):
    """Spherical cap around +Z: polar angle 0..pi/2 (unit sphere)."""
    def build():
        vs, fs = [], []
        vs.append((0, 0, 1))
        for r in range(1, rings + 1):
            th = (math.pi / 2) * r / rings
            for s in range(seg):
                ph = 2 * math.pi * s / seg
                vs.append((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
        for s in range(seg):
            fs.append((0, 1 + s, 1 + (s + 1) % seg))
        for r in range(rings - 1):
            a = 1 + r * seg; b = a + seg
            for s in range(seg):
                fs.append((a + s, b + s, b + (s + 1) % seg, a + (s + 1) % seg))
        return vs, fs
    return _mk('cap', build)

def lathe_mesh(name, profile, seg=56):
    """Revolve profile [(r,z), ...] around Z."""
    def build():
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
        return vs, fs
    me = bpy.data.meshes.new(name)
    vs, fs = build()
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

# camera
cd = bpy.data.cameras.new('cam'); cd.lens = 50.0; cd.sensor_width = 36.0; cd.sensor_fit = 'AUTO'; cd.clip_end = 200
cam = bpy.data.objects.new('cam', cd); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (0.0, -8.25, 1.99); cam.rotation_euler = Euler((math.pi / 2, 0.0, 0.0))
focus = bpy.data.objects.new('focus', None); sc.collection.objects.link(focus); focus.location = (0.0, -0.6, 2.0)
cd.dof.use_dof = True; cd.dof.focus_object = focus; cd.dof.aperture_fstop = 1.8

# world
w = bpy.data.worlds.new('world'); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes.get('Background')
bg.inputs['Color'].default_value = (0.012, 0.014, 0.03, 1.0); bg.inputs['Strength'].default_value = 1.0

# ------------------------------------------------------------------ materials
M_SKIN = clay('skin', '#f2c7bb', rough=0.5, sss=0.08, bump=0.4, scale=9.0, var=0.05)
M_SKIN2 = clay('skin_girl', '#f6d8c9', rough=0.5, sss=0.10, bump=0.4, scale=9.0, var=0.05)
M_BLUSH = clay('blush', '#f2a6a8', rough=0.55, sss=0.05, bump=0.3, scale=9.0, var=0.04)
M_NOSE = clay('nose', '#ee9e9a', rough=0.5, sss=0.08, bump=0.35, scale=9.0, var=0.04)
M_EYE = mat('eyewhite', '#fbf8f5', rough=0.07, coat=1.0, coat_r=0.02, spec=0.6)
M_IRIS_D = mat('iris_dark', '#2a6012', rough=0.35, spec=0.5)
M_IRIS_B = mat('iris_bright', '#93d42a', rough=0.35, spec=0.5)
M_PUPIL = mat('pupil', '#070606', rough=0.15, coat=0.6)
M_GLINT = mat('glint', '#ffffff', rough=0.3, emit='#ffffff', es=3.0)
M_RIM = clay('eyelid_rim', '#4a2332', rough=0.5, sss=0.03, bump=0.3, scale=10.0, var=0.08)
M_BAG = clay('eyebag', '#d9a3a3', rough=0.55, sss=0.04, bump=0.25, scale=12.0, var=0.06)
M_WRINK = clay('wrinkle', '#b97a80', rough=0.55, bump=0.1, var=0.05)
M_BROW = clay('brow', '#96572e', rough=0.5, sss=0.03, bump=0.35, scale=10.0, var=0.07)
M_MOUTH = clay('mouth', '#7a3243', rough=0.5, bump=0.2, var=0.05)
M_HAIR = clay('hair_blonde', '#f0d592', rough=0.5, sss=0.05, bump=0.45, scale=8.0, var=0.06)
M_HAIR2 = clay('hair_blonde2', '#e6c985', rough=0.5, sss=0.05, bump=0.45, scale=8.0, var=0.06)
M_HAT = clay('hat_pink', '#e0476f', rough=0.5, sss=0.07, bump=0.45, scale=7.0, var=0.07)
M_TRIM = clay('trim_white', '#f5f0e7', rough=0.55, sss=0.05, bump=0.5, scale=11.0, var=0.05)
M_GOLD = mat('gold', '#e2a81c', rough=0.28, metal=0.95, spec=0.6)
M_LIME = clay('jacket_lime', '#92cf3f', rough=0.5, sss=0.04, bump=0.45, scale=8.0, var=0.07)
M_FEET = clay('feet_white', '#f1ece4', rough=0.55, sss=0.04, bump=0.4, scale=10.0, var=0.05)
M_BOWL = clay('bowl_red', '#c41c2d', rough=0.35, sss=0.02, bump=0.25, scale=7.0, var=0.06, spec=0.55)
M_BOWLW = clay('bowl_white', '#f4efe5', rough=0.45, sss=0.03, bump=0.3, scale=9.0, var=0.04)
M_SALAD_BASE = clay('mayo', '#f2e6c8', rough=0.5, bump=0.5, scale=13.0, var=0.04)
M_POTATO = clay('potato', '#f1e0b2', rough=0.5, bump=0.35, scale=14.0, var=0.08)
M_CARROT = clay('carrot', '#f0801f', rough=0.5, bump=0.35, scale=14.0, var=0.08)
M_HAM = clay('ham', '#f2998f', rough=0.5, bump=0.35, scale=14.0, var=0.08)
M_PEA = clay('pea', '#69b92f', rough=0.4, bump=0.3, scale=14.0, var=0.08)
M_CUC = clay('cucumber', '#c4dd72', rough=0.5, bump=0.35, scale=14.0, var=0.08)
M_EGG = clay('egg', '#f5cf55', rough=0.5, bump=0.35, scale=14.0, var=0.06)
M_WHITE = clay('cube_white', '#f6f1e6', rough=0.5, bump=0.3, scale=14.0, var=0.04)
M_DILL = clay('dill', '#44a436', rough=0.5, bump=0.2, var=0.08)
M_GIRLHAIR = clay('girlhair', '#c9502c', rough=0.5, sss=0.05, bump=0.5, scale=12.0, var=0.08)
M_GIRLHAT = clay('girlhat', '#d8273a', rough=0.45, sss=0.05, bump=0.35, scale=9.0, var=0.06)
M_YELLOW = clay('yellow_cloth', '#f0ae3c', rough=0.5, sss=0.04, bump=0.45, scale=9.0, var=0.07)
M_GIRL_IRIS = mat('girl_iris', '#2bb0a2', rough=0.3, spec=0.5)
M_GIRL_PUP = mat('girl_pupil', '#0c1a22', rough=0.15, coat=0.6)
# set materials
M_FRAME = clay('frame_white', '#efe9de', rough=0.5, bump=0.25, scale=5.0, var=0.05)
M_GOLDTRIM = clay('gold_trim', '#d9a23a', rough=0.33, metal=0.85, bump=0.3, scale=22.0, var=0.08, sss=0.0)
M_REDWOOD = wood('redwood', '#8c2f2b', '#5e1e20', rough=0.5, scale=1.6, axis='X', bump=0.2)
M_REDBEAM = clay('red_beam', '#bf433c', rough=0.5, bump=0.25, scale=6.0, var=0.06)
M_DARKMAROON = mat('dark_maroon', '#2c0d12', rough=0.7)
M_TEAL = clay('teal', '#1d6e6a', rough=0.5, bump=0.3, scale=6.0, var=0.08)
M_TEAL_D = mat('teal_dark', '#124b49', rough=0.6)
M_FLOOR = wood('floor_wood', '#55291f', '#28120d', rough=0.40, scale=2.6, axis='X', bump=0.22, coat=0.30)
M_FLOOR_ROOM = wood('floor_room', '#a15c32', '#6d3a1d', rough=0.55, scale=3.0, axis='X', bump=0.15)
M_BACKWALL = wood('backwall_wood', '#8a4728', '#5d2c18', rough=0.6, scale=2.0, axis='Z', bump=0.1)
M_BATTEN = clay('batten', '#6a341c', rough=0.55, bump=0.15, var=0.06)
M_PINE = clay('pine', '#1d6a37', rough=0.6, bump=0.6, scale=10.0, var=0.12)
M_PINE2 = clay('pine2', '#2b8a48', rough=0.6, bump=0.6, scale=12.0, var=0.12)
M_TREE = clay('tree_green', '#1f7a40', rough=0.55, bump=0.5, scale=7.0, var=0.10)
M_ORNA_RED = mat('orn_red', '#e0222b', rough=0.15, coat=0.9, coat_r=0.03)
M_ORNA_PINK = mat('orn_pink', '#f2679a', rough=0.2, coat=0.8)
M_ORNA_GREEN = mat('orn_green', '#2fae62', rough=0.2, coat=0.8)
M_ORNA_WHITE = mat('orn_white', '#f2ede2', rough=0.25, coat=0.6)
M_GIFT_G = clay('gift_green', '#2f9460', rough=0.45, bump=0.25, scale=8.0, var=0.06)
M_GIFT_P = clay('gift_purple', '#6a3aa3', rough=0.45, bump=0.25, scale=8.0, var=0.06)
M_GIFT_O = clay('gift_orange', '#e08a2a', rough=0.45, bump=0.25, scale=8.0, var=0.06)
M_RIBBON = mat('ribbon_gold', '#e6b437', rough=0.3, metal=0.6)
M_SNOW = mat('snow', '#ffffff', rough=0.4, emit='#ffffff', es=0.9)
M_SHELF = clay('shelf_green', '#1c5747', rough=0.6, bump=0.2, var=0.06)
M_DARKWOOD = clay('dark_wood', '#4a1c1c', rough=0.6, bump=0.2, var=0.06)

def bulb_mat(color, es):
    return mat('bulb_' + color + '_' + str(es), color, rough=0.3, emit=color, es=es)

# ================================================================== CHARACTER (mom)
CX = 0.0
HEAD_C = Vector((-0.03, 0.02, 2.35)); HEAD_R = Vector((1.00, 0.92, 0.95))
def face_y(x, z, c=HEAD_C, r=HEAD_R, out=0.0):
    q = 1.0 - ((x - c.x) / r.x) ** 2 - ((z - c.z) / r.z) ** 2
    q = max(q, 0.02)
    return c.y - r.y * math.sqrt(q) - out

log('head')
sph('head', (HEAD_C.x, HEAD_C.y, HEAD_C.z), (HEAD_R.x, HEAD_R.y, HEAD_R.z), M_SKIN, rot=(0, math.radians(-2), math.radians(2)))

# eyes
EYES = [Vector((-0.36, -0.66, 2.05)), Vector((0.50, -0.66, 2.04))]
ER = [0.40, 0.39]
LOOK = [Vector((-0.11, -1.0, 0.42)), Vector((-0.07, -1.0, 0.33))]
for i, (ec, R) in enumerate(zip(EYES, ER)):
    sph('eyeball%d' % i, ec, R, M_EYE)

def cap_mesh2(deg, seg=40, rings=6):
    key = 'cap_%d' % int(deg * 10)
    if key in _MESH: return _MESH[key]
    tmax = math.radians(deg)
    def build():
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
        return vs, fs
    return _mk(key, build)

for i, (ec, R) in enumerate(zip(EYES, ER)):
    w = LOOK[i].normalized(); a = Vector((0, 0, 1)).cross(w).normalized(); b = w.cross(a).normalized()
    for nm, rad, mm, fac in (('irisd%d' % i, 0.242, M_IRIS_D, 1.010), ('irisb%d' % i, 0.200, M_IRIS_B, 1.022), ('pup%d' % i, 0.140, M_PUPIL, 1.034)):
        ang = math.degrees(math.asin(min(1.0, rad / R)))
        add(nm, cap_mesh2(ang), ec, w.to_track_quat('Z', 'Y').to_euler(), (R * fac,) * 3, mm)
    # specular highlights (painted white clay dots on the pupil)
    def hp(du, dv):
        d = (w + a * du + b * dv).normalized()
        return ec + d * (R * 1.045), d
    p, d = hp(-0.12, 0.14); sph('glint_big%d' % i, p, (0.054, 0.054, 0.018), M_GLINT, orient(d))
    p, d = hp(0.155, -0.095); sph('glint_mid%d' % i, p, (0.028, 0.028, 0.012), M_GLINT, orient(d))
    p, d = hp(0.23, 0.02); sph('glint_s%d' % i, p, (0.015, 0.015, 0.008), M_GLINT, orient(d))

# eyelid rims: heart-shaped dark clay rims around the top of the eyeballs
log('rims')
rim_pts = []
ALPHA = math.radians(68.0)
def rim_ring(ec, R):
    k1 = R * 1.025 * math.sin(ALPHA); ky = ec.y - R * 1.025 * math.cos(ALPHA)
    return k1, ky
k1, ky = rim_ring(EYES[0], ER[0])
for k in range(31):
    th = math.radians(204 + (50 - 204) * k / 30.0)
    rim_pts.append((EYES[0].x + k1 * math.cos(th), ky, EYES[0].z + k1 * math.sin(th)))
rim_pts += [(0.065, min(ky, rim_ring(EYES[1], ER[1])[1]) - 0.01, 2.295)]
k2, ky2 = rim_ring(EYES[1], ER[1])
for k in range(31):
    th = math.radians(130 + (-26 - 130) * k / 30.0)
    rim_pts.append((EYES[1].x + k2 * math.cos(th), ky2, EYES[1].z + k2 * math.sin(th)))
tube('eyelid_rim', rim_pts, 0.050, M_RIM, res=5)
# lower eye bags
for i, (ec, R) in enumerate(zip(EYES, ER)):
    pts = []
    for k in range(21):
        th = math.radians(200 + 140 * k / 20.0)
        pts.append((ec.x + R * 0.80 * math.cos(th), ec.y - R * 0.72, ec.z + R * 0.80 * math.sin(th) - 0.02))
    tube('eyebag%d' % i, pts, 0.021, M_BAG, res=3)
    # small outer-corner wrinkles
    sgn = -1 if i == 0 else 1
    for j, (dz, ln) in enumerate(((0.10, 0.13), (0.0, 0.15), (-0.10, 0.12))):
        ox = ec.x + sgn * (R * 1.02 + 0.03); oz = ec.z + dz - 0.02
        pts = []
        for k in range(7):
            t = k / 6.0
            bx = ox + sgn * ln * t
            bz = oz + (0.05 * math.sin(t * 2.6) + dz * 0.4 * t) * (1 if dz >= 0 else -1) * 0.8
            pts.append((bx, face_y(bx, bz, out=0.012), bz))
        tube('wink%d_%d' % (i, j), pts, 0.009, M_WRINK, res=2)

# eyebrows
for nm, pts, rad in (('browL', [(-0.70, 2.79), (-0.61, 2.87), (-0.49, 2.92), (-0.36, 2.90), (-0.22, 2.835)],
                      [0.036, 0.05, 0.055, 0.05, 0.036]),
                     ('browR', [(0.22, 2.705), (0.32, 2.775), (0.46, 2.81), (0.60, 2.79), (0.74, 2.715)],
                      [0.036, 0.05, 0.055, 0.05, 0.036])):
    # densify along a smooth curve
    pts3 = []
    n = 24
    for k in range(n + 1):
        t = k / n * (len(pts) - 1); i0 = min(int(t), len(pts) - 2); f = t - i0
        x = pts[i0][0] * (1 - f) + pts[i0 + 1][0] * f
        z = pts[i0][1] * (1 - f) + pts[i0 + 1][1] * f
        pts3.append((x, face_y(x, z, out=0.035), z))
    tube(nm, pts3, 0.058, M_BROW, res=4)
    # rounded tapered ends
    for e in (pts3[0], pts3[-1]):
        sph(nm + '_end', (e[0], e[1], e[2]), 0.056, M_BROW)

# nose
sph('nose', (0.02, -0.95, 1.85), (0.155, 0.16, 0.14), M_NOSE)
# mouth (worried wavy little line)
mp = [(-0.21, 1.54), (-0.14, 1.515), (-0.06, 1.527), (0.03, 1.507), (0.11, 1.525), (0.19, 1.513), (0.28, 1.525)]
tube('mouth', [(x, face_y(x, z, out=0.02) - 0.015, z) for x, z in mp], 0.022, M_MOUTH, res=4)

# cheeks blush
for nm, x, z, s in (('blushL', -0.76, 1.72, 0.20), ('blushR', 0.88, 1.70, 0.18)):
    y = face_y(x, z, out=-0.03)
    nrm = Vector(((x - HEAD_C.x) / HEAD_R.x ** 2, (y - HEAD_C.y) / HEAD_R.y ** 2, (z - HEAD_C.z) / HEAD_R.z ** 2)).normalized()
    sph(nm, (x, y, z), (s, s * 0.75, 0.06), M_BLUSH, orient(nrm))

# ---------------------------------------------------------------- hair
log('hair')
# skin crown: fills the forehead so the head stays wide near the top (egg-like clay head)
def crown_y(x, z, out=0.0):
    q = 1.0 - ((x + 0.03) / 0.97) ** 2 - ((z - 2.72) / 0.66) ** 2
    q = max(q, 0.03)
    return 0.06 - 0.88 * math.sqrt(q) - out
sph('crown', (-0.03, 0.06, 2.72), (0.97, 0.88, 0.66), M_SKIN)
# hair cap (top/back of the head, behind the face)
sph('hair_cap', (-0.03, 0.26, 2.76), (1.0, 0.84, 0.64), M_HAIR2)
# wavy blonde bangs across the forehead (under the white trim): two rows of tapered clay locks
bang = [(-0.88, 2.97, 0.135), (-0.77, 3.085, 0.16), (-0.60, 3.14, 0.17), (-0.41, 3.10, 0.16), (-0.21, 3.155, 0.165),
        (0.0, 3.108, 0.155), (0.20, 3.155, 0.165), (0.40, 3.108, 0.16), (0.60, 3.145, 0.17), (0.77, 3.07, 0.16), (0.88, 2.96, 0.135)]
for i, (x, z, s) in enumerate(bang):
    y = crown_y(x, z) - 0.02
    rot = (math.radians(6), math.radians(22 if i % 2 else -20), math.radians(10 if x < 0 else -10))
    sph('bang%d' % i, (x, y, z), (s * 1.12, 0.115, s * 1.06), M_HAIR if i % 2 == 0 else M_HAIR2, rot=rot)
    # pointed lock tip hanging slightly lower
    tx = x + (0.055 if i % 2 else -0.055); tz = z - s * 1.05
    sph('bangtip%d' % i, (tx, crown_y(tx, tz) - 0.045, tz), (s * 0.62, 0.10, s * 0.62), M_HAIR2 if i % 2 == 0 else M_HAIR, rot=rot)
# side braid on the left
for i, (x, y, z, s) in enumerate(((-0.92, -0.30, 3.04, 0.14), (-0.98, -0.27, 2.92, 0.135), (-1.0, -0.24, 2.80, 0.125),
                                  (-0.99, -0.22, 2.69, 0.11), (-0.95, -0.20, 2.60, 0.085))):
    sph('braid%d' % i, (x, y, z), (s, s * 0.95, s * 1.1), M_HAIR if i % 2 == 0 else M_HAIR2,
        rot=(0, math.radians(25 if i % 2 else -20), 0))
# right side hair tuft
for i, (x, y, z, s) in enumerate(((0.94, -0.26, 3.0, 0.135), (0.99, -0.23, 2.89, 0.125), (0.99, -0.21, 2.78, 0.11))):
    sph('tuftR%d' % i, (x, y, z), (s, s * 0.95, s * 1.1), M_HAIR2 if i % 2 else M_HAIR)

# ---------------------------------------------------------------- Santa hat
log('hat')
HAT_C = Vector((0.05, 0.10, 3.22)); HAT_R = Vector((0.90, 0.86, 0.78))
sph('hat', HAT_C, HAT_R, M_HAT, rot=(math.radians(-4), math.radians(-4), 0))
# gold star on the hat
sd = Vector((0.21, -0.86, 0.40)).normalized()
spt = Vector((HAT_C.x + HAT_R.x * sd.x * 1.0, HAT_C.y + HAT_R.y * sd.y, HAT_C.z + HAT_R.z * sd.z))
# push the star onto the ellipsoid surface along sd
s = 1.0 / math.sqrt(((spt.x - HAT_C.x) / HAT_R.x) ** 2 + ((spt.y - HAT_C.y) / HAT_R.y) ** 2 + ((spt.z - HAT_C.z) / HAT_R.z) ** 2)
spt = Vector((HAT_C.x, HAT_C.y, HAT_C.z)) + (spt - Vector((HAT_C.x, HAT_C.y, HAT_C.z))) * s
sn = Vector(((spt.x - HAT_C.x) / HAT_R.x ** 2, (spt.y - HAT_C.y) / HAT_R.y ** 2, (spt.z - HAT_C.z) / HAT_R.z ** 2)).normalized()
st = add('hat_star', star_mesh(), spt + sn * 0.015, orient(sn), (0.175, 0.175, 0.30), M_GOLD)
st.rotation_euler.rotate_axis('Z', math.radians(12))
# pompom
sph('pompom', (0.81, 0.07, 3.86), 0.17, M_TRIM)
for i in range(6):
    an = i * 1.05
    sph('pompom_b%d' % i, (0.81 + 0.10 * math.cos(an), 0.07 + 0.10 * math.sin(an), 3.86 + 0.07 * math.sin(an * 2.3)), 0.10, M_TRIM)
# trim band: thick white clay roll + rib bumps
trim_arc = [(-0.86, 3.19), (-0.72, 3.265), (-0.52, 3.31), (-0.28, 3.33), (-0.02, 3.34), (0.24, 3.33), (0.50, 3.30), (0.72, 3.25), (0.88, 3.16)]
tp = []
for x, z in trim_arc:
    q = max(0.04, 1 - ((x - HAT_C.x) / HAT_R.x) ** 2 - ((z - HAT_C.z) / HAT_R.z) ** 2)
    y = HAT_C.y - HAT_R.y * math.sqrt(q) - 0.02
    tp.append((x, y, z))
def densify(pts, n=40):
    out = []
    for k in range(n + 1):
        t = k / n * (len(pts) - 1); i0 = min(int(t), len(pts) - 2); f = t - i0
        out.append(tuple(pts[i0][j] * (1 - f) + pts[i0 + 1][j] * f for j in range(3)))
    return out
tp_d = densify(tp, 48)
tube('trim_roll', tp_d, 0.155, M_TRIM, res=5)
for k in range(1, 30, 2):
    p = tp_d[int(k * 48 / 30)]
    sph('trim_bump%d' % k, (p[0], p[1] - 0.03, p[2] + 0.005), (0.10, 0.135, 0.155), M_TRIM, rot=(0.1, 0.3 * math.sin(k), 0))

# ---------------------------------------------------------------- body
log('body')
sph('torso', (0.0, 0.05, 0.86), (0.62, 0.48, 0.55), M_LIME)
sph('sleeveL', (-0.84, -0.05, 0.93), (0.21, 0.27, 0.32), M_LIME, rot=(0, math.radians(-12), 0))
sph('sleeveR', (0.87, -0.05, 0.96), (0.21, 0.27, 0.31), M_LIME, rot=(0, math.radians(12), 0))
sph('footL', (-0.34, -0.26, 0.135), (0.195, 0.27, 0.15), M_FEET)
sph('footR', (0.27, -0.26, 0.135), (0.195, 0.27, 0.15), M_FEET)

# ---------------------------------------------------------------- bowl of Olivier
log('bowl')
BC = Vector((0.03, -0.70, 0.0))
prof = [(0.0, 0.055), (0.30, 0.055), (0.46, 0.07), (0.58, 0.14), (0.70, 0.28), (0.79, 0.45), (0.845, 0.62),
        (0.868, 0.78), (0.862, 0.88), (0.855, 0.95), (0.80, 0.955), (0.76, 0.90), (0.0, 0.88)]
bm_ = lathe_mesh('bowl_mesh', prof, seg=64)
add('bowl', bm_, (BC.x, BC.y, 0.0), (0, 0, 0), (1, 1, 1), M_BOWL)
# gold rim + white wavy band
add('rim_gold', torus_mesh(64, 12, 1.0, 0.035), (BC.x, BC.y, 0.995), (0, 0, 0), (0.855, 0.855, 1.0), M_GOLD)
add('rim_white', torus_mesh(64, 12, 1.0, 0.040), (BC.x, BC.y, 0.905), (0, 0, 0), (0.872, 0.872, 1.0), M_BOWLW)
add('rim_white2', torus_mesh(64, 10, 1.0, 0.028), (BC.x, BC.y, 0.855), (0, 0, 0), (0.880, 0.880, 1.0), M_BOWLW)
# white dots row under the band
for k in range(26):
    a = math.radians(-86 + 172 * k / 25.0)
    rr = 0.878
    sph('bowl_dot%d' % k, (BC.x + rr * math.sin(a), BC.y - rr * math.cos(a), 0.845), (0.020, 0.020, 0.020), M_BOWLW)
# white stars on the bowl front
def bowl_r(z):
    for i in range(len(prof) - 1):
        (r0, z0), (r1, z1) = prof[i], prof[i + 1]
        if z0 <= z <= z1 and r1 > r0:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
    return 0.8
for i, (sx, sz, sr) in enumerate(((-0.40, 0.44, 0.105), (-0.02, 0.37, 0.11), (0.38, 0.45, 0.105), (-0.68, 0.60, 0.085), (0.68, 0.62, 0.085), (-0.22, 0.66, 0.07), (0.22, 0.68, 0.07))):
    rr = bowl_r(sz)
    dx = sx - BC.x
    yy = BC.y - math.sqrt(max(0.01, rr * rr - dx * dx)) - 0.008
    beta = math.atan2(dx, -(yy - BC.y))
    o = add('bowl_star%d' % i, star_mesh(), (sx, yy, sz), (math.pi / 2, 0, beta), (sr, sr, 0.22), M_BOWLW)
    o.rotation_euler.rotate_axis('Y', math.radians(15 * (1 if i % 2 else -1)))

# salad mound
log('salad')
SC = Vector((BC.x, BC.y, 0.895)); SR = Vector((0.785, 0.775, 0.55))
sph('salad_base', SC, SR, M_SALAD_BASE)
CUBE = claycube_mesh()
palette = [M_POTATO] * 30 + [M_CARROT] * 14 + [M_HAM] * 14 + [M_CUC] * 9 + [M_EGG] * 8 + [M_WHITE] * 10 + [M_POTATO] * 6
random_s = random.Random(5)
count = 190
for k in range(count):
    # uniform on a spheroid cap (theta 0..82 deg)
    ct = random_s.uniform(math.cos(math.radians(88)), 1.0)
    th = math.acos(ct); ph = random_s.uniform(0, 2 * math.pi)
    d = Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
    if d.z < -0.05: d.z = abs(d.z)
    p = Vector((SC.x + SR.x * d.x, SC.y + SR.y * d.y, SC.z + SR.z * d.z)) * 1.0
    p.z = SC.z + SR.z * d.z
    p.x = SC.x + SR.x * d.x; p.y = SC.y + SR.y * d.y
    # rim clipping: keep inside bowl radius 0.80
    rd = math.hypot(p.x - BC.x, p.y - BC.y)
    if rd > 0.79:
        p.x = BC.x + (p.x - BC.x) * 0.79 / rd; p.y = BC.y + (p.y - BC.y) * 0.79 / rd
    s = random_s.uniform(0.085, 0.122)
    o = add('cube%d' % k, CUBE, p, (random_s.uniform(0, 3.1), random_s.uniform(0, 3.1), random_s.uniform(0, 3.1)),
            (s, s * random_s.uniform(0.85, 1.1), s * random_s.uniform(0.7, 0.95)), random_s.choice(palette))
# peas as green spheres
for k in range(64):
    ct = random_s.uniform(math.cos(math.radians(86)), 1.0)
    th = math.acos(ct); ph = random_s.uniform(0, 2 * math.pi)
    d = Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
    p = Vector((BC.x + (SR.x + 0.01) * d.x, BC.y + (SR.y + 0.01) * d.y, SC.z + (SR.z + 0.012) * d.z))
    rd = math.hypot(p.x - BC.x, p.y - BC.y)
    if rd > 0.80:
        p.x = BC.x + (p.x - BC.x) * 0.80 / rd; p.y = BC.y + (p.y - BC.y) * 0.80 / rd
    rr = random_s.uniform(0.058, 0.080)
    sph('pea%d' % k, p, (rr, rr, rr * 0.9), M_PEA)
# dill shreds
for k in range(34):
    a0 = random_s.uniform(0, 2 * math.pi); r0 = random_s.uniform(0.0, 0.40)
    x0 = BC.x + r0 * math.cos(a0); y0 = BC.y + r0 * math.sin(a0) * 0.95
    ln = random_s.uniform(0.22, 0.42); ang = random_s.uniform(0, math.pi)
    pts = []
    for j in range(9):
        t = j / 8.0 - 0.5
        x = x0 + ln * t * math.cos(ang); y = y0 + ln * t * math.sin(ang)
        rr = math.hypot(x - BC.x, y - BC.y)
        zz = SC.z + SR.z * math.sqrt(max(0.05, 1 - (rr / SR.x) ** 2)) + 0.055 + 0.02 * math.sin(t * 9 + k)
        pts.append((x, y, zz))
    tube('dill%d' % k, pts, 0.019, M_DILL, res=2)

# ================================================================== VERANDA
log('veranda')
WY = 7.2   # wall front plane
def wbox(name, x0, x1, z0, z1, y0, y1, mm):
    return box(name, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), mm)
# floor planks (veranda) from y=-3.5 to WY
plank_w = 1.18
y = -3.6; k = 0
floor_under = wbox('floor_under', -7, 7, -0.12, -0.02, -3.6, WY + 0.3, mat('floor_dark', '#120a08', rough=0.8))
while y < WY - 0.05:
    y1 = min(y + plank_w, WY)
    b = wbox('plank%d' % k, -6.5, 6.5, -0.06, 0.0, y + 0.012, y1 - 0.012, M_FLOOR)
    k += 1; y = y1
# room floor
wbox('room_floor', -5.5, 1.7, -0.06, 0.004, WY, 12.0, M_FLOOR_ROOM)
wbox('room_floor_r', 1.7, 5.5, -0.06, 0.004, WY, 12.0, wood('floor_room_r', '#7a4226', '#4f2614', rough=0.6, scale=3.0, axis='X', bump=0.15))
# interior back walls
wbox('backwall', -5.0, 1.72, 0.0, 6.6, 11.6, 11.85, M_BACKWALL)
for i in range(12):
    xb = -4.6 + i * 0.62
    if -4.9 < xb < 1.6:
        wbox('batten%d' % i, xb - 0.035, xb + 0.035, 0.0, 6.6, 11.54, 11.6, M_BATTEN)
wbox('rail', -5.0, 1.72, 3.35, 3.45, 11.5, 11.6, M_BATTEN)
wbox('room_wall_l', -5.2, -5.0, 0.0, 6.6, WY, 11.8, M_BACKWALL)
wbox('room_ceil', -5.5, 1.8, 6.55, 6.7, WY, 12.0, clay('room_ceil', '#7a4a2e', rough=0.6, bump=0.1, var=0.05))
# right room back / side
wbox('backwall_r', 1.7, 5.5, 0.0, 7.6, 11.0, 11.25, M_DARKWOOD)
wbox('room_ceil_r', 1.8, 5.5, 6.5, 6.7, WY, 11.2, M_DARKWOOD)
# shelves / dark green cabinet behind the girl
wbox('shelf_r1', 2.55, 3.05, 2.9, 3.35, 9.9, 10.4, M_SHELF)
wbox('shelf_r2', 3.15, 3.45, 2.5, 3.9, 9.9, 10.4, M_SHELF)
wbox('shelf_r3', 2.2, 2.5, 2.3, 3.5, 10.1, 10.4, clay('teal_mid', '#1a5c52', rough=0.6, bump=0.2, var=0.06))

# window wall pieces (y 7.05 .. 7.33)
Y0, Y1 = 7.05, 7.33
wbox('top_beam', -3.85, 3.85, 6.88, 7.18, Y0 - 0.03, Y1 + 0.02, M_FRAME)
wbox('mid_beam', -3.85, 3.85, 5.82, 6.09, Y0 - 0.02, Y1 + 0.02, M_FRAME)
wbox('red_band', -3.85, 3.85, 7.18, 7.36, Y0, Y0 + 0.36, M_REDBEAM)
wbox('upper_wall', -4.2, 4.2, 7.36, 9.2, Y0 + 0.05, Y1 + 0.2, M_REDWOOD)
wbox('plank_line', -4.2, 4.2, 7.60, 7.64, Y0 + 0.03, Y0 + 0.06, mat('plank_line', '#5e1e20', rough=0.6))
# posts
wbox('postA', -2.84, -2.44, 0.0, 6.88, Y0, Y1, M_FRAME)
wbox('postB', 1.57, 1.98, 0.0, 6.88, Y0 - 0.02, Y1, M_FRAME)
wbox('postL', -3.85, -3.55, 0.0, 6.88, Y0, Y1, M_FRAME)
wbox('postR', 3.42, 3.85, 0.0, 6.88, Y0, Y1, M_FRAME)
# gold strips on the posts (front)
wbox('goldA', -2.755, -2.525, 1.63, 6.88, Y0 - 0.035, Y0, M_GOLDTRIM)
wbox('goldB', 1.63, 1.84, 1.63, 6.88, Y0 - 0.04, Y0 - 0.005, M_GOLDTRIM)
# transom dark backing
wbox('transom_dark', -4.2, 4.2, 6.05, 6.92, 7.50, 7.55, M_DARKMAROON)
# sills (left & right windows)
wbox('sillL', -3.55, -2.84, 1.63, 1.90, 6.86, 7.42, M_FRAME)
wbox('sillR', 1.98, 3.42, 1.63, 1.90, 6.86, 7.42, M_FRAME)
# teal wainscot below sills
wbox('tealL', -3.55, -2.84, 0.0, 1.63, 7.1, 7.4, M_TEAL)
wbox('tealR', 1.98, 3.42, 0.0, 1.63, 7.1, 7.4, M_TEAL)
for i in range(1, 4):
    xx = 1.98 + i * (1.44 / 4)
    wbox('tealR_g%d' % i, xx - 0.018, xx + 0.018, 0.0, 1.63, 7.07, 7.10, M_TEAL_D)
for i in range(1, 2):
    xx = -3.55 + i * (0.71 / 2)
    wbox('tealL_g%d' % i, xx - 0.018, xx + 0.018, 0.0, 1.63, 7.07, 7.10, M_TEAL_D)

# interior window frame trim (wooden lining inside the central opening) - adds depth
wbox('inner_top', -2.46, 1.57, 5.78, 5.86, 7.33, 7.95, M_BATTEN)
wbox('inner_sideL', -2.50, -2.44, 0.0, 5.86, 7.33, 7.95, M_BATTEN)
wbox('inner_sideR', 1.55, 1.61, 0.0, 5.86, 7.33, 7.95, M_BATTEN)

# ---------------------------------------------------------------- interior: tree, gifts
log('tree')
TX, TY = -2.78, 9.45
add('trunk', cone_mesh(0.0, 24), (TX, TY, 0.0), (0, 0, 0), (0.2, 0.2, 2.9), clay('trunk', '#5a3418', rough=0.6, bump=0.2, var=0.08))
layers = [(1.52, 2.3, 3.55), (1.30, 3.05, 4.15), (1.05, 3.70, 4.75), (0.82, 4.30, 5.25), (0.56, 4.85, 5.80)]
for i, (r, z0, z1) in enumerate(layers):
    add('tree_l%d' % i, cone_mesh(0.0, 36), (TX, TY, z0), (0, 0, i * 0.4), (r, r, z1 - z0), M_TREE if i % 2 == 0 else clay('tree_green2', '#1a6c38', rough=0.55, bump=0.5, scale=7.0, var=0.10))
# ornaments + lights on the tree (front/right facing side)
rs = random.Random(11)
for k in range(46):
    li = rs.randrange(len(layers)); r, z0, z1 = layers[li]
    tt = rs.uniform(0.15, 0.9)
    zz = z0 + (z1 - z0) * tt
    rr = r * (1.0 - 0.95 * tt) * 0.96
    ang = rs.uniform(-math.pi * 0.95, math.pi * 0.45)   # facing -Y and +X
    px_ = TX + rr * math.cos(ang) * -1.0 if False else TX - rr * math.cos(ang) * 1.0
    py_ = TY - rr * abs(math.sin(ang)) - 0.04
    px_ = TX + rr * math.cos(ang)
    if k % 3 == 2:
        sph('tlight%d' % k, (px_, py_, zz), 0.055, bulb_mat('#ffdf9c', 16))
    else:
        mm = (M_ORNA_RED, M_ORNA_RED, M_ORNA_WHITE, M_ORNA_RED, M_ORNA_GREEN)[k % 5]
        sph('torn%d' % k, (px_, py_, zz), rs.uniform(0.10, 0.135), mm)
star_t = add('tree_star', star_mesh(), (TX, TY, 5.92), (math.pi / 2, 0, 0), (0.24, 0.24, 0.3), mat('star_gold', '#ffcf4a', rough=0.3, metal=0.6, emit='#ffc23a', es=3.5))
# gifts
def gift(name, c, size, mm, ribbon=True):
    box(name, (c[0], c[1], c[2] + size[2] / 2), size, mm)
    if ribbon:
        box(name + '_rb1', (c[0], c[1], c[2] + size[2] / 2), (size[0] * 0.16, size[1] * 1.03, size[2] * 1.03), M_RIBBON)
        box(name + '_rb2', (c[0], c[1], c[2] + size[2] / 2), (size[0] * 1.03, size[1] * 0.16, size[2] * 1.03), M_RIBBON)
gift('gift_g', (-2.22, 8.75, 0.0), (0.52, 0.46, 0.50), M_GIFT_G)
gift('gift_p', (-1.86, 8.95, 0.0), (0.62, 0.55, 0.68), M_GIFT_P)
gift('gift_o', (-1.60, 8.62, 0.0), (0.40, 0.36, 0.36), M_GIFT_O, ribbon=False)
gift('gift_g2', (-2.50, 9.0, 0.0), (0.5, 0.5, 0.74), M_GIFT_G, ribbon=True)

# ---------------------------------------------------------------- little girl in the right window
log('girl')
GX, GY = 3.15, 8.15
ghead = Vector((GX, GY, 2.42)); gr = 0.74
sph('g_head', ghead, (gr, gr * 0.95, gr), M_SKIN2)
# eyes (teal iris)
for i, (dx, rr) in enumerate(((-0.29, 0.255), (0.29, 0.255))):
    ec = Vector((ghead.x + dx, GY - gr * 0.82, 2.72))
    sph('g_eye%d' % i, ec, rr, M_EYE)
    w = Vector((0.0, -1.0, 0.05)).normalized()
    for nm, rad, mm, fac in (('g_id%d' % i, 0.148, M_GIRL_IRIS, 1.012), ('g_ip%d' % i, 0.094, M_GIRL_PUP, 1.040)):
        ang = math.degrees(math.asin(min(1.0, rad / rr)))
        add(nm, cap_mesh2(ang), ec, w.to_track_quat('Z', 'Y').to_euler(), (rr * fac,) * 3, mm)
    a = Vector((0, 0, 1)).cross(w).normalized(); b = w.cross(a).normalized()
    p = ec + (w + a * -0.18 + b * 0.22).normalized() * (rr * 1.05)
    sph('g_glint%d' % i, p, (0.046, 0.046, 0.015), M_GLINT, orient((p - ec)))
    # dark rim above
    pts = []
    for kk in range(15):
        th = math.radians(165 + 200 * kk / 14.0)
        pts.append((ec.x + rr * 1.04 * math.cos(th), ec.y - 0.02, ec.z + rr * 1.04 * math.sin(th)))
    tube('g_rim%d' % i, pts, 0.030, M_RIM, res=3)
# nose + smile + blush
sph('g_nose', (GX - 0.02, GY - gr * 0.98, 2.46), (0.085, 0.085, 0.075), M_NOSE)
sp = []
for k in range(13):
    t = k / 12.0 * 2 - 1
    sp.append((GX - 0.06 + 0.2 * t, GY - gr * 0.93 + 0.04 * t * t, 2.27 + 0.045 * t * t - 0.02 * (1 - t * t)))
# place the smile on the face surface
sp2 = []
for k in range(13):
    t = k / 12.0 * 2 - 1
    x = GX - 0.08 + 0.17 * t; z = 2.225 + 0.05 * t * t
    yy = GY - gr * math.sqrt(max(0.05, 1 - ((x - GX) / gr) ** 2 - ((z - ghead.z) / gr) ** 2)) - 0.012
    sp2.append((x, yy, z))
tube('g_smile', sp2, 0.026, M_MOUTH, res=4)
for dx in (-0.46, 0.42):
    x = GX + dx; z = 2.36
    yy = GY - gr * math.sqrt(max(0.05, 1 - ((x - GX) / gr) ** 2 - ((z - ghead.z) / gr) ** 2)) + 0.0
    nrm = Vector(((x - GX) / gr ** 2, (yy - GY) / gr ** 2, (z - ghead.z) / gr ** 2)).normalized()
    sph('g_blush', (x, yy - 0.01, z), (0.14, 0.11, 0.05), M_BLUSH, orient(nrm))
# hair: cluster of clay curls
rsg = random.Random(21)
for k in range(46):
    ph = rsg.uniform(0, 2 * math.pi); th = rsg.uniform(0.15, 1.35)
    d = Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph) * 0.7 - 0.25, math.cos(th)))
    # keep the face clear: skip curls in front lower area
    if d.y < -0.35 and d.z < 0.45 and abs(d.x) < 0.55:
        continue
    p = Vector((GX, GY, ghead.z)) + Vector((d.x * 0.78, d.y * 0.74, d.z * 0.78))
    rr = rsg.uniform(0.15, 0.20)
    sph('g_curl%d' % k, p, (rr, rr, rr * 0.95), M_GIRLHAIR if k % 3 else clay('girlhair2', '#d06a3e', rough=0.5, sss=0.05, bump=0.5, scale=12.0, var=0.08))
# fringe row above the eyes
for k in range(7):
    x = GX - 0.55 + k * 0.185
    z = 3.03 + 0.03 * math.cos(k * 1.7)
    yy = GY - 0.60 - 0.06 * abs(math.sin(k * 2.1))
    sph('g_fr%d' % k, (x, yy, z), (0.155, 0.15, 0.13), M_GIRLHAIR if k % 2 else clay('girlhair3', '#c9643c', rough=0.5, sss=0.05, bump=0.5, scale=12.0, var=0.08))
# hat: tilted red cone + white trim + pom
hx_, hy_, hz_ = GX - 0.18, GY - 0.25, 3.12
hat_o = add('g_hat', cone_mesh(0.0, 36), (hx_, hy_, hz_), (math.radians(-8), math.radians(-22), 0), (0.41, 0.41, 0.88), M_GIRLHAT)
add('g_trim', torus_mesh(40, 12, 1.0, 0.30), (hx_ + 0.02, hy_, hz_ - 0.02), (math.radians(-8), math.radians(-22), 0), (0.39, 0.39, 0.9), M_TRIM)
sph('g_pom', (hx_ - 0.33, hy_, hz_ + 0.82), 0.11, M_TRIM)
sph('g_bell', (hx_ - 0.22, hy_ - 0.14, hz_ + 0.12), 0.07, M_GOLD)
# body (yellow clay outfit)
sph('g_body', (GX, GY, 1.72), (0.62, 0.50, 0.62), M_YELLOW)
sph('g_armL', (GX - 0.68, GY - 0.12, 2.00), (0.20, 0.22, 0.28), M_YELLOW, rot=(0, math.radians(-25), 0))
sph('g_armR', (GX + 0.62, GY - 0.12, 2.02), (0.20, 0.22, 0.28), M_YELLOW, rot=(0, math.radians(20), 0))
sph('g_handL', (GX - 0.80, GY - 0.22, 2.16), 0.135, M_SKIN2)
add('g_chest_star', star_mesh(), (GX - 0.05, GY - 0.50, 1.86), (math.pi / 2, 0, 0), (0.09, 0.09, 0.25), M_GOLD)
# mini tree with glowing star behind the girl
add('g_minitree', cone_mesh(0.0, 24), (GX + 0.22, GY + 0.9, 3.3), (0, 0, 0), (0.30, 0.30, 0.80), M_TREE)
add('g_ministar', star_mesh(), (GX + 0.22, GY + 0.9, 4.28), (math.pi / 2, 0, 0), (0.20, 0.20, 0.3), mat('ministar', '#fff0c0', rough=0.3, emit='#ffe2a0', es=9.0))

# ---------------------------------------------------------------- garland
log('garland')
sag = 0.30; anchors = [-3.9, -1.95, 0.0, 1.95, 3.9]
GY_ = 6.86; GZ = 7.15
bulb_cols = ['#fff1d6', '#ffc4d4', '#c9f3e2', '#ffd9b3', '#ffffff', '#cfe6ff', '#fff1d6', '#ffc4d4']
bulb_mats = [bulb_mat(c, 14.0) for c in bulb_cols]
for si in range(len(anchors) - 1):
    xa, xb = anchors[si], anchors[si + 1]
    pts = []
    for k in range(17):
        t = k / 16.0
        pts.append((xa + (xb - xa) * t, GY_, GZ - 4 * sag * t * (1 - t) + 0.02 * math.sin(k * 2.1 + si)))
    tube('pine%d' % si, pts, 0.095, M_PINE, res=4)
    rs2 = random.Random(100 + si)
    for k in range(70):
        t = rs2.random()
        x = xa + (xb - xa) * t; z = GZ - 4 * sag * t * (1 - t)
        dy = rs2.uniform(-0.11, 0.11); dz = rs2.uniform(-0.10, 0.11)
        rr = rs2.uniform(0.05, 0.085)
        sph('needle%d_%d' % (si, k), (x + rs2.uniform(-0.10, 0.10), GY_ + dy - 0.02, z + dz), (rr, rr, rr * 1.15),
            M_PINE2 if k % 2 else M_PINE, rot=(rs2.uniform(0, 3), rs2.uniform(0, 3), rs2.uniform(0, 3)))
    nb = 8
    for k in range(nb):
        t = (k + 0.5) / nb
        x = xa + (xb - xa) * t; z = GZ - 4 * sag * t * (1 - t)
        mm = bulb_mats[(si * nb + k) % len(bulb_mats)]
        sph('bulb%d_%d' % (si, k), (x, GY_ - 0.13, z - 0.075), (0.058, 0.058, 0.105), mm)
        sph('bulbcap%d_%d' % (si, k), (x, GY_ - 0.13, z + 0.03), (0.035, 0.035, 0.035), mat('bulbcap', '#e8dcc0', rough=0.5))
# ornaments on the garland
sph('gorn_gold1', (-1.95, GY_ - 0.12, 7.10), 0.14, M_GOLD)
sph('gorn_pink1', (-3.05, GY_ - 0.10, 7.12), 0.11, M_ORNA_PINK)
sph('gorn_gold2', (0.0, GY_ - 0.12, 7.08), 0.13, M_GOLD)
sph('gorn_green1', (0.98, GY_ - 0.10, 7.10), 0.10, M_ORNA_GREEN)
sph('gorn_gold3', (1.95, GY_ - 0.12, 7.10), 0.14, M_GOLD)
sph('gorn_pink2', (2.32, GY_ - 0.10, 7.17), 0.115, M_ORNA_PINK)
sph('gorn_red1', (2.92, GY_ - 0.12, 7.10), 0.13, M_ORNA_RED)
sph('gorn_gold4', (3.5, GY_ - 0.08, 7.12), 0.12, M_GOLD)
# big hanging gold bauble near the right post
tube('thread_gold', [(1.72, 6.80, 7.05), (1.72, 6.80, 5.25)], 0.010, mat('thread', '#caa25a', rough=0.5))
sph('hang_gold', (1.72, 6.80, 5.25), 0.145, M_GOLD)
sph('hang_gold_cap', (1.72, 6.80, 5.385), (0.05, 0.05, 0.04), M_GOLD)

# ---------------------------------------------------------------- snow
log('snow')
rs3 = random.Random(99)
for k in range(52):
    x = rs3.uniform(-1.7, 1.7); y = rs3.uniform(-3.0, 6.2); z = rs3.uniform(0.25, 4.9)
    rr = rs3.uniform(0.007, 0.016)
    sph('snow%d' % k, (x, y, z), rr, M_SNOW)

# ---------------------------------------------------------------- lights
log('lights')
def area(name, loc, target, energy, size, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, 'AREA'); ld.energy = energy; ld.size = size; ld.color = color
    o = bpy.data.objects.new(name, ld); sc.collection.objects.link(o)
    o.location = loc
    d = Vector(target) - Vector(loc)
    o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return o
def point(name, loc, energy, color, radius=0.2):
    ld = bpy.data.lights.new(name, 'POINT'); ld.energy = energy; ld.color = color; ld.shadow_soft_size = radius
    o = bpy.data.objects.new(name, ld); sc.collection.objects.link(o); o.location = loc
    return o
area('key', (-3.2, -5.2, 5.8), (0.0, 0.0, 2.0), 1280.0, 5.0, (1.0, 0.90, 0.78))
area('fill', (3.8, -4.6, 2.8), (0.0, 0.0, 1.6), 320.0, 4.0, (1.0, 0.86, 0.90))
area('rim', (0.8, 1.6, 6.4), (0.0, 0.0, 2.4), 420.0, 3.0, (1.0, 0.90, 0.80))
area('front_low', (0.0, -5.5, 0.6), (0.0, -0.7, 0.9), 170.0, 3.0, (1.0, 0.90, 0.82))
area('back_l', (-1.6, 1.1, 4.6), (-0.3, 0.0, 2.6), 220.0, 2.0, (1.0, 0.88, 0.80))
point('room_light', (-1.5, 9.3, 4.3), 640.0, (1.0, 0.70, 0.42), 0.35)
point('room_light2', (-2.3, 8.8, 1.5), 130.0, (1.0, 0.68, 0.38), 0.3)
point('room_light3', (0.6, 9.6, 3.0), 320.0, (1.0, 0.72, 0.45), 0.3)
point('girl_light', (2.5, 7.5, 3.3), 170.0, (1.0, 0.80, 0.58), 0.25)
point('girl_light2', (2.3, 6.8, 2.9), 50.0, (1.0, 0.85, 0.7), 0.25)
point('garland_glow', (0.0, 6.2, 6.9), 120.0, (1.0, 0.72, 0.55), 0.5)
point('garland_glow2', (-2.5, 6.2, 6.9), 80.0, (1.0, 0.72, 0.55), 0.5)
point('garland_glow3', (2.5, 6.2, 6.9), 80.0, (1.0, 0.72, 0.55), 0.5)

# ---------------------------------------------------------------- colour management + render
try:
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Punchy'
except Exception as e:
    log('view settings: %s' % e)
sc.view_settings.exposure = args.exposure
log('render %dx%d samples=%d objects=%d' % (W, H, args.samples, len(sc.collection.objects)))
bpy.ops.render.render(write_still=True)
log('done -> %s' % args.out)
