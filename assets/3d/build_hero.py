"""
CineTicket 3D hero - "Retro film projector casting a beam onto a glowing cinema screen"
=========================================================================================
Procedural Blender (5.x, bpy) generator. Builds the whole composition from primitives
(no external assets, no image textures, Principled BSDF materials only), renders the
poster still (WebP) and exports the optimised GLB for React Three Fiber.

Usage (from the repository root):
    blender -b --factory-startup -P assets/3d/build_hero.py
    blender -b --factory-startup -P assets/3d/build_hero.py -- --preview
    blender -b --factory-startup -P assets/3d/build_hero.py -- --preview --view back
    blender -b --factory-startup -P assets/3d/build_hero.py -- --no-render --no-export

Flags after "--":
    --preview          fast 1280x720 PNG preview -> assets/3d/_preview_<view>.png (no GLB / no poster)
    --view NAME        poster | front | three_quarter | left | right | back | top   (camera; default poster)
    --no-export        skip GLB export
    --no-render        skip poster render
    --out PATH         override output directory for previews / poster / glb
    --vt NAME          view transform (default AgX)
    --look NAME        look (default "AgX - Punchy")
    --exp FLOAT        exposure (default 0.0)
    --fog FLOAT        volumetric fog density for the poster render (default 0.07; 0 = off)
"""
import bpy
import bmesh
import math
import sys
import time
from mathutils import Vector, Matrix, Euler

T0 = time.time()
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, default=None):
    if name in ARGS:
        i = ARGS.index(name)
        if i + 1 < len(ARGS):
            return ARGS[i + 1]
    return default


PREVIEW = "--preview" in ARGS
NO_EXPORT = "--no-export" in ARGS
NO_RENDER = "--no-render" in ARGS
VIEW = arg("--view", "poster")
VT = arg("--vt", "AgX")
LOOK = arg("--look", "AgX - Punchy")
EXPOSURE = float(arg("--exp", "0.0"))
FOG = float(arg("--fog", "0.07"))

try:
    _f = __file__.replace("\\", "/")
    HERE = _f.rsplit("/", 1)[0] if "/" in _f else "."
except NameError:
    HERE = "assets/3d"
OUT = arg("--out", HERE)
BG_HEX = "#07070b"          # site background the poster matches
WORLD_HEX = "#07070a"       # world colour fed to AgX (a hair less blue than the site bg, tuned so the render matches)
WORLD_STRENGTH = 7.6        # lifted so poster corners land on ~rgb(7,7,13) vs site bg #07070b

rad = math.radians

# =====================================================================================
# 0. Fresh scene
# =====================================================================================
bpy.ops.wm.read_homefile(use_empty=True)
sc = bpy.context.scene
sc.name = "CineTicketHero"
sc.unit_settings.system = "METRIC"
sc.render.engine = "BLENDER_EEVEE"

# =====================================================================================
# 1. Materials (Principled BSDF only -> glTF PBR friendly)
# =====================================================================================
MATS = {}


def _lin(v):
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def hexlin(h, a=1.0):
    h = h.lstrip("#")
    return (_lin(int(h[0:2], 16) / 255.0), _lin(int(h[2:4], 16) / 255.0), _lin(int(h[4:6], 16) / 255.0), a)


