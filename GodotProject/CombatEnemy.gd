extends CharacterBody3D
## Lightweight enemy fighter that uses an actual roster GLB and attacks the player.

signal defeated(enemy: Node)

const MOVE_SPEED := 3.15
const GRAVITY := 18.0
const MAX_HEALTH := 115.0

var character_id := ""
var model_path := ""
var faction := "enemy"
var target: CharacterBody3D
var _target_refresh := 0.0
var health := MAX_HEALTH
var _dead := false
var _attack_cooldown := 1.1
var _ranged_cooldown := 2.4
var _animation_player: AnimationPlayer
var _active_animation := ""
var _visual_root: Node3D
var _weapon_pivot: Node3D
var _health_fill: MeshInstance3D
var _display_name := ""
var _skeletons: Array[Skeleton3D] = []
var _bone_rest: Dictionary = {}
var _bone_groups := {"left_arm": [], "right_arm": [], "left_leg": [], "right_leg": [], "left_forearm": [], "right_forearm": []}
var _has_walk_animation := false
var _has_attack_animation := false
var _procedural_time := 0.0
var _attack_pose_time := 0.0

func setup(hero_id: String, glb_path: String, player_target: CharacterBody3D, team: String = "enemy") -> void:
	character_id = hero_id
	model_path = glb_path
	target = player_target
	faction = team
	_display_name = hero_id.replace("-", " ").to_upper()

func _ready() -> void:
	name = ("Ally_" if faction == "ally" else "Enemy_") + character_id
	add_to_group("combat_ally" if faction == "ally" else "combat_enemy")
	collision_layer = 1
	collision_mask = 1
	_add_collision()
	_add_health_display()
	_load_model()

func _add_collision() -> void:
	var collision := CollisionShape3D.new()
	var capsule := CapsuleShape3D.new()
	capsule.radius = 0.36
	capsule.height = 1.78
	collision.shape = capsule
	collision.position.y = 0.89
	add_child(collision)

func _add_health_display() -> void:
	var label := Label3D.new()
	label.name = "EnemyName"
	label.text = _display_name
	label.font_size = 30
	label.pixel_size = 0.006
	label.position.y = 2.35
	label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	label.modulate = Color(1.0, 0.52, 0.46)
	add_child(label)

	var bar_root := Node3D.new()
	bar_root.name = "EnemyHealthBar"
	bar_root.position.y = 2.12
	bar_root.scale = Vector3(0.75, 0.75, 0.75)
	add_child(bar_root)
	var background := MeshInstance3D.new()
	var back_mesh := BoxMesh.new()
	back_mesh.size = Vector3(1.25, 0.10, 0.035)
	background.mesh = back_mesh
	var back_material := StandardMaterial3D.new()
	back_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	back_material.albedo_color = Color(0.08, 0.035, 0.045)
	background.material_override = back_material
	bar_root.add_child(background)

	_health_fill = MeshInstance3D.new()
	_health_fill.name = "HealthFill"
	var fill_mesh := BoxMesh.new()
	fill_mesh.size = Vector3(1.18, 0.065, 0.045)
	_health_fill.mesh = fill_mesh
	var fill_material := StandardMaterial3D.new()
	fill_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	fill_material.albedo_color = Color(1.0, 0.13, 0.19)
	_health_fill.material_override = fill_material
	_health_fill.position.z = 0.025
	bar_root.add_child(_health_fill)

func _load_model() -> void:
	if model_path.is_empty() or not FileAccess.file_exists(model_path):
		push_error("Combat enemy model is missing: " + character_id)
		queue_free()
		return
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	var error := document.append_from_file(ProjectSettings.globalize_path(model_path), state)
	if error != OK:
		push_error("Cannot parse combat enemy GLB %s (code %d)." % [character_id, error])
		queue_free()
		return
	var generated := document.generate_scene(state) as Node3D
	if generated == null:
		push_error("Combat enemy GLB did not create a scene: " + character_id)
		queue_free()
		return
	_visual_root = Node3D.new()
	_visual_root.name = "EnemyVisual"
	add_child(_visual_root)
	_visual_root.add_child(generated)
	_fit_model(generated)
	_find_animation_player(generated)
	_collect_rig(generated)
	_weapon_pivot = CombatWeapon.new()
	_weapon_pivot.setup(character_id)
	_weapon_pivot.name = "EnemyWeapon"
	_weapon_pivot.position = Vector3(0.42, 1.0, -0.22)
	_weapon_pivot.rotation_degrees = Vector3(10, -12, -38)
	add_child(_weapon_pivot)
	_play_animation("idle")

