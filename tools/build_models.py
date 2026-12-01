"""Builds the low-poly airport diorama + airliner and exports docs/assets/airport.glb.
Run:  blender.exe -b --factory-startup --python tools/build_models.py -- <output.glb> [preview.png]
All models are built from primitives in this script (no external assets).
Coordinates: Blender Z-up, front of the diorama faces -Y. Base top at z=0, back edge y=0, front edge y=-DEPTH."""
import bpy, bmesh, math, sys
from mathutils import Matrix, Vector as V

ARGS = sys.argv[sys.argv.index('--') + 1:]
OUT = ARGS[0]
PREVIEW = ARGS[1] if len(ARGS) > 1 else None
W, DEPTH, THICK = 1.50, 0.60, 0.055

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
COL = bpy.context.scene.collection

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return [(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c] + [1.0]

PAL = {'BaseTop': '#A9CBF6', 'BaseSide': '#3E7FE8', 'White': '#F6F8FC', 'Glass': '#4A95F2', 'GlassCab': '#6FB0FA',
       'Blue': '#2F74EA', 'BlueDark': '#2363D2', 'Navy': '#0B2A5B', 'Gray': '#A3AFC0', 'Dark': '#1D2B42',
       'Green': '#5DBE57', 'GreenDark': '#47A846', 'Trunk': '#8A5A3C', 'Cloud': '#D2E4FC'}
MATS = {}
for n, h in PAL.items():
    m = bpy.data.materials.new('AR_' + n); m.use_nodes = True
    b = next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = lin(h); b.inputs['Roughness'].default_value = 0.5
    MATS[n] = m

class Part:
    def __init__(self, name): self.name, self.bm, self.mats = name, bmesh.new(), []
    def mi(self, mat):
        if mat not in self.mats: self.mats.append(mat)
        return self.mats.index(mat)
    def _paint(self, faces, mat):
        k = self.mi(mat)
        for f in faces: f.material_index = k
    def _faces(self, verts): return {f for v in verts for f in v.link_faces}
    def _bevel(self, faces, amount, seg=3):
        if not amount: return set()
        res = bmesh.ops.bevel(self.bm, geom=list({e for f in faces for e in f.edges}), offset=amount, segments=seg,
                              profile=0.5, affect='EDGES', clamp_overlap=True)
        return set(res['faces'])
    def box(self, size, loc, mat, bevel=0, rotz=0.0, seg=3):
        m = Matrix.Translation(loc) @ Matrix.Rotation(rotz, 4, 'Z') @ Matrix.Diagonal((*size, 1))
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        f = self._faces(r['verts']); self._paint(f, mat)
        self._paint(self._bevel(f, bevel, seg), mat)
    def cyl(self, r1, r2, depth, loc, mat, axis='Z', seg=24, rot=None):
        R = rot or {'Z': Matrix(), 'X': Matrix.Rotation(math.pi/2, 4, 'Y'), 'Y': Matrix.Rotation(math.pi/2, 4, 'X')}[axis]
        r = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r1, radius2=r2,
                                  depth=depth, matrix=Matrix.Translation(loc) @ R)
        self._paint(self._faces(r['verts']), mat)
    def sphere(self, rad, loc, mat, scale=(1, 1, 1), seg=20, rings=12):
        r = bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=rings, radius=rad,
                                      matrix=Matrix.Translation(loc) @ Matrix.Diagonal((*scale, 1)))
        self._paint(self._faces(r['verts']), mat)
    def hemisphere(self, rad, loc, mat, seg=20, rings=8, scale=(1, 1, 1)):
        r = bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=rings * 2, radius=rad,
                                      matrix=Matrix.Translation(loc) @ Matrix.Diagonal((*scale, 1)))
        bmesh.ops.delete(self.bm, geom=[v for v in r['verts'] if v.co.z < loc[2] - 1e-5], context='VERTS')
        self._paint({f for v in r['verts'] if v.is_valid for f in v.link_faces}, mat)
    def prism(self, outline, z0, z1, mat, bevel=0, seg=3, plane='XY', top_mat=None):
        """Extrude a closed 2D outline. XY: extrude along Z from z0..z1. XZ: outline is (x,z), extruded along Y z0..z1."""
        def co(a, b, s): return (a, b, s) if plane == 'XY' else (a, s, b)
        lo = [self.bm.verts.new(co(a, b, z0)) for a, b in outline]
        hi = [self.bm.verts.new(co(a, b, z1)) for a, b in outline]
        n = len(outline)
        fs = [self.bm.faces.new(lo[::-1]), self.bm.faces.new(hi)] + \
             [self.bm.faces.new((lo[i], lo[(i+1) % n], hi[(i+1) % n], hi[i])) for i in range(n)]
        bmesh.ops.recalc_face_normals(self.bm, faces=fs)
        self._paint(fs, mat)
        if bevel:
            cap = [e for e in self.bm.edges if e.is_valid and all(v in set(hi) for v in e.verts)]
            res = bmesh.ops.bevel(self.bm, geom=cap, offset=bevel, segments=seg, profile=0.5, affect='EDGES', clamp_overlap=True)
            self._paint(res['faces'], mat)
        if top_mat:
            k = self.mi(top_mat)
            for f in self.bm.faces:
                if f.is_valid and f.normal.z > 0.92 and f.calc_center_median().z > z1 - 0.004: f.material_index = k
    def build(self, loc=(0, 0, 0), rotz=0.0, sharp_deg=40):
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=1e-6)
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        for f in self.bm.faces: f.smooth = True
        for e in self.bm.edges:   # soft "clay" shading with crisp edges above sharp_deg
            if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(sharp_deg): e.smooth = False
        me = bpy.data.meshes.new(self.name); self.bm.to_mesh(me); self.bm.free()
        for m in self.mats: me.materials.append(MATS[m])
        ob = bpy.data.objects.new(self.name, me); ob.location = loc; ob.rotation_euler = (0, 0, rotz)
        COL.objects.link(ob); return ob

