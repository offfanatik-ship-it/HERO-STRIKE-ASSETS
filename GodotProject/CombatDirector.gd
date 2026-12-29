extends Node3D
## Five-versus-five combat director with four persistent allied roster fighters.

const ENEMIES_PER_WAVE := 5
const ALLIES_PER_TEAM := 4
const MAX_WAVES := 3
const ROSTER := ["saitama", "yuji-itadori", "meliodas", "gabimaru", "ichigo", "albedo", "naruto", "sung-jin-woo"]
const SPAWN_ANGLES := [18.0, 90.0, 162.0, 234.0, 306.0]

var player: CharacterBody3D
var current_wave := 0
var active_enemies := 0
var total_kills := 0
var _spawning := false
var _allies_spawned := false
var _spawned_ally_ids: Array[String] = []
var active_allies := 0

func setup(player_node: CharacterBody3D) -> void:
	player = player_node

func _ready() -> void:
	name = "CombatDirector"
	call_deferred("_start_battle")

func _start_battle() -> void:
	await get_tree().create_timer(1.2).timeout
	if not is_instance_valid(player):
		return
	_spawn_next_wave()

func _spawn_next_wave() -> void:
	if _spawning or current_wave >= MAX_WAVES or not is_instance_valid(player):
		return
	_spawning = true
	current_wave += 1
	if player.has_method("update_battle_status"):
		player.call("update_battle_status", current_wave, 0, total_kills)
	if player.has_method("show_combat_message"):
		player.call("show_combat_message", "ВОЛНА %d  •  ПРИГОТОВЬСЯ" % current_wave, Color(1.0, 0.78, 0.28))

	if not _allies_spawned:
		await _spawn_allied_fighters()
		if not _allies_spawned:
			_spawning = false
			push_error("Cannot start 5v5 battle: all four allied fighters did not load.")
			if player.has_method("show_combat_message"):
				player.call("show_combat_message", "НЕ УДАЛОСЬ ЗАГРУЗИТЬ СОЮЗНИКОВ", Color(1.0, 0.25, 0.2))
			return

	var candidates: Array[String] = []
	for hero_id in ROSTER:
		if hero_id != Settings.selected_character:
			candidates.append(hero_id)
	var active_ids: Array[String] = []
	var rotation_index: int = (current_wave + 2) % maxi(1, candidates.size()) # overlap allies so all seven non-player roster members appear in the opening 5v5
	for index in range(ENEMIES_PER_WAVE):
		active_ids.append(candidates[(index + rotation_index) % candidates.size()])

	active_enemies = 0
	for index in range(active_ids.size()):
		if not is_instance_valid(player):
			break
		var hero_id := active_ids[index]
		var model_path: String = await CloudCharacterService.ensure_character(hero_id)
		if model_path.is_empty():
			push_error("Combat wave cannot load enemy model: " + hero_id)
			continue
		var enemy := preload("res://CombatEnemy.gd").new() as CharacterBody3D
		enemy.call("setup", hero_id, model_path, player)
		add_child(enemy)
		enemy.global_position = _find_spawn_position(index)
		enemy.connect("defeated", _on_enemy_defeated)
		active_enemies += 1
		await get_tree().process_frame

	_spawning = false
	if player.has_method("update_battle_status"):
		player.call("update_battle_status", current_wave, active_enemies, total_kills)
	if active_enemies <= 0:
		if player.has_method("show_combat_message"):
			player.call("show_combat_message", "ПРОТИВНИКИ НЕ ЗАГРУЗИЛИСЬ", Color(1.0, 0.25, 0.2))

	# Five opponents face the player team; allies persist across waves.

