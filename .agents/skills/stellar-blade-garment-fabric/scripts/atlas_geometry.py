"""Rasterize rest-pose garment UVs, preserving the physical grain of each chart."""

import math
from collections import defaultdict

import bpy
import numpy as np
from PIL import Image, ImageDraw


def _corner_uv(layer):
    values = np.empty(len(layer.data) * 2, dtype=np.float32)
    layer.data.foreach_get("uv", values)
    return values.reshape(-1, 2).astype(np.float64)


def _frames(positions, uv):
    """Rows of each orthonormal frame are tangent and signed bitangent."""
    de = positions[:, 1:] - positions[:, :1]
    dq = uv[:, 1:] - uv[:, :1]
    det = dq[:, 0, 0] * dq[:, 1, 1] - dq[:, 0, 1] * dq[:, 1, 0]
    safe_det = np.where(abs(det) > 1e-12, det, 1.0)
    du = (dq[:, 1, 1, None] * de[:, 0] - dq[:, 0, 1, None] * de[:, 1]) / safe_det[:, None]
    tangent = du / np.maximum(np.linalg.norm(du, axis=1, keepdims=True), 1e-12)
    n = np.cross(de[:, 0], de[:, 1])
    area2 = np.linalg.norm(n, axis=1)
    n /= np.maximum(area2[:, None], 1e-12)
    bitangent = np.cross(n, tangent) * np.sign(det)[:, None]
    return np.stack((tangent, bitangent), axis=1), area2, det


def _charts(mesh, uv):
    """Collect directed face sides and partition geometry at real UV cuts."""
    parents = list(range(len(mesh.polygons)))

    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    sides = defaultdict(list)
    for face in mesh.polygons:
        loops = list(face.loop_indices)
        for i, j in zip(loops, loops[1:] + loops[:1]):
            a, b = mesh.loops[i].vertex_index, mesh.loops[j].vertex_index
            if a > b:
                a, b, i, j = b, a, j, i
            sides[a, b].append((face.index, i, j))
    for entries in sides.values():
        if len(entries) == 2:
            (p, i, j), (q, k, l) = entries
            if np.array_equal(uv[[i, j]], uv[[k, l]]):
                parents[root(p)] = root(q)
    return np.array([root(i) for i in range(len(parents))]), sides