func _fit_model(model: Node3D) -> void:
	var bounds := _model_bounds(model)
	if bounds.size.y <= 0.001:
		return
	var factor := 1.68 / bounds.size.y
	model.scale = Vector3.ONE * factor
	model.position = Vector3(-bounds.position.x - bounds.size.x * 0.5, -bounds.position.y, -bounds.position.z - bounds.size.z * 0.5) * factor

func _model_bounds(root: Node3D) -> AABB:
	var result := AABB()
	var valid := false
	var pending: Array[Node] = [root]
	while not pending.is_empty():
		var node: Node = pending.pop_back()
		if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
			var mesh_node := node as MeshInstance3D
			var relative := root.global_transform.affine_inverse() * mesh_node.global_transform
			var box := mesh_node.get_aabb() * relative
			result = box if not valid else result.merge(box)
			valid = true
		for child in node.get_children():
			pending.append(child)
	return result if valid else AABB()

func _find_animation_player(root: Node) -> void:
	var pending: Array[Node] = [root]
	while not pending.is_empty():
		var node: Node = pending.pop_back()
		if node is AnimationPlayer and _animation_player == null:
			_animation_player = node as AnimationPlayer
		for child in node.get_children():
			pending.append(child)
	if _animation_player != null:
		for animation_name in _animation_player.get_animation_list():
			var lowered := animation_name.to_lower()
			if lowered.contains("walk") or lowered.contains("run"):
				_has_walk_animation = true
			if lowered.contains("attack") or lowered.contains("slash") or lowered.contains("swing") or lowered.contains("punch"):
				_has_attack_animation = true


func _collect_rig(root: Node) -> void:
	var pending: Array[Node] = [root]
	var records: Array[Dictionary] = []
	var min_y := INF
	var max_y := -INF
	var max_x := 0.0
	var max_z := 0.0
	while not pending.is_empty():
		var node: Node = pending.pop_back()
		if node is Skeleton3D:
			var skeleton := node as Skeleton3D
			_skeletons.append(skeleton)
			for index in range(skeleton.get_bone_count()):
				var key := skeleton.get_instance_id() * 100000 + index
				_bone_rest[key] = skeleton.get_bone_pose_rotation(index)
				var bone_name := skeleton.get_bone_name(index).to_lower().replace("-", "_").replace(" ", "_")
				var rest_position := skeleton.get_bone_global_rest(index).origin
				records.append({"skeleton": skeleton, "index": index, "name": bone_name, "position": rest_position})
				min_y = minf(min_y, rest_position.y)
				max_y = maxf(max_y, rest_position.y)
				max_x = maxf(max_x, absf(rest_position.x))
				max_z = maxf(max_z, absf(rest_position.z))
		for child in node.get_children():
			pending.append(child)
	# First use semantic names; otherwise classify generic rigs by their rest-pose shape.
	for record in records:
		var bone_name: String = record.name
		var side := ""
		if bone_name.contains("left") or bone_name.ends_with("_l") or bone_name.begins_with("l_"):
			side = "left_"
		elif bone_name.contains("right") or bone_name.ends_with("_r") or bone_name.begins_with("r_"):
			side = "right_"
		if side.is_empty():
			continue
		var key := "arm" if bone_name.contains("arm") else ("forearm" if bone_name.contains("forearm") else ("leg" if bone_name.contains("leg") or bone_name.contains("thigh") else ""))
		if not key.is_empty():
			_bone_groups[side + key].append([record.skeleton, int(record.index)])
	if not records.is_empty() and _bone_groups["left_arm"].is_empty() and _bone_groups["right_arm"].is_empty():
		var use_x := max_x >= max_z
		var height := maxf(0.001, max_y - min_y)
		var lateral_limit := maxf(max_x, max_z) * 0.12
		for record in records:
			var pos: Vector3 = record.position
			var lateral := pos.x if use_x else pos.z
			if absf(lateral) < lateral_limit:
				continue
			var side := "left_" if lateral < 0.0 else "right_"
			if pos.y >= min_y + height * 0.52:
				_bone_groups[side + "arm"].append([record.skeleton, int(record.index)])
			elif pos.y <= min_y + height * 0.48:
				_bone_groups[side + "leg"].append([record.skeleton, int(record.index)])


