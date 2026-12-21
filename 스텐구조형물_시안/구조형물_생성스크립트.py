"""스텐 나뭇잎·꽃·나비 구 조형물 시안 (Ø1500 큰 구, Ø500 작은 구), 단위: m"""
import math, random, sys, os
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "/tmp/out"
os.makedirs(OUT, exist_ok=True)
rng = random.Random(7)

# ---------------- 초기화 ----------------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.length_unit = 'MILLIMETERS'

# ---------------- 재질 ----------------
def metal(name, rough, col=(0.86, 0.86, 0.88)):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = rough
    m.use_backface_culling = False
    return m

M_LEAF = metal("폴리싱스텐_나뭇잎", 0.035)
M_FLOWER = metal("폴리싱스텐_꽃", 0.035)
M_BUTTER = metal("폴리싱스텐_나비", 0.035)
M_ROD = metal("폴리싱스텐_봉", 0.05)
M_BALL = metal("폴리싱스텐_구", 0.02)

# ---------------- 메쉬 유틸 ----------------
def mesh_from(name, verts, faces, mat, smooth=True, merge=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    bm = bmesh.new(); bm.from_mesh(me)
    if merge:
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-7)
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    me.materials.append(mat)
    return me

PLATE_T = 0.001  # 판 두께 1t

def thicken(bm, faces):
    """면을 뒤쪽(법선 반대)으로 1t 두께의 판으로 만듦"""
    bmesh.ops.solidify(bm, geom=list(faces), thickness=PLATE_T)

LEAF_L, LEAF_W = 0.100, 0.058

def leaf_hw(y):
    t = y / LEAF_L + 0.5
    if t <= 0 or t >= 1: return 0.0
    return LEAF_W / 2 * (math.sin(math.pi * t) ** 0.8) * (1 + 0.12 * (0.5 - t))

def leaf_z(x, y):
    hw = leaf_hw(y)
    t = y / LEAF_L + 0.5
    s = x / hw if hw > 1e-9 else 0.0
    return 0.0  # 실물처럼 평평한 판

def ridge_strip(bm, pts, w0, w1, h0, h1):
    """잎맥: 표면 위로 도드라진 삼각 단면 띠 (프레스 엠보싱)"""
    n = len(pts)
    rows = []
    for i, (x, y) in enumerate(pts):
        a = pts[max(i - 1, 0)]; b = pts[min(i + 1, n - 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]
        l = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / l, tx / l
        f = i / (n - 1)
        w = w0 + (w1 - w0) * f
        h = h0 + (h1 - h0) * f
        if i == 0 or i == n - 1:
            w *= 0.35; h *= 0.3
        zl = leaf_z(x + nx * w / 2, y + ny * w / 2) - 0.0002
        zr = leaf_z(x - nx * w / 2, y - ny * w / 2) - 0.0002
        rows.append((bm.verts.new((x + nx * w / 2, y + ny * w / 2, zl)),
                     bm.verts.new((x, y, leaf_z(x, y) + h)),
                     bm.verts.new((x - nx * w / 2, y - ny * w / 2, zr))))
    for i in range(n - 1):
        l0, t0, r0 = rows[i]; l1, t1, r1 = rows[i + 1]
        bm.faces.new((l0, l1, t1, t0)); bm.faces.new((t0, t1, r1, r0))

def bezier(p0, p1, p2, n):
    out = []
    for i in range(n):
        u = i / (n - 1)
        out.append(((1-u)**2*p0[0] + 2*(1-u)*u*p1[0] + u*u*p2[0], (1-u)**2*p0[1] + 2*(1-u)*u*p1[1] + u*u*p2[1]))
    return out

def leaf_mesh():
    """나뭇잎: 긴 쪽 100 mm, 폴리싱 스텐 프레스, 주맥·측맥 엠보싱, 중앙 고정 볼트"""
    L = LEAF_L
    nu, nv = 28, 14
    bm = bmesh.new()
    grid = []
    for i in range(nu + 1):
        y = (i / nu - 0.5) * L
        hw = leaf_hw(y)
        row = []
        for j in range(nv + 1):
            x = (-1 + 2 * j / nv) * hw
            row.append(bm.verts.new((x, y, leaf_z(x, y))))
        grid.append(row)
    for i in range(nu):
        for j in range(nv):
            bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-8)
    thicken(bm, bm.faces)
    # 주맥 (밑동에서 끝까지)
    ridge_strip(bm, [(0.0, -L / 2 + 0.004 + (L - 0.010) * k / 24) for k in range(25)], 0.0024, 0.0010, 0.0010, 0.0004)
    # 측맥: 한쪽 5줄, 주맥에서 나와 잎끝 쪽으로 휘어 가장자리 가까이까지
    for sx in (1, -1):
        for k in range(5):
            y0 = -L / 2 + L * (0.15 + 0.14 * k) + (0.003 if sx < 0 else 0.0)
            y2 = y0 + L * 0.19
            if leaf_hw(y2) < 0.004: y2 = y0 + L * 0.12
            p0 = (0.0, y0)
            p1 = (sx * 0.45 * leaf_hw(y0 + 0.008), y0 + 0.0095)
            p2 = (sx * 0.84 * leaf_hw(y2), y2)
            ridge_strip(bm, bezier(p0, p1, p2, 14), 0.0017, 0.0007, 0.0008, 0.0003)
    # 중앙 고정 볼트 (둥근머리, Ø약 6 mm)
    bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=8, radius=1.0,
                              matrix=Matrix.Translation((0, 0, leaf_z(0, 0) + 0.0006)) @ Matrix.Diagonal((0.0031, 0.0031, 0.0021, 1)))
    me = bpy.data.meshes.new("나뭇잎")
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    me.materials.append(M_LEAF)
    return me

