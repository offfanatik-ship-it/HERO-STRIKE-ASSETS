extends CharacterBody3D
## Split touch FPS controls with cloud-loaded animated Sung Jin-Woo character.

const MOVE_SPEED := 5.2
const GRAVITY := 18.0
const LOOK_SENSITIVITY := 0.0032
const MAX_PITCH := deg_to_rad(72.0)
const TARGET_CHARACTER_HEIGHT := 1.78

var _camera_pivot: Node3D
var _camera: Camera3D
var _joystick: Control
var _jump_button: Control
var _crouch_button: Control
var _fire_button: Control
var _attack_button: Control
var _skill_button: Control
var _block_button: Control
var _dodge_button: Control
var _weapon_pivot: Node3D
var _combat_hud: CanvasLayer
var _health := 100.0
var _max_health := 100.0
var _combat_kills := 0
var _current_wave := 1
var _enemies_alive := 0
var _attack_cooldown := 0.0
var _skill_cooldown := 0.0
var _fire_cooldown := 0.0
var _dodge_cooldown := 0.0
var _dodge_time := 0.0
var _dodge_direction := Vector3.ZERO
var _combo_window := 0.0
var _combo_count := 0
var _blocking := false
var _attack_pose_time := 0.0
var _action_animation_until := 0.0
var _is_dead := false
var _crouching := false
var _fire_held := false
var _camera_finger := -1
var _look_mouse_active := false
var _character_root: Node3D
var _fallback_visual: MeshInstance3D
var _spawn_ring: MeshInstance3D
var _skeletons: Array[Skeleton3D] = []
var _bone_rest: Dictionary = {}
var _bone_groups := {"left_arm": [], "right_arm": [], "left_leg": [], "right_leg": [], "left_forearm": [], "right_forearm": [], "left_calf": [], "right_calf": []}
var _animation_player: AnimationPlayer
var _procedural_time := 0.0
var _locomotion_speed := 0.0
var _has_embedded_locomotion := false
var _active_animation_name := ""

func _ready() -> void:
    name = "Player"
    add_to_group("combat_player")
    _add_collision()
    _add_camera()
    _add_touch_controls()
    _camera.current = true
    _add_fallback_visual()
    _add_combat_hud()
    call_deferred("_finalize_spawn_on_ground")
    _load_cloud_character()

func _add_collision() -> void:
    var collision := CollisionShape3D.new()
    var capsule := CapsuleShape3D.new()
    capsule.radius = 0.38
    capsule.height = 1.8
    collision.shape = capsule
    collision.position.y = 0.9
    add_child(collision)

func _add_camera() -> void:
    _camera_pivot = Node3D.new()
    _camera_pivot.name = "CameraPivot"
    _camera_pivot.position = Vector3(0.0, 1.55, 0.0)
    add_child(_camera_pivot)
    _camera = Camera3D.new()
    _camera.name = "PlayerCamera"
    _camera.position = Vector3(0.0, 0.30, 5.2)
    _camera_pivot.add_child(_camera)
    # Set orientation only after parenting so it is relative to the player pivot.
    # Local -Z is the player's forward direction; camera stays centered behind the back.
    _camera.look_at(_camera_pivot.global_position, Vector3.UP)