def make_mat(name, base, metallic=0.0, rough=0.5, emit=None, strength=0.0, alpha=1.0,
             blended=False, double=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = None
    for n in m.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            bsdf = n
    bc = hexlin(base, alpha)
    bsdf.inputs["Base Color"].default_value = bc
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Alpha"].default_value = alpha
    if emit is not None:
        bsdf.inputs["Emission Color"].default_value = hexlin(emit)
        bsdf.inputs["Emission Strength"].default_value = strength
    m.use_backface_culling = not (blended or double)
    if blended:
        m.surface_render_method = "BLENDED"
        m.blend_method = "BLEND"
        try:
            m.use_transparency_overlap = False
        except Exception:
            pass
    m.diffuse_color = bc
    MATS[name] = m
    return m


M = {}
M["charcoal"] = make_mat("Charcoal", "#282a34", 0.4, 0.42)
M["charcoal_flat"] = make_mat("CharcoalFlat", "#2c2e39", 0.4, 0.40, double=True)
M["charcoal_gloss"] = make_mat("CharcoalGloss", "#1e2029", 0.7, 0.22)
M["dark_metal"] = make_mat("DarkMetal", "#2b2d38", 0.9, 0.3)
M["brass"] = make_mat("Brass", "#e6a544", 0.7, 0.32)
M["brass_ring"] = make_mat("BrassGlow", "#f5b642", 0.8, 0.3, emit="#f5b642", strength=1.1)
M["red_velvet"] = make_mat("RedVelvet", "#9c0f27", 0.0, 0.80, double=True)
M["red_carpet"] = make_mat("RedCarpet", "#6e0a1c", 0.0, 0.74)
M["red_film"] = make_mat("RedFilm", "#8a1024", 0.1, 0.38)
M["red_ticket"] = make_mat("RedTicket", "#b3122e", 0.0, 0.5)
M["paper"] = make_mat("TicketPaper", "#f3d48c", 0.0, 0.55)
M["ink"] = make_mat("Ink", "#2a1c12", 0.0, 0.6)
# emissives
M["screen"] = make_mat("ScreenAmber", "#b34c08", 0.0, 0.45, emit="#ff8a12", strength=1.0)
M["sun"] = make_mat("ScreenSun", "#ffe9ba", 0.0, 0.45, emit="#ffe9ba", strength=2.6)
M["stripe"] = make_mat("ScreenStripe", "#4a0612", 0.0, 0.5, emit="#6a0818", strength=0.42)
M["lens"] = make_mat("LensGlow", "#ffc35c", 0.0, 0.3, emit="#ffc35c", strength=6.0)
M["mote"] = make_mat("MoteAmber", "#ffb347", 0.0, 0.4, emit="#ffb347", strength=3.4)
M["teal"] = make_mat("TealGlow", "#2fd6c9", 0.0, 0.4, emit="#2fd6c9", strength=2.2)
M["beam_soft"] = make_mat("BeamSoft", "#ffb347", 0.0, 0.5, emit="#ffb347", strength=2.2, alpha=0.10, blended=True)
M["beam"] = make_mat("BeamGlow", "#ffb347", 0.0, 0.5, emit="#ffb347", strength=2.6, alpha=0.15, blended=True)
M["beam_core"] = make_mat("BeamCore", "#ffd58a", 0.0, 0.5, emit="#ffd58a", strength=3.6, alpha=0.20, blended=True)
M["fr_amber"] = make_mat("FilmFrameAmber", "#ff8f1f", 0.0, 0.45, emit="#ff8f1f", strength=0.85)
M["fr_red"] = make_mat("FilmFrameRed", "#d0142f", 0.0, 0.45, emit="#d0142f", strength=0.75)
M["fr_teal"] = make_mat("FilmFrameTeal", "#1fb9ad", 0.0, 0.45, emit="#1fb9ad", strength=0.8)
M["fr_gold"] = make_mat("FilmFrameGold", "#ffcf7a", 0.0, 0.45, emit="#ffcf7a", strength=1.0)

# =====================================================================================
# 2. Mesh helpers (everything is appended into a few per-object bmeshes)
# =====================================================================================


def xf(loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), base=None):
    m = Matrix.Translation(Vector(loc)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    if scale != (1, 1, 1):
        m = m @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
    return (base @ m) if base is not None else m


def slot(mats, mat):
    for i, m in enumerate(mats):
        if m is mat:
            return i
    mats.append(mat)
    return len(mats) - 1


def merge(bm, mats, tb, mat, smooth=True):
    idx = slot(mats, mat)
    me = bpy.data.meshes.new("_tmp")
    tb.to_mesh(me)
    tb.free()
    before = len(bm.faces)
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    bm.faces.ensure_lookup_table()
    for f in bm.faces[before:]:
        f.material_index = idx
        f.smooth = smooth


def add_box(bm, mats, mat, size, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0, segs=2, base=None, smooth=True):
    tb = bmesh.new()
    bmesh.ops.create_cube(tb, size=1.0)
    bmesh.ops.scale(tb, vec=Vector(size), verts=tb.verts)
    if bevel > 0:
        bmesh.ops.bevel(tb, geom=list(tb.edges) + list(tb.verts), offset=bevel, offset_type="OFFSET",
                        segments=segs, profile=0.5, affect="EDGES", clamp_overlap=True)
    bmesh.ops.transform(tb, matrix=xf(loc, rot, base=base), verts=tb.verts)
    merge(bm, mats, tb, mat, smooth)


def add_cyl(bm, mats, mat, r1, r2, depth, segs=32, loc=(0, 0, 0), rot=(0, 0, 0), base=None,
            cap=True, smooth=True, scale=(1, 1, 1)):
    tb = bmesh.new()
    bmesh.ops.create_cone(tb, cap_ends=cap, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth)
    bmesh.ops.transform(tb, matrix=xf(loc, rot, scale, base), verts=tb.verts)
    merge(bm, mats, tb, mat, smooth)


def add_ico(bm, mats, mat, r, loc, subdiv=1, base=None, scale=(1, 1, 1)):
    tb = bmesh.new()
    bmesh.ops.create_icosphere(tb, subdivisions=subdiv, radius=r)
    bmesh.ops.transform(tb, matrix=xf(loc, (0, 0, 0), scale, base), verts=tb.verts)
    merge(bm, mats, tb, mat, True)


def add_lathe(bm, mats, mat, profile, segs=48, loc=(0, 0, 0), rot=(0, 0, 0), base=None,
              smooth=True, closed=True, scale=(1, 1, 1)):
    """Revolve a (r, z) profile around Z. r == 0 points become poles."""
    tb = bmesh.new()
    n = len(profile)
    loops = []
    for (r, z) in profile:
        if r < 1e-6:
            loops.append([tb.verts.new((0.0, 0.0, z))])
        else:
            loops.append([tb.verts.new((r * math.cos(2 * math.pi * i / segs), r * math.sin(2 * math.pi * i / segs), z))
                          for i in range(segs)])
    pairs = [(i, (i + 1) % n) for i in range(n if closed else n - 1)]
    for i0, i1 in pairs:
        A = loops[i0]
        B = loops[i1]
        if len(A) == 1 and len(B) == 1:
            continue
        for i in range(segs):
            j = (i + 1) % segs
            if len(A) == 1:
                tb.faces.new((A[0], B[i], B[j]))
            elif len(B) == 1:
                tb.faces.new((A[i], A[j], B[0]))
            else:
                tb.faces.new((A[i], A[j], B[j], B[i]))
    bmesh.ops.recalc_face_normals(tb, faces=list(tb.faces))
    bmesh.ops.transform(tb, matrix=xf(loc, rot, scale, base), verts=tb.verts)
    merge(bm, mats, tb, mat, smooth)


def add_torus(bm, mats, mat, R, r, loc=(0, 0, 0), rot=(0, 0, 0), base=None, seg_major=48, seg_minor=10,
              a0=0.0, a1=2 * math.pi, smooth=True):
    tb = bmesh.new()
    full = abs((a1 - a0) - 2 * math.pi) < 1e-6
    n_major = seg_major if full else seg_major + 1
    rings = []
    for i in range(n_major):
        a = a0 + (a1 - a0) * (i / seg_major)
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for j in range(seg_minor):
            b = 2 * math.pi * j / seg_minor
            rr = R + r * math.cos(b)
            ring.append(tb.verts.new((rr * ca, rr * sa, r * math.sin(b))))
        rings.append(ring)
    n = len(rings)
    for i in range(n if full else n - 1):
        r0 = rings[i]
        r1_ = rings[(i + 1) % n]
        for j in range(seg_minor):
            j2 = (j + 1) % seg_minor
            tb.faces.new((r0[j], r1_[j], r1_[j2], r0[j2]))
    if not full:
        tb.faces.new(list(reversed(rings[0])))
        tb.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(tb, faces=list(tb.faces))
    bmesh.ops.transform(tb, matrix=xf(loc, rot, base=base), verts=tb.verts)
    merge(bm, mats, tb, mat, smooth)


def add_tube(bm, mats, mat, pts, radius, segs=10, base=None, smooth=True, caps=True, closed=False):
    tb = bmesh.new()
    P = [Vector(p) for p in pts]
    n = len(P)
    rings = []
    prev_n = None
    for i in range(n):
        if closed:
            t = P[(i + 1) % n] - P[(i - 1) % n]
        elif i == 0:
            t = P[1] - P[0]
        elif i == n - 1:
            t = P[-1] - P[-2]
        else:
            t = P[i + 1] - P[i - 1]
        t.normalize()
        if prev_n is None:
            up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            nrm = (up - t * up.dot(t)).normalized()
        else:
            nrm = prev_n - t * prev_n.dot(t)
            if nrm.length < 1e-6:
                nrm = t.orthogonal()
            nrm.normalize()
        prev_n = nrm
        b = t.cross(nrm).normalized()
        rings.append([tb.verts.new(P[i] + (nrm * math.cos(2 * math.pi * j / segs) + b * math.sin(2 * math.pi * j / segs)) * radius)
                      for j in range(segs)])
    for i in range(n if closed else n - 1):
        ra = rings[i]
        rb = rings[(i + 1) % n]
        for j in range(segs):
            j2 = (j + 1) % segs
            tb.faces.new((ra[j], rb[j], rb[j2], ra[j2]))
    if caps and not closed:
        tb.faces.new(list(reversed(rings[0])))
        tb.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(tb, faces=list(tb.faces))
    if base is not None:
        bmesh.ops.transform(tb, matrix=base, verts=tb.verts)
    merge(bm, mats, tb, mat, smooth)


def add_frustum(bm, mats, mat, p0, p1, r0, r1, segs=48, base=None, smooth=True):
    """Open-ended cone from p0 (radius r0) to p1 (radius r1)."""
    p0 = Vector(p0)
    p1 = Vector(p1)
    d = p1 - p0
    tb = bmesh.new()
    bmesh.ops.create_cone(tb, cap_ends=False, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=d.length)
    m = Matrix.Translation((p0 + p1) * 0.5) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    if base is not None:
        m = base @ m
    bmesh.ops.transform(tb, matrix=m, verts=tb.verts)
    merge(bm, mats, tb, mat, smooth)


def add_quad(bm, mats, mat, a, b, c, d):
    idx = slot(mats, mat)
    vs = [bm.verts.new(Vector(p)) for p in (a, b, c, d)]
    f = bm.faces.new(vs)
    f.material_index = idx
    f.smooth = True
    return f


def add_plate(bm, mats, mat, outline, thickness, base=None, smooth=True):
    """Extrude a 2D outline [(x, z), ...] (CCW seen from -Y) along Y, centered on y = 0."""
    tb = bmesh.new()
    t = thickness * 0.5
    front = [tb.verts.new((p[0], -t, p[1])) for p in outline]
    back = [tb.verts.new((p[0], t, p[1])) for p in outline]
    tb.faces.new(front)
    tb.faces.new(list(reversed(back)))
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        tb.faces.new((front[i], back[i], back[j], front[j]))
    bmesh.ops.recalc_face_normals(tb, faces=list(tb.faces))
    if base is not None:
        bmesh.ops.transform(tb, matrix=base, verts=tb.verts)
    merge(bm, mats, tb, mat, smooth)


def rounded_rect(w, h, r, n=5):
    pts = []
    for (cx, cz, a0) in ((w / 2 - r, h / 2 - r, 0.0), (-w / 2 + r, h / 2 - r, 90.0),
                         (-w / 2 + r, -h / 2 + r, 180.0), (w / 2 - r, -h / 2 + r, 270.0)):
        for i in range(n + 1):
            a = rad(a0 + 90.0 * i / n)
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts


def finish(name, bm, mats, sharp_deg=50.0):
    lim = rad(sharp_deg)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) < lim
        else:
            e.smooth = False
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    obj = bpy.data.objects.new(name, me)
    sc.collection.objects.link(obj)
    return obj