def flower_rout(th, R):
    """다섯 꽃잎(원 5개 합집합)의 외곽 반지름"""
    d, pr = 0.62 * R, 0.38 * R
    best = 0.30 * R
    for k in range(5):
        a = math.pi / 2 + 2 * math.pi * k / 5
        cx, cy = d * math.cos(a), d * math.sin(a)
        b = cx * math.cos(th) + cy * math.sin(th)
        c = cx * cx + cy * cy - pr * pr
        disc = b * b - c
        if disc >= 0:
            best = max(best, b + math.sqrt(disc))
    return best

def flower_mesh():
    """스텐꽃: Ø130 mm, 꽃잎 5장 각각 볼록 성형, 성형높이 약 33 mm, 중앙 볼트"""
    R, H0 = 0.065, 0.018
    d, pr = 0.62 * R, 0.38 * R
    centers = [(d * math.cos(math.pi / 2 + 2 * math.pi * k / 5), d * math.sin(math.pi / 2 + 2 * math.pi * k / 5)) for k in range(5)]
    nth, nr = 200, 20
    verts = [(0, 0, H0)]
    faces = []
    for k in range(1, nr + 1):
        rho = k / nr
        for m in range(nth):
            th = 2 * math.pi * m / nth
            r = rho * flower_rout(th, R)
            x, y = r * math.cos(th), r * math.sin(th)
            z = H0 * (1 - rho ** 2) ** 1.3
            # 꽃잎마다 볼록
            dm = min(math.hypot(x - cx, y - cy) for cx, cy in centers)
            z += 0.0065 * max(0.0, 1 - (dm / pr) ** 2)
            z += 0.002 * rho ** 5
            verts.append((x, y, z))
    def v(k, m): return 1 + (k - 1) * nth + (m % nth)
    for m in range(nth): faces.append((0, v(1, m), v(1, m + 1)))
    for k in range(1, nr):
        for m in range(nth):
            faces.append((v(k, m), v(k + 1, m), v(k + 1, m + 1), v(k, m + 1)))
    me = mesh_from("스텐꽃", verts, faces, M_FLOWER)
    bm = bmesh.new(); bm.from_mesh(me)
    thicken(bm, bm.faces)
    # 중앙 볼트 머리
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=10, radius=1.0,
                              matrix=Matrix.Translation((0, 0, H0 + 0.004)) @ Matrix.Diagonal((0.009, 0.009, 0.0095, 1)))
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    return me