func _add_touch_controls() -> void:
    var layer := CanvasLayer.new()
    layer.name = "TouchControls"
    layer.layer = 20
    # Attach the HUD to the active map scene, not the previous menu scene.
    # CanvasLayer is parented directly to the player node. It renders in screen
    # coordinates and cannot inherit the map's 3D transform or camera angle.
    add_child(layer)
    var safe_area := Control.new()
    safe_area.name = "TouchOverlay"
    safe_area.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    safe_area.mouse_filter = Control.MOUSE_FILTER_PASS
    layer.add_child(safe_area)
    _joystick = preload("res://VirtualJoystick.gd").new()
    _joystick.name = "MovementJoystick"
    _joystick.anchor_left = 0.0
    _joystick.anchor_top = 1.0
    _joystick.anchor_right = 0.0
    _joystick.anchor_bottom = 1.0
    _joystick.offset_left = 38.0
    _joystick.offset_top = -258.0
    _joystick.offset_right = 258.0
    _joystick.offset_bottom = -38.0
    _joystick.z_index = 20
    _joystick.visible = true
    safe_area.add_child(_joystick)
    # Force a concrete touch target size after the full-screen parent enters layout.
    _joystick.size = Vector2(220.0, 220.0)
    _apply_control_layout(_joystick, "move")
    _jump_button = _create_action_button(safe_area, "jump", "ПРЫЖОК", Vector2(0.82, 0.70), Color(0.08, 0.38, 0.22, 0.92))
    _crouch_button = _create_action_button(safe_area, "crouch", "ПРИСЕСТЬ", Vector2(0.70, 0.84), Color(0.30, 0.22, 0.08, 0.92))
    _fire_button = _create_action_button(safe_area, "fire", "ОГОНЬ", Vector2(0.91, 0.86), Color(0.62, 0.10, 0.12, 0.96))
    _attack_button = _create_combat_button(safe_area, "attack", "УДАР", Vector2(0.72, 0.57), 92.0, Color(0.72, 0.22, 0.12, 0.96))
    _skill_button = _create_combat_button(safe_area, "skill", "СУПЕР", Vector2(0.86, 0.45), 96.0, Color(0.35, 0.18, 0.88, 0.97))
    _block_button = _create_combat_button(safe_area, "block", "БЛОК", Vector2(0.57, 0.69), 76.0, Color(0.12, 0.42, 0.72, 0.96))
    _dodge_button = _create_combat_button(safe_area, "dodge", "УКЛОН", Vector2(0.57, 0.85), 76.0, Color(0.12, 0.58, 0.42, 0.96))
    _jump_button.action_pressed.connect(_on_action_pressed)
    _crouch_button.action_pressed.connect(_on_action_pressed)
    _crouch_button.action_released.connect(_on_action_released)
    _fire_button.action_pressed.connect(_on_action_pressed)
    _fire_button.action_released.connect(_on_action_released)
    _attack_button.action_pressed.connect(_on_action_pressed)
    _skill_button.action_pressed.connect(_on_action_pressed)
    _block_button.action_pressed.connect(_on_action_pressed)
    _block_button.action_released.connect(_on_action_released)
    _dodge_button.action_pressed.connect(_on_action_pressed)
    var look_hint := Label.new()
    look_hint.name = "CameraLookHint"
    look_hint.text = "ПОВОРОТ КАМЕРЫ"
    look_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    look_hint.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
    look_hint.add_theme_font_size_override("font_size", 18)
    look_hint.add_theme_color_override("font_color", Color(0.82, 0.88, 1.0, 0.52))
    look_hint.anchor_left = 0.58
    look_hint.anchor_top = 1.0
    look_hint.anchor_right = 0.98
    look_hint.anchor_bottom = 1.0
    look_hint.offset_top = -76.0
    look_hint.offset_bottom = -26.0
    look_hint.mouse_filter = Control.MOUSE_FILTER_IGNORE
    safe_area.add_child(look_hint)
    var look_pad := Control.new()
    look_pad.name = "CameraTouchAreaIndicator"
    look_pad.anchor_left = 1.0
    look_pad.anchor_top = 1.0
    look_pad.anchor_right = 1.0
    look_pad.anchor_bottom = 1.0
    look_pad.offset_left = -238.0
    look_pad.offset_top = -238.0
    look_pad.offset_right = -34.0
    look_pad.offset_bottom = -34.0
    look_pad.mouse_filter = Control.MOUSE_FILTER_IGNORE
    look_pad.draw.connect(func() -> void:
        var center := look_pad.size * 0.5
        look_pad.draw_circle(center, 82.0, Color(0.10, 0.20, 0.34, 0.12))
        look_pad.draw_arc(center, 82.0, 0.0, TAU, 64, Color(0.72, 0.86, 1.0, 0.28), 3.0, true)
        look_pad.draw_arc(center, 60.0, 0.0, TAU, 64, Color(0.72, 0.86, 1.0, 0.16), 2.0, true)
    )
    safe_area.add_child(look_pad)

func _finalize_spawn_on_ground() -> void:
    # Wait until map collision bodies are inside the active physics world.
    await get_tree().physics_frame
    if not is_inside_tree():
        return
    var query := PhysicsRayQueryParameters3D.create(
        global_position + Vector3.UP * 30.0,
        global_position - Vector3.UP * 120.0
    )
    query.exclude = [get_rid()]
    query.collide_with_areas = false
    query.collide_with_bodies = true
    var hit := get_world_3d().direct_space_state.intersect_ray(query)
    if not hit.is_empty():
        global_position = hit.position + Vector3.UP * 0.10
    else:
        push_warning("PlayerSpawn has no ground collision beneath it; keeping authored spawn height.")
    _add_spawn_ring()

