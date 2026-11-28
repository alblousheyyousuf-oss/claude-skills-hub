"""UNTESTED IN THIS ENVIRONMENT (no Unreal Engine available where it was written). Target: UE 5.4+ editor Python.

Run inside the Unreal Editor (Python Editor Script Plugin enabled):
    py "<studio>/unreal/ue_build_sequence.py" "<project>/ue_export/ue_shots.json" /Game/Studio/<Project>
or headless:  UnrealEditor-Cmd.exe <uproject> -ExecutePythonScript="ue_build_sequence.py <json> /Game/Studio/X" -unattended

What it does: imports actor/set FBX, creates a LevelSequence with one CineCameraActor spawnable per shot (keyed
transform, focal length, focus distance), a Camera Cut track, skeletal actors with their baked animation, and
optionally queues a Movie Render Queue job. Report problems back so the script can be corrected; API names follow
the UE 5.x Python docs (unreal.MovieSceneSequenceExtensions / MovieSceneBindingExtensions).
"""
import json
import sys

import unreal

src, dest = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "/Game/Studio/Shot")
meta = json.load(open(src))
fps = meta["fps"]
tools = unreal.AssetToolsHelpers.get_asset_tools()


def import_fbx(path, skeletal):
    task = unreal.AssetImportTask()
    task.filename = path
    task.destination_path = dest + "/Assets"
    task.automated = True
    task.save = True
    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = skeletal
    opts.import_animations = skeletal
    opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH if skeletal else unreal.FBXImportType.FBXIT_STATIC_MESH
    opts.import_materials = True
    task.options = opts
    tools.import_asset_tasks([task])
    return [unreal.load_asset(p) for p in task.imported_object_paths]


seq = tools.create_asset("SEQ_Main", dest, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
seq.set_display_rate(unreal.FrameRate(fps, 1))
seq.set_tick_resolution(unreal.FrameRate(fps, 1))
seq.set_playback_start(1)
seq.set_playback_end(meta["frames"] + 1)

# actors
for name, path in meta["fbx"].items():
    assets = import_fbx(path, skeletal=(name != "_set"))
    if name == "_set":
        for a in assets:
            if isinstance(a, unreal.StaticMesh):
                unreal.EditorLevelLibrary.spawn_actor_from_object(a, unreal.Vector(0, 0, 0))
        continue
    mesh = next((a for a in assets if isinstance(a, unreal.SkeletalMesh)), None)
    anim = next((a for a in assets if isinstance(a, unreal.AnimSequence)), None)
    if not mesh:
        continue
    binding = seq.add_spawnable_from_instance(mesh)
    if anim:
        track = binding.add_track(unreal.MovieSceneSkeletalAnimationTrack)
        sec = track.add_section()
        sec.set_range(1, meta["frames"] + 1)
        params = sec.get_editor_property("params")
        params.set_editor_property("animation", anim)
        sec.set_editor_property("params", params)

# cameras + cuts
cut_track = seq.add_track(unreal.MovieSceneCameraCutTrack)
for shot in meta["shots"]:
    cam_b = seq.add_spawnable_from_class(unreal.CineCameraActor)
    cam_b.set_display_name(f"CAM_{shot['id']}")
    f0, f1 = shot["frames"]
    tr = cam_b.add_track(unreal.MovieScene3DTransformTrack)
    ts = tr.add_section()
    ts.set_range(f0, f1 + 1)
    ch = ts.get_all_channels()  # Location X,Y,Z, Rotation X(roll),Y(pitch),Z(yaw), Scale X,Y,Z
    for k in shot["keys"]:
        fn = unreal.FrameNumber(k["f"])
        for i, v in enumerate(k["loc"] + k["rot"]):
            ch[i].add_key(fn, v)
    # lens + focus on the camera component
    comp_b = None
    try:
        template = cam_b.get_object_template()
        cc = template.get_cine_camera_component()
        cc.set_editor_property("current_aperture", shot["fstop"])
        fb = cc.get_editor_property("filmback")
        fb.set_editor_property("sensor_width", shot["sensor_mm"][0])
        fb.set_editor_property("sensor_height", shot["sensor_mm"][1])
        cc.set_editor_property("filmback", fb)
        comp_b = seq.add_possessable(cc)
    except Exception as e:  # noqa
        unreal.log_warning(f"lens setup skipped: {e}")
    if comp_b:
        for prop, key in (("CurrentFocalLength", "focal_mm"), ("FocusSettings.ManualFocusDistance", "focus_cm")):
            t = comp_b.add_track(unreal.MovieSceneFloatTrack)
            t.set_property_name_and_path(prop.split(".")[-1], prop)
            s = t.add_section()
            s.set_range(f0, f1 + 1)
            c = s.get_all_channels()[0]
            for k in shot["keys"]:
                c.add_key(unreal.FrameNumber(k["f"]), k[key])
    cs = cut_track.add_section()
    cs.set_range(f0, f1 + 1)
    cs.set_camera_binding_id(seq.get_binding_id(cam_b))

unreal.EditorAssetLibrary.save_loaded_asset(seq)
unreal.log(f"Studio: sequence {seq.get_path_name()} with {len(meta['shots'])} shots")

# optional: Movie Render Queue (pass --render as 3rd arg)
if "--render" in sys.argv:
    mrq = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
    job = mrq.get_queue().allocate_new_job(unreal.MoviePipelineExecutorJob)
    job.sequence = unreal.SoftObjectPath(seq.get_path_name())
    job.map = unreal.SoftObjectPath(unreal.EditorLevelLibrary.get_editor_world().get_path_name())
    cfg = job.get_configuration()
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    out = cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting)
    out.output_resolution = unreal.IntPoint(*meta["resolution"])
    aa = cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting)
    aa.spatial_sample_count, aa.temporal_sample_count = 1, 8  # temporal samples = motion blur quality
    mrq.render_queue_with_executor(unreal.MoviePipelinePIEExecutor)