def ellipse_r(phi, c, a, b, rot):
    """원점에서 phi 방향 반직선이 타원과 만나는 거리"""
    d = np.array([math.cos(phi), math.sin(phi)])
    cr, sr = math.cos(-rot), math.sin(-rot)
    o = np.array([-c[0] * cr + c[1] * sr, -c[0] * sr - c[1] * cr])
    dd = np.array([d[0] * cr - d[1] * sr, d[0] * sr + d[1] * cr])
    A = (dd[0] / a) ** 2 + (dd[1] / b) ** 2
    B = 2 * (o[0] * dd[0] / a ** 2 + o[1] * dd[1] / b ** 2)
    C = (o[0] / a) ** 2 + (o[1] / b) ** 2 - 1
    return (-B + math.sqrt(B * B - 4 * A * C)) / (2 * A)

def catmull(pts, per=10):
    out = []
    n = len(pts)
    for i in range(n):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        for k in range(per):
            t = k / per
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in range(2)))
    return out

# 오른쪽 날개 외곽 (mm, 몸통 축 = +Y 머리 방향)
FORE = [(3, 6), (8, 30), (24, 56), (52, 73), (80, 78), (97, 70), (100, 54), (91, 35), (73, 18), (48, 6), (22, 0), (6, -1)]
HIND = [(4, -3), (30, -3), (56, -9), (73, -23), (75, -43), (64, -61), (46, -73), (27, -70), (13, -54), (6, -30)]

def butterfly_mesh():
    """나비: 펼친 크기 200 × 150 mm, 앞날개(끝 둥근 삼각형)·뒷날개(둥근), 날개를 세운 자세"""
    sc = 0.001
    ys = [p[1] for p in FORE + HIND]
    sy = 150 / (max(ys) - min(ys))
    yoff = -(max(ys) + min(ys)) / 2
    lift = math.radians(58)
    nr = 14
    bm = bmesh.new()
    for side in (1, -1):
        for outline, ctr, veins in ((FORE, (50, 38), [(92, 72), (96, 44), (62, 12)]),
                                    (HIND, (38, -34), [(70, -32), (50, -68), (18, -58)])):
            ol = [((x) * sc, (y + yoff) * sy * sc) for x, y in catmull(outline, 12)]
            c = (ctr[0] * sc, (ctr[1] + yoff) * sy * sc)
            root = (0.004, (0 + yoff) * sy * sc)
            vl = [(vx * sc, (vy + yoff) * sy * sc) for vx, vy in veins]
            def zf(x, y, rho):
                z = 0.0012 * math.exp(-((1 - rho) / 0.06) ** 2)          # 테두리 엠보싱
                for ex, ey in vl:                                          # 날개맥 엠보싱
                    dx, dy = ex - root[0], ey - root[1]
                    L2 = dx * dx + dy * dy
                    u = max(0.0, min(1.0, ((x - root[0]) * dx + (y - root[1]) * dy) / L2))
                    d = math.hypot(x - root[0] - u * dx, y - root[1] - u * dy)
                    z += 0.0008 * math.exp(-(d / 0.0016) ** 2) * min(1.0, u * 4) * (1 - u * 0.6)
                return z
            def put(x, y, z):
                xr = x * math.cos(lift) - z * math.sin(lift)
                zr = x * math.sin(lift) + z * math.cos(lift)
                return bm.verts.new((side * xr, y, zr + 0.003))
            center = put(c[0], c[1], zf(c[0], c[1], 0))
            rings = []
            for k in range(1, nr + 1):
                rho = k / nr
                row = []
                for (ox, oy) in ol:
                    x = c[0] + (ox - c[0]) * rho; y = c[1] + (oy - c[1]) * rho
                    row.append(put(x, y, zf(x, y, rho)))
                rings.append(row)
            n = len(ol)
            def face(vs): bm.faces.new(vs if side == 1 else list(reversed(vs)))
            for m in range(n):
                face([center, rings[0][m], rings[0][(m + 1) % n]])
            for k in range(nr - 1):
                for m in range(n):
                    face([rings[k][m], rings[k + 1][m], rings[k + 1][(m + 1) % n], rings[k][(m + 1) % n]])
    thicken(bm, bm.faces)
    # 가는 몸통·머리·더듬이
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0,
                              matrix=Matrix.Translation((0, -0.004, 0.004)) @ Matrix.Diagonal((0.0055, 0.052, 0.006, 1)))
    head = Vector((0, 0.052, 0.005))
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.0062, matrix=Matrix.Translation(head))
    for s_ in (1, -1):
        d = Vector((0.40 * s_, 1.0, 0.55)).normalized()
        q = Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.0009, radius2=0.0009, depth=0.045,
                              matrix=Matrix.Translation(head + d * 0.026) @ q)
        bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=0.0024,
                                  matrix=Matrix.Translation(head + d * 0.049))
    me = bpy.data.meshes.new("나비")
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    me.materials.append(M_BUTTER)
    return me

