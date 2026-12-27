extends SceneTree

const MAP_ID := "widestreet-warface-voxel"
const MAP_TITLE := "Widestreet — Warface"
const OUTPUT_DIR := "screenshots"
var loader: Node

func _initialize() -> void:
    call_deferred("_run_capture")

func _run_capture() -> void:
    var output_path := ProjectSettings.globalize_path("res://" + OUTPUT_DIR)
    var output_error := DirAccess.make_dir_recursive_absolute(output_path)
    if output_error != OK:
        push_error("Cannot create screenshot output directory: " + error_string(output_error))
        quit(10)
        return
    print("CAPTURE_STAGE=output_directory_ready path=", output_path)
    DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("user://resources/" + MAP_ID))
    var manifest := {"id": MAP_ID, "title": MAP_TITLE, "version": "1.0.1"}
    var mf := FileAccess.open("user://resources/" + MAP_ID + "/manifest.json", FileAccess.WRITE)
    mf.store_string(JSON.stringify(manifest))
    mf.close()

    var menu_scene := load("res://MainMenu.tscn") as PackedScene
    if menu_scene == null:
        push_error("MainMenu.tscn missing")
        quit(1)
        return
    print("CAPTURE_STAGE=main_menu_scene_loaded")
    var menu := menu_scene.instantiate()
    root.add_child(menu)
    await process_frame
    await process_frame
    _save_viewport("01-main-menu.png")
    print("CAPTURE_STAGE=main_menu_saved")
    menu.call("_show_maps")
    await process_frame
    await process_frame
    _save_viewport("02-map-selection.png")
    print("CAPTURE_STAGE=map_selection_saved")
    menu.queue_free()
    await process_frame

    var map_dir := OS.get_environment("MAP_DIR")
    if map_dir.is_empty() or not FileAccess.file_exists(map_dir.path_join("map.json")):
        push_error("MAP_DIR/map.json missing")
        quit(2)
        return
    print("CAPTURE_STAGE=map_loader_start directory=", map_dir)
    loader = load("res://MapRuntimeLoader.gd").new()
    root.add_child(loader)
    var map_root: Node3D = await loader.build_map(map_dir)
    print("CAPTURE_STAGE=map_loader_finished")
    if map_root == null:
        push_error("Map build failed: " + str(loader.last_error))
        quit(3)
        return

    var world := Node3D.new()
    world.name = "ScreenshotWorld"
    root.add_child(world)
    world.add_child(map_root)
    var env := WorldEnvironment.new()
    var environment := Environment.new()
    environment.background_mode = Environment.BG_SKY
    environment.sky = Sky.new()
    environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
    environment.ambient_light_color = Color(0.55, 0.62, 0.72)
    environment.ambient_light_energy = 0.8
    env.environment = environment
    world.add_child(env)
    var sun := DirectionalLight3D.new()
    sun.rotation_degrees = Vector3(-48, -32, 0)
    sun.light_energy = 1.4
    world.add_child(sun)

    var bounds := _find_bounds(map_root)
    var center := bounds.get_center()
    var extent := bounds.size.length()
    if extent < 5.0:
        extent = 80.0
    var camera := Camera3D.new()
    camera.fov = 62.0
    camera.near = 0.1
    camera.far = maxf(4000.0, extent * 8.0)
    world.add_child(camera)
    camera.make_current()
    print("CAPTURE_CAMERA bounds=", bounds, " center=", center, " extent=", extent, " far=", camera.far)
    var directions := [
        Vector3(1.0, 0.62, 1.0),
        Vector3(-1.0, 0.48, 0.35),
        Vector3(0.1, 0.92, -1.0)
    ]
    for i in range(directions.size()):
        var direction: Vector3 = directions[i].normalized()
        camera.global_position = center + direction * maxf(extent * 1.25, 30.0)
        camera.look_at(center, Vector3.UP)
        await process_frame
        await process_frame
        await process_frame
        camera.make_current()
        RenderingServer.force_draw(true)
        await process_frame
        _save_viewport("0%d-map-angle.png" % (i + 3))
        print("CAPTURE_STAGE=map_angle_saved index=", i + 1)
    quit(0)

func _find_bounds(node: Node) -> AABB:
    var holder := {"box": AABB(), "has": false}
    _accumulate_bounds(node, Transform3D.IDENTITY, holder)
    if not holder["has"]:
        return AABB(Vector3(-40, 0, -40), Vector3(80, 20, 80))
    return holder["box"]

func _accumulate_bounds(node: Node, parent_xform: Transform3D, holder: Dictionary) -> void:
    var current := parent_xform
    if node is Node3D:
        current = parent_xform * (node as Node3D).transform
    if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
        var world_box := current * (node as MeshInstance3D).mesh.get_aabb()
        if not holder["has"]:
            holder["box"] = world_box
            holder["has"] = true
        else:
            holder["box"] = holder["box"].merge(world_box)
    for child in node.get_children():
        _accumulate_bounds(child, current, holder)

func _save_viewport(filename: String) -> void:
    RenderingServer.force_draw(false)
    var image := root.get_texture().get_image()
    if image == null or image.is_empty():
        push_error("Empty viewport: " + filename)
        return
    var path := ProjectSettings.globalize_path("res://" + OUTPUT_DIR + "/" + filename)
    var err := image.save_png(path)
    if err != OK:
        push_error("Save failed: " + filename + " " + error_string(err))
    else:
        print("SCREENSHOT_SAVED=", path)