def new_part():
    return bmesh.new(), []


# =====================================================================================
# 3. Geometry
# =====================================================================================
BASE_Z = 0.12

# ---------------------------------------------------------------- Stage (platform + red carpet + projector pedestal)
bm, mats = new_part()
pc = (0.10, 0.02)
add_lathe(bm, mats, M["charcoal"], [(0.0, 0.0), (1.90, 0.0), (1.95, 0.02), (1.95, 0.055), (1.925, 0.075), (0.0, 0.075)],
          segs=96, loc=(pc[0], pc[1], 0), closed=False)
add_lathe(bm, mats, M["charcoal_gloss"], [(0.0, 0.075), (1.85, 0.075), (1.88, 0.095), (1.88, 0.108), (1.86, 0.12), (0.0, 0.12)],
          segs=96, loc=(pc[0], pc[1], 0), closed=False)
add_torus(bm, mats, M["brass_ring"], 1.80, 0.014, loc=(pc[0], pc[1], 0.122), seg_major=96, seg_minor=8)
add_torus(bm, mats, M["teal"], 1.72, 0.011, loc=(pc[0], pc[1], 0.124), seg_major=24, seg_minor=8, a0=rad(200), a1=rad(232))
add_torus(bm, mats, M["teal"], 1.72, 0.011, loc=(pc[0], pc[1], 0.124), seg_major=24, seg_minor=8, a0=rad(308), a1=rad(340))
carpet_base = Matrix.Translation(Vector((-0.35, -0.03, 0.0))) @ Euler((0, 0, rad(3)), "XYZ").to_matrix().to_4x4()
add_box(bm, mats, M["red_carpet"], (2.60, 0.52, 0.014), loc=(0, 0, 0.127), bevel=0.005, segs=1, base=carpet_base)
for sy in (-1, 1):
    add_box(bm, mats, M["brass"], (2.60, 0.014, 0.018), loc=(0, sy * 0.266, 0.128), bevel=0.004, segs=1, base=carpet_base)
# projector pedestal
PED = (-1.15, -0.12)
add_lathe(bm, mats, M["charcoal"], [(0.0, 0.12), (0.57, 0.12), (0.59, 0.14), (0.59, 0.325), (0.57, 0.345), (0.0, 0.345)],
          segs=72, loc=(PED[0], PED[1], 0), closed=False)
add_torus(bm, mats, M["brass_ring"], 0.582, 0.012, loc=(PED[0], PED[1], 0.336), seg_major=72, seg_minor=8)
add_torus(bm, mats, M["teal"], 0.595, 0.010, loc=(PED[0], PED[1], 0.22), seg_major=24, seg_minor=8, a0=rad(248), a1=rad(292))
stage_obj = finish("Stage", bm, mats)

# ---------------------------------------------------------------- Screen assembly (local frame S)
S = Matrix.Translation(Vector((0.90, 0.32, 1.22))) @ Euler((0, 0, rad(-9)), "XYZ").to_matrix().to_4x4()
R_SC = 2.6
A_F = 0.352   # frame half angle
A_S = 0.300   # screen half angle


def sc_point(a, z, off):
    return Vector((R_SC * math.sin(a), R_SC * math.cos(a) - R_SC - off, z))


def add_curved_sheet(bm, mats, mat, a0, a1, z0, z1, off, segs=36, base=None):
    idx = slot(mats, mat)
    top = [bm.verts.new(sc_point(a0 + (a1 - a0) * i / segs, z1, off)) for i in range(segs + 1)]
    bot = [bm.verts.new(sc_point(a0 + (a1 - a0) * i / segs, z0, off)) for i in range(segs + 1)]
    for i in range(segs):
        f = bm.faces.new((bot[i], bot[i + 1], top[i + 1], top[i]))
        f.material_index = idx
        f.smooth = True
    if base is not None:
        bmesh.ops.transform(bm, matrix=base, verts=top + bot)