func _add_spawn_ring() -> void:
    # Keep a visible marker fixed at the actual map spawn coordinate.
    # It is parented to the map, not the moving player.
    var marker := Node3D.new()
    marker.name = "VisiblePlayerSpawnPoint"
    var map_root := get_parent()
    if map_root != null:
        map_root.add_child(marker)
        marker.global_transform = global_transform
    else:
        add_child(marker)

    var ring := MeshInstance3D.new()
    ring.name = "SpawnGroundRing"
    var torus := TorusMesh.new()
    torus.inner_radius = 0.62
    torus.outer_radius = 0.78
    ring.mesh = torus
    # TorusMesh is already horizontal (XZ plane); do not rotate it upright.
    ring.position.y = 0.055
    var ring_material := StandardMaterial3D.new()
    ring_material.albedo_color = Color(0.22, 0.62, 1.0, 0.88)
    ring_material.emission_enabled = true
    ring_material.emission = Color(0.08, 0.28, 1.0)
    ring_material.emission_energy_multiplier = 1.8
    ring_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
    ring.material_override = ring_material
    marker.add_child(ring)

    var beacon := MeshInstance3D.new()
    beacon.name = "SpawnBeacon"
    var beam_mesh := CylinderMesh.new()
    beam_mesh.top_radius = 0.035
    beam_mesh.bottom_radius = 0.11
    beam_mesh.height = 1.8
    beacon.mesh = beam_mesh
    beacon.position.y = 0.95
    var beam_material := StandardMaterial3D.new()
    beam_material.albedo_color = Color(0.20, 0.62, 1.0, 0.20)
    beam_material.emission_enabled = true
    beam_material.emission = Color(0.06, 0.35, 1.0)
    beam_material.emission_energy_multiplier = 1.2
    beam_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
    beacon.material_override = beam_material
    marker.add_child(beacon)

    var label := Label3D.new()
    label.name = "SpawnLabel"
    label.text = "SPAWN"
    label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
    label.font_size = 48
    label.pixel_size = 0.004
    label.position.y = 2.0
    label.modulate = Color(0.55, 0.82, 1.0, 0.95)
    marker.add_child(label)
    _spawn_ring = ring

func _load_cloud_character() -> void:
    # The playable model must come from the character confirmed in the picker.
    # Never silently substitute Sung Jin-Woo when the selection is missing.
    var character_id := Settings.selected_character.strip_edges()
    if character_id.is_empty():
        push_error("No character was selected before the match started.")
        return
    var model_path := await CloudCharacterService.ensure_character(character_id)
    if model_path.is_empty() or not FileAccess.file_exists(model_path):
        push_error("Selected character model is unavailable: " + character_id)
        return
    var document := GLTFDocument.new()
    var state := GLTFState.new()
    var parse_error := document.append_from_file(ProjectSettings.globalize_path(model_path), state)
    if parse_error != OK:
        push_error("Selected character GLB could not be parsed (%s): %s" % [character_id, parse_error])
        return
    var generated := document.generate_scene(state) as Node3D
    if generated == null:
        push_error("Selected character GLB did not produce a scene: " + character_id)
        return
    _character_root = Node3D.new()
    _character_root.name = "PlayerCharacter_" + character_id
    add_child(_character_root)
    generated.name = "SelectedCharacterModel"
    _character_root.add_child(generated)
    _fit_character_to_player(generated)
    if is_instance_valid(_fallback_visual):
        _fallback_visual.queue_free()
        _fallback_visual = null
    _collect_rig(generated)
    _setup_embedded_animations(generated)
    _setup_combat_weapon(character_id)
    _add_camera_follow_offset()
    print("HERO STRIKE: spawned selected character ", character_id, " from ", model_path)

func _fit_character_to_player(model: Node3D) -> void:
    var bounds := _calculate_visual_bounds(model)
    if bounds.size.y > 0.01:
        var scale_factor := TARGET_CHARACTER_HEIGHT / bounds.size.y
        model.scale = Vector3.ONE * scale_factor
        model.position.y = -bounds.position.y * scale_factor

func _calculate_visual_bounds(root: Node3D) -> AABB:
    var result := AABB()
    var has_bounds := false
    var nodes: Array[Node] = [root]
    while not nodes.is_empty():
        var node: Node = nodes.pop_back()
        if node is MeshInstance3D:
            var mesh_node := node as MeshInstance3D
            if mesh_node.mesh != null:
                # Include every parent/bone transform in the model-local bounds.
                var relative := root.global_transform.affine_inverse() * mesh_node.global_transform
                var box := mesh_node.get_aabb() * relative
                result = box if not has_bounds else result.merge(box)
                has_bounds = true
        for child in node.get_children():
            nodes.append(child)
    return result if has_bounds else AABB()