def rod_mesh():
    """봉: Ø4 mm, 길이 1 m 단위(인스턴스마다 Z로 늘림)"""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=6, radius1=0.002, radius2=0.002, depth=1.0,
                          matrix=Matrix.Translation((0, 0, 0.5)))
    me = bpy.data.meshes.new("봉"); bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(M_ROD)
    return me

ME_LEAF, ME_FLOWER, ME_BUTTER, ME_ROD = leaf_mesh(), flower_mesh(), butterfly_mesh(), rod_mesh()

# ---------------- 배치 유틸 ----------------
coll_cache = {}
def collection(name):
    if name not in coll_cache:
        c = bpy.data.collections.new(name); scene.collection.children.link(c); coll_cache[name] = c
    return coll_cache[name]

def place(me, name, mat4, parent, coll):
    ob = bpy.data.objects.new(name, me)
    collection(coll).objects.link(ob)
    ob.parent = parent
    ob.matrix_world = mat4
    return ob

def frame(n, t):
    """Z=n(바깥 방향), Y=t(접선)인 회전행렬"""
    z = n.normalized()
    y = (t - z * t.dot(z)).normalized()
    x = y.cross(z)
    return Matrix((x, y, z)).transposed().to_4x4()

def rand_tangent(n):
    a = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))
    u = n.cross(a).normalized(); w = n.cross(u)
    th = rng.uniform(0, 2 * math.pi)
    return u * math.cos(th) + w * math.sin(th)

def fib(n, jitter=0.0):
    pts = []
    ga = math.pi * (3 - math.sqrt(5))
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        r = math.sqrt(1 - z * z)
        th = ga * i
        v = Vector((r * math.cos(th), r * math.sin(th), z))
        if jitter:
            v = (v + Vector((rng.gauss(0, jitter), rng.gauss(0, jitter), rng.gauss(0, jitter)))).normalized()
        pts.append(v)
    return pts

def empty(name, loc, coll):
    e = bpy.data.objects.new(name, None)
    collection(coll).objects.link(e)
    e.location = loc
    return e

# ================= 큰 구 Ø1500 =================
R_BIG = 0.75
C_BIG = Vector((0, 0, R_BIG))
COLL_B = "큰구_Ø1500"
root_b = empty("큰구_Ø1500", C_BIG, COLL_B)
bpy.context.view_layer.update()

# 중심 허브
hub = bpy.data.meshes.new("허브")
bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=0.08); bm.to_mesh(hub); bm.free()
for p in hub.polygons: p.use_smooth = True
hub.materials.append(M_BALL)
place(hub, "중심허브", Matrix.Translation(C_BIG), root_b, COLL_B)

flowers_b = fib(44, jitter=0.05)
butter_b = [Vector(v).normalized() for v in [(0.62, -0.42, 0.66), (-0.96, -0.28, 0.10), (-0.62, -0.50, -0.60)]]
# 나비 자리와 겹치는 꽃 제거
flowers_b = [f for f in flowers_b if all((f - b).length * R_BIG > 0.16 for b in butter_b)]
cand = fib(1500, jitter=0.012)
leaves_b = []
for p in cand:
    if any((p - f).length * R_BIG < 0.080 for f in flowers_b):
        continue
    if any((p - b).length * R_BIG < 0.10 for b in butter_b):
        continue
    leaves_b.append(p)

def rod(n, r_end, parent, center, coll, idx):
    r0 = 0.07
    L = r_end - r0
    m = Matrix.Translation(center + n * r0) @ frame(n, rand_tangent(n)) @ Matrix.Diagonal((1, 1, L, 1))
    place(ME_ROD, f"봉_{idx:04d}", m, parent, coll)

idx = 0
for f in flowers_b:
    r = R_BIG - 0.035
    m = Matrix.Translation(C_BIG + f * r) @ frame(f, rand_tangent(f))
    place(ME_FLOWER, f"꽃_{idx:04d}", m, root_b, COLL_B)
    rod(f, r - 0.002, root_b, C_BIG, COLL_B, idx); idx += 1