def add_curved_slab(bm, mats, mat, a0, a1, z0, z1, off_front, off_back, segs=36, base=None):
    tb = bmesh.new()

    def grid(off):
        return [[tb.verts.new(sc_point(a0 + (a1 - a0) * i / segs, z, off)) for i in range(segs + 1)] for z in (z0, z1)]

    gf = grid(off_front)
    gb = grid(off_back)
    for i in range(segs):
        tb.faces.new((gf[0][i], gf[0][i + 1], gf[1][i + 1], gf[1][i]))      # front
        tb.faces.new((gb[0][i + 1], gb[0][i], gb[1][i], gb[1][i + 1]))      # back
        tb.faces.new((gf[1][i], gf[1][i + 1], gb[1][i + 1], gb[1][i]))      # top edge
        tb.faces.new((gf[0][i + 1], gf[0][i], gb[0][i], gb[0][i + 1]))      # bottom edge
    tb.faces.new((gf[0][segs], gf[1][segs], gb[1][segs], gb[0][segs]))      # right edge
    tb.faces.new((gf[1][0], gf[0][0], gb[0][0], gb[1][0]))                  # left edge
    bmesh.ops.recalc_face_normals(tb, faces=list(tb.faces))
    if base is not None:
        bmesh.ops.transform(tb, matrix=base, verts=tb.verts)
    merge(bm, mats, tb, mat, True)


def add_drape(bm, mats, mat, x0, x1, z_bot, z_top, y0, folds, amp, nu, nv, phase=0.0, sway=0.0, base=None):
    rows = []
    for j in range(nv + 1):
        v = j / nv
        z = z_bot + (z_top - z_bot) * v
        row = []
        for i in range(nu + 1):
            u = i / nu
            x = x0 + (x1 - x0) * u
            a_eff = amp * (1.15 - 0.3 * v)
            y = y0 + a_eff * math.cos(2 * math.pi * folds * u + phase) + sway * (v - 0.5)
            row.append(Vector((x, y, z)))
        rows.append(row)
    idx = slot(mats, mat)
    vr = [[bm.verts.new(p) for p in row] for row in rows]
    for j in range(nv):
        for i in range(nu):
            f = bm.faces.new((vr[j][i], vr[j][i + 1], vr[j + 1][i + 1], vr[j + 1][i]))
            f.material_index = idx
            f.smooth = True
    if base is not None:
        bmesh.ops.transform(bm, matrix=base, verts=[v for row in vr for v in row])


def add_valance(bm, mats, mat, x0, x1, z_top, h0, h1, swags, folds, amp, y0, nu, nv, base=None):
    rows = []
    for j in range(nv + 1):
        v = j / nv
        row = []
        for i in range(nu + 1):
            u = i / nu
            x = x0 + (x1 - x0) * u
            h = h0 + h1 * (0.5 - 0.5 * math.cos(2 * math.pi * swags * u))
            z = z_top - v * h
            y = y0 + amp * math.cos(2 * math.pi * folds * u) * (0.55 + 0.45 * v) + 0.05 * v
            row.append(Vector((x, y, z)))
        rows.append(row)
    idx = slot(mats, mat)
    vr = [[bm.verts.new(p) for p in row] for row in rows]
    for j in range(nv):
        for i in range(nu):
            f = bm.faces.new((vr[j][i], vr[j][i + 1], vr[j + 1][i + 1], vr[j + 1][i]))
            f.material_index = idx
            f.smooth = True
    if base is not None:
        bmesh.ops.transform(bm, matrix=base, verts=[v for row in vr for v in row])


bm, mats = new_part()
# frame slab + emissive screen face
add_curved_slab(bm, mats, M["charcoal"], -A_F, A_F, -0.66, 0.66, 0.020, -0.06, segs=40, base=S)
add_curved_sheet(bm, mats, M["screen"], -A_S, A_S, -0.56, 0.56, 0.026, segs=36, base=S)
# retro-sunset poster motif: sun disc + halo ring + 3 stripes + title band with 3 bars
add_cyl(bm, mats, M["sun"], 0.185, 0.185, 0.008, segs=64, loc=(-0.10, -0.046, 0.20), rot=(rad(90), 0, 0), base=S)
add_torus(bm, mats, M["sun"], 0.212, 0.010, loc=(-0.10, -0.044, 0.20), rot=(rad(90), 0, 0), base=S, seg_major=64, seg_minor=8)
for zc, hh in ((-0.045, 0.022), (-0.125, 0.034), (-0.215, 0.048)):
    add_curved_sheet(bm, mats, M["stripe"], -A_S, A_S, zc - hh / 2, zc + hh / 2, 0.060, segs=36, base=S)
add_curved_sheet(bm, mats, M["stripe"], -A_S, A_S, -0.56, -0.465, 0.034, segs=36, base=S)
for a0, a1 in ((-0.21, -0.02), (0.0, 0.075), (0.095, 0.155)):
    add_curved_sheet(bm, mats, M["sun"], a0, a1, -0.527, -0.498, 0.042, segs=10, base=S)
# gold rim tube around the frame border
a_r, z_r, off_r = A_F - 0.022, 0.638, 0.036
rim_pts = []
for i in range(25):
    rim_pts.append(S @ sc_point(-a_r + 2 * a_r * i / 24, -z_r, off_r))
for i in range(1, 7):
    rim_pts.append(S @ sc_point(a_r, -z_r + 2 * z_r * i / 6, off_r))
for i in range(1, 25):
    rim_pts.append(S @ sc_point(a_r - 2 * a_r * i / 24, z_r, off_r))
for i in range(1, 6):
    rim_pts.append(S @ sc_point(-a_r, z_r - 2 * z_r * i / 6, off_r))
add_tube(bm, mats, M["brass"], rim_pts, 0.022, segs=10, closed=True)
# curtains
add_drape(bm, mats, M["red_velvet"], 0.87, 1.22, -0.86, 0.86, -0.205, 3, 0.045, 36, 14, phase=0.6, sway=-0.03, base=S)
add_drape(bm, mats, M["red_velvet"], -1.22, -0.87, -0.86, 0.86, -0.205, 3, 0.045, 36, 14, phase=0.6, sway=-0.03, base=S)
add_valance(bm, mats, M["red_velvet"], -1.24, 1.24, 0.88, 0.13, 0.11, 4, 5, 0.035, -0.215, 72, 8, base=S)
fringe_pts = []
for i in range(61):
    u = i / 60
    h = 0.13 + 0.11 * (0.5 - 0.5 * math.cos(2 * math.pi * 4 * u))
    y = -0.215 + 0.035 * math.cos(2 * math.pi * 5 * u) + 0.05 + 0.012
    fringe_pts.append(S @ Vector((-1.24 + 2.48 * u, y, 0.88 - h)))
add_tube(bm, mats, M["brass_ring"], fringe_pts, 0.012, segs=8, caps=True)
screen_obj = finish("Screen", bm, mats)

# ---------------------------------------------------------------- Retro film projector (local frame P: +X = lens axis, origin = base plate centre)
PROJ_POS = (-1.15, -0.12, 0.345)
PROJ_S = 1.45
TARGET = S @ Vector((-0.06, -0.05, 0.05))