class GarmentUV:
    def __init__(self, ob, roles, regions, uv_layer):
        mesh = ob.data
        self.mesh = mesh
        self.roles = roles
        self.regions = regions
        self.uv = _corner_uv(uv_layer)
        if not np.isfinite(self.uv).all():
            raise ValueError(f"{ob.name}: UV contains non-finite coordinates")
        self.chart, self.sides = _charts(mesh, self.uv)
        mesh.calc_loop_triangles()
        loops = np.array([list(t.loops) for t in mesh.loop_triangles], dtype=int)
        vert = np.array([list(t.vertices) for t in mesh.loop_triangles], dtype=int)
        if not len(loops):
            raise ValueError(f"{ob.name}: empty mesh")
        self.faces = np.array([t.polygon_index for t in mesh.loop_triangles])
        self.slot = np.array([p.material_index for p in mesh.polygons], dtype=int)
        scene_scale = bpy.context.scene.unit_settings.scale_length
        self.xyz = (
            np.array([tuple(v.co) for v in mesh.vertices])
            @ np.array(ob.matrix_world.to_3x3()).T
            * (1000 * scene_scale)
        )
        xyz = self.xyz[vert]
        self.uv_tri = self.uv[loops]
        frame, area, det = _frames(xyz, self.uv_tri)
        tri_chart = self.chart[self.faces]
        spatial_area = np.bincount(tri_chart, weights=area, minlength=len(self.chart))
        uv_area = np.bincount(tri_chart, weights=abs(det), minlength=len(self.chart))
        self.mm_per_uv = np.sqrt(spatial_area / np.maximum(uv_area, 1e-12))

        physical = mesh.uv_layers.get("FabricUV")
        if physical:
            self.mm = _corner_uv(physical)[loops] * 100
            self.grain_source = "FabricUV (100 mm per unit)"
        elif mesh.uv_layers.get("ClothMM"):
            self.mm = _corner_uv(mesh.uv_layers["ClothMM"])[loops]
            self.grain_source = "ClothMM (millimetres)"
        else:
            # Infer one grain axis per connected chart. Rotation stays continuous
            # across its triangles even if Blender rotated the chart during packing.
            edges = self.uv_tri[:, 1:] - self.uv_tri[:, :1]
            dz = xyz[:, 1:, 2] - xyz[:, :1, 2]
            up = np.stack(
                (
                    edges[:, 1, 1] * dz[:, 0] - edges[:, 0, 1] * dz[:, 1],
                    edges[:, 0, 0] * dz[:, 1] - edges[:, 1, 0] * dz[:, 0],
                ),
                axis=1,
            )
            up *= np.sign(det)[:, None]
            sums = np.stack(
                [
                    np.bincount(tri_chart, weights=up[:, dim], minlength=len(self.chart))
                    for dim in (0, 1)
                ],
                axis=1,
            )
            lengths = np.linalg.norm(sums, axis=1)
            axes = sums / np.maximum(lengths[:, None], 1e-12)
            axes[lengths < 1e-7] = [0, 1]
            v = axes[tri_chart]
            u = np.stack((v[:, 1], -v[:, 0]), axis=1)
            self.mm = np.stack(
                ((self.uv_tri * u[:, None]).sum(2), (self.uv_tri * v[:, None]).sum(2)), axis=2
            )
            self.mm *= self.mm_per_uv[tri_chart, None, None]
            self.grain_source = "rest surface area and projected up per UV island"
        for rid, reg in enumerate(regions):
            angle = math.radians(float(reg.get("grain_deg", 0)))
            if angle:
                c, s = math.cos(angle), math.sin(angle)
                indices = roles[self.faces] == rid
                self.mm[indices] = self.mm[indices] @ np.array([[c, -s], [s, c]])
        if not np.isfinite(self.mm).all():
            raise ValueError(f"{ob.name}: non-finite fabric coordinates")
        src, _, ds = _frames(xyz, self.mm)
        applicable = roles[self.faces] >= 0
        if np.any(applicable & (abs(det) > 1e-10) & (area > 1e-7) & (abs(ds) <= 1e-9)):
            raise ValueError(
                f"{ob.name}: degenerate fabric coordinates; repair FabricUV or remove it for inferred grain"
            )
        self.rotation = np.matmul(src, frame.swapaxes(1, 2)).astype(np.float32)
        self.valid = (abs(det) > 1e-12) & (area > 1e-8)
        # Largest derivative controls the antialiasing mip on stretched triangles.
        self.deriv = np.zeros((len(loops), 2, 2))
        valid = self.valid
        self.deriv[valid] = np.linalg.solve(
            self.uv_tri[valid, 1:] - self.uv_tri[valid, :1], self.mm[valid, 1:] - self.mm[valid, :1]
        )
        self.path_phase = self._seam_phase()

    def _seam_phase(self):
        edges = {}
        for key, entries in self.sides.items():
            r = {self.roles[p] for p, _, _ in entries}
            if len(entries) == 1 or len(r) > 1:
                a, b = key
                edges[key] = float(np.linalg.norm(self.xyz[b] - self.xyz[a]))
        adj = defaultdict(set)
        for a, b in edges:
            adj[a].add(b)
            adj[b].add(a)
        # Arc length continues across the mesh's polygon edges. Branches and
        # intersections start new runs, while closed hems wrap around once.
        result = {}
        starts = sorted(adj, key=lambda a: (len(adj[a]) == 2, a))
        for a in starts:
            for b in sorted(adj[a]):
                cur, nxt, phase = a, b, 0.0
                while True:
                    key = tuple(sorted((cur, nxt)))
                    if key in result:
                        break
                    length = edges[key]
                    result[key] = (
                        phase if cur == key[0] else phase + length,
                        1 if cur == key[0] else -1,
                    )
                    phase += length
                    following = adj[nxt] - {cur}
                    if len(following) != 1:
                        break
                    cur, nxt = nxt, next(iter(following))
        return result

    def slot_atlas(self, slot, size):
        owner = np.full((size, size), -1, dtype=np.int32)
        mm = np.zeros((size, size, 2), dtype=np.float32)
        relevant = self.slot[self.faces] == slot
        targets = self.uv_tri[relevant]
        if targets.min() < -1e-5 or targets.max() > 1.00001:
            raise ValueError(
                f"slot {slot}: UV0 must be an atlas in 0..1; unwrap tiled or UDIM UVs to a copy"
            )
        for index in np.flatnonzero(relevant & self.valid):
            tri = self.uv_tri[index].copy()
            tri[:, 1] = 1 - tri[:, 1]
            tri = tri * size - 0.5
            lo = np.maximum(np.ceil(tri.min(0)).astype(int), 0)
            hi = np.minimum(np.floor(tri.max(0)).astype(int), size - 1)
            if (hi < lo).any():
                continue
            x0, y0 = lo
            x1, y1 = hi
            u, v = tri[1:] - tri[0]
            det = u[0] * v[1] - v[0] * u[1]
            y, x = np.ogrid[y0 : y1 + 1, x0 : x1 + 1]
            x, y = x - tri[0, 0], y - tri[0, 1]
            s = (v[1] * x - v[0] * y) / det
            t = (u[0] * y - u[1] * x) / det
            field = owner[y0 : y1 + 1, x0 : x1 + 1]
            covered = np.minimum(np.minimum(s, t), 1 - s - t)
            if np.any((field >= 0) & (covered > 2e-5)):
                raise ValueError(f"slot {slot}: overlapping faces in UV0; a unique bake UV is required")
            mask = covered >= -1e-9
            field[mask] = index
            pts = self.mm[index]
            mm[y0 : y1 + 1, x0 : x1 + 1][mask] = (
                pts[0] + s[mask, None] * (pts[1] - pts[0]) + t[mask, None] * (pts[2] - pts[0])
            )
        return owner, mm, int(np.count_nonzero(relevant & ~self.valid))

    def seam_masks(self, slot, size):
        factor = 2
        full = size * factor
        images = [Image.new("L", (full, full)) for _ in range(2)]
        groove, thread = map(ImageDraw.Draw, images)
        for key, (phase, sgn) in self.path_phase.items():
            edge_length = float(np.linalg.norm(self.xyz[key[1]] - self.xyz[key[0]]))
            if edge_length < 0.01:
                continue
            for face_idx, ia, ib in self.sides[key]:
                rid = self.roles[face_idx]
                if self.slot[face_idx] != slot or rid < 0:
                    continue
                setting = self.regions[rid].get("stitch", True)
                if setting is False:
                    continue
                setting = {} if setting is True else setting
                if not isinstance(setting, dict):
                    raise TypeError("stitch must be boolean or an object")
                pitch = float(setting.get("pitch_mm", 3.3))
                width = float(setting.get("width_mm", 0.65))
                offset = float(setting.get("offset_mm", 1.5))
                if (
                    not all(math.isfinite(v) for v in (pitch, width, offset))
                    or pitch <= 0
                    or width <= 0
                    or offset < 0
                ):
                    raise ValueError(
                        "stitch pitch_mm and width_mm must be positive, offset_mm nonnegative"
                    )
                points = self.uv[[ia, ib]] * np.array([full, -full]) + [0, full]
                vector = points[1] - points[0]
                length = np.linalg.norm(vector)
                if length < 0.01:
                    continue
                normal = np.array([-vector[1], vector[0]]) / length
                center = self.uv[list(self.mesh.polygons[face_idx].loop_indices)].mean(0) * [
                    full,
                    -full,
                ] + [0, full]
                if np.dot(normal, center - points.mean(0)) < 0:
                    normal = -normal
                px_per_mm = full / max(self.mm_per_uv[self.chart[face_idx]], 0.001)
                groove.line(
                    [tuple(p) for p in points], fill=255, width=max(1, round(width * px_per_mm * 1.6))
                )
                start = points[0] + normal * (offset * px_per_mm)
                phase0, phase1 = sorted((phase, phase + sgn * edge_length))
                i0 = math.floor(phase0 / pitch)
                i1 = math.floor(phase1 / pitch)
                for i in range(i0, i1 + 1):
                    left = max(phase0, i * pitch)
                    right = min(phase1, (i + 0.62) * pitch)
                    if left >= right:
                        continue
                    line = [start + vector * ((p - phase) / (sgn * edge_length)) for p in (left, right)]
                    thread.line(
                        [tuple(p) for p in line], fill=255, width=max(1, round(width * px_per_mm))
                    )
        return [
            np.asarray(im.resize((size, size), Image.Resampling.LANCZOS), dtype=np.float32) / 255
            for im in images
        ]