def rounded_rect(w, d, r, cx=0.0, cy=0.0, seg=8):
    pts = []
    for (sx, sy, a0) in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        ccx, ccy = cx + sx * (w / 2 - r), cy + sy * (d / 2 - r)
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg); pts.append((ccx + r * math.cos(a), ccy + r * math.sin(a)))
    return pts

def ring_sector(cx, cy, r_in, r_out, a0, a1, seg=28):
    a = [math.radians(a0 + (a1 - a0) * i / seg) for i in range(seg + 1)]
    return [(cx + r_out * math.cos(t), cy + r_out * math.sin(t)) for t in a] + \
           [(cx + r_in * math.cos(t), cy + r_in * math.sin(t)) for t in reversed(a)]

# ---------------- base platform ----------------
p = Part('Base')
p.prism(rounded_rect(W, DEPTH, 0.09, 0, -DEPTH / 2), -THICK, 0.0, 'BaseSide', bevel=0.018, top_mat='BaseTop')
p.build(sharp_deg=55)

# ---------------- curved main terminal (right) ----------------
CX, CY, R, A0, A1 = 0.36, 0.24, 0.42, 218, 322
p = Part('Terminal')
p.prism(ring_sector(CX, CY, R - 0.13, R - 0.008, A0, A1), 0.02, 0.31, 'Glass')                       # glass body
for z, h, grow in ((0.0, 0.026, 0.012), (0.104, 0.02, 0.014), (0.204, 0.02, 0.014), (0.302, 0.03, 0.02)):  # white floor bands + roof
    p.prism(ring_sector(CX, CY, R - 0.14, R + grow, A0 - 1.5, A1 + 1.5), z, z + h, 'White', bevel=0.006)
for i in range(17):                                                                                  # vertical mullions
    t = math.radians(A0 + 3 + (A1 - A0 - 6) * i / 16)
    x, y = CX + (R - 0.002) * math.cos(t), CY + (R - 0.002) * math.sin(t)
    p.box((0.008, 0.01, 0.29), V((x, y, 0.165)), 'White', rotz=t + math.pi / 2)
p.build()

# ---------------- arched pavilion (front centre-left) ----------------
p = Part('Pavilion')
PX, PY, PW, PD = -0.12, -0.27, 0.62, 0.16
p.box((PW, PD, 0.022), V((PX, PY, 0.011)), 'White', bevel=0.006)                                    # plinth
p.box((PW - 0.02, PD - 0.02, 0.12), V((PX, PY, 0.082)), 'Glass')                                     # glass hall
p.box((PW - 0.01, PD - 0.006, 0.012), V((PX, PY, 0.084)), 'White')                                   # transom band
for i in range(6):                                                                                   # front columns
    x = PX - PW / 2 + 0.03 + i * (PW - 0.06) / 5
    p.box((0.016, 0.016, 0.13), V((x, PY - PD / 2 + 0.004, 0.085)), 'White', bevel=0.003)
