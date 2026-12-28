extends SceneTree

const OUT := "screenshots/quality"
const SCENE := "res://scenes/maps/Morthea.tscn"

func _initialize() -> void:
    call_deferred("_run")

func _run() -> void:
    var out_dir := ProjectSettings.globalize_path("res://" + OUT)
    DirAccess.make_dir_recursive_absolute(out_dir)
    var low_pck := OS.get_environment("LOW_PCK")
    var med_pck := OS.get_environment("MEDIUM_PCK")
    var ultra_pck := OS.get_environment("ULTRA_PCK")
    var low_glb := OS.get_environment("LOW_GLB")
    var med_glb := OS.get_environment("MEDIUM_GLB")
    var ultra_glb := OS.get_environment("ULTRA_GLB")
    for p in [low_pck, med_pck, ultra_pck, low_glb, med_glb, ultra_glb]:
        if p.is_empty() or not FileAccess.file_exists(p):
            push_error("Missing visual-test input: " + p)
            quit(2)
            return
    var variants := [
        {"name":"LOW", "pck":low_pck, "glb":low_glb},
        {"name":"MEDIUM", "pck":med_pck, "glb":med_glb},
        {"name":"ULTRA", "pck":ultra_pck, "glb":ultra_glb}
    ]
    for item in variants:
        if not ProjectSettings.load_resource_pack(item.pck, true):
            push_error("Could not mount " + item.name)
            quit(3)
            return
        await _capture_map(item.name)
        await _capture_character(item.name, item.glb)
    print("QUALITY_VISUAL_CAPTURE=PASS")
    quit(0)

func _capture_map(label: String) -> void:
    var packed := ResourceLoader.load(SCENE) as PackedScene
    if packed == null:
        push_error("Map scene unavailable after mounting " + label)
        quit(4)
        return
    var world := Node3D.new()
    root.add_child(world)
    var map := packed.instantiate()
    world.add_child(map)
    var env := WorldEnvironment.new()
    var e := Environment.new()
    e.background_mode = Environment.BG_SKY
    e.sky = Sky.new()
    e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
    e.ambient_light_color = Color(0.58,0.64,0.74)
    e.ambient_light_energy = 0.85
    env.environment = e
    world.add_child(env)
    var sun := DirectionalLight3D.new()
    sun.rotation_degrees = Vector3(-48,-32,0)
    sun.light_energy = 1.4
    world.add_child(sun)
    var bounds := _bounds(map)
    var center := bounds.get_center()
    var extent := maxf(bounds.size.length(), 20.0)
    var camera := Camera3D.new()
    camera.fov = 62.0
    camera.far = maxf(4000.0, extent * 8.0)
    world.add_child(camera)
    camera.global_position = center + Vector3(1.0,0.62,1.0).normalized() * maxf(extent*1.25,30.0)
    camera.look_at(center, Vector3.UP)
    camera.make_current()
    await process_frame
    await process_frame
    RenderingServer.force_draw(true)
    await process_frame
    _save(label.to_lower() + "-map.png")
    world.queue_free()
    await process_frame

func _capture_character(label: String, glb_path: String) -> void:
    var doc := GLTFDocument.new()
    var state := GLTFState.new()
    var err := doc.append_from_file(glb_path, state)
    if err != OK:
        push_error(label + " character GLB parse failed: " + str(err))
        quit(5)
        return
    var model := doc.generate_scene(state)
    if model == null:
        push_error(label + " character scene generation failed")
        quit(5)
        return
    var world := Node3D.new()
    root.add_child(world)
    world.add_child(model)
    var env := WorldEnvironment.new()
    var e := Environment.new()
    e.background_mode = Environment.BG_COLOR
    e.background_color = Color(0.055,0.07,0.10)
    e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
    e.ambient_light_color = Color(0.7,0.74,0.82)
    e.ambient_light_energy = 0.9
    env.environment = e
    world.add_child(env)
    var sun := DirectionalLight3D.new()
    sun.rotation_degrees = Vector3(-35,-25,0)
    sun.light_energy = 1.6
    world.add_child(sun)
    var bounds := _bounds(model)
    var h := maxf(bounds.size.y, 0.1)
    model.scale = Vector3.ONE * (2.0 / h)
    model.position.y = -bounds.position.y * (2.0 / h)
    var camera := Camera3D.new()
    camera.fov = 38.0
    world.add_child(camera)
    camera.position = Vector3(0,1.0,4.2)
    camera.look_at(Vector3(0,1.0,0), Vector3.UP)
    camera.make_current()
    await process_frame
    await process_frame
    RenderingServer.force_draw(true)
    await process_frame
    _save(label.to_lower() + "-character.png")
    world.queue_free()
    await process_frame

func _bounds(node: Node) -> AABB:
    var result := AABB()
    var has := false
    var todo: Array[Node] = [node]
    while not todo.is_empty():
        var n: Node = todo.pop_back()
        if n is MeshInstance3D and (n as MeshInstance3D).mesh != null:
            var box := (n as MeshInstance3D).global_transform * (n as MeshInstance3D).mesh.get_aabb()
            if not has:
                result = box
                has = true
            else:
                result = result.merge(box)
        for child in n.get_children():
            todo.append(child)
    if not has:
        return AABB(Vector3(-1,0,-1),Vector3(2,2,2))
    return result

func _save(filename: String) -> void:
    RenderingServer.force_draw(false)
    var img := root.get_texture().get_image()
    var path := ProjectSettings.globalize_path("res://" + OUT + "/" + filename)
    var err := img.save_png(path)
    if err != OK:
        push_error("Could not save " + path + ": " + error_string(err))
        quit(6)
    else:
        print("QUALITY_SCREENSHOT=", path)
