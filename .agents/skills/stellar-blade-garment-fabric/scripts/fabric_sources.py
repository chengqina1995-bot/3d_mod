"""Resolve licensed fabric maps from a verified cache, optionally populating it online."""
import hashlib
import json
import math
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from PIL import Image


CONFIG = Path(__file__).resolve().parents[1] / "config"
ALLOWED_RESOLUTIONS = ("1k", "2k", "4k")


class FabricSourceError(ValueError):
    """A source was unavailable or could not be verified."""


def load_catalog(filename, key):
    def unique(pairs):
        result = {}
        for k, v in pairs:
            if k in result:
                raise ValueError(f"{filename}: duplicate key {k}")
            result[k] = v
        return result
    with (CONFIG / filename).open(encoding="utf-8") as src:
        return json.load(src, object_pairs_hook=unique)[key]


def _fetch(url):
    request = Request(url, headers={"User-Agent": "StellarBlade-FabricSkill/1.0"})
    return urlopen(request, timeout=20)


def _verify(path, spec):
    if path.stat().st_size != spec["bytes"]:
        raise ValueError(f"{path.name}: size mismatch")
    found = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            found.update(chunk)
    if found.hexdigest() != spec["sha256"]:
        raise ValueError(f"{path.name}: checksum mismatch")
    with Image.open(path) as image:
        image.load()
        if list(image.size) != spec["dimensions_px"]:
            raise ValueError(f"{path.name}: dimensions mismatch")


def _cache_hit(folder, source_id, resolution):
    data = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if data.get("source_id") != source_id or data.get("resolution") != resolution:
        raise ValueError("cache entry belongs to a different source or resolution")
    if len(data["tile_mm"]) != 2 or not all(math.isfinite(x) and x > 0 for x in data["tile_mm"]):
        raise ValueError("invalid physical dimensions")
    if set(data["maps"]) != {"N_DX", "Rough"}:
        raise ValueError("incomplete channel set")
    maps = {"_meta": data}
    for channel, spec in data["maps"].items():
        if not re.fullmatch(r"[a-f0-9]{64}", spec["sha256"]):
            raise ValueError(f"Invalid {channel} SHA-256")
        path = folder / (spec["sha256"] + ".jpg")
        _verify(path, spec)
        maps[channel] = path
    return maps


def _download_map(official, folder):
    url = official["url"]
    parsed = urlparse(url)
    host = parsed.hostname or ""
    if parsed.scheme != "https" or not (host == "polyhaven.org" or host.endswith(".polyhaven.org")
                                       or host == "polyhaven.com" or host.endswith(".polyhaven.com")):
        raise FabricSourceError(f"Unexpected Poly Haven download host {host!r}")
    expected_size = int(official["size"])
    if not 0 < expected_size <= 128 * 1024 * 1024:
        raise FabricSourceError("Unexpected file size in official index")
    md5 = hashlib.md5()
    sha256 = hashlib.sha256()
    temp_path = None
    try:
        with _fetch(url) as response, tempfile.NamedTemporaryFile(dir=folder, delete=False) as out:
            temp_path = Path(out.name)
            for chunk in iter(lambda: response.read(1024 * 1024), b""):
                if out.tell() + len(chunk) > expected_size:
                    raise FabricSourceError("Download exceeds advertised size")
                out.write(chunk)
                md5.update(chunk)
                sha256.update(chunk)
        if temp_path.stat().st_size != expected_size or md5.hexdigest() != official["md5"].lower():
            raise FabricSourceError("Download does not match the official byte length and MD5")
        with Image.open(temp_path) as image:
            image.load()
            shape = list(image.size)
        digest = sha256.hexdigest()
        temp_path.replace(folder / (digest + ".jpg"))
        return {"url": url, "official_md5": md5.hexdigest(), "sha256": digest,
                "bytes": expected_size, "dimensions_px": shape}
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def resolve_source(source_id, cache_dir, resolution="1k", allow_download=False):
    """Return absolute N_DX/Rough paths and JSON provenance; networking is opt-in."""
    catalog = load_catalog("sources.json", "sources")
    entry = catalog.get(source_id)
    if not entry or (entry["usage"], entry.get("provider")) != ("download_material", "polyhaven"):
        raise FabricSourceError(f"{source_id}: no downloadable material configured")
    if resolution not in ALLOWED_RESOLUTIONS:
        raise FabricSourceError(f"Choose a resolution from {ALLOWED_RESOLUTIONS}")
    folder = Path(cache_dir).expanduser().resolve() / source_id / resolution
    try:
        return _cache_hit(folder, source_id, resolution)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        if not allow_download:
            raise FabricSourceError(f"{source_id} {resolution}: no verified local cache ({exc})") from exc
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with _fetch(entry["files_api"]) as response:
            files = json.load(response)
        with _fetch(entry["info_api"]) as response:
            info = json.load(response)
        tile_mm = info["dimensions"][:2]  # Poly Haven dimensions are millimetres.
        if len(tile_mm) != 2 or not all(math.isfinite(v) and v > 0 for v in tile_mm):
            raise ValueError("official physical footprint missing")
        mapped = {}
        for channel, remote_key in entry["channels"].items():
            mapped[channel] = _download_map(files[remote_key][resolution]["jpg"], folder)
        if mapped["N_DX"]["dimensions_px"] != mapped["Rough"]["dimensions_px"]:
            raise ValueError("normal and roughness dimensions differ")
        manifest = {"source_id": source_id, "asset_page": entry["asset_page"], "authors": info["authors"],
                    "license": entry["license"], "license_url": entry["license_url"], "resolution": resolution,
                    "retrieved_utc": datetime.now(timezone.utc).isoformat(), "tile_mm": tile_mm,
                    "files_hash": info.get("files_hash"), "maps": mapped}
        with tempfile.NamedTemporaryFile(dir=folder, mode="w", encoding="utf-8", delete=False) as out:
            json.dump(manifest, out, indent=2, ensure_ascii=False)
            tmp = Path(out.name)
        try:
            os.replace(tmp, folder / "manifest.json")
        finally:
            tmp.unlink(missing_ok=True)
        return _cache_hit(folder, source_id, resolution)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise FabricSourceError(f"{source_id} {resolution}: {exc}") from exc
