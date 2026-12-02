"""Save a movable Blender handoff without resolving input assets against staging."""
import os
from pathlib import Path, PureWindowsPath

import bpy


def _absolute(raw, library=None):
    if not raw:
        return ""
    # Preserve foreign drive names rather than treating them as Linux filenames.
    if os.name != "nt" and PureWindowsPath(raw).drive and not raw.startswith("//"):
        return raw
    return os.path.normpath(bpy.path.abspath(raw, library=library))


def _bundled_path(absolute, package):
    path = Path(absolute)
    if path.is_absolute() and path.is_relative_to(package):
        return "//" + path.relative_to(package).as_posix()
    return absolute


def _libraries():
    weak_paths = set()
    required = set()
    for prop in bpy.data.bl_rna.properties:
        if prop.type != "COLLECTION":
            continue
        for item in getattr(bpy.data, prop.identifier):
            if not item.users and not item.use_fake_user:
                continue
            weak = item.library_weak_reference
            if weak and weak.filepath:
                weak_paths.add(_absolute(weak.filepath, item.library))
            library = item.library
            while library is not None and library not in required:
                required.add(library)
                library = library.parent
    return weak_paths, required


def save_scene(package):
    """Return packed image names, remaining external dependencies, and missing files.

    The worker saves under a temporary parent and publishes by rename. Blender
    must resolve source-relative media against the input .blend while it is
    still current. Never rebase those paths against the temporary destination.
    """
    package = Path(package).resolve()
    scene_file = package / "garment.blend"
    local_images = [image for image in bpy.data.images if image.library is None]
    original_paths = {im.name: _absolute(im.filepath_raw) for im in local_images}
    if bpy.data.filepath:
        # Includes sounds, fonts, linked libraries, sequences and other Blender
        # path owners. Preserve those independent external paths on this machine.
        bpy.ops.file.make_paths_absolute()
    packed = []
    incomplete_images = {}
    external_images = {}
    for image in local_images:
        raw = original_paths[image.name]
        if raw:
            image.filepath_raw = raw
        eligible = image.source in {"FILE", "TILED"} or (image.source == "GENERATED" and image.is_dirty)
        if eligible and (not image.packed_file or image.is_dirty):
            try:
                image.pack()
            except (RuntimeError, OSError) as exc:
                incomplete_images[image.name] = str(exc)
        if image.packed_file:
            packed.append(image.name)
            if image.source == "TILED" and len(image.packed_files) < len(image.tiles):
                incomplete_images[image.name] = "Some UDIM tiles are not packed."
        elif raw and image.source in {"FILE", "TILED", "SEQUENCE", "MOVIE"}:
            external_images.setdefault(raw, []).append(image.name)

    # Some Blender versions return image and packed-member paths even with
    # packed=True. Inventory them while all names still refer to the input
    # scene, then remove standalone image paths recoverable from embedded bytes.
    packed_paths = set()
    for image in bpy.data.images:
        if image.packed_file:
            packed_paths.add(_absolute(image.filepath_raw, image.library))
            packed_paths.update(_absolute(e.filepath, image.library) for e in image.packed_files)
    weak_paths, required_libraries = _libraries()
    library_paths = {_absolute(lib.filepath) for lib in bpy.data.libraries if lib.filepath}
    paths = {_absolute(p) for p in bpy.utils.blend_paths(absolute=True, packed=True)}
    paths -= packed_paths | weak_paths | library_paths
    paths.update(_absolute(lib.filepath) for lib in required_libraries if not lib.packed_file)
    paths.update(external_images)
    for image_name in incomplete_images:
        if original_paths[image_name]:
            paths.add(original_paths[image_name])
    # Re-add other path owners explicitly in case two datablocks share a path.
    for resources in (bpy.data.movieclips, bpy.data.cache_files,
                      bpy.data.sounds, bpy.data.fonts, bpy.data.volumes):
        for resource in resources:
            raw = resource.filepath
            if raw and raw != '<builtin>' and not getattr(resource, 'packed_file', None):
                paths.add(_absolute(raw, resource.library))

    # Only assets physically inside the output change to local relative paths.
    for image in local_images:
        raw = original_paths[image.name]
        if raw:
            image.filepath_raw = _bundled_path(raw, package)
        for entry in image.packed_files:
            if entry.filepath:
                entry.filepath = _bundled_path(_absolute(entry.filepath), package)
    external = []
    missing = []
    for raw in sorted(filter(None, paths)):
        absolute = _absolute(raw)
        display = _bundled_path(absolute, package)
        if display.startswith("//") and Path(absolute).is_relative_to(package):
            continue
        if not Path(absolute).exists():
            if any(key in absolute for key in ("<UDIM>", "<UVTILE>", "#", "%")):
                status = "pattern; verify sequence or tiles"
            else:
                status = "missing"
                missing.append(display)
        else:
            status = "available on build machine"
        external.append({"path": display, "status": status, "images": external_images.get(raw, [])})

    bpy.context.preferences.filepaths.save_version = 0
    result = bpy.ops.wm.save_as_mainfile(filepath=str(scene_file), relative_remap=False)
    if "FINISHED" not in result or not scene_file.is_file():
        raise RuntimeError("Blender could not save the garment scene")
    return {"packed_images": sorted(packed), "external_dependencies": external,
            "missing": missing, "incomplete_image_packs": incomplete_images,
            "appended_sources": sorted(weak_paths)}
