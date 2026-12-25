extends SceneTree

const MAP_PATH := "res://UnityProject/Assets/GoldenPavilion/GoldenPavilion/Models/Scene.fbx"
const GoldenPavilionMaterials = preload("res://Godot/golden_pavilion_materials.gd")
const MAIN_SCENE_PATH := "res://Godot/main.tscn"
const OUTPUT_DIR := "res://build/web/screenshots"

func _initialize() -> void:
    call_deferred("_run_capture")

func _run_capture() -> void:
    DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(OUTPUT_DIR))

    var map_packed := load(MAP_PATH) as PackedScene
    if map_packed == null:
        push_error("Golden Pavilion FBX did not import as a PackedScene: " + MAP_PATH)
        quit(1)
        return

    var map_root := map_packed.instantiate()
    GoldenPavilionMaterials.apply(map_root)
    root.add_child(map_root)
    await _wait_frames(2)

    var mesh_nodes: Array[MeshInstance3D] = []
    _collect_meshes(map_root, mesh_nodes)
    if mesh_nodes.is_empty():
        push_error("Golden Pavilion imported, but contains no MeshInstance3D nodes.")
        quit(1)
        return

    var bounds := _calculate_bounds(mesh_nodes)
    var terrain_bounds := bounds
    for mesh_node in mesh_nodes:
        if mesh_node.name == "Terrain_Ground":
            terrain_bounds = mesh_node.get_aabb() * mesh_node.global_transform
            break
    print("TERRAIN_GLOBAL_BOUNDS=", terrain_bounds)
    var center := bounds.get_center()
    var span := maxf(maxf(bounds.size.x, bounds.size.y), bounds.size.z)
    span = maxf(span, 10.0)
    var seen_materials := {}
    for mesh_node in mesh_nodes:
        for surface_index in range(mesh_node.mesh.get_surface_count()):
            var surface_material := mesh_node.mesh.surface_get_material(surface_index)
            var material_name: String = "<null>"
            if surface_material != null:
                material_name = str(surface_material.resource_name)
            var surface_name: String = str(mesh_node.mesh.surface_get_name(surface_index))
            var material_key: String = material_name + " / " + surface_name
            if not seen_materials.has(material_key):
                seen_materials[material_key] = true
                print("MAP_SURFACE_INFO material=", material_name, " surface=", surface_name, " node=", mesh_node.name)
    for mesh_node in mesh_nodes:
        var local_bounds: AABB = mesh_node.get_aabb()
        if local_bounds.size.x > 20.0 or local_bounds.size.z > 20.0:
            print("MAP_MESH_INFO name=", mesh_node.name, " size=", local_bounds.size, " surfaces=", mesh_node.mesh.get_surface_count())
    var env_node := _make_lighting()
    root.add_child(env_node)
    var overview_camera := Camera3D.new()
    overview_camera.name = "FullMapOverviewCamera"
    overview_camera.projection = Camera3D.PROJECTION_ORTHOGONAL
    overview_camera.size = span * 0.90
    overview_camera.near = 0.05
    overview_camera.far = span * 12.0
    overview_camera.position = center + Vector3(span * 0.40, span * 1.30, span * 0.40)
    root.add_child(overview_camera)
    overview_camera.look_at(center, Vector3.UP)
    var max_vertical_extent := 0.0
    var max_horizontal_extent := 0.0
    for x_value in [bounds.position.x, bounds.end.x]:
        for y_value in [bounds.position.y, bounds.end.y]:
            for z_value in [bounds.position.z, bounds.end.z]:
                var camera_space := overview_camera.to_local(Vector3(x_value, y_value, z_value))
                max_vertical_extent = maxf(max_vertical_extent, absf(camera_space.y))
                max_horizontal_extent = maxf(max_horizontal_extent, absf(camera_space.x))
    var aspect_ratio := 16.0 / 9.0
    overview_camera.size = maxf(max_vertical_extent * 2.12, max_horizontal_extent * 2.12 / aspect_ratio)
    overview_camera.current = true

    await _wait_frames(2)
    var overview_path := OUTPUT_DIR + "/golden-pavilion-full-map.png"
    var overview_error := root.get_viewport().get_texture().get_image().save_png(overview_path)
    if overview_error != OK:
        push_error("Could not save full map screenshot. Error: " + str(overview_error))
        quit(1)
        return
    print("SCREENSHOT_FULL_MAP=", overview_path)
    print("MAP_BOUNDS=", bounds, " MESH_COUNT=", mesh_nodes.size())

    overview_camera.queue_free()
    map_root.queue_free()
    env_node.queue_free()
    await _wait_frames(3)

    var main_packed := load(MAIN_SCENE_PATH) as PackedScene
    if main_packed == null:
        push_error("Could not load the game main scene.")
        quit(1)
        return
    var game_root := main_packed.instantiate()
    root.add_child(game_root)
    await _wait_frames(3)
    var gameplay_path := OUTPUT_DIR + "/golden-pavilion-gameplay.png"
    var gameplay_error := root.get_viewport().get_texture().get_image().save_png(gameplay_path)
    if gameplay_error != OK:
        push_error("Could not save gameplay screenshot. Error: " + str(gameplay_error))
        quit(1)
        return
    print("SCREENSHOT_GAMEPLAY=", gameplay_path)
    print("Golden Pavilion screenshot capture completed.")
    quit(0)

func _wait_frames(count: int) -> void:
    for i in range(count):
        await process_frame

func _collect_meshes(node: Node, result: Array[MeshInstance3D]) -> void:
    if node is MeshInstance3D and node.mesh != null:
        result.append(node)
    for child in node.get_children():
        _collect_meshes(child, result)

func _calculate_bounds(mesh_nodes: Array[MeshInstance3D]) -> AABB:
    var has_bounds := false
    var combined := AABB()
    for mesh_node in mesh_nodes:
        var item_bounds: AABB = mesh_node.get_aabb() * mesh_node.global_transform
        if not has_bounds:
            combined = item_bounds
            has_bounds = true
        else:
            combined = combined.merge(item_bounds)
    return combined

func _make_lighting() -> WorldEnvironment:
    var world_env := WorldEnvironment.new()
    var environment := Environment.new()
    environment.background_mode = Environment.BG_COLOR
    environment.background_color = Color(0.55, 0.72, 0.88)
    environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
    environment.ambient_light_color = Color(0.68, 0.72, 0.78)
    environment.ambient_light_energy = 0.9
    environment.tonemap_mode = Environment.TONE_MAPPER_FILMIC
    world_env.environment = environment
    var sun := DirectionalLight3D.new()
    sun.rotation_degrees = Vector3(-48, -32, 0)
    sun.light_energy = 1.35
    sun.shadow_enabled = false
    world_env.add_child(sun)
    return world_env
