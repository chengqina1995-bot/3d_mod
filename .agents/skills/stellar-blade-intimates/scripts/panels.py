"""Editable surface charts for a standing Z-up fitting form. The front faces -Y."""

from math import acos, cos, exp, pi, sin, sqrt

import bpy
from mathutils import Vector


def samples(a, b, n):
    return [a + (b - a) * i / n for i in range(n + 1)]


class Mesh:
    def __init__(self):
        self.points = []
        self.uv = []
        self.faces = []
        self.roles = []

    def point(self, p, uv):
        self.points.append(tuple(p))
        self.uv.append(uv)
        return len(self.points) - 1

    def face(self, indices, role, back=False):
        ids = list(dict.fromkeys(indices))
        if len(ids) >= 3:
            self.faces.append(ids[::-1] if back else ids)
            self.roles.append(role)

    def finish(self, name, materials, thickness=0.0):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.points, [], self.faces)
        me.update()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        slots = list(dict.fromkeys(self.roles))
        for key in slots:
            me.materials.append(materials[key])
        uv = me.uv_layers.new(name="ClothUV")
        for f, role in zip(me.polygons, self.roles):
            f.use_smooth = True
            f.material_index = slots.index(role)
            for i in f.loop_indices:
                uv.data[i].uv = self.uv[me.loops[i].vertex_index]
        if thickness:
            shell = ob.modifiers.new("Cloth edge thickness", "SOLIDIFY")
            shell.thickness = thickness
            shell.offset = 0
        return ob


def strip(name, points, width, role, materials):
    """Ribbon path; actual width, turn and thickness remain editable in the mesh."""
    pts = [Vector(p) for p in points]
    mesh = Mesh()
    length = 0.0
    for i, p in enumerate(pts):
        direction = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        normal = Vector((p.x * 0.55, p.y, 0)).normalized()
        across = direction.cross(normal)
        if across.length < 0.0001:
            across = direction.cross(Vector((0, 0, 1)))
        across.normalize()
        width_here = width(i / (len(pts) - 1)) if callable(width) else width
        if i:
            length += (p - pts[i - 1]).length
        for side in (-1, 1):
            mesh.point(
                p + across * (side * width_here / 2), (side * width_here / 0.128, length / 0.064)
            )
        if i:
            mesh.face([2 * i - 2, 2 * i - 1, 2 * i + 1, 2 * i], role)
    return mesh.finish(name, materials, 0.00065)


def ribbon_bow(name, center, span, materials, role="ribbon", long_tail=False):
    anchor = Vector(center)
    normal = Vector((anchor.x * 0.55, anchor.y, 0)).normalized()
    horizontal = Vector((-normal.y, normal.x, 0))
    up = Vector((0, 0, 1))

    def loc(x, z, d):
        return anchor + horizontal * x + up * z + normal * d

    for side in (-1, 1):
        pts = []
        for t in samples(0, 2 * pi, 34):
            pts.append(
                loc(
                    side * span * (1 - cos(t)) * 0.46,
                    span * (0.21 * sin(t) + 0.11 * (1 - cos(t))),
                    0.0015 + span * 0.07 * (1 - cos(t)),
                )
            )
        strip(
            name + ".loop." + str(side),
            pts,
            lambda t: span * (0.13 + 0.09 * sin(pi * t)),
            role,
            materials,
        )
        length = span * (3.1 if long_tail else 0.83) * (1.16 if side == 1 else 0.9)
        pts = [
            loc(
                side * span * (0.09 + 0.52 * t + 0.06 * sin(2 * pi * t)),
                -t * length,
                0.002 + span * 0.15 * sin(pi * t),
            )
            for t in samples(0, 1, 18)
        ]
        strip(name + ".tail." + str(side), pts, span * 0.18, role, materials)
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=12, ring_count=8, radius=1, location=loc(0, 0, 0.003)
    )
    knot = bpy.context.object
    knot.name = name + ".knot"
    knot.scale = (span * 0.15, span * 0.11, span * 0.15)
    knot.data.uv_layers.active.name = "ClothUV"
    for face in knot.data.polygons:
        face.use_smooth = True
    knot.data.materials.append(materials[role])