func _animate_rig(delta: float, moving: bool) -> void:
	if (_has_walk_animation and (_has_attack_animation or _attack_pose_time <= 0.0)) or _skeletons.is_empty():
		return
	_procedural_time += delta * (8.0 if moving else 2.0)
	var stride := sin(_procedural_time) * (0.62 if moving else 0.025)
	var swing := sin(_procedural_time + PI) * (0.48 if moving else 0.02)
	_apply_bone_group("left_leg", stride)
	_apply_bone_group("right_leg", -stride)
	_apply_bone_group("left_arm", swing)
	_apply_bone_group("right_arm", -swing)
	if _attack_pose_time > 0.0:
		_attack_pose_time = maxf(0.0, _attack_pose_time - delta)
		var punch := sin((1.0 - _attack_pose_time / 0.38) * PI) * 1.6
		_apply_bone_group("right_arm", -punch)
		_apply_bone_group("right_forearm", -punch * 0.6)


func _apply_bone_group(group_name: String, angle: float) -> void:
	for entry in _bone_groups[group_name]:
		var skeleton: Skeleton3D = entry[0]
		var index: int = entry[1]
		var key := skeleton.get_instance_id() * 100000 + index
		var base: Quaternion = _bone_rest.get(key, Quaternion.IDENTITY)
		skeleton.set_bone_pose_rotation(index, base * Quaternion(Vector3.RIGHT, angle))

func _play_animation(wanted: String) -> void:
	if _animation_player == null:
		return
	var aliases := {
		"idle": ["idle", "stand", "breath"],
		"walk": ["walk", "run", "sprint"],
		"attack": ["attack", "slash", "swing", "punch", "strike"],
		"hit": ["hit", "hurt", "damage", "react"],
		"death": ["death", "die", "dead", "knockout"]
	}
	var tokens: Array = aliases.get(wanted, [wanted])
	var chosen := ""
	for animation_name in _animation_player.get_animation_list():
		var lower := animation_name.to_lower()
		for token in tokens:
			if lower.contains(str(token)):
				chosen = animation_name
				break
		if not chosen.is_empty():
			break
	if not chosen.is_empty() and chosen != _active_animation:
		_active_animation = chosen
		_animation_player.play(chosen)
		if wanted == "death":
			var death_clip: Animation = _animation_player.get_animation(chosen)
			death_clip.loop_mode = Animation.LOOP_NONE

func _physics_process(delta: float) -> void:
	if _dead:
		return
	_attack_cooldown = maxf(0.0, _attack_cooldown - delta)
	_ranged_cooldown = maxf(0.0, _ranged_cooldown - delta)
	_target_refresh = maxf(0.0, _target_refresh - delta)
	if _target_refresh <= 0.0 or target == null or not is_instance_valid(target) or (target.has_method("is_combat_defeated") and target.call("is_combat_defeated")):
		target = _find_combat_target()
		_target_refresh = 0.25
	if target == null or not is_instance_valid(target):
		velocity.x = move_toward(velocity.x, 0.0, MOVE_SPEED * delta)
		velocity.z = move_toward(velocity.z, 0.0, MOVE_SPEED * delta)
		_apply_gravity(delta)
		move_and_slide()
		return

	var offset := target.global_position - global_position
	offset.y = 0.0
	var distance := offset.length()
	var direction := offset.normalized() if distance > 0.01 else Vector3.ZERO
	var is_moving := distance > 2.15
	if distance > 5.5 and _ranged_cooldown <= 0.0:
		_fire_energy_bolt(direction)
	if is_moving:
		velocity.x = direction.x * MOVE_SPEED
		velocity.z = direction.z * MOVE_SPEED
		_play_animation("walk")
		velocity.y = maxf(velocity.y, 0.0)
		look_at(global_position + direction, Vector3.UP)
	else:
		velocity.x = move_toward(velocity.x, 0.0, MOVE_SPEED * 5.0 * delta)
		velocity.z = move_toward(velocity.z, 0.0, MOVE_SPEED * 5.0 * delta)
		if _attack_pose_time <= 0.0:
			_play_animation("idle")
		if _attack_cooldown <= 0.0:
			_attack_player(direction)
	_apply_gravity(delta)
	move_and_slide()
	_animate_rig(delta, is_moving)