func _collect_rig(root: Node) -> void:
    var nodes: Array[Node] = [root]
    while not nodes.is_empty():
        var node: Node = nodes.pop_back()
        if node is Skeleton3D:
            var skeleton := node as Skeleton3D
            _skeletons.append(skeleton)
            for index in range(skeleton.get_bone_count()):
                var bone_name := skeleton.get_bone_name(index).to_lower().replace("-", "_").replace(" ", "_")
                _bone_rest[skeleton.get_instance_id() * 100000 + index] = skeleton.get_bone_pose_rotation(index)
                _classify_bone(skeleton, index, bone_name)
        for child in node.get_children():
            nodes.append(child)
    var classified := 0
    for group_name in _bone_groups:
        classified += _bone_groups[group_name].size()
    if classified == 0:
        _classify_bones_by_rest_pose()

func _classify_bones_by_rest_pose() -> void:
    # This model uses generic Bone_### names. Infer limbs from the rig's rest-pose
    # positions rather than relying on semantic bone labels.
    var records: Array[Dictionary] = []
    var min_y := INF
    var max_y := -INF
    var max_abs_x := 0.0
    var max_abs_z := 0.0
    for skeleton in _skeletons:
        for index in range(skeleton.get_bone_count()):
            var position := skeleton.get_bone_global_rest(index).origin
            records.append({"skeleton": skeleton, "index": index, "position": position})
            min_y = minf(min_y, position.y)
            max_y = maxf(max_y, position.y)
            max_abs_x = maxf(max_abs_x, absf(position.x))
            max_abs_z = maxf(max_abs_z, absf(position.z))
    var lateral_uses_x := max_abs_x >= max_abs_z
    var max_lateral := maxf(max_abs_x, max_abs_z)
    var height := maxf(0.001, max_y - min_y)
    var lateral_threshold := maxf(0.025, max_lateral * 0.12)
    var arm_threshold := min_y + height * 0.52
    var leg_threshold := min_y + height * 0.48
    for record in records:
        var position: Vector3 = record.position
        var lateral := position.x if lateral_uses_x else position.z
        var side := "left_" if lateral < 0.0 else "right_"
        var entry := [record.skeleton, int(record.index)]
        if absf(lateral) < lateral_threshold:
            continue
        if position.y >= arm_threshold:
            _bone_groups[side + "arm"].append(entry)
        elif position.y <= leg_threshold:
            _bone_groups[side + "leg"].append(entry)
    # If the source rig's coordinate origin is unusual, animate its lateral
    # upper/lower extremities as arm/leg groups using the median height split.
    if _bone_groups["left_arm"].is_empty() and _bone_groups["right_arm"].is_empty():
        for record in records:
            var position: Vector3 = record.position
            var lateral := position.x if lateral_uses_x else position.z
            if absf(lateral) >= lateral_threshold and position.y >= min_y + height * 0.45:
                var side := "left_" if lateral < 0.0 else "right_"
                _bone_groups[side + "arm"].append([record.skeleton, int(record.index)])

func _classify_bone(skeleton: Skeleton3D, index: int, bone_name: String) -> void:
    var left := bone_name.contains("left") or bone_name.ends_with("_l") or bone_name.begins_with("l_")
    var right := bone_name.contains("right") or bone_name.ends_with("_r") or bone_name.begins_with("r_")
    if not left and not right:
        return
    var side := "left_" if left else "right_"
    if bone_name.contains("forearm") or bone_name.contains("lowerarm"):
        _bone_groups[side + "forearm"].append([skeleton, index])
    elif bone_name.contains("upperarm") or bone_name.contains("arm"):
        _bone_groups[side + "arm"].append([skeleton, index])
    elif bone_name.contains("calf") or bone_name.contains("lowerleg"):
        _bone_groups[side + "calf"].append([skeleton, index])
    elif bone_name.contains("thigh") or bone_name.contains("upleg") or bone_name.contains("leg"):
        _bone_groups[side + "leg"].append([skeleton, index])

func _setup_embedded_animations(root: Node) -> void:
    var nodes: Array[Node] = [root]
    while not nodes.is_empty():
        var node: Node = nodes.pop_back()
        if node is AnimationPlayer and _animation_player == null:
            _animation_player = node as AnimationPlayer
        for child in node.get_children():
            nodes.append(child)
    if _animation_player == null:
        return
    for animation_name in _animation_player.get_animation_list():
        var lowered := animation_name.to_lower()
        if lowered.contains("walk") or lowered.contains("run"):
            _has_embedded_locomotion = true
            break
    if _has_embedded_locomotion:
        _play_embedded_locomotion()