class Brief:
    def __init__(self, job, materials):
        self.design = job["design"]
        self.m = materials
        self.scale = job["hip_mm"] / 960
        self.limit = 0.66 if self.design["sides"] == "open-sides" else 1.0
        self.holes = []
        self.front = self.design["front"]
        self.back = self.design["back"]

    def surface(self, back, u, v):
        a = u * pi / 2
        f = abs(sin(a))
        center = abs(cos(a))
        top = 0.968 + 0.035 * f**1.45 + (0.009 if back else 0) * center
        if back and self.back == "tie":
            top -= 0.044 * center
        base = 0.755 + (
            0.194
            * max(0, (f - 0.143) / 0.857) ** (0.63 if back and self.back == "narrow" else 1.62)
        )
        if back and self.back == "narrow":
            base += 0.017 * sin(pi * min(1, f)) ** 0.8
        if (not back and self.front in ("all-lace", "galloon", "satin-wings")) or (
            back and self.back in ("lace", "narrow", "tie")
        ):
            arc = u * 0.247 * self.scale
            top += 0.0027 * (cos(2 * pi * arc / 0.016) - 1)
            base += 0.0018 * (cos(2 * pi * arc / 0.014) - 1) * min(1, abs(u) * 4)
        z = base + (top - base) * v
        width = 0.149 + 0.035 * exp(-(((z - 0.855) / 0.118) ** 2))
        depth = 0.073 + 0.068 * min(1, max(0, (z - 0.748) / 0.145))
        if back:
            depth *= 1.10
        return Vector(
            (width * sin(a) * self.scale, (1 if back else -1) * depth * cos(a) * self.scale, z)
        )

    def windows(self, back):
        # Half-width, vertical centre, half-height, horizontal centre in the panel chart.
        if back and self.back == "window":
            return [
                (0.068, 0.31, 0.18, 0),
                (0.21, 0.31, 0.16, -0.74),
                (0.21, 0.31, 0.16, 0.74),
                (0.42, 0.77, 0.20, 0),
            ]
        if back and self.back == "cross-window":
            return [(0.64, 0.59, 0.285, 0)]
        if not back and self.front == "laced":
            return [(0.24, 0.68, 0.205, 0)]
        return []

    @staticmethod
    def rims(u, hole):
        width, middle, span, center = hole
        r = max(0, 1 - ((u - center) / width) ** 2)
        return middle - span * sqrt(r), middle + span * sqrt(r)

    def role(self, back, u, v):
        if self.front == "galloon" and abs(u) > 0.085:
            if v < 0.055 + 0.045 * abs(u):
                return "lace"
        if back:
            if self.back in ("lace", "narrow", "window", "cross-window", "tie"):
                return "lace"
            if self.front == "printed":
                return "print" if v < 0.75 else "lace"
            return "lace" if v > 0.62 else "solid"
        if self.front == "all-lace":
            return "lace"
        if self.front == "vine":
            return "lace" if v > 0.22 else "solid"
        if self.front == "satin-wings":
            return "satin" if abs(u) < 0.40 + 0.17 * v else "net"
        if self.front == "crossover":
            return "net" if v > 0.46 + 0.13 * abs(u) else "satin"
        if self.front == "sheer-sprig":
            return "lace"
        if self.front == "point-net":
            return "net" if v > 0.18 else "solid"
        if self.front == "laced":
            return "print"
        if self.front == "printed":
            return "lace" if v > 0.81 and self.design["motif"] == "dots" else "print"
        return "lace" if v > 0.59 - 0.075 * cos(u * pi) else "solid"

    def panel(self, back):
        holes = self.windows(back)
        xs = set(round(x, 9) for x in samples(-self.limit, self.limit, 96))
        xs.update([-0.085, 0.0, 0.085])
        for width, _, _, center in holes:
            xs.update([round(center - width, 9), round(center + width, 9)])
        xs = sorted(xs)
        rows = {}
        for hole in holes:
            rows.setdefault(hole[1], []).append(hole)
        mesh = Mesh()
        cache = {}

        def rowvals(u):
            levels = [0.0]
            for group in rows.values():
                nearest = min(group, key=lambda h: abs(u - h[3]) / h[0])
                levels.extend(self.rims(u, nearest))
            levels.append(1.0)
            return levels

        def vert(ix, v):
            key = ix, round(v, 8)
            if key not in cache:
                u = xs[ix]
                p = self.surface(back, u, v)
                cache[key] = mesh.point(
                    p, (u * 0.247 * self.scale / 0.064 + 0.5, (p.z - 0.748) / 0.064)
                )
            return cache[key]

        for i, (u1, u2) in enumerate(zip(xs, xs[1:])):
            left, right = rowvals(u1), rowvals(u2)
            for j in range(0, len(left) - 1, 2):
                # Identical row counts per interval on every column keep the panel connected.
                n = 36 if not holes else (22 if j == 0 else 17)
                vl = samples(left[j], left[j + 1], n)
                vr = samples(right[j], right[j + 1], n)
                for k in range(n):
                    ids = [
                        vert(i, vl[k]),
                        vert(i + 1, vr[k]),
                        vert(i + 1, vr[k + 1]),
                        vert(i, vl[k + 1]),
                    ]
                    mesh.face(
                        ids,
                        self.role(back, (u1 + u2) / 2, (vl[k] + vl[k + 1] + vr[k] + vr[k + 1]) / 4),
                        back,
                    )
        name = "Brief.Back" if back else "Brief.Front"
        mesh.finish(name, self.m)
        for h in holes:
            width, mid, amp, center = h
            rim = [
                self.surface(back, center + width * cos(t), mid + amp * sin(t))
                for t in samples(0, 2 * pi, 120)
            ]
            strip(name + ".opening", rim, 0.0037, "ribbon", self.m)
            self.holes.append(
                {
                    "panel": name,
                    "width_u": width,
                    "center_u": center,
                    "center_v": mid,
                    "half_height_v": amp,
                }
            )
        us = samples(-self.limit, self.limit, 150)
        strip(name + ".waist", [self.surface(back, u, 1) for u in us], 0.0034, "ribbon", self.m)
        for sign in (-1, 1):
            strip(
                name + ".leg." + str(sign),
                [self.surface(back, sign * u, 0) for u in samples(0.085, self.limit, 110)],
                0.0031,
                "ribbon",
                self.m,
            )
            if self.limit < 1:
                strip(
                    name + ".panel-edge." + str(sign),
                    [self.surface(back, sign * self.limit, v) for v in samples(0, 1, 28)],
                    0.0035,
                    "ribbon",
                    self.m,
                )
        if not back and self.front in ("satin-wings", "crossover", "galloon"):
            if self.front == "satin-wings":
                for sign in (-1, 1):
                    pts = [
                        self.surface(False, sign * (0.40 + 0.17 * v), v) for v in samples(0, 1, 55)
                    ]
                    strip(name + ".join." + str(sign), pts, 0.0029, "ribbon", self.m)
            else:
                pts = [
                    self.surface(
                        False,
                        u,
                        (
                            (0.46 + 0.13 * abs(u))
                            if self.front == "crossover"
                            else 0.59 - 0.075 * cos(u * pi)
                        ),
                    )
                    for u in us
                ]
                strip(name + ".join", pts, 0.0025, "ribbon", self.m)
        return xs

    def bridge(self, xs):
        xgrid = [u for u in xs if -0.085 <= u <= 0.085]
        mesh = Mesh()
        for j, t in enumerate(samples(0, 1, 18)):
            for i, u in enumerate(xgrid):
                p = self.surface(False, u, 0).lerp(self.surface(True, u, 0), t)
                p.z -= 0.014 * sin(pi * t)
                mesh.point(p, (u * 0.247 * self.scale / 0.064, t * 2.5))
                if i and j:
                    k = j * len(xgrid) + i
                    mesh.face([k - len(xgrid) - 1, k - len(xgrid), k, k - 1], "solid", True)
        mesh.finish("Brief.Gusset", self.m, 0.0008)

    def make(self):
        xs = self.panel(False)
        self.panel(True)
        self.bridge(xs)
        if self.limit < 1:
            for sign in (-1, 1):
                for v, lift in ((1.0, 0.012), (0.73, 0.0)):
                    pts = []
                    for t in samples(0, 1, 44):
                        front = t <= 0.5
                        u = self.limit + (1 - self.limit) * 2 * min(t, 1 - t)
                        p = self.surface(not front, sign * u, v)
                        p.z += lift * sin(pi * t)
                        pts.append(p)
                    strip("Brief.Side-strap", pts, 0.005, "ribbon", self.m)
                if self.front == "crossover":
                    pts = []
                    for t in samples(0, 1, 38):
                        p = self.surface(False, sign * self.limit * t, 1.0)
                        p.z += 0.023 * sin(pi * t)
                        pts.append(p)
                    strip("Brief.Cross-strap", pts, 0.0033, "ribbon", self.m)
        if self.front == "laced":
            hole = self.windows(False)[0]
            for step in range(5):
                lo = -0.72 + step * 0.29
                hi = lo + 0.29
                for sign in (-1, 1):
                    pts = []
                    for t in samples(0, 1, 20):
                        dy = lo * (1 - t) + hi * t
                        u = sign * hole[0] * sqrt(1 - dy * dy) * (1 - 2 * t)
                        p = self.surface(False, u, hole[1] + hole[2] * dy)
                        p.y -= 0.0016 if sign > 0 else 0.0001
                        pts.append(p)
                    strip("Brief.Lacing", pts, 0.0027, "ribbon", self.m)
        if self.back == "cross-window":
            hole = self.windows(True)[0]
            for sign in (-1, 1):
                pts = []
                for t in samples(0, 1, 44):
                    dy = 0.73 * (1 - 2 * t)
                    p = self.surface(
                        True,
                        sign * hole[0] * sqrt(1 - 0.73**2) * (1 - 2 * t),
                        hole[1] + hole[2] * dy,
                    )
                    p.y += 0.002 * (1 + sign * 0.4)
                    pts.append(p)
                strip("Brief.Rear-cross", pts, 0.004, "ribbon", self.m)
        if self.back == "tie":
            pts = []
            for u in samples(-1, 1, 100):
                p = self.surface(True, u, 1.0)
                p.z += 0.045 * cos(pi * u / 2)
                pts.append(p)
            strip("Brief.Floating-waist-tie", pts, 0.0046, "ribbon", self.m)
        bows = self.design["bows"]
        if bows == "side":
            for side in (-1, 1):
                p = self.surface(False, side * self.limit, 0.91)
                p.y -= 0.002
                ribbon_bow("Brief.Side-bow", p, 0.013, self.m)
        if bows in ("front", "both"):
            waist_join = self.front == "galloon" and self.design["motif"] == "wave"
            p = self.surface(False, 0, 0.515 if waist_join else 1.0)
            p.y -= 0.002
            ribbon_bow("Brief.Front-bow", p, 0.022 if waist_join else 0.015, self.m)
        if bows in ("rear", "both", "rear-long"):
            v = {"window": 0.535, "cross-window": 0.59}.get(self.back, 0.98)
            p = self.surface(True, 0, v)
            p.y += 0.002
            if self.back == "tie":
                p.z += 0.044
            ribbon_bow(
                "Brief.Back-bow",
                p,
                0.021,
                self.m,
                "bow" if self.back == "narrow" else "ribbon",
                bows == "rear-long",
            )
        return self.holes