# curved roof: arc in elevation, extruded front-to-back with an overhang
x0, x1, zs, sag, t = PX - PW / 2 - 0.05, PX + PW / 2 + 0.06, 0.148, 0.07, 0.024
outer = [(x0 + (x1 - x0) * i / 24, zs + sag * math.sin(math.pi * i / 24)) for i in range(25)]
inner = [(x, z - t) for x, z in reversed(outer)]
p.prism(outer + inner, PY - PD / 2 - 0.05, PY + PD / 2 + 0.01, 'White', plane='XZ')
p.build()

# ---------------- control tower ----------------
TX, TY = 0.56, -0.33
p = Part('Tower')
p.cyl(0.07, 0.07, 0.03, V((0, 0, 0.015)), 'White', seg=32)
p.cyl(0.042, 0.033, 0.47, V((0, 0, 0.265)), 'White', seg=32)
p.cyl(0.092, 0.08, 0.026, V((0, 0, 0.51)), 'White', seg=40)                                          # collar
p.cyl(0.074, 0.09, 0.075, V((0, 0, 0.56)), 'GlassCab', seg=40)                                       # flared glass cab
for i in range(12):
    a = 2 * math.pi * i / 12
    p.box((0.007, 0.007, 0.075), V((0.083 * math.cos(a), 0.083 * math.sin(a), 0.56)), 'White', rotz=a)
p.cyl(0.098, 0.098, 0.016, V((0, 0, 0.605)), 'White', seg=40)
p.cyl(0.058, 0.058, 0.034, V((0, 0, 0.63)), 'GlassCab', seg=32)
p.hemisphere(0.062, V((0, 0, 0.647)), 'White', seg=32, rings=8)
p.cyl(0.004, 0.004, 0.06, V((0, 0, 0.735)), 'Gray', seg=8)
p.build(loc=(TX, TY, 0))

# ---------------- clouds backdrop ----------------
p = Part('Clouds')
puffs = [(-0.38, 0.30, 0.17), (-0.18, 0.42, 0.20), (0.06, 0.48, 0.21), (0.28, 0.44, 0.18), (0.45, 0.36, 0.14),
         (-0.52, 0.22, 0.12), (-0.05, 0.30, 0.18), (0.18, 0.30, 0.16), (-0.28, 0.20, 0.13), (0.38, 0.24, 0.12)]
for x, z, r in puffs:
    p.sphere(r, V((x, 0.02, z)), 'Cloud', scale=(1, 0.55, 0.92), seg=24, rings=14)
p.sphere(0.11, V((-0.46, -0.1, 0.24)), 'Cloud', scale=(1, 0.7, 0.9), seg=22, rings=12)               # front-left puff
p.sphere(0.08, V((-0.32, -0.1, 0.2)), 'Cloud', scale=(1, 0.7, 0.9), seg=22, rings=12)
p.build(sharp_deg=80)

# ---------------- trees & bushes ----------------
p = Part('Trees')
def tree(x, y, s):
    p.cyl(0.011 * s, 0.008 * s, 0.09 * s, V((x, y, 0.045 * s)), 'Trunk', seg=8)
    p.sphere(0.06 * s, V((x, y, 0.13 * s)), 'Green', seg=18, rings=10)
    p.sphere(0.045 * s, V((x - 0.04 * s, y + 0.01, 0.105 * s)), 'Green', seg=16, rings=9)
    p.sphere(0.045 * s, V((x + 0.04 * s, y - 0.01, 0.11 * s)), 'Green', seg=16, rings=9)
    p.sphere(0.04 * s, V((x, y, 0.18 * s)), 'Green', seg=16, rings=9)
def bush(x, y, s):
    for dx, r in ((-0.03, 0.03), (0.0, 0.038), (0.032, 0.028)):
        p.hemisphere(r * s, V((x + dx * s, y, 0.0)), 'GreenDark', seg=14, rings=5)
tree(-0.64, -0.2, 1.15); tree(-0.36, -0.14, 0.95); tree(0.30, -0.36, 0.7); tree(0.7, -0.42, 0.95)
bush(-0.68, -0.4, 1.2); bush(-0.34, -0.32, 1.0); bush(0.36, -0.46, 0.9); bush(0.68, -0.52, 0.8); bush(0.14, -0.4, 0.8)
p.build(sharp_deg=80)

