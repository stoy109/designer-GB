#!/usr/bin/env python3
"""Inspect a Blender scene, render review views, and optionally export GLB.

Run inside Blender. Helpers that do not need bpy can be syntax-checked and
invoked with the system Python:

    python3 blender_check.py --help
    python3 blender_check.py --self-test

    blender --background scene.blend --disable-autoexec --python-exit-code 1 \\
      --python blender_check.py -- --out ./review --views hero,front,side,back \\
      --export ./review/scene.glb
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from typing import Any, Iterable, Sequence

SUPPORTED_VIEWS = ("hero", "front", "side", "back")
DEFAULT_VIEWS = "hero,front,side,back"
EEVEE_CANDIDATES = ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT")
HARD_EMPTY_SCENE = "no mesh objects in the scene"
HARD_MISSING_TEXTURE = "missing texture"


def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(code)


def blender_argv(argv: Sequence[str] | None = None) -> list[str]:
    raw = list(sys.argv if argv is None else argv)
    if "--" in raw:
        return raw[raw.index("--") + 1 :]
    # System Python: drop the script path. Blender without -- : keep flags only.
    if raw and raw[0].endswith("blender_check.py"):
        return raw[1:]
    flags = [a for a in raw[1:] if a.startswith("-") or a in SUPPORTED_VIEWS]
    return flags if flags else raw[1:]


def parse_views(value: str) -> list[str]:
    views: list[str] = []
    for part in (value or "").split(","):
        name = part.strip().lower()
        if not name:
            continue
        if name not in SUPPORTED_VIEWS:
            raise ValueError(f"unknown view '{name}'. Use: {', '.join(SUPPORTED_VIEWS)}")
        if name not in views:
            views.append(name)
    if not views:
        raise ValueError("at least one view is required")
    return views


def nearly_one(values: Iterable[float], eps: float = 1e-4) -> bool:
    return all(abs(float(v) - 1.0) <= eps for v in values)


def compact_json(data: Any) -> str:
    return json.dumps(data, separators=(",", ":"), ensure_ascii=True)


def triangle_count_from_polygons(vertex_counts: Iterable[int]) -> int:
    total = 0
    for n in vertex_counts:
        if n >= 3:
            total += n - 2
    return total


def budget_warnings(
    triangles: int,
    mobile_limit: int = 100_000,
    desktop_limit: int = 300_000,
) -> list[str]:
    warnings: list[str] = []
    if triangles > desktop_limit:
        warnings.append(
            f"triangles {triangles} exceed desktop landing-page start budget {desktop_limit}"
        )
    elif triangles > mobile_limit:
        warnings.append(
            f"triangles {triangles} exceed mobile landing-page start budget {mobile_limit}"
        )
    return warnings


def hard_failures(report: dict[str, Any]) -> list[str]:
    failures: list[str] = []
    if int(report.get("meshes") or 0) <= 0:
        failures.append(HARD_EMPTY_SCENE)
    missing = report.get("missing_textures") or []
    if missing:
        failures.append(f"{HARD_MISSING_TEXTURE}: {', '.join(str(x) for x in missing[:8])}")
    if report.get("export_error"):
        failures.append(f"glb export failed: {report['export_error']}")
    if report.get("render_error"):
        failures.append(f"review render failed: {report['render_error']}")
    bounds = report.get("bounds") or {}
    size = bounds.get("size") or [0, 0, 0]
    if report.get("meshes") and max(float(x) for x in size) <= 0:
        failures.append("scene bounds are empty")
    return failures


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Inspect meshes, render review views, and export GLB without saving the .blend."
    )
    p.add_argument("--blend", default="", help="optional .blend to open; otherwise use the loaded file")
    p.add_argument("--out", default="./review", help="directory for review PNGs and the JSON report")
    p.add_argument("--views", default=DEFAULT_VIEWS, help="comma list: hero,front,side,back")
    p.add_argument("--export", default="", help="GLB path; source .blend is never overwritten")
    p.add_argument("--resolution", type=int, default=640, help="review image width and height")
    p.add_argument("--samples", type=int, default=8, help="Cycles preview samples")
    p.add_argument("--engine", default="auto", choices=("auto", "eevee", "cycles"), help="render engine")
    p.add_argument("--skip-render", action="store_true", help="inspect only")
    p.add_argument("--self-test", action="store_true", help="run bpy-free helper tests and exit")
    p.add_argument("--report", default="", help="JSON report path (default: <out>/blender-check.json)")
    return p.parse_args(list(argv) if argv is not None else blender_argv())


def run_self_test() -> None:
    assert parse_views("hero,front,side,back") == ["hero", "front", "side", "back"]
    assert parse_views("hero, hero, SIDE") == ["hero", "side"]
    try:
        parse_views("hero,top")
        raise AssertionError("expected unknown view to fail")
    except ValueError:
        pass
    assert triangle_count_from_polygons([3, 4, 5]) == 1 + 2 + 3
    assert nearly_one([1.0, 1.00001, 0.99995])
    assert not nearly_one([1.0, 1.2, 1.0])
    assert budget_warnings(50_000) == []
    assert budget_warnings(150_000)
    assert budget_warnings(400_000)
    empty = {"meshes": 0, "missing_textures": [], "bounds": {"size": [0, 0, 0]}}
    assert HARD_EMPTY_SCENE in hard_failures(empty)
    missing = {
        "meshes": 1,
        "missing_textures": ["wood.png"],
        "bounds": {"size": [1, 1, 1]},
    }
    assert any(HARD_MISSING_TEXTURE in f for f in hard_failures(missing))
    ok = {"meshes": 2, "missing_textures": [], "bounds": {"size": [1.2, 0.8, 1.0]}}
    assert hard_failures(ok) == []
    dumped = compact_json({"b": 1, "a": 2})
    assert dumped == '{"b":1,"a":2}'
    args = parse_args(["--out", "./review", "--views", "hero,front", "--skip-render"])
    assert args.out == "./review"
    assert parse_views(args.views) == ["hero", "front"]
    print("self-test: ok")


def _try_import_bpy() -> Any:
    try:
        import bpy  # type: ignore

        return bpy
    except ImportError:
        return None


def _engine_ids(bpy: Any) -> set[str]:
    scene = bpy.context.scene
    current = scene.render.engine
    found: set[str] = set()
    for name in (*EEVEE_CANDIDATES, "BLENDER_WORKBENCH", "CYCLES"):
        try:
            scene.render.engine = name
            found.add(name)
        except Exception:
            continue
    try:
        scene.render.engine = current
    except Exception:
        pass
    return found


def choose_engine(bpy: Any, requested: str) -> str:
    available = _engine_ids(bpy)
    if requested == "cycles":
        if "CYCLES" not in available:
            die("Cycles is not available in this Blender build")
        return "CYCLES"
    if requested == "eevee":
        for name in EEVEE_CANDIDATES:
            if name in available:
                return name
        die("EEVEE is not available; re-run with --engine cycles")
    for name in EEVEE_CANDIDATES:
        if name in available:
            return name
    if "CYCLES" in available:
        return "CYCLES"
    die("no usable render engine found")
    return "CYCLES"


def configure_engine(bpy: Any, engine: str, samples: int) -> str:
    scene = bpy.context.scene
    scene.render.engine = engine
    scene.render.resolution_x = scene.render.resolution_x  # keep until caller sets size
    if engine == "CYCLES":
        scene.cycles.device = "CPU"
        scene.cycles.samples = max(1, samples)
        if hasattr(scene.cycles, "use_denoising"):
            # Ubuntu/distro builds often ship without OpenImageDenoiser.
            scene.cycles.use_denoising = False
        return "CYCLES"
    eevee = getattr(scene, "eevee", None)
    if eevee is not None and hasattr(eevee, "taa_render_samples"):
        eevee.taa_render_samples = max(1, samples)
    return engine


def world_bounds(points: Sequence[Sequence[float]]) -> dict[str, list[float]]:
    if not points:
        return {"min": [0.0, 0.0, 0.0], "max": [0.0, 0.0, 0.0], "size": [0.0, 0.0, 0.0]}
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    zs = [p[2] for p in points]
    mn = [min(xs), min(ys), min(zs)]
    mx = [max(xs), max(ys), max(zs)]
    size = [mx[i] - mn[i] for i in range(3)]
    return {
        "min": [round(v, 4) for v in mn],
        "max": [round(v, 4) for v in mx],
        "size": [round(v, 4) for v in size],
    }


def inspect_scene(bpy: Any) -> dict[str, Any]:
    depsgraph = bpy.context.evaluated_depsgraph_get()
    meshes = 0
    triangles = 0
    objects = 0
    unapplied: list[str] = []
    materials: set[str] = set()
    textures: list[dict[str, Any]] = []
    missing: list[str] = []
    corners: list[list[float]] = []
    clips: list[str] = []

    for obj in bpy.context.scene.objects:
        objects += 1
        if obj.type == "MESH" and not nearly_one(obj.scale):
            unapplied.append(obj.name)
        if obj.type != "MESH":
            continue
        meshes += 1
        eval_obj = obj.evaluated_get(depsgraph)
        mesh = eval_obj.to_mesh()
        try:
            triangles += triangle_count_from_polygons(len(p.vertices) for p in mesh.polygons)
            for slot in eval_obj.material_slots:
                if slot.material:
                    materials.add(slot.material.name)
            for corner in eval_obj.bound_box:
                world = eval_obj.matrix_world @ __import__("mathutils").Vector(corner)
                corners.append([float(world.x), float(world.y), float(world.z)])
        finally:
            eval_obj.to_mesh_clear()

    seen_images: set[str] = set()
    for mat in bpy.data.materials:
        if not mat.use_nodes or not mat.node_tree:
            continue
        for node in mat.node_tree.nodes:
            image = getattr(node, "image", None)
            if image is None:
                continue
            key = image.name
            if key in seen_images:
                continue
            seen_images.add(key)
            packed = bool(getattr(image, "packed_file", None))
            path = bpy.path.abspath(image.filepath) if image.filepath else ""
            exists = packed or (path and os.path.isfile(path))
            width, height = (image.size[0], image.size[1]) if image.size else (0, 0)
            textures.append(
                {
                    "name": image.name,
                    "path": path,
                    "packed": packed,
                    "width": int(width),
                    "height": int(height),
                    "exists": bool(exists),
                }
            )
            if not exists:
                missing.append(image.name or path or "unnamed")

    for action in bpy.data.actions:
        clips.append(action.name)
    for obj in bpy.context.scene.objects:
        anim = getattr(obj, "animation_data", None)
        if not anim:
            continue
        for track in anim.nla_tracks:
            for strip in track.strips:
                label = strip.action.name if strip.action else strip.name
                if label not in clips:
                    clips.append(label)

    bounds = world_bounds(corners)
    warnings = budget_warnings(triangles)
    if unapplied:
        warnings.append("unapplied scale: " + ", ".join(unapplied[:12]))
    oversized = [t["name"] for t in textures if max(t["width"], t["height"]) > 2048]
    if oversized:
        warnings.append("textures larger than 2048px: " + ", ".join(oversized[:8]))

    return {
        "blender": bpy.app.version_string,
        "filepath": bpy.data.filepath or "",
        "objects": objects,
        "meshes": meshes,
        "triangles": triangles,
        "materials": sorted(materials),
        "textures": textures,
        "missing_textures": missing,
        "bounds": bounds,
        "unapplied_scales": unapplied,
        "clips": clips,
        "warnings": warnings,
    }


def _ensure_camera(bpy: Any) -> Any:
    scene = bpy.context.scene
    if scene.camera and scene.camera.type == "CAMERA":
        return scene.camera
    cam_data = bpy.data.cameras.new("designer_hero")
    cam = bpy.data.objects.new("designer_hero", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def _look_at(cam: Any, target: Sequence[float]) -> None:
    # Blender is Z-up. Using Y as the track-up axis breaks front/back views
    # whose direction is nearly parallel to world Y.
    direction = __import__("mathutils").Vector(target) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Z").to_euler()


def place_view_camera(bpy: Any, view: str, bounds: dict[str, list[float]], hero: Any) -> Any:
    mathutils = __import__("mathutils")
    center = mathutils.Vector(
        [(bounds["min"][i] + bounds["max"][i]) / 2.0 for i in range(3)]
    )
    size = mathutils.Vector(bounds["size"])
    radius = max(size.length / 2.0, 0.5)
    distance = radius * 2.6
    scene = bpy.context.scene

    lift = max(size.z * 0.85, radius * 0.7)
    if view == "hero":
        if hero and hero.type == "CAMERA":
            scene.camera = hero
            return hero
        loc = center + mathutils.Vector((distance * 0.8, -distance * 0.9, distance * 0.55))
    elif view == "front":
        loc = center + mathutils.Vector((distance * 0.15, -distance, lift))
    elif view == "side":
        loc = center + mathutils.Vector((distance, distance * 0.15, lift))
    else:
        loc = center + mathutils.Vector((-distance * 0.15, distance, lift))

    name = f"designer_view_{view}"
    cam_data = bpy.data.cameras.new(name)
    cam = bpy.data.objects.new(name, cam_data)
    scene.collection.objects.link(cam)
    cam.location = loc
    _look_at(cam, center)
    scene.camera = cam
    return cam


def render_views(
    bpy: Any,
    views: Sequence[str],
    out_dir: str,
    bounds: dict[str, list[float]],
    resolution: int,
) -> list[str]:
    scene = bpy.context.scene
    hero = scene.camera
    scene.render.resolution_x = resolution
    scene.render.resolution_y = resolution
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    written: list[str] = []
    review_light = None
    fill_light = None
    try:
        light_data = bpy.data.lights.new("designer_review", "SUN")
        light_data.energy = 2.0
        review_light = bpy.data.objects.new("designer_review", light_data)
        scene.collection.objects.link(review_light)
        review_light.rotation_euler = (0.7, 0.2, 0.6)
        fill_data = bpy.data.lights.new("designer_fill", "POINT")
        fill_data.energy = 400.0
        fill_light = bpy.data.objects.new("designer_fill", fill_data)
        scene.collection.objects.link(fill_light)
        for view in views:
            cam = place_view_camera(bpy, view, bounds, hero)
            temp = cam if cam.name.startswith("designer_view_") else None
            fill_light.location = cam.location
            path = os.path.join(out_dir, f"{view}.png")
            scene.render.filepath = path
            try:
                bpy.ops.render.render(write_still=True)
                if not os.path.isfile(path):
                    raise RuntimeError(f"render did not write {path}")
                written.append(path)
            finally:
                if temp is not None:
                    data = temp.data
                    bpy.data.objects.remove(temp, do_unlink=True)
                    if data and data.users == 0:
                        bpy.data.cameras.remove(data)
    finally:
        if hero:
            scene.camera = hero
        for obj in (review_light, fill_light):
            if obj is None:
                continue
            data = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if data and data.users == 0:
                bpy.data.lights.remove(data)
    return written


def export_glb(bpy: Any, path: str) -> None:
    out = os.path.abspath(path)
    src = os.path.abspath(bpy.data.filepath) if bpy.data.filepath else ""
    if src and os.path.abspath(src) == out:
        die("refusing to export over the source .blend")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    kwargs = {
        "filepath": out,
        "export_format": "GLB",
        "export_yup": True,
        "export_apply": False,
        "export_animations": True,
        "use_visible": True,
    }
    try:
        bpy.ops.export_scene.gltf(**kwargs)
    except TypeError:
        kwargs.pop("use_visible", None)
        bpy.ops.export_scene.gltf(**kwargs)
    if not os.path.isfile(out):
        raise RuntimeError(f"GLB was not written: {out}")


def maybe_open_blend(bpy: Any, blend: str) -> None:
    if not blend:
        return
    path = os.path.abspath(blend)
    if not os.path.isfile(path):
        die(f"blend file not found: {path}")
    bpy.ops.wm.open_mainfile(filepath=path)


def run_blender(args: argparse.Namespace, bpy: Any) -> int:
    maybe_open_blend(bpy, args.blend)
    try:
        views = parse_views(args.views)
    except ValueError as e:
        die(str(e))

    out_dir = os.path.abspath(args.out)
    os.makedirs(out_dir, exist_ok=True)
    source_before = bpy.data.filepath
    source_mtime = os.path.getmtime(source_before) if source_before and os.path.isfile(source_before) else None

    report = inspect_scene(bpy)
    report["views"] = []
    report["engine"] = None
    report["export"] = None
    report["export_error"] = None
    report["render_error"] = None

    if not args.skip_render and report["meshes"] > 0:
        try:
            engine = choose_engine(bpy, args.engine)
            try:
                configure_engine(bpy, engine, args.samples)
                report["engine"] = engine
                report["views"] = render_views(bpy, views, out_dir, report["bounds"], args.resolution)
            except Exception as first_err:
                if engine != "CYCLES" and args.engine == "auto":
                    configure_engine(bpy, "CYCLES", args.samples)
                    report["engine"] = "CYCLES"
                    report["warnings"].append(f"EEVEE render failed ({first_err}); used Cycles CPU")
                    report["views"] = render_views(bpy, views, out_dir, report["bounds"], args.resolution)
                else:
                    raise
        except Exception as e:
            report["render_error"] = str(e)

    if args.export:
        try:
            export_glb(bpy, args.export)
            report["export"] = os.path.abspath(args.export)
        except Exception as e:
            report["export_error"] = str(e)

    if source_before and os.path.isfile(source_before) and source_mtime is not None:
        if abs(os.path.getmtime(source_before) - source_mtime) > 1e-6:
            report.setdefault("warnings", []).append("source .blend mtime changed; check that nothing saved over it")

    failures = hard_failures(report)
    report["failures"] = failures
    report_path = os.path.abspath(args.report or os.path.join(out_dir, "blender-check.json"))
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(compact_json(report) + "\n")

    summary = {
        "blender": report["blender"],
        "meshes": report["meshes"],
        "triangles": report["triangles"],
        "materials": len(report["materials"]),
        "textures": len(report["textures"]),
        "missing_textures": report["missing_textures"],
        "unapplied_scales": report["unapplied_scales"],
        "clips": report["clips"],
        "bounds": report["bounds"]["size"],
        "engine": report["engine"],
        "views": [os.path.basename(p) for p in report["views"]],
        "export": report["export"],
        "warnings": report["warnings"],
        "failures": failures,
        "report": report_path,
    }
    print(compact_json(summary))
    return 1 if failures else 0


def main(argv: Sequence[str] | None = None) -> None:
    args = parse_args(argv)
    if args.self_test:
        run_self_test()
        return
    bpy = _try_import_bpy()
    if bpy is None:
        die(
            "this script must run inside Blender. "
            "Example: blender --background scene.blend --python blender_check.py -- --out ./review"
        )
    raise SystemExit(run_blender(args, bpy))


if __name__ == "__main__":
    main()