def aim_projector(p0, s, target):
    yaw = rad(12.0)
    px = py = 0.0
    for _ in range(10):
        px = p0[0] + s * 0.34 * math.cos(yaw)
        py = p0[1] + s * 0.34 * math.sin(yaw)
        yaw = math.atan2(target[1] - py, target[0] - px)
    pz = p0[2] + s * 0.27
    pitch = rad(15.0)
    for _ in range(14):
        tipz = pz + s * 0.315 * math.sin(pitch)
        tipr = s * 0.315 * math.cos(pitch)
        horiz = math.hypot(target[0] - px, target[1] - py) - tipr
        pitch = math.atan2(target[2] - tipz, horiz)
    return yaw, pitch


YAW, PITCH = aim_projector(PROJ_POS, PROJ_S, TARGET)
print("projector yaw=%.1f pitch=%.1f deg" % (math.degrees(YAW), math.degrees(PITCH)))
P = Matrix.Translation(Vector(PROJ_POS)) @ Euler((0, 0, YAW), "XYZ").to_matrix().to_4x4() @ Matrix.Scale(PROJ_S, 4)
L = P @ Matrix.Translation(Vector((0.34, 0, 0.27))) @ Euler((0, -PITCH, 0), "XYZ").to_matrix().to_4x4()


def add_reel(bm, mats, center, r, thick, base):
    Mreel = base @ Matrix.Translation(Vector(center)) @ Euler((rad(90), 0, 0), "XYZ").to_matrix().to_4x4()
    h = thick * 0.5
    add_lathe(bm, mats, M["dark_metal"],
              [(r - 0.034, -h), (r - 0.007, -h), (r, -h + 0.007), (r, h - 0.007), (r - 0.007, h), (r - 0.034, h)],
              segs=56, base=Mreel)
    add_lathe(bm, mats, M["red_film"],
              [(r * 0.50, -h * 0.72), (r - 0.036, -h * 0.72), (r - 0.036, h * 0.72), (r * 0.50, h * 0.72)],
              segs=56, base=Mreel)
    add_cyl(bm, mats, M["brass"], 0.055, 0.055, thick + 0.035, segs=28, base=Mreel)
    add_cyl(bm, mats, M["dark_metal"], 0.030, 0.024, 0.03, segs=20, loc=(0, 0, h + 0.03), base=Mreel)
    for k in range(6):
        a = 2 * math.pi * k / 6 + 0.26
        rm = (0.05 + r * 0.50) * 0.5
        add_box(bm, mats, M["brass"], (r * 0.50 - 0.045, 0.024, thick * 0.5),
                loc=(rm * math.cos(a), rm * math.sin(a), 0), rot=(0, 0, a), base=Mreel, bevel=0.004, segs=1)


bm, mats = new_part()
add_box(bm, mats, M["charcoal"], (0.68, 0.48, 0.05), loc=(0.02, 0, 0.025), bevel=0.018, segs=2, base=P)       # base plate
add_box(bm, mats, M["charcoal"], (0.50, 0.38, 0.30), loc=(-0.02, 0, 0.20), bevel=0.035, segs=3, base=P)       # main body
add_box(bm, mats, M["dark_metal"], (0.46, 0.34, 0.025), loc=(-0.02, 0, 0.357), bevel=0.008, segs=1, base=P)   # top rail
add_box(bm, mats, M["charcoal"], (0.30, 0.30, 0.12), loc=(-0.06, 0, 0.415), bevel=0.025, segs=2, base=P)      # film carriage
add_box(bm, mats, M["dark_metal"], (0.22, 0.32, 0.34), loc=(0.20, 0, 0.22), bevel=0.03, segs=3, base=P)       # lamp house
add_box(bm, mats, M["charcoal"], (0.03, 0.26, 0.26), loc=(0.315, 0, 0.27), bevel=0.01, segs=2, base=P)        # lens mount
add_box(bm, mats, M["dark_metal"], (0.04, 0.30, 0.22), loc=(-0.28, 0, 0.20), bevel=0.012, segs=2, base=P)     # rear vent block
for k in range(4):                                                                                             # teal vents
    add_box(bm, mats, M["teal"], (0.12, 0.014, 0.014), loc=(0.20, -0.162, 0.125 + 0.045 * k), base=P)
for kx in (-0.14, 0.03):                                                                                       # brass knobs
    add_cyl(bm, mats, M["brass"], 0.042, 0.042, 0.035, segs=28, loc=(kx, -0.198, 0.21), rot=(rad(90), 0, 0), base=P)
add_box(bm, mats, M["brass"], (0.17, 0.012, 0.045), loc=(-0.06, -0.193, 0.305), bevel=0.004, segs=1, base=P)   # nameplate
# reels + supports
add_box(bm, mats, M["charcoal"], (0.055, 0.05, 0.34), loc=(-0.20, -0.105, 0.64), bevel=0.012, segs=2, base=P)
add_cyl(bm, mats, M["dark_metal"], 0.03, 0.03, 0.10, segs=20, loc=(-0.20, -0.12, 0.80), rot=(rad(90), 0, 0), base=P)
add_reel(bm, mats, (-0.20, -0.185, 0.80), 0.27, 0.05, P)
add_box(bm, mats, M["charcoal"], (0.05, 0.05, 0.18), loc=(0.20, -0.105, 0.56), bevel=0.012, segs=2, base=P)
add_cyl(bm, mats, M["dark_metal"], 0.026, 0.026, 0.10, segs=20, loc=(0.20, -0.12, 0.60), rot=(rad(90), 0, 0), base=P)
add_reel(bm, mats, (0.20, -0.185, 0.60), 0.135, 0.045, P)
# lens group (pitched up to hit the screen centre)
add_cyl(bm, mats, M["dark_metal"], 0.10, 0.10, 0.035, segs=40, loc=(0.035, 0, 0), rot=(0, rad(90), 0), base=L)
add_cyl(bm, mats, M["dark_metal"], 0.085, 0.085, 0.25, segs=40, loc=(0.135, 0, 0), rot=(0, rad(90), 0), base=L)
add_torus(bm, mats, M["brass"], 0.094, 0.014, loc=(0.10, 0, 0), rot=(0, rad(90), 0), base=L, seg_major=40, seg_minor=10)
add_lathe(bm, mats, M["brass"],
          [(0.074, -0.02), (0.104, -0.02), (0.112, -0.008), (0.112, 0.028), (0.104, 0.04), (0.074, 0.04)],
          segs=40, loc=(0.27, 0, 0), rot=(0, rad(90), 0), base=L)
add_cyl(bm, mats, M["lens"], 0.074, 0.074, 0.014, segs=40, loc=(0.292, 0, 0), rot=(0, rad(90), 0), base=L)
add_ico(bm, mats, M["lens"], 0.036, loc=(0.30, 0, 0), subdiv=2, base=L)
proj_obj = finish("Projector", bm, mats)