func _play_embedded_locomotion() -> void:
    if _animation_player == null:
        return
    var desired := ""
    for animation_name in _animation_player.get_animation_list():
        var lowered := animation_name.to_lower()
        if _locomotion_speed > 0.15 and (lowered.contains("walk") or lowered.contains("run")):
            desired = animation_name
            if lowered.contains("walk"):
                break
        elif _locomotion_speed <= 0.15 and lowered.contains("idle"):
            desired = animation_name
            break
    if not desired.is_empty() and desired != _active_animation_name:
        _active_animation_name = desired
        _animation_player.play(desired)
    elif desired.is_empty() and _locomotion_speed <= 0.15 and _animation_player.is_playing():
        # Never leave the last walk/run clip looping when the joystick is released.
        _animation_player.stop()
        _active_animation_name = ""
    if _animation_player.is_playing():
        _animation_player.speed_scale = clampf(_locomotion_speed / 3.2, 0.65, 1.35) if _locomotion_speed > 0.15 else 1.0

func _add_fallback_visual() -> void:
    if is_instance_valid(_fallback_visual) or _character_root != null:
        return
    var body := MeshInstance3D.new()
    body.name = "PlayerBody"
    var mesh := CapsuleMesh.new()
    mesh.radius = 0.36
    mesh.height = 1.75
    body.mesh = mesh
    body.position.y = 0.9
    var material := StandardMaterial3D.new()
    material.albedo_color = Color(0.12, 0.48, 0.92)
    body.material_override = material
    add_child(body)
    _fallback_visual = body

func _add_camera_follow_offset() -> void:
    # Reassert centered over-the-shoulder framing after the cloud model is fitted.
    _camera.position = Vector3(0.0, 0.30, 5.2)
    _camera.look_at(_camera_pivot.global_position, Vector3.UP)

func _physics_process(delta: float) -> void:
    _attack_cooldown = maxf(0.0, _attack_cooldown - delta)
    _skill_cooldown = maxf(0.0, _skill_cooldown - delta)
    _fire_cooldown = maxf(0.0, _fire_cooldown - delta)
    _dodge_cooldown = maxf(0.0, _dodge_cooldown - delta)
    _dodge_time = maxf(0.0, _dodge_time - delta)
    _combo_window = maxf(0.0, _combo_window - delta)
    if _combo_window <= 0.0:
        _combo_count = 0
    _action_animation_until = maxf(0.0, _action_animation_until - delta)
    if _is_dead:
        velocity = Vector3.ZERO
        return
    if _fire_held and _fire_cooldown <= 0.0:
        _fire_energy_projectile()
    var input_vector: Vector2 = _joystick.call("get_value") if is_instance_valid(_joystick) else Vector2.ZERO
    var forward := -global_transform.basis.z
    var right := global_transform.basis.x
    var direction := (right * input_vector.x + forward * -input_vector.y).normalized()
    _locomotion_speed = direction.length() * (MOVE_SPEED if direction.length() > 0.01 else 0.0)
    var movement_speed := MOVE_SPEED * (0.55 if _crouching else (0.72 if _blocking else 1.0))
    if _dodge_time > 0.0:
        velocity.x = _dodge_direction.x * 10.5
        velocity.z = _dodge_direction.z * 10.5
    else:
        velocity.x = direction.x * movement_speed
        velocity.z = direction.z * movement_speed
    if _crouching:
        _locomotion_speed *= 0.55
    if not is_on_floor():
        velocity.y -= GRAVITY * delta
    else:
        velocity.y = -0.15
    move_and_slide()
    _update_locomotion(delta, input_vector)
    _update_combat_pose(delta)

func _update_locomotion(delta: float, input_vector: Vector2) -> void:
    if _action_animation_until > 0.0:
        return
    if _has_embedded_locomotion:
        _play_embedded_locomotion()
        return
    if _skeletons.is_empty():
        return
    _procedural_time += delta * (7.5 if _locomotion_speed > 0.15 else 2.0)
    var amount := clampf(input_vector.length(), 0.0, 1.0)
    var stride := sin(_procedural_time) * 0.58 * amount
    var arm_swing := -stride * 0.85
    _apply_bone_group("left_leg", stride)
    _apply_bone_group("right_leg", -stride)
    _apply_bone_group("left_calf", maxf(0.0, -stride) * 0.55)
    _apply_bone_group("right_calf", maxf(0.0, stride) * 0.55)
    _apply_bone_group("left_arm", arm_swing)
    _apply_bone_group("right_arm", -arm_swing)
    _apply_bone_group("left_forearm", 0.12 * amount)
    _apply_bone_group("right_forearm", 0.12 * amount)

func _apply_bone_group(group_name: String, angle: float) -> void:
    for entry in _bone_groups[group_name]:
        var skeleton: Skeleton3D = entry[0]
        var index: int = entry[1]
        var key: int = skeleton.get_instance_id() * 100000 + index
        var base: Quaternion = _bone_rest.get(key, Quaternion.IDENTITY)
        skeleton.set_bone_pose_rotation(index, base * Quaternion(Vector3.RIGHT, angle))

