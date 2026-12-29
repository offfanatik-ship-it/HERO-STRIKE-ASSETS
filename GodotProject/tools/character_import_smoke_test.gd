extends SceneTree
## Loads downloaded/source GLB files directly, without importing them into res:// or the APK.

const CHARACTERS := ["saitama", "yuji", "meliodas", "gabimaru", "ichigo", "albedo", "naruto"]
const TIERS := ["low", "medium", "ultra"]

func _initialize() -> void:
    call_deferred("_run")

func _run() -> void:
    var failures: Array[String] = []
    for character in CHARACTERS:
        for tier in TIERS:
            var relative_path := "res://Assets/Characters/Variants/%s/%s.glb" % [character, tier]
            var absolute_path := ProjectSettings.globalize_path(relative_path)
            if not FileAccess.file_exists(absolute_path):
                failures.append("%s/%s: source GLB is missing" % [character, tier])
                continue
            var document := GLTFDocument.new()
            var state := GLTFState.new()
            var parse_error := document.append_from_file(absolute_path, state)
            if parse_error != OK:
                failures.append("%s/%s: GLTFDocument parse failed (%d)" % [character, tier, parse_error])
                continue
            var instance := document.generate_scene(state)
            if instance == null:
                failures.append("%s/%s: could not instantiate downloaded GLB" % [character, tier])
                continue
            var stats := {"meshes": 0, "skeletons": 0, "bones": 0, "animations": 0, "animated_tracks": 0, "animation_names": []}
            _walk(instance, stats)
            print("CHARACTER_VARIANT %s/%s %s" % [character, tier, JSON.stringify(stats)])
            if int(stats["meshes"]) < 1:
                failures.append("%s/%s: no MeshInstance3D" % [character, tier])
            if int(stats["skeletons"]) < 1 or int(stats["bones"]) < 15:
                failures.append("%s/%s: missing usable humanoid Skeleton3D (15+ bones)" % [character, tier])
            if int(stats["animations"]) < 3 or int(stats["animated_tracks"]) < 3:
                failures.append("%s/%s: expected three non-empty idle, run and attack clips" % [character, tier])
            if character == "naruto" and int(stats["animations"]) < 12:
                failures.append("naruto/%s: expected 12 named combat/movement clips, found %d" % [tier, int(stats["animations"])])
            instance.free()
    if not failures.is_empty():
        for failure in failures:
            push_error(failure)
        quit(1)
        return
    print("CHARACTER_IMPORT_SMOKE_TEST_OK")
    quit(0)

func _walk(node: Node, stats: Dictionary) -> void:
    if node is MeshInstance3D:
        stats["meshes"] = int(stats["meshes"]) + 1
    if node is Skeleton3D:
        stats["skeletons"] = int(stats["skeletons"]) + 1
        stats["bones"] = int(stats["bones"]) + node.get_bone_count()
    if node is AnimationPlayer:
        for library_name in node.get_animation_library_list():
            var library: AnimationLibrary = node.get_animation_library(library_name)
            for animation_name in library.get_animation_list():
                var animation: Animation = library.get_animation(animation_name)
                stats["animations"] = int(stats["animations"]) + 1
                stats["animation_names"].append(animation_name)
                if animation.get_track_count() > 0:
                    stats["animated_tracks"] = int(stats["animated_tracks"]) + 1
    for child in node.get_children():
        _walk(child, stats)