# ---------------------------------------------------------------- Beam (3 nested translucent cones)
LENS_TIP = L @ Vector((0.315, 0, 0))
BDIR = (TARGET - LENS_TIP).normalized()
BEAM_END = TARGET - BDIR * 0.12

bm, mats = new_part()
for r0, r1, key in ((0.075, 0.70, "beam_soft"), (0.058, 0.50, "beam"), (0.030, 0.25, "beam_core")):
    add_frustum(bm, mats, M[key], LENS_TIP, BEAM_END, r0, r1, segs=56)
beam_obj = finish("Beam", bm, mats, sharp_deg=80.0)

# ---------------------------------------------------------------- Film strip (continuous ribbon with real perforation holes)
import bisect

R0 = P @ Vector((-0.20, -0.185, 1.07))     # top of the big reel
CP = [R0 + Vector(d) for d in ((0.0, 0.0, -0.03), (0.06, -0.10, 0.30), (0.48, -0.18, 0.50), (1.02, -0.20, 0.46),
                               (1.42, -0.16, 0.30), (1.66, -0.10, 0.16), (1.78, -0.04, 0.36))]
CR = [CP[0] + (CP[0] - CP[1])] + CP + [CP[-1] + (CP[-1] - CP[-2])]
DENSE = []
for seg in range(1, len(CR) - 2):
    p0, p1, p2, p3 = CR[seg - 1], CR[seg], CR[seg + 1], CR[seg + 2]
    for k in range(60):
        t = k / 60.0
        t2, t3 = t * t, t * t * t
        DENSE.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
DENSE.append(CP[-1].copy())
LS = [0.0]
for i in range(1, len(DENSE)):
    LS.append(LS[-1] + (DENSE[i] - DENSE[i - 1]).length)
L_TOT = LS[-1]


def path_at(s):
    s = max(0.0, min(L_TOT - 1e-5, s))
    i = bisect.bisect_right(LS, s) - 1
    i = max(0, min(len(DENSE) - 2, i))
    seg = LS[i + 1] - LS[i]
    f = (s - LS[i]) / seg if seg > 1e-9 else 0.0
    p = DENSE[i].lerp(DENSE[i + 1], f)
    t = (DENSE[i + 1] - DENSE[i]).normalized()
    return p, t


def strip_frame(s):
    p, t = path_at(s)
    bn = Vector((0, -1, 0))
    n = bn - t * bn.dot(t)
    if n.length < 1e-5:
        n = Vector((0, 0, 1))
    n.normalize()
    roll = rad(24.0) * (s / L_TOT) ** 1.4
    n = (Matrix.Rotation(roll, 3, t) @ n).normalized()
    a = n.cross(t).normalized()
    return p, t, a, n


CELL = 0.22
N_CELLS = int(L_TOT / CELL)
HALF_W = 0.12
MID = 0.075          # half height of the picture band
H_IN, H_OUT = 0.078, 0.102   # perforation hole band (distance from the strip centre line)
ST_FR = (0.0, 0.14, 0.28, 0.72, 0.86, 1.0)
FR_MATS = ("fr_amber", "fr_red", "fr_teal", "fr_gold")
FR_CYCLE = (0, 0, 1, 0, 2, 3, 0, 1, 0, 2, 3, 0, 1, 0)

bm, mats = new_part()


def spt(st, s, a, off=0.0):
    p, t, av, n = st
    return p + t * s + av * a + n * off


stations = []
for c in range(N_CELLS):
    for f in ST_FR:
        stations.append(strip_frame((c + f) * CELL))

for k in range(len(stations) - 1):
    st0, st1 = stations[k], stations[k + 1]
    sub = k % 5
    if sub in (1, 3):
        bands = [(MID, H_IN), (H_OUT, HALF_W), (-H_IN, -MID), (-HALF_W, -H_OUT)]
    else:
        bands = [(MID, HALF_W), (-HALF_W, -MID)]
    bands.append((-MID, MID))
    for a0, a1 in bands:
        add_quad(bm, mats, M["charcoal_flat"], spt(st0, 0, a0), spt(st1, 0, a0), spt(st1, 0, a1), spt(st0, 0, a1))

for c in range(N_CELLS):
    st = strip_frame((c + 0.5) * CELL)
    mat = M[FR_MATS[FR_CYCLE[c % len(FR_CYCLE)]]]
    add_quad(bm, mats, mat, spt(st, -0.07, -0.048, 0.004), spt(st, 0.07, -0.048, 0.004),
             spt(st, 0.07, 0.048, 0.004), spt(st, -0.07, 0.048, 0.004))
strip_obj = finish("FilmStrip", bm, mats, sharp_deg=60.0)
print("strip cells=%d length=%.2f end=%s" % (N_CELLS, L_TOT, tuple(round(v, 2) for v in CP[-1])))

# ---------------------------------------------------------------- Floating ticket stub
T_card = Matrix.Translation(Vector((-0.30, -1.04, 0.54))) @ Euler((0, 0, rad(9)), "XYZ").to_matrix().to_4x4() \
    @ Euler((rad(-14), rad(-10), 0), "XYZ").to_matrix().to_4x4() @ Matrix.Scale(0.86, 4)
bm, mats = new_part()
add_plate(bm, mats, M["paper"], rounded_rect(0.52, 0.24, 0.03, 5), 0.016, base=T_card)
Tb = T_card @ Matrix.Translation(Vector((-0.07, -0.011, 0.0)))
add_plate(bm, mats, M["red_ticket"], rounded_rect(0.33, 0.175, 0.018, 4), 0.010, base=Tb)
Tbar = T_card @ Matrix.Translation(Vector((-0.07, -0.018, 0.0)))
add_box(bm, mats, M["brass_ring"], (0.20, 0.006, 0.024), loc=(-0.01, 0, 0.04), base=Tbar)
add_box(bm, mats, M["brass_ring"], (0.13, 0.006, 0.016), loc=(-0.045, 0, 0.0), base=Tbar)
add_box(bm, mats, M["brass_ring"], (0.075, 0.006, 0.012), loc=(-0.0725, 0, -0.036), base=Tbar)
add_torus(bm, mats, M["teal"], 0.04, 0.009, loc=(0.165, -0.012, 0.03), rot=(rad(90), 0, 0), base=T_card, seg_major=32, seg_minor=8)
add_cyl(bm, mats, M["teal"], 0.018, 0.018, 0.008, segs=24, loc=(0.165, -0.012, 0.03), rot=(rad(90), 0, 0), base=T_card)
add_box(bm, mats, M["ink"], (0.11, 0.006, 0.012), loc=(0.165, -0.012, -0.045), base=T_card)
add_box(bm, mats, M["ink"], (0.07, 0.006, 0.010), loc=(0.145, -0.012, -0.075), base=T_card)
for pz in (-0.075, -0.025, 0.025, 0.075):
    add_cyl(bm, mats, M["ink"], 0.0065, 0.0065, 0.008, segs=12, loc=(0.108, -0.011, pz), rot=(rad(90), 0, 0), base=T_card)