func _input(event: InputEvent) -> void:
    if event is InputEventKey and event.pressed and not event.echo:
        match event.keycode:
            KEY_J:
                _perform_melee_attack()
            KEY_K:
                _perform_special_attack()
            KEY_L:
                _fire_energy_projectile()
    if event is InputEventScreenTouch and event.pressed and _touch_over_action_button(event.position):
        return
    if event is InputEventScreenDrag and _touch_over_action_button(event.position):
        return
    var half_width := get_viewport().get_visible_rect().size.x * 0.5
    if event is InputEventScreenTouch:
        if event.pressed and event.position.x >= half_width and _camera_finger == -1:
            _camera_finger = event.index
        elif not event.pressed and event.index == _camera_finger:
            _camera_finger = -1
    elif event is InputEventScreenDrag and event.index == _camera_finger:
        _rotate_camera(event.relative)
    elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
        _look_mouse_active = event.pressed and event.position.x >= half_width
    elif event is InputEventMouseMotion and _look_mouse_active:
        _rotate_camera(event.relative)

func _rotate_camera(delta: Vector2) -> void:
    rotate_y(-delta.x * LOOK_SENSITIVITY)
    _camera_pivot.rotation.x = clampf(_camera_pivot.rotation.x - delta.y * LOOK_SENSITIVITY, -MAX_PITCH, MAX_PITCH)

func _create_action_button(parent: Control, key: String, title: String, fallback_position: Vector2, tint: Color) -> Control:
    var button = preload("res://CircleActionButton.gd").new()
    button.name = key.capitalize() + "Button"
    button.action = key
    button.caption = title
    button.fill = tint
    parent.add_child(button)
    _apply_control_layout(button, key, fallback_position)
    return button

func _apply_control_layout(control: Control, key: String, fallback_position: Vector2 = Vector2(-1.0, -1.0)) -> void:
    var data: Dictionary = ControlLayout.get_item(key)
    var view_size := get_viewport().get_visible_rect().size
    var diameter := float(data.get("size", 220.0))
    control.anchor_left = 0.0
    control.anchor_top = 0.0
    control.anchor_right = 0.0
    control.anchor_bottom = 0.0
    var x := float(data.get("x", fallback_position.x if fallback_position.x >= 0.0 else 0.145))
    var y := float(data.get("y", fallback_position.y if fallback_position.y >= 0.0 else 0.79))
    control.position = Vector2(x * view_size.x - diameter * 0.5, y * view_size.y - diameter * 0.5)
    control.size = Vector2(diameter, diameter)
    control.modulate.a = float(data.get("alpha", 0.9))

func _on_action_pressed(action: String) -> void:
    if _is_dead:
        return
    match action:
        "jump":
            if is_on_floor():
                velocity.y = 7.0
                _play_combat_animation("jump")
        "crouch":
            _crouching = true
        "fire":
            _fire_held = true
            _fire_energy_projectile()
        "attack":
            _perform_melee_attack()
        "skill":
            _perform_special_attack()
        "block":
            _blocking = true
            _play_combat_animation("block")
        "dodge":
            _perform_dodge()

func _on_action_released(action: String) -> void:
    match action:
        "crouch":
            _crouching = false
        "fire":
            _fire_held = false
        "block":
            _blocking = false

func _perform_dodge() -> void:
    if _is_dead or _dodge_cooldown > 0.0 or not is_on_floor():
        return
    var input_vector: Vector2 = _joystick.call("get_value") if is_instance_valid(_joystick) else Vector2.ZERO
    var forward := -global_transform.basis.z.normalized()
    var right := global_transform.basis.x.normalized()
    var intended := (right * input_vector.x + forward * -input_vector.y)
    _dodge_direction = intended.normalized() if intended.length() > 0.1 else forward
    _dodge_time = 0.20
    _dodge_cooldown = 1.35
    _blocking = false
    _play_combat_animation("dodge")

func _touch_over_action_button(screen_position: Vector2) -> bool:
    for control in [_jump_button, _crouch_button, _fire_button, _attack_button, _skill_button, _block_button, _dodge_button]:
        if is_instance_valid(control) and control.get_global_rect().has_point(screen_position):
            return true
    return false