for p in leaves_b:
    r = R_BIG - 0.006 - rng.uniform(0, 0.022)
    # 가까운 꽃이 있으면 꽃에서 뻗어 나가는 방향
    near = min(flowers_b, key=lambda f: (p - f).length)
    if (p - near).length * R_BIG < 0.24:
        t = (p - near) - p * (p - near).dot(p)
        t = t.normalized() if t.length > 1e-6 else rand_tangent(p)
        t = (t + rand_tangent(p) * 0.25).normalized()
    else:
        t = rand_tangent(p)
    tilt = Matrix.Rotation(math.radians(rng.uniform(-14, 14)), 4, 'X') @ Matrix.Rotation(math.radians(rng.uniform(-10, 10)), 4, 'Y')
    m = Matrix.Translation(C_BIG + p * r) @ frame(p, t) @ tilt
    place(ME_LEAF, f"나뭇잎_{idx:04d}", m, root_b, COLL_B)
    rod(p, r - 0.001, root_b, C_BIG, COLL_B, idx); idx += 1

for b in butter_b:
    r = R_BIG - 0.010
    m = Matrix.Translation(C_BIG + b * r) @ frame(b, rand_tangent(b))
    place(ME_BUTTER, f"나비_{idx:04d}", m, root_b, COLL_B)
    rod(b, r - 0.004, root_b, C_BIG, COLL_B, idx); idx += 1

# ================= 작은 구 Ø500 =================
R_S = 0.25
C_S = Vector((1.20, 0, R_S))
COLL_S = "작은구_Ø500"
root_s = empty("작은구_Ø500", C_S, COLL_S)
bpy.context.view_layer.update()
ball = bpy.data.meshes.new("경면구")
bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=96, v_segments=48, radius=R_S); bm.to_mesh(ball); bm.free()
for p in ball.polygons: p.use_smooth = True
ball.materials.append(M_BALL)
place(ball, "경면구_Ø500", Matrix.Translation(C_S), root_s, COLL_S)

def sdir(az, el):
    """az: 정면(-Y)에서 오른쪽(+X) 방향 각도, el: 위로 각도"""
    a, e = math.radians(az), math.radians(el)
    return Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))

def up_tangent(n, spin):
    t = Vector((0, 0, 1)) - n * n.z
    if t.length < 1e-3: t = Vector((0, 1, 0))
    return (Matrix.Rotation(math.radians(spin), 3, n) @ t.normalized())

small_flowers = [(42, 44), (-8, -4), (36, -28), (-58, 30), (66, 8)]
small_leaves = [(-60, -14, 30), (-40, 58, -30), (16, 26, 110), (58, -52, 150), (6, -40, 190), (-30, 20, -55)]
small_butter = [(-30, 58, 15), (74, -22, -60)]
k = 0
for az, el in small_flowers:
    n = sdir(az, el)
    m = Matrix.Translation(C_S + n * (R_S + 0.007)) @ frame(n, up_tangent(n, rng.uniform(0, 72)))
    place(ME_FLOWER, f"작은구_꽃_{k:02d}", m, root_s, COLL_S); k += 1
for az, el, spin in small_leaves:
    n = sdir(az, el)
    m = Matrix.Translation(C_S + n * (R_S + 0.0075)) @ frame(n, up_tangent(n, spin))
    place(ME_LEAF, f"작은구_나뭇잎_{k:02d}", m, root_s, COLL_S); k += 1
for az, el, spin in small_butter:
    n = sdir(az, el)
    m = Matrix.Translation(C_S + n * (R_S + 0.008)) @ frame(n, up_tangent(n, spin))
    place(ME_BUTTER, f"작은구_나비_{k:02d}", m, root_s, COLL_S); k += 1

print("COUNT big: flowers", len(flowers_b), "leaves", len(leaves_b), "butterflies", len(butter_b))
print("COUNT small: flowers", len(small_flowers), "leaves", len(small_leaves), "butterflies", len(small_butter))
with open(os.path.join(OUT, "counts.txt"), "w") as fh:
    fh.write(f"big flowers {len(flowers_b)} leaves {len(leaves_b)} butterflies {len(butter_b)}\n")
    fh.write(f"small flowers {len(small_flowers)} leaves {len(small_leaves)} butterflies {len(small_butter)}\n")