def bra(job, materials):
    scale = job["bust_mm"] / 880
    shape = job["design"]["bra"]
    front = job["design"]["front"]

    def band(t, v):
        return Vector(
            (
                scale * 0.148 * sin(t),
                -scale * 0.112 * cos(t),
                1.144 + 0.025 * v + 0.003 * cos(2 * t),
            )
        )

    mesh = Mesh()
    for j, v in enumerate(samples(0, 1, 5)):
        for i, t in enumerate(samples(-pi, pi, 120)):
            p = band(t, v)
            mesh.point(p, (t * 0.131 * scale / 0.064, p.z / 0.064))
            if i and j:
                k = j * 121 + i
                mesh.face([k - 122, k - 121, k, k - 1], "ribbon" if v < 0.3 else "lace")
    mesh.finish("Bra.Underband", materials)
    for s in (-1, 1):

        def cup(u, v):
            center = 0.069 + 0.027 * v
            half = 0.065 * (1 - (0.88 if shape == "triangle" else 0.40) * v)
            x = (center + u * half) * scale
            base = 1.164 + 0.003 * cos(2 * acos(min(1, abs(x) / (0.148 * scale))))
            cap = (
                (1.317 + 0.012 * u)
                if shape == "triangle"
                else (1.268 + 0.035 * u + 0.008 * cos(u * pi / 2))
            )
            z = base + (cap - base) * v
            dome = 0.046 * sin(pi * v) ** 0.8 * max(0, 1 - u * u) ** 0.76
            y = -scale * (0.112 * sqrt(max(0.03, 1 - (x / (0.148 * scale)) ** 2)) + dome + 0.003)
            return Vector((s * x, y, z))

        mesh = Mesh()
        for j, v in enumerate(samples(0, 1, 30)):
            for i, u in enumerate(samples(-1, 1, 48)):
                p = cup(u, v)
                mesh.point(p, (s * u * 0.073 * scale / 0.064 + 0.5, (p.z - 1.16) / 0.064))
                if i and j:
                    k = j * 49 + i
                    main = (
                        "print"
                        if front in ("printed", "laced")
                        else ("satin" if front == "satin-wings" else "solid")
                    )
                    mesh.face(
                        [k - 50, k - 49, k, k - 1],
                        "lace" if v > 0.48 + 0.055 * cos(u * pi) else main,
                        s < 0,
                    )
        mesh.finish("Bra.Cup." + str(s), materials)
        for u in (-1, 1):
            strip(
                "Bra.Cup-binding",
                [cup(u, v) for v in samples(0, 1, 30)],
                0.0031,
                "ribbon",
                materials,
            )
        strip("Bra.Neckline", [cup(u, 1) for u in samples(-1, 1, 52)], 0.0032, "ribbon", materials)
        start = cup(0.42 if shape == "triangle" else 0.83, 1)
        end = band(s * 2.52, 1)
        ctrl_a = Vector((s * 0.12 * scale, -0.075 * scale, 1.465))
        ctrl_b = Vector((s * 0.112 * scale, 0.086 * scale, 1.435))
        pts = [
            (1 - t) ** 3 * start
            + 3 * (1 - t) ** 2 * t * ctrl_a
            + 3 * (1 - t) * t * t * ctrl_b
            + t**3 * end
            for t in samples(0, 1, 66)
        ]
        strip("Bra.Shoulder-strap", pts, 0.007, "ribbon", materials)
    ribbon_bow("Bra.Center-bow", band(0, 0.82) + Vector((0, -0.003, 0)), 0.012, materials)