func _find_combat_target() -> CharacterBody3D:
	var groups: Array[String] = ["combat_enemy"] if faction == "ally" else ["combat_player", "combat_ally"]
	var nearest: CharacterBody3D = null
	var nearest_distance := INF
	for group_name in groups:
		for candidate in get_tree().get_nodes_in_group(group_name):
			if candidate == self or not (candidate is CharacterBody3D):
				continue
			if candidate.has_method("is_combat_defeated") and candidate.call("is_combat_defeated"):
				continue
			var distance := global_position.distance_squared_to((candidate as Node3D).global_position)
			if distance < nearest_distance:
				nearest_distance = distance
				nearest = candidate as CharacterBody3D
	return nearest

func is_combat_defeated() -> bool:
	return _dead

func _apply_gravity(delta: float) -> void:
	if not is_on_floor():
		velocity.y -= GRAVITY * delta
	else:
		velocity.y = -0.12

func _fire_energy_bolt(direction: Vector3) -> void:
	_ranged_cooldown = 3.8
	var bolt := preload("res://CombatProjectile.gd").new() as Area3D
	bolt.call("configure", global_position + Vector3.UP * 1.18 + direction * 0.9, direction, "blue" if faction == "ally" else "red", 8.0, Color(1.0, 0.18, 0.24) if faction == "enemy" else Color(0.25, 0.72, 1.0), self)
	get_parent().add_child(bolt)
	CombatVFX.spawn_impact(get_parent() as Node3D, global_position + Vector3.UP * 1.18 + direction * 0.65, Color(1.0, 0.2, 0.25), 0.4)


func _attack_player(direction: Vector3) -> void:
	_attack_cooldown = 1.45
	_attack_pose_time = 0.38
	_play_animation("attack")
	if _weapon_pivot != null:
		var tween := create_tween()
		tween.tween_property(_weapon_pivot, "rotation:z", deg_to_rad(80.0), 0.18)
		tween.tween_property(_weapon_pivot, "rotation:z", deg_to_rad(-38.0), 0.24)
	CombatVFX.spawn_slash(get_parent() as Node3D, global_position + Vector3.UP * 1.05 + direction * 0.9, direction, Color(1.0, 0.24, 0.22))
	if target.has_method("receive_damage"):
		target.call("receive_damage", 9.0, self)

func receive_damage(amount: float, source: Node = null) -> void:
	if _dead or amount <= 0.0:
		return
	health = maxf(0.0, health - amount)
	if health > 0.0:
		_play_animation("hit")
	_update_health_bar()
	var away := Vector3.FORWARD
	if source is Node3D:
		away = (global_position - (source as Node3D).global_position).normalized()
	CombatVFX.spawn_impact(get_parent() as Node3D, global_position + Vector3.UP * 1.05 + away * 0.35, Color(0.95, 0.35, 0.28), 0.65)
	if health <= 0.0:
		_die()

func _update_health_bar() -> void:
	if _health_fill == null:
		return
	var ratio := clampf(health / MAX_HEALTH, 0.0, 1.0)
	_health_fill.scale.x = ratio
	_health_fill.position.x = -0.44 * (1.0 - ratio)

func _die() -> void:
	if _dead:
		return
	_dead = true
	_play_animation("death")
	remove_from_group("combat_ally" if faction == "ally" else "combat_enemy")
	defeated.emit(self)
	CombatVFX.spawn_impact(get_parent() as Node3D, global_position + Vector3.UP * 1.0, Color(1.0, 0.42, 0.18), 1.4)
	var tween := create_tween()
	# Keep the defeated model visible long enough for its non-looping death clip.
	tween.tween_interval(0.9)
	tween.tween_property(self, "scale", Vector3(0.01, 0.01, 0.01), 0.22)
	tween.tween_callback(Callable(self, "queue_free"))