func _create_combat_button(parent: Control, key: String, title: String, anchor: Vector2, diameter: float, tint: Color) -> Control:
    var button = preload("res://CircleActionButton.gd").new()
    button.name = key.capitalize() + "Button"
    button.action = key
    button.caption = title
    button.fill = tint
    button.anchor_left = anchor.x
    button.anchor_right = anchor.x
    button.anchor_top = anchor.y
    button.anchor_bottom = anchor.y
    button.offset_left = -diameter * 0.5
    button.offset_right = diameter * 0.5
    button.offset_top = -diameter * 0.5
    button.offset_bottom = diameter * 0.5
    button.custom_minimum_size = Vector2(diameter, diameter)
    button.mouse_filter = Control.MOUSE_FILTER_STOP
    parent.add_child(button)
    return button


func _add_combat_hud() -> void:
    _combat_hud = preload("res://CombatHUD.gd").new()
    add_child(_combat_hud)
    _combat_hud.call("update_health", _health, _max_health)
    _combat_hud.call("update_objective", 1, 0, _combat_kills)


func _setup_combat_weapon(character_id: String) -> void:
    if is_instance_valid(_weapon_pivot):
        _weapon_pivot.queue_free()
    _weapon_pivot = preload("res://CombatWeapon.gd").new()
    _weapon_pivot.name = "HeroWeaponPivot"
    _weapon_pivot.call("setup", character_id)
    _weapon_pivot.position = Vector3(0.42, 1.02, -0.24)
    _weapon_pivot.rotation_degrees = Vector3(8.0, -16.0, -42.0)
    add_child(_weapon_pivot)


func _perform_melee_attack() -> void:
    if _is_dead or _attack_cooldown > 0.0:
        return
    _attack_cooldown = 0.62
    _attack_pose_time = 0.42
    _combo_count = _combo_count + 1 if _combo_window > 0.0 else 1
    _combo_window = 1.05
    var is_combo_finisher := _combo_count >= 3
    if is_combo_finisher:
        _combo_count = 0
        _combo_window = 0.0
    _play_combat_animation("combo" if is_combo_finisher else "attack")
    _swing_weapon()
    var forward := -global_transform.basis.z.normalized()
    var hit_count := 0
    var candidates := get_tree().get_nodes_in_group("combat_enemy")
    for candidate in candidates:
        if not is_instance_valid(candidate) or not candidate.has_method("receive_damage"):
            continue
        var offset: Vector3 = candidate.global_position - global_position
        var distance := offset.length()
        var flat_offset := Vector3(offset.x, 0.0, offset.z)
        if distance > 3.25 or flat_offset.length() < 0.01:
            continue
        if forward.dot(flat_offset.normalized()) < 0.12:
            continue
        candidate.call("receive_damage", 48.0 if is_combo_finisher else 34.0, self)
        hit_count += 1
    var tint := _hero_energy_color()
    CombatVFX.spawn_slash(get_parent() as Node3D, global_position + Vector3.UP * 1.08 + forward * 1.0, forward, tint)
    if hit_count > 0:
        CombatVFX.spawn_impact(get_parent() as Node3D, global_position + Vector3.UP * 1.0 + forward * 1.4, tint, 0.7)


func _fire_energy_projectile() -> void:
    if _is_dead or _fire_cooldown > 0.0:
        return
    _fire_cooldown = 0.42
    var forward := -global_transform.basis.z.normalized()
    var projectile := preload("res://CombatProjectile.gd").new() as Area3D
    projectile.call("configure", global_position + Vector3.UP * 1.25 + forward * 0.9, forward, "blue", 19.0, _hero_energy_color(), self)
    get_parent().add_child(projectile)
    _play_combat_animation("attack")
    CombatVFX.spawn_impact(get_parent() as Node3D, global_position + Vector3.UP * 1.25 + forward * 0.55, _hero_energy_color(), 0.45)


func _perform_special_attack() -> void:
    if _is_dead or _skill_cooldown > 0.0:
        return
    _skill_cooldown = 5.5
    _attack_pose_time = 0.62
    _play_combat_animation("special")
    var tint := _hero_energy_color()
    CombatVFX.spawn_ground_burst(get_parent() as Node3D, global_position, tint)
    CombatVFX.spawn_impact(get_parent() as Node3D, global_position + Vector3.UP * 1.2, tint, 1.65)
    var hit_count := 0
    for candidate in get_tree().get_nodes_in_group("combat_enemy"):
        if not is_instance_valid(candidate) or not candidate.has_method("receive_damage"):
            continue
        if global_position.distance_to(candidate.global_position) <= 7.0:
            candidate.call("receive_damage", 58.0, self)
            hit_count += 1
    show_combat_message("УДАР ПО ОБЛАСТИ  •  ПОПАДАНИЙ: %d" % hit_count, tint)


func _swing_weapon() -> void:
    if not is_instance_valid(_weapon_pivot):
        return
    var base_rotation := Vector3(deg_to_rad(8.0), deg_to_rad(-16.0), deg_to_rad(-42.0))
    var tween := create_tween()
    tween.tween_property(_weapon_pivot, "rotation", base_rotation + Vector3(0.45, 0.0, 2.0), 0.12)
    tween.tween_property(_weapon_pivot, "rotation", base_rotation, 0.24)


