"""Render reproducible Blender CPU comparisons from the current evaluated garments."""
from math import isfinite, radians
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector


DEFAULT_VIEWS = ("front", "back", "side", "side-light", "detail")


def _bounds(objects):
    corners = [ob.matrix_world @ Vector(v) for ob in objects for v in ob.bound_box]
    low = Vector(min(v[axis] for v in corners) for axis in range(3))
    high = Vector(max(v[axis] for v in corners) for axis in range(3))
    return low, high


def _detail_anchor(ob):
    low, high = _bounds([ob])
    extent = high - low
    name = ob.name.lower()
    fraction = 0.48
    for token, value in (("sock", .86), ("legging", .88), ("pant", .88),
                         ("skirt", .16), ("sporttop", .16), ("shirt", .76), ("jacket", .76)):
        if token in name:
            fraction = value
            break
    # Pick an actual face at the requested level. This keeps the two legs' gap
    # or an open neckline from becoming the center of a close-up.
    span = max(max(extent), 1e-5)
    probe = Vector((low.x + extent.x * .64, low.y, low.z + extent.z * fraction))
    points = (ob.matrix_world @ face.center for face in ob.data.polygons)
    def distance(point):
        delta = point - probe
        return delta.x**2 + 1.5 * delta.y**2 + 3 * delta.z**2
    focus = min(points, key=distance)
    return focus, span * .40


def _aim(ob, point):
    ob.rotation_euler = (point - ob.location).to_track_quat("-Z", "Y").to_euler()