# ---------------- suitcase (front-left) ----------------
p = Part('Suitcase')
p.box((0.15, 0.09, 0.19), V((0, 0, 0.115)), 'Blue', bevel=0.026, seg=4)
for x in (-0.042, 0.0, 0.042):
    p.box((0.016, 0.096, 0.15), V((x, 0, 0.115)), 'BlueDark', bevel=0.006)
for x in (-0.035, 0.035):
    p.cyl(0.0055, 0.0055, 0.1, V((x, 0.012, 0.26)), 'Gray', seg=10)
p.box((0.09, 0.02, 0.018), V((0, 0.012, 0.312)), 'Dark', bevel=0.007)
for x in (-0.056, 0.056):
    for y in (-0.03, 0.03):
        p.cyl(0.012, 0.012, 0.012, V((x, y, 0.012)), 'Dark', axis='X', seg=12)
p.build(loc=(-0.5, -0.47, 0), rotz=math.radians(-14))

# ---------------- airliner: forward = +X, origin at centre ----------------
p = Part('Airliner')
p.cyl(0.024, 0.024, 0.2, V((0, 0, 0)), 'White', axis='X', seg=24)
p.sphere(0.024, V((0.1, 0, 0)), 'White', scale=(1.8, 1, 1), seg=24, rings=14)
p.cyl(0.024, 0.008, 0.075, V((-0.1375, 0, 0.005)), 'White', axis='X', seg=24)
for i in range(14):                                                                                  # cabin windows
    x = 0.075 - i * 0.012
    for sy in (1, -1):
        p.box((0.006, 0.004, 0.007), V((x, 0.0232 * sy, 0.008)), 'Navy')
p.box((0.02, 0.034, 0.009), V((0.118, 0, 0.012)), 'Navy')                                              # cockpit
wing = [(0.045, 0.0), (-0.035, 0.0), (-0.085, 0.16), (-0.058, 0.16)]
for sg in (1, -1):
    p.prism([(a, b * sg) for a, b in wing], -0.012, -0.005, 'Blue')
    p.prism([(a, b * sg) for a, b in [(-0.12, 0), (-0.16, 0), (-0.18, 0.062), (-0.162, 0.062)]], 0.006, 0.011, 'Blue')
    p.cyl(0.013, 0.011, 0.05, V((0.01, 0.065 * sg, -0.022)), 'Blue', axis='X', seg=18)
    p.cyl(0.0085, 0.0085, 0.002, V((0.036, 0.065 * sg, -0.022)), 'Navy', axis='X', seg=14)
p.prism([(-0.115, 0.014), (-0.17, 0.014), (-0.19, 0.092), (-0.165, 0.092)], -0.003, 0.003, 'Blue', plane='XZ')
p.build()

bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_apply=True, export_yup=True,
                          export_lights=False, export_cameras=False, export_texcoords=False, export_normals=True,
                          export_materials='EXPORT', export_animations=False)
print('EXPORTED', OUT)
tris = sum(sum(len(pl.vertices) - 2 for pl in o.data.polygons) for o in COL.objects if o.type == 'MESH')
print('TRIS', tris, 'DRAWCALLS', sum(len(o.data.materials) for o in COL.objects if o.type == 'MESH'))

# ---------------- optional preview render (not exported) ----------------
if PREVIEW:
    sc = bpy.context.scene
    air = bpy.data.objects['Airliner']; air.location = (0.05, -0.1, 0.86); air.rotation_euler = (0, math.radians(-18), math.radians(8))
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam')); COL.objects.link(cam); sc.camera = cam
    cam.data.lens = 55
    cam.location = (0.15, -3.0, 1.05)
    d = V((0.0, -0.15, 0.36)) - cam.location; cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN')); COL.objects.link(sun)
    sun.data.energy = 3.2; sun.rotation_euler = (math.radians(48), math.radians(-12), math.radians(-28))
    sc.world = bpy.data.worlds.new('W'); sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (1, 1, 1, 1); bg.inputs[1].default_value = 1.0
    try: sc.render.engine = 'BLENDER_EEVEE_NEXT'
    except TypeError:
        try: sc.render.engine = 'BLENDER_EEVEE'
        except TypeError: pass
    sc.render.resolution_x, sc.render.resolution_y = 1200, 800
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'Standard'
    sc.render.filepath = PREVIEW
    bpy.ops.render.render(write_still=True)
    print('PREVIEW', PREVIEW)
