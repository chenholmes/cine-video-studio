#!/usr/bin/env python3
"""Zero-credit Blender headless EEVEE 1080x1920 30fps cinematic 3D art-scene renderer (animated water ripples, rim lights, levitating gold rings, smooth volumetric haze)."""

import argparse
import glob
import json
import os
import shutil
import subprocess
import tempfile

W, H = 1080, 1920
FPS = 30

BLENDER_SCENE_SCRIPT = r"""
import bpy
import json
import math
import os
import random
import sys

argv = sys.argv
cfg_path = argv[argv.index("--") + 1]
with open(cfg_path, "r", encoding="utf-8") as f:
    cfg = json.load(f)

preset = cfg.get("preset", "water_mirror_arch")
n_frames = int(cfg["n_frames"])
frames_dir = cfg["frames_dir"]
palette = cfg.get("palette", {})

def rgb_norm(arr, fallback):
    if not isinstance(arr, list) or len(arr) < 3:
        return fallback
    return (arr[0] / 255.0, arr[1] / 255.0, arr[2] / 255.0)

bg_c = rgb_norm(palette.get("bg"), (0.03, 0.05, 0.07))
accent_c = rgb_norm(palette.get("accent"), (0.88, 0.66, 0.34))
muted_c = rgb_norm(palette.get("muted"), (0.24, 0.30, 0.36))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
if "BLENDER_EEVEE_NEXT" in engines:
    scene.render.engine = "BLENDER_EEVEE_NEXT"
elif "BLENDER_EEVEE" in engines:
    scene.render.engine = "BLENDER_EEVEE"
else:
    scene.render.engine = engines[0]

scene.render.resolution_x = 1080
scene.render.resolution_y = 1920
scene.render.resolution_percentage = 100
scene.render.fps = 30
scene.frame_start = 1
scene.frame_end = n_frames
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = os.path.join(frames_dir, "frame_")
if hasattr(scene.eevee, "taa_render_samples"):
    scene.eevee.taa_render_samples = 32
if hasattr(scene.eevee, "volumetric_tile_size"):
    try:
        scene.eevee.volumetric_tile_size = "4"
    except Exception:
        pass
if hasattr(scene.eevee, "use_raytracing"):
    try:
        scene.eevee.use_raytracing = True
    except Exception:
        pass

# Clean dark atmospheric world (smooth subtle fog without blocky noise)
world = bpy.data.worlds.new("CinemaWorld")
scene.world = world
world.use_nodes = True
wn = world.node_tree.nodes
wl = world.node_tree.links
wn.clear()
w_out = wn.new("ShaderNodeOutputWorld")
w_bg = wn.new("ShaderNodeBackground")
w_bg.inputs["Color"].default_value = (bg_c[0]*0.65, bg_c[1]*0.75, bg_c[2]*0.85, 1.0)
w_bg.inputs["Strength"].default_value = 0.25
wl.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

w_vol = wn.new("ShaderNodeVolumeScatter")
w_vol.inputs["Color"].default_value = (0.76, 0.82, 0.88, 1.0)
w_vol.inputs["Density"].default_value = 0.010
w_vol.inputs["Anisotropy"].default_value = 0.68
wl.new(w_vol.outputs["Volume"], w_out.inputs["Volume"])

def make_mat(name, color, metallic=0.15, roughness=0.35, emission=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if emission > 0 and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission
    return mat

def make_animated_water_mat():
    mat = bpy.data.materials.new("RipplingMirrorWater")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (bg_c[0]*0.45, bg_c[1]*0.62, bg_c[2]*0.72, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.65
    bsdf.inputs["Roughness"].default_value = 0.06

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.6, 2.2, 1.0)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 4.5
    noise.inputs["Detail"].default_value = 4.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.085

    nt.links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    # Animate water flow along Y
    mapping.inputs["Location"].default_value = (0.0, 0.0, 0.0)
    mapping.inputs["Location"].keyframe_insert(data_path="default_value", frame=1)
    mapping.inputs["Location"].default_value = (0.25, 1.4, 0.0)
    mapping.inputs["Location"].keyframe_insert(data_path="default_value", frame=n_frames)
    return mat

mat_water = make_animated_water_mat()
mat_stone = make_mat("DarkBasaltStone", (muted_c[0]*0.55, muted_c[1]*0.62, muted_c[2]*0.70), metallic=0.22, roughness=0.38)
mat_gold = make_mat("BrushedGold", accent_c, metallic=0.92, roughness=0.18, emission=0.85)
mat_glow = make_mat("SunCore", (1.0, 0.84, 0.56), metallic=0.0, roughness=0.05, emission=8.5)
mat_spark = make_mat("GoldSpark", accent_c, metallic=0.2, roughness=0.1, emission=4.5)

# Infinite rippling water mirror floor
bpy.ops.mesh.primitive_plane_add(size=80, location=(0, -10, 0))
floor = bpy.context.active_object
floor.data.materials.append(mat_water)

# Camera with gentle cinema depth of field
cam_data = bpy.data.cameras.new("CinemaCam")
cam_data.lens = 42
cam_data.dof.use_dof = True
cam_data.dof.aperture_fstop = 2.8
cam = bpy.data.objects.new("CinemaCam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam

target = bpy.data.objects.new("CamTarget", None)
target.location = (0, -8.0, 1.8)
scene.collection.objects.link(target)
cam_data.dof.focus_object = target
track = cam.constraints.new(type="TRACK_TO")
track.target = target
track.track_axis = "TRACK_NEGATIVE_Z"
track.up_axis = "UP_Y"

def key_loc(obj, frame, loc):
    obj.location = loc
    obj.keyframe_insert(data_path="location", frame=frame)

def key_rot(obj, frame, rot):
    obj.rotation_euler = rot
    obj.keyframe_insert(data_path="rotation_euler", frame=frame)

rng = random.Random(2026)

if preset == "water_mirror_arch":
    # Grand colonnade of basalt arches with warm golden edge-lit trim & levitating concentric rings
    for i in range(7):
        y_pos = -i * 2.9
        for side in (-1.55, 1.55):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(side, y_pos, 2.1))
            col = bpy.context.active_object
            col.scale = (0.26, 0.30, 2.1)
            col.data.materials.append(mat_stone)
            # Fine vertical gold inlay accent strip
            bpy.ops.mesh.primitive_cube_add(size=1, location=(side * 0.83, y_pos, 2.1))
            strip = bpy.context.active_object
            strip.scale = (0.02, 0.03, 1.95)
            strip.data.materials.append(mat_gold)

        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, y_pos, 4.3))
        lintel = bpy.context.active_object
        lintel.scale = (1.85, 0.32, 0.22)
        lintel.data.materials.append(mat_stone)

    # Luminous horizon orb + rotating golden sanctuary halo rings
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.05, location=(0, -21.5, 2.25))
    sun_orb = bpy.context.active_object
    sun_orb.data.materials.append(mat_glow)

    for r_idx, rad in enumerate((1.75, 2.45)):
        bpy.ops.mesh.primitive_torus_add(major_radius=rad, minor_radius=0.026, location=(0, -19.5, 2.25))
        ring = bpy.context.active_object
        ring.data.materials.append(mat_gold)
        key_rot(ring, 1, (math.radians(88), math.radians(15 * r_idx), 0))
        key_rot(ring, n_frames, (math.radians(88), math.radians(15 * r_idx + 110 * (1 if r_idx == 0 else -1)), 0))

    # Rising golden luminous motes over the water
    for m_i in range(28):
        mx = rng.uniform(-2.6, 2.6)
        my = rng.uniform(-16.0, 2.5)
        mz0 = rng.uniform(0.15, 2.2)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=rng.uniform(0.025, 0.055), location=(mx, my, mz0))
        sp = bpy.context.active_object
        sp.data.materials.append(mat_spark)
        key_loc(sp, 1, (mx, my, mz0))
        key_loc(sp, n_frames, (mx + rng.uniform(-0.25, 0.25), my, mz0 + rng.uniform(0.8, 1.9)))

    # Key backlight + cool cyan side fill for sculpted arch depth
    light_d = bpy.data.lights.new("BackSun", type="AREA")
    light_d.energy = 4200
    light_d.color = accent_c
    light_d.size = 4.2
    light_o = bpy.data.objects.new("BackSun", light_d)
    light_o.location = (0, -20.0, 2.6)
    light_o.rotation_euler = (math.radians(-86), 0, 0)
    scene.collection.objects.link(light_o)

    for side_x in (-5.5, 5.5):
        fill_d = bpy.data.lights.new("CyanRim", type="POINT")
        fill_d.energy = 650
        fill_d.color = (0.42, 0.78, 0.92)
        fill_o = bpy.data.objects.new("CyanRim", fill_d)
        fill_o.location = (side_x, -6.5, 3.2)
        scene.collection.objects.link(fill_o)

    target.location = (0, -17.0, 2.15)
    key_loc(cam, 1, (-0.35, 5.4, 1.05))
    key_loc(cam, n_frames, (0.30, -3.2, 1.45))

elif preset == "balance_scale_zen":
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.65, depth=1.8, location=(0, 0, 0.9))
    bpy.context.active_object.data.materials.append(mat_stone)
    pivot = bpy.data.objects.new("ScalePivot", None)
    pivot.location = (0, 0, 1.85)
    scene.collection.objects.link(pivot)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1.85))
    beam = bpy.context.active_object
    beam.scale = (2.1, 0.08, 0.06)
    beam.data.materials.append(mat_gold)
    beam.parent = pivot
    beam.matrix_parent_inverse = pivot.matrix_world.inverted()
    bpy.ops.mesh.primitive_cube_add(size=0.68, location=(-1.75, 0, 2.25))
    heavy = bpy.context.active_object
    heavy.data.materials.append(mat_stone)
    heavy.parent = pivot
    heavy.matrix_parent_inverse = pivot.matrix_world.inverted()
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.38, location=(1.75, 0, 2.28))
    orb = bpy.context.active_object
    orb.data.materials.append(mat_glow)
    orb.parent = pivot
    orb.matrix_parent_inverse = pivot.matrix_world.inverted()
    key_rot(pivot, 1, (0, math.radians(-18), 0))
    key_rot(pivot, int(n_frames * 0.55), (0, math.radians(4), 0))
    key_rot(pivot, n_frames, (0, 0, 0))
    sp_d = bpy.data.lights.new("RembrandtSpot", type="SPOT")
    sp_d.energy = 3800
    sp_d.color = accent_c
    sp_o = bpy.data.objects.new("RembrandtSpot", sp_d)
    sp_o.location = (4.2, 3.8, 6.2)
    sp_o.rotation_euler = (math.radians(48), math.radians(-22), math.radians(38))
    scene.collection.objects.link(sp_o)
    target.location = (0, 0, 1.95)
    key_loc(cam, 1, (-2.0, 7.6, 2.4))
    key_loc(cam, n_frames, (1.8, 6.4, 2.1))

else:
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 2.2))
    mono = bpy.context.active_object
    mono.scale = (0.52, 0.24, 1.45)
    mono.data.materials.append(mat_stone)
    key_loc(mono, 1, (0, 0, 1.95))
    key_loc(mono, n_frames, (0, 0, 2.45))
    key_rot(mono, 1, (0, 0, math.radians(-22)))
    key_rot(mono, n_frames, (0, 0, math.radians(32)))
    bpy.ops.mesh.primitive_torus_add(major_radius=1.35, minor_radius=0.025, location=(0, 0, 2.2))
    ring = bpy.context.active_object
    ring.data.materials.append(mat_gold)
    key_rot(ring, 1, (math.radians(72), math.radians(15), 0))
    key_rot(ring, n_frames, (math.radians(72), math.radians(15), math.radians(140)))
    sp_d = bpy.data.lights.new("GodRaySpot", type="SPOT")
    sp_d.energy = 5200
    sp_d.color = accent_c
    sp_d.spot_size = math.radians(30)
    sp_o = bpy.data.objects.new("GodRaySpot", sp_d)
    sp_o.location = (0, 0.2, 8.8)
    scene.collection.objects.link(sp_o)
    target.location = (0, 0, 2.2)
    key_loc(cam, 1, (-1.6, 7.2, 2.0))
    key_loc(cam, n_frames, (1.4, 5.6, 2.6))

bpy.ops.render.render(animation=True)
"""