func _spawn_allied_fighters() -> void:
	if not is_instance_valid(player):
		return
	var ally_candidates: Array[String] = []
	for hero_id in ROSTER:
		if hero_id != Settings.selected_character:
			ally_candidates.append(hero_id)
	active_allies = get_tree().get_nodes_in_group("combat_ally").size()
	for index in range(mini(ALLIES_PER_TEAM, ally_candidates.size())):
		var hero_id := ally_candidates[index]
		if _spawned_ally_ids.has(hero_id):
			continue
		var model_path: String = await CloudCharacterService.ensure_character(hero_id)
		if model_path.is_empty():
			push_error("Combat ally model is unavailable: " + hero_id)
			continue
		var ally := preload("res://CombatEnemy.gd").new() as CharacterBody3D
		ally.call("setup", hero_id, model_path, player, "ally")
		add_child(ally)
		ally.global_position = _find_ally_spawn_position(index)
		ally.connect("defeated", _on_ally_defeated)
		_spawned_ally_ids.append(hero_id)
		active_allies += 1
		await get_tree().process_frame
	_allies_spawned = _spawned_ally_ids.size() == ALLIES_PER_TEAM
	if player.has_method("show_combat_message"):
		player.call("show_combat_message", "СОЮЗНИКИ: %d  •  ПРОТИВНИКИ: %d" % [active_allies + 1, ENEMIES_PER_WAVE], Color(0.35, 0.85, 1.0))

func _find_ally_spawn_position(index: int) -> Vector3:
	var angle := deg_to_rad(float(index) * 90.0 + 45.0)
	var offset := Vector3(cos(angle), 0.0, sin(angle)) * 3.8
	var desired := player.global_position + offset
	var query := PhysicsRayQueryParameters3D.create(desired + Vector3.UP * 28.0, desired - Vector3.UP * 100.0)
	query.exclude = [player.get_rid()]
	query.collide_with_areas = false
	query.collide_with_bodies = true
	var hit := get_world_3d().direct_space_state.intersect_ray(query)
	if not hit.is_empty():
		return hit.position + Vector3.UP * 0.12
	return Vector3(desired.x, player.global_position.y, desired.z)

func _on_ally_defeated(_ally: Node) -> void:
	active_allies = maxi(0, active_allies - 1)
	if is_instance_valid(player) and player.has_method("show_combat_message"):
		player.call("show_combat_message", "СОЮЗНИК ПОВЕРЖЕН  •  ОСТАЛОСЬ: %d" % active_allies, Color(1.0, 0.62, 0.28))

func _find_spawn_position(index: int) -> Vector3:
	var angle := deg_to_rad(SPAWN_ANGLES[index % SPAWN_ANGLES.size()])
	var offset := Vector3(cos(angle), 0.0, sin(angle)) * (10.0 + float(index % 2) * 2.0)
	var desired := player.global_position + offset
	var query := PhysicsRayQueryParameters3D.create(desired + Vector3.UP * 28.0, desired - Vector3.UP * 100.0)
	query.exclude = [player.get_rid()]
	query.collide_with_areas = false
	query.collide_with_bodies = true
	var hit := get_world_3d().direct_space_state.intersect_ray(query)
	if not hit.is_empty():
		return hit.position + Vector3.UP * 0.12
	return Vector3(desired.x, player.global_position.y, desired.z)

func _on_enemy_defeated(_enemy: Node) -> void:
	active_enemies = maxi(0, active_enemies - 1)
	total_kills += 1
	if is_instance_valid(player):
		if player.has_method("register_combat_kill"):
			player.call("register_combat_kill")
		if player.has_method("update_battle_status"):
			player.call("update_battle_status", current_wave, active_enemies, total_kills)
	if active_enemies == 0 and not _spawning:
		if current_wave >= MAX_WAVES:
			if is_instance_valid(player) and player.has_method("show_combat_message"):
				player.call("show_combat_message", "ПОБЕДА! ВСЕ ВОЛНЫ ПРОЙДЕНЫ", Color(1.0, 0.84, 0.28))
		else:
			_continue_after_break()

func _continue_after_break() -> void:
	await get_tree().create_timer(3.0).timeout
	_spawn_next_wave()