func _play_combat_animation(kind: String) -> void:
    if _animation_player == null:
        return
    var aliases := {
        "idle": ["idle", "stand", "breath"],
        "walk": ["walk", "locomotion"],
        "run": ["run", "sprint", "jog"],
        "jump": ["jump", "leap", "takeoff"],
        "attack": ["attack", "slash", "swing", "punch", "strike", "light"],
        "combo": ["combo", "chain", "finisher", "heavy", "attack"],
        "special": ["skill", "special", "magic", "ultimate", "attack"],
        "block": ["block", "guard", "defend", "parry"],
        "dodge": ["dodge", "evade", "roll", "dash"],
        "hit": ["hit", "hurt", "damage", "react"],
        "death": ["death", "die", "dead", "knockout"]
    }
    var tokens: Array = aliases.get(kind, [kind])
    var chosen := ""
    for animation_name in _animation_player.get_animation_list():
        var lowered := animation_name.to_lower()
        for token in tokens:
            if lowered.contains(str(token)):
                chosen = animation_name
                break
        if not chosen.is_empty():
            break
    if not chosen.is_empty():
        _active_animation_name = chosen
        _action_animation_until = 0.85 if kind in ["special", "combo", "death"] else 0.48
        _animation_player.play(chosen)
        if kind == "death":
            var death_clip: Animation = _animation_player.get_animation(chosen)
            death_clip.loop_mode = Animation.LOOP_NONE
    elif kind in ["attack", "combo", "special", "block", "dodge", "hit", "death", "jump"]:
        _action_animation_until = 0.85 if kind in ["special", "combo", "death"] else 0.48
        _active_animation_name = ""
        if _animation_player.is_playing():
            _animation_player.stop()

func _update_combat_pose(delta: float) -> void:
    if _attack_pose_time <= 0.0:
        return
    _attack_pose_time = maxf(0.0, _attack_pose_time - delta)
    var duration := 0.62 if _action_animation_until > 0.0 else 0.42
    var progress := 1.0 - clampf(_attack_pose_time / duration, 0.0, 1.0)
    var swing := sin(progress * PI) * (1.7 if duration < 0.5 else 1.35)
    _apply_bone_group("right_arm", -swing)
    _apply_bone_group("right_forearm", -swing * 0.62)
    if duration > 0.5:
        _apply_bone_group("left_arm", swing * 0.55)


func is_combat_defeated() -> bool:
    return _is_dead

func receive_damage(amount: float, _source: Node = null) -> void:
    if _is_dead or amount <= 0.0:
        return
    var applied_damage := amount * (0.35 if _blocking else 1.0)
    _health = maxf(0.0, _health - applied_damage)
    if _combat_hud != null:
        _combat_hud.call("update_health", _health, _max_health)
    if _health <= 0.0:
        _is_dead = true
        _fire_held = false
        _blocking = false
        _play_combat_animation("death")
        show_combat_message("ТЫ ПОВЕРЖЕН", Color(1.0, 0.2, 0.18))
    else:
        _play_combat_animation("hit")


func register_combat_kill() -> void:
    _combat_kills += 1
    _enemies_alive = get_tree().get_nodes_in_group("combat_enemy").size()
    if _combat_hud != null:
        _combat_hud.call("update_objective", _current_wave, _enemies_alive, _combat_kills)


func update_battle_status(wave: int, enemies_alive: int, kills: int) -> void:
    _current_wave = wave
    _enemies_alive = enemies_alive
    _combat_kills = kills
    if _combat_hud != null:
        _combat_hud.call("update_objective", _current_wave, _enemies_alive, _combat_kills)


func show_combat_message(message: String, color: Color = Color(1.0, 0.88, 0.48)) -> void:
    if _combat_hud != null:
        _combat_hud.call("show_message", message, color)


func _hero_energy_color() -> Color:
    match Settings.selected_character:
        "saitama": return Color(1.0, 0.56, 0.20)
        "yuji-itadori": return Color(0.92, 0.18, 0.3)
        "meliodas": return Color(0.25, 0.92, 0.5)
        "gabimaru": return Color(1.0, 0.34, 0.16)
        "ichigo": return Color(1.0, 0.38, 0.12)
        "albedo": return Color(0.65, 0.82, 1.0)
        "naruto": return Color(1.0, 0.62, 0.16)
        "sung-jin-woo": return Color(0.48, 0.3, 1.0)
        _: return Color(0.3, 0.78, 1.0)