ticket_obj = finish("Ticket", bm, mats, sharp_deg=40.0)

# ---------------------------------------------------------------- Dust motes (amber glints in / around the beam)
bm, mats = new_part()
BEAM_MOTES = [(0.10, 0.05, 0.07, -0.03, 0.016), (0.18, -0.04, -0.05, -0.04, 0.012), (0.26, 0.10, 0.02, 0.02, 0.022),
              (0.34, -0.09, 0.06, -0.02, 0.014), (0.42, 0.02, -0.09, 0.03, 0.018), (0.50, 0.13, 0.05, -0.03, 0.012),
              (0.58, -0.12, -0.04, 0.02, 0.026), (0.66, 0.05, 0.10, -0.02, 0.015), (0.74, -0.06, -0.08, 0.03, 0.020),
              (0.82, 0.09, 0.03, 0.02, 0.013), (0.90, -0.03, -0.02, -0.03, 0.017)]
FREE_MOTES = [(-1.62, -0.55, 1.55, 0.020), (-0.95, -0.70, 2.30, 0.026), (-0.45, -0.66, 2.05, 0.014),
              (0.30, -0.62, 2.35, 0.018), (0.62, -0.50, 1.30, 0.012), (-0.55, -0.80, 0.72, 0.016),
              (0.18, -0.70, 0.36, 0.020), (1.35, -0.45, 2.20, 0.014), (-1.55, -0.45, 0.55, 0.013)]
for (tt, dx, dz, dy, r) in BEAM_MOTES:
    p = LENS_TIP.lerp(TARGET, tt) + Vector((dx, dy, dz))
    add_ico(bm, mats, M["mote"], r, loc=p, subdiv=1 if r < 0.02 else 2)
for (mx, my, mz, r) in FREE_MOTES:
    add_ico(bm, mats, M["mote"], r, loc=(mx, my, mz), subdiv=1 if r < 0.02 else 2)
motes_obj = finish("Motes", bm, mats, sharp_deg=80.0)

HERO_OBJECTS = [stage_obj, screen_obj, proj_obj, beam_obj, strip_obj, ticket_obj, motes_obj]

# =====================================================================================
# 4. World, camera, lights, render settings
# =====================================================================================
world = bpy.data.worlds.new("CineWorld")
world.use_nodes = True
for n in world.node_tree.nodes:
    if n.type == "BACKGROUND":
        n.inputs["Color"].default_value = hexlin(WORLD_HEX)
        n.inputs["Strength"].default_value = WORLD_STRENGTH   # AgX crushes near-black; lifted so the poster bg lands near #07070b
sc.world = world

# ---------------------------------------------------------------- Camera
cam_data = bpy.data.cameras.new("HeroCam")
cam_data.lens = 50
cam_data.sensor_width = 36
cam_data.clip_start = 0.1
cam_data.clip_end = 100
cam = bpy.data.objects.new("HeroCam", cam_data)
sc.collection.objects.link(cam)
sc.camera = cam

VIEWS = {
    "front": ((-0.86, -8.4, 2.98), (0.06, 0.0, 1.10), 50),
    "three_quarter": ((-5.2, -6.4, 3.1), (0.06, 0.0, 1.14), 50),
    "left": ((-8.8, -1.6, 2.2), (0.10, 0.0, 1.15), 50),
    "right": ((8.6, -2.6, 2.2), (0.10, 0.0, 1.15), 50),
    "back": ((1.2, 8.8, 3.0), (0.10, 0.0, 1.15), 50),
    "top": ((0.10, -1.2, 8.0), (0.10, 0.0, 1.0), 50),
    "poster": ((-3.35, -7.35, 2.85), (0.05, 0.0, 1.14), 50),
}
vpos, vtgt, vlens = VIEWS[VIEW]
cam.location = Vector(vpos)
cam.rotation_euler = (Vector(vtgt) - Vector(vpos)).to_track_quat("-Z", "Y").to_euler()
cam_data.lens = vlens


# ---------------------------------------------------------------- Lights
def add_light(name, kind, loc, target, energy, color, size=1.0, size_y=None, spot_deg=None, blend=0.5,
              soft=0.05, shadow=True, volume=0.0):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = hexlin(color)[:3]
    ld.use_shadow = shadow
    ld.volume_factor = volume   # only the projector lamp lights the poster fog
    if kind == "SPOT":
        ld.spot_size = rad(spot_deg)
        ld.spot_blend = blend
        ld.shadow_soft_size = soft
    elif kind == "AREA":
        ld.size = size
        if size_y is not None:
            ld.size_y = size_y
    ob = bpy.data.objects.new(name, ld)
    sc.collection.objects.link(ob)
    ob.location = Vector(loc)
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


# 1. projector lamp: warm spot along the beam axis (also lights the volumetric fog)
add_light("KeySpot", "SPOT", LENS_TIP + BDIR * 0.02, TARGET, 330, "#ffb347", spot_deg=47, blend=0.7, soft=0.05, volume=1.0)
# 2. screen spill: warm area in front of the screen washing back over the projector
add_light("ScreenSpill", "SPOT", S @ Vector((0.0, -0.42, 0.12)), (-1.10, -0.25, 0.86), 520, "#ffab45", spot_deg=84, blend=0.8, soft=0.15)
# 3. cool teal rim from back-left
add_light("TealRim", "AREA", (-3.2, 2.2, 2.4), (-1.1, 0.1, 0.9), 230, "#2fd6c9", size=1.2)
# 4. warm rim from back-right (screen edge / curtain)
add_light("WarmRim", "AREA", (3.0, 2.6, 2.6), (0.9, 0.2, 1.2), 180, "#ffd9a0", size=1.2, size_y=1.6)
# 5. soft cool front fill so the charcoal shapes read
add_light("FrontFill", "AREA", (-1.8, -4.4, 2.6), (-0.8, 0.0, 0.95), 190, "#cfd6ff", size=2.6, size_y=1.6, shadow=False)
add_light("ProjFrontWarm", "AREA", (-2.4, -2.6, 1.6), (-1.15, -0.2, 0.75), 190, "#ffcf8f", size=1.2, size_y=1.0, shadow=False)
# 6. teal accent on the stage front
add_light("StageTeal", "AREA", (0.1, -2.3, 0.45), (0.1, 0.2, 0.3), 26, "#2fd6c9", size=2.0, size_y=0.3, shadow=False)