def find_blender_executable() -> str | None:
    found = shutil.which("blender")
    if found and os.path.isfile(found):
        return found
    candidates = sorted(
        glob.glob(r"C:\Program Files\Blender Foundation\*\blender.exe"),
        reverse=True,
    )
    return candidates[0] if candidates else None


def render_blender_video(
    preset: str,
    duration: float,
    palette: dict,
    out_mp4: str,
):
    blender_exe = find_blender_executable()
    if not blender_exe:
        raise FileNotFoundError("Blender executable not found on this machine.")

    n_frames = max(1, int(round(duration * FPS)))
    tmp_dir = tempfile.mkdtemp(prefix="book_blender_")
    frames_dir = os.path.join(tmp_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)
    script_path = os.path.join(tmp_dir, "scene.py")
    cfg_path = os.path.join(tmp_dir, "cfg.json")

    with open(script_path, "w", encoding="utf-8") as f:
        f.write(BLENDER_SCENE_SCRIPT)
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump({"preset": preset, "n_frames": n_frames, "frames_dir": frames_dir, "palette": palette or {}}, f)

    try:
        subprocess.run(
            [blender_exe, "-b", "--python", script_path, "--", cfg_path],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-framerate", str(FPS),
                "-i", os.path.join(frames_dir, "frame_%04d.png"),
                "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                out_mp4,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description="Render a 1080x1920 30fps Blender EEVEE 3D cinematic FX clip")
    parser.add_argument(
        "--preset",
        default="water_mirror_arch",
        choices=["volumetric_light_pillar", "water_mirror_arch", "balance_scale_zen"],
    )
    parser.add_argument("--duration", type=float, default=12.0)
    parser.add_argument("--palette-json", default="{}")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    palette = json.loads(args.palette_json) if args.palette_json else {}
    render_blender_video(args.preset, args.duration, palette, os.path.abspath(args.out))
    print(json.dumps({"ok": True, "engine": "blender_3d", "preset": args.preset, "out": os.path.abspath(args.out)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