# ---------------- 내보내기 ----------------
sculpt = [o for o in scene.objects]
def select_sculpt():
    for o in scene.objects: o.select_set(False)
    for o in sculpt: o.select_set(True)

select_sculpt()
common = dict(export_format='GLB', use_selection=True, export_cameras=False, export_lights=False,
              export_yup=True, export_apply=False)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "구조형물_시안.glb"), **common)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "_web_instanced.glb"), export_gpu_instances=True, **common)

# ---------------- 렌더 환경 ----------------
world = bpy.data.worlds.new("World"); scene.world = world
world.use_nodes = True
nt = world.node_tree; nt.nodes.clear()
tc = nt.nodes.new("ShaderNodeTexCoord")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
ramp = nt.nodes.new("ShaderNodeValToRGB")
bg = nt.nodes.new("ShaderNodeBackground")
out = nt.nodes.new("ShaderNodeOutputWorld")
nt.links.new(tc.outputs["Generated"], sep.inputs[0])
nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
nt.links.new(bg.outputs[0], out.inputs[0])
cr = ramp.color_ramp
cr.elements[0].position = 0.35; cr.elements[0].color = (0.10, 0.11, 0.12, 1)
cr.elements[1].position = 0.75; cr.elements[1].color = (0.35, 0.48, 0.72, 1)
e = cr.elements.new(0.52); e.color = (0.70, 0.72, 0.76, 1)
bg.inputs["Strength"].default_value = 1.0

floor_me = bpy.data.meshes.new("바닥")
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=15); bm.to_mesh(floor_me); bm.free()
fm = bpy.data.materials.new("바닥재"); fm.use_nodes = True
fb = fm.node_tree.nodes["Principled BSDF"]
fb.inputs["Base Color"].default_value = (0.42, 0.44, 0.47, 1); fb.inputs["Roughness"].default_value = 0.6
floor_me.materials.append(fm)
floor = bpy.data.objects.new("바닥", floor_me); scene.collection.objects.link(floor)

def area(name, loc, target, size, power):
    ld = bpy.data.lights.new(name, 'AREA'); ld.size = size; ld.energy = power
    ob = bpy.data.objects.new(name, ld); scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
area("주광", (-3.0, -4.0, 4.0), (0.5, 0, 0.6), 3.0, 1100)
area("보조광", (4.5, -3.0, 2.0), (0.5, 0, 0.6), 2.5, 350)
area("윗광", (0.5, 1.5, 5.0), (0.5, 0, 0.5), 4.0, 500)

cam_d = bpy.data.cameras.new("카메라"); cam = bpy.data.objects.new("카메라", cam_d)
scene.collection.objects.link(cam); scene.camera = cam

def aim(loc, target, lens):
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cam_d.lens = lens

scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = int(os.environ.get("SAMPLES", "64"))
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 8
scene.cycles.glossy_bounces = 6
scene.render.threads_mode = 'FIXED'; scene.render.threads = 4
scene.render.image_settings.file_format = 'PNG'
scene.view_settings.view_transform = 'AgX'

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "구조형물_시안.blend"))

if os.environ.get("BFLY"):
    bo = place(ME_BUTTER, "나비_확인", Matrix.Translation((3.0, 0, 0.3)) @ Matrix.Rotation(math.radians(-70), 4, 'X'), None, "확인용")
shots = [
    ("확인_나비", (3.0, -0.75, 0.55), (3.0, 0, 0.3), 50, (900, 700)),
    ("확인_1_정면_두구", (0.55, -5.6, 1.05), (0.55, 0, 0.62), 50, (3000, 1680)),
    ("확인_2_큰구_사선", (-2.0, -2.4, 1.6), (0, 0, 0.75), 45, (2400, 2400)),
    ("확인_3_큰구_근접", (0.35, -1.35, 0.95), (0.05, 0, 0.85), 40, (2400, 1800)),
    ("확인_4_작은구", (1.75, -1.25, 0.55), (1.2, 0, 0.27), 55, (2400, 1800)),
]
only = os.environ.get("SHOTS")
for name, loc, tgt, lens, (w, h) in shots:
    if only and name not in only.split(","):
        continue
    if name == "확인_나비" and not os.environ.get("BFLY"):
        continue
    aim(loc, tgt, lens)
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", name, flush=True)