# ---------------------------------------------------------------- EEVEE settings
ee = sc.eevee
ee.taa_render_samples = int(arg("--samples", "96"))
ee.use_shadows = True
try:
    ee.use_raytracing = True
    ee.ray_tracing_method = "SCREEN"
except Exception as e:
    print("raytracing setup:", str(e)[-120:])

# ---------------------------------------------------------------- Optional volumetric fog for the poster render (not exported)
if FOG > 0:
    ee.use_volumetric_shadows = True
    ee.volumetric_samples = 96
    ee.volumetric_sample_distribution = 0.8
    ee.use_volume_custom_range = True
    ee.volumetric_start = 0.2
    ee.volumetric_end = 16.0
    ee.volumetric_tile_size = "4"
    fog_mat = bpy.data.materials.new("BeamFog")
    fog_mat.use_nodes = True
    nt = fog_mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    outn = nt.nodes.new("ShaderNodeOutputMaterial")
    scat = nt.nodes.new("ShaderNodeVolumeScatter")
    scat.inputs["Color"].default_value = hexlin("#ffe2b8")
    scat.inputs["Density"].default_value = FOG
    scat.inputs["Anisotropy"].default_value = 0.55
    nt.links.new(scat.outputs[0], outn.inputs["Volume"])
    bmf = bmesh.new()
    bmesh.ops.create_cube(bmf, size=1.0)
    bmesh.ops.scale(bmf, vec=Vector((5.2, 3.4, 3.6)), verts=bmf.verts)
    bmesh.ops.transform(bmf, matrix=Matrix.Translation(Vector((0.35, 0.2, 1.85))), verts=bmf.verts)
    mef = bpy.data.meshes.new("FogBox")
    bmf.to_mesh(mef)
    bmf.free()
    mef.materials.append(fog_mat)
    fog_obj = bpy.data.objects.new("FogBox", mef)
    sc.collection.objects.link(fog_obj)

# ---------------------------------------------------------------- Color management
sc.display_settings.display_device = "sRGB"
sc.view_settings.view_transform = VT
try:
    sc.view_settings.look = LOOK
except Exception as e:
    print("look not set:", str(e)[-140:])
sc.view_settings.exposure = EXPOSURE

# ---------------------------------------------------------------- Compositor: bloom on the emissives
comp = bpy.data.node_groups.new("CineComp", "CompositorNodeTree")
comp.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
rl = comp.nodes.new("CompositorNodeRLayers")
gl = comp.nodes.new("CompositorNodeGlare")
gout = comp.nodes.new("NodeGroupOutput")
rl.location = (-400, 0)
gl.location = (-60, 0)
gout.location = (280, 0)
comp.links.new(rl.outputs["Image"], gl.inputs["Image"])
comp.links.new(gl.outputs["Image"], gout.inputs[0])
gl.inputs["Type"].default_value = "Bloom"
gl.inputs["Quality"].default_value = "High"
gl.inputs["Threshold"].default_value = 0.9
gl.inputs["Smoothness"].default_value = 0.35
gl.inputs["Strength"].default_value = 0.55
gl.inputs["Saturation"].default_value = 0.92
gl.inputs["Size"].default_value = 0.55
sc.compositing_node_group = comp
sc.render.use_compositing = True

# ---------------------------------------------------------------- Render
sc.render.film_transparent = False
sc.render.image_settings.color_mode = "RGB"
if PREVIEW:
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 720
    sc.render.resolution_percentage = 100
    ee.taa_render_samples = min(ee.taa_render_samples, int(arg("--samples", "40")))
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.compression = 30
    sc.render.filepath = OUT + "/_preview_" + VIEW + ".png"
else:
    sc.render.resolution_x = 1920
    sc.render.resolution_y = 1080
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "WEBP"
    sc.render.image_settings.quality = 88
    sc.render.filepath = OUT + "/hero-poster.webp"

if not NO_RENDER:
    t1 = time.time()
    bpy.ops.render.render(write_still=True)
    print("RENDERED %s in %.1fs -> %s" % (sc.render.filepath, time.time() - t1, sc.render.filepath))

# ---------------------------------------------------------------- Export GLB (hero meshes only, no camera / lights / fog)
if not PREVIEW and not NO_EXPORT:
    bpy.ops.object.select_all(action="DESELECT")
    for o in HERO_OBJECTS:
        o.select_set(True)
    bpy.context.view_layer.objects.active = HERO_OBJECTS[0]
    path = OUT + "/hero.glb"
    opts = dict(filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_yup=True,
                export_cameras=False, export_lights=False, export_animations=False, export_extras=False,
                export_materials="EXPORT")
    extra = dict(export_texcoords=False, export_tangents=False, export_attributes=False, export_normals=True,
                 export_draco_mesh_compression_enable=False, export_meshopt_compression_enable=False,
                 export_image_format="NONE", export_vertex_color="NONE", export_skins=False, export_morph=False)
    try:
        bpy.ops.export_scene.gltf(**opts, **extra)
    except TypeError as e:
        print("GLTF extra options rejected, retrying minimal:", str(e)[-200:])
        bpy.ops.export_scene.gltf(**opts)
    print("EXPORTED", path)

# ---------------------------------------------------------------- Stats
lo = Vector((1e9, 1e9, 1e9))
hi = Vector((-1e9, -1e9, -1e9))
tris = 0
verts = 0
for o in HERO_OBJECTS:
    mw = o.matrix_world
    for v in o.data.vertices:
        p = mw @ v.co
        lo.x = min(lo.x, p.x)
        lo.y = min(lo.y, p.y)
        lo.z = min(lo.z, p.z)
        hi.x = max(hi.x, p.x)
        hi.y = max(hi.y, p.y)
        hi.z = max(hi.z, p.z)
    for poly in o.data.polygons:
        tris += len(poly.vertices) - 2
    verts += len(o.data.vertices)
print("STATS objects=%d verts=%d tris=%d" % (len(HERO_OBJECTS), verts, tris))
print("STATS blender bbox min=(%.3f, %.3f, %.3f) max=(%.3f, %.3f, %.3f) size=(%.3f, %.3f, %.3f)" %
      (lo.x, lo.y, lo.z, hi.x, hi.y, hi.z, hi.x - lo.x, hi.y - lo.y, hi.z - lo.z))
print("STATS gltf(y-up) bbox min=(%.3f, %.3f, %.3f) max=(%.3f, %.3f, %.3f) size=(%.3f, %.3f, %.3f)" %
      (lo.x, lo.z, -hi.y, hi.x, hi.z, -lo.y, hi.x - lo.x, hi.z - lo.z, hi.y - lo.y))
for o in HERO_OBJECTS:
    print("  %-10s tris=%6d mats=%s" % (o.name, sum(len(p.vertices) - 2 for p in o.data.polygons),
                                         ",".join(m.name for m in o.data.materials)))
print("DONE in %.1fs" % (time.time() - T0))