def render_previews(objects, out_dir, *, views=DEFAULT_VIEWS, resolution=512, samples=48,
                    rotation_z_deg=0.0):
    """Write PNGs under out_dir/previews and return their paths and camera settings.

    The input scene is evaluated at its current pose. Only the supplied mesh
    objects appear in the temporary studio. Front is Blender -Y, up is +Z.
    Pass the profile's applied Z rotation to undo it for the preview cameras.
    """
    garments = list(objects.values() if isinstance(objects, dict) else objects)
    if not garments or any(obj.type != "MESH" or not obj.data.polygons for obj in garments):
        raise ValueError("Select at least one nonempty garment mesh for the preview.")
    if isinstance(views, str):
        views = (views,)
    views = tuple(dict.fromkeys(views))
    if not views or set(views) - set(DEFAULT_VIEWS):
        raise ValueError(f"Select preview views from {DEFAULT_VIEWS}.")
    if not 64 <= resolution <= 4096 or not 1 <= samples <= 512:
        raise ValueError("Preview resolution must be 64–4096 and samples must be 1–512.")
    if not isfinite(rotation_z_deg):
        raise ValueError("Preview rotation_z_deg must be a finite angle.")
    facing = Matrix.Rotation(radians(-rotation_z_deg), 4, "Z")
    output = Path(out_dir).resolve() / "previews"
    output.mkdir(parents=True, exist_ok=True)
    graph = bpy.context.evaluated_depsgraph_get()
    original_scene = bpy.context.scene
    stage = bpy.data.scenes.new("Garment comparison")
    temp_objects = []
    temp_data = []
    snapshots = []
    frames = []
    def link(name, data, collection):
        temp_data.append((collection, data))
        ob = bpy.data.objects.new(name, data)
        temp_objects.append(ob)
        stage.collection.objects.link(ob)
        return ob
    try:
        for source in garments:
            result = source.evaluated_get(graph)
            mesh = bpy.data.meshes.new_from_object(result, preserve_all_data_layers=True, depsgraph=graph)
            if not mesh.polygons:
                bpy.data.meshes.remove(mesh)
                raise ValueError(f"No faces remain after evaluating {source.name}")
            ob = link(source.name + " Preview", mesh, bpy.data.meshes)
            ob.matrix_world = facing @ result.matrix_world
            for index, slot in enumerate(result.material_slots):
                if index < len(ob.material_slots):
                    ob.material_slots[index].material = slot.material
            snapshots.append(ob)

        stage.view_layers[0].update()
        low, high = _bounds(snapshots)
        focus = (high + low) / 2
        span = max(high - low)
        if span <= 1e-6:
            raise ValueError("Garment bounds are too small to frame.")
        camera = link("Comparison camera", bpy.data.cameras.new("Comparison camera"), bpy.data.cameras)
        camera.data.type = "ORTHO"
        camera.data.clip_start = span * .001
        camera.data.clip_end = span * 15
        stage.camera = camera

        world = bpy.data.worlds.new("Comparison soft studio")
        temp_data.append((bpy.data.worlds, world))
        world.use_nodes = True
        background = world.node_tree.nodes.get("Background")
        background.inputs["Color"].default_value = (.47, .47, .47, 1)
        background.inputs["Strength"].default_value = .42
        stage.world = world
        def softbox(name, position, diameter, power):
            lamp = bpy.data.lights.new(name, "AREA")
            lamp.shape = "DISK"
            lamp.size = diameter * span
            lamp.energy = power * span**2
            ob = link(name, lamp, bpy.data.lights)
            ob.location = focus + Vector(position) * span
            _aim(ob, focus)
            return ob
        key = softbox("Large key", (-1, -1.45, 1.30), 1.30, 140)
        softbox("Front fill", (.85, -.9, .30), 1.20, 44)
        softbox("Back softbox", (.0, 1.5, .85), 1.05, 98)
        stage.render.engine = "CYCLES"
        stage.cycles.device = "CPU"
        stage.cycles.samples = samples
        stage.cycles.seed = 41
        stage.cycles.max_bounces = 4
        # Distribution builds of Blender may omit the CPU denoiser.
        try:
            stage.cycles.denoiser = "OPENIMAGEDENOISE"
            stage.cycles.use_denoising = True
        except TypeError:
            stage.cycles.use_denoising = False
        denoised = stage.cycles.use_denoising
        stage.view_settings.view_transform = "AgX"
        stage.view_settings.exposure = 0.0
        stage.render.resolution_x = stage.render.resolution_y = resolution
        stage.render.resolution_percentage = 100
        stage.render.image_settings.file_format = "PNG"
        stage.render.image_settings.color_mode = "RGB"
        stage.render.image_settings.color_depth = "8"
        full_scale = span * 1.12
        with TemporaryDirectory(prefix=".garment-preview-", dir=output) as scratch:
            def take(name, point, scale, eye, side_light):
                camera.location = point + Vector(eye).normalized() * span * 3.5
                _aim(camera, point)
                camera.data.ortho_scale = scale
                position = (-1.8, -.24, .62) if side_light else (-1, -1.45, 1.30)
                key.location = focus + Vector(position) * span
                key.data.size = span * (.78 if side_light else 1.30)
                _aim(key, focus)
                stage.render.filepath = str(Path(scratch) / (name + ".png"))
                bpy.ops.render.render(write_still=True, scene=stage.name)
                frames.append({"path": f"previews/{name}.png",
                               "focus": list(point), "ortho_scale": scale,
                               "light": "grazing" if side_light else "soft"})
            for view in views:
                if view == "detail":
                    for index, (source, ob) in enumerate(zip(garments, snapshots), start=1):
                        point, scale = _detail_anchor(ob)
                        slug = re.sub(r"[^\w-]", "-", source.name).strip("-")[:48] or "piece"
                        take(f"detail-{index:02d}-{slug}", point, scale, (0, -1, 0), True)
                else:
                    eye = {"back": (0, 1, 0), "side": (1, 0, 0)}.get(view, (0, -1, 0))
                    take(view, focus, full_scale, eye, view == "side-light")
            for frame in frames:
                filename = Path(frame["path"]).name
                (Path(scratch) / filename).replace(output / filename)
    finally:
        if bpy.context.window and bpy.context.window.scene == stage:
            bpy.context.window.scene = original_scene
        bpy.data.scenes.remove(stage)
        for ob in temp_objects:
            bpy.data.objects.remove(ob, do_unlink=True)
        for collection, data in temp_data:
            collection.remove(data)
    return {"engine": "Cycles CPU", "color_management": "AgX", "exposure": 0.0,
            "resolution": resolution, "samples": samples, "seed": 41, "denoised": denoised,
            "rotation_z_deg": rotation_z_deg, "images": frames}
