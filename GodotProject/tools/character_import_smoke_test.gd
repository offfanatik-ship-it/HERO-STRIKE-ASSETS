extends SceneTree
## Loads every converted playable character through Godot's importer and instantiates it.

const MODELS := [
    "res://Assets/Characters/Incoming/saitama_one_punch_man_-_revised.glb",
    "res://Assets/Characters/Incoming/yuji_itadori.glb",
    "res://Assets/Characters/Incoming/seven_deadly_sins_meliodas_rig.glb",
    "res://Assets/Characters/Incoming/gabimaru_3d.glb",
    "res://Assets/Characters/Incoming/ichigo_kurosaki.glb",
    "res://Assets/Characters/Imported/naruto.glb",
    "res://Assets/Characters/Imported/albedo.glb",
]

func _initialize() -> void:
    call_deferred("_run")

func _run() -> void:
    var failures: Array[String] = []
    for path in MODELS:
        if not FileAccess.file_exists(path):
            failures.append("%s: converted/source GLB file is missing" % path)
            continue
        var packed := ResourceLoader.load(path) as PackedScene
        if packed == null:
            failures.append("%s: Godot did not import this as PackedScene" % path)
            continue
        var instance := packed.instantiate()
        if instance == null:
            failures.append("%s: instantiate returned null" % path)
            continue
        var stats := {"meshes": 0, "skeletons": 0, "animation_players": 0, "bones": 0, "animations": 0}
        _walk(instance, stats)
        print("CHARACTER_IMPORT %s %s" % [path, JSON.stringify(stats)])
        if int(stats.meshes) < 1:
            failures.append("%s: no MeshInstance3D found" % path)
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
        stats["animation_players"] = int(stats["animation_players"]) + 1
        for library_name in node.get_animation_library_list():
            var library: AnimationLibrary = node.get_animation_library(library_name)
            stats["animations"] = int(stats["animations"]) + library.get_animation_list().size()
    for child in node.get_children():
        _walk(child, stats)
