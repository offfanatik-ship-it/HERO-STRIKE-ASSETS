extends SceneTree
## Headless integration smoke test for combat components and team projectile routing.

class DummyFighter:
	extends CharacterBody3D
	var health := 100.0
	func receive_damage(amount: float, _source: Node = null) -> void:
		health = maxf(0.0, health - amount)

func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	var director_script := load("res://CombatDirector.gd")
	var director_constants: Dictionary = director_script.get_script_constant_map()
	if int(director_constants.get("ENEMIES_PER_WAVE", 0)) != 5 or int(director_constants.get("ALLIES_PER_TEAM", 0)) != 4:
		push_error("COMBAT_TEAM_SIZE_INVALID: expected five fighters per team")
		quit(1)
		return

	var layout_script := load("res://ControlLayout.gd")
	var layout_defaults: Dictionary = layout_script.get_script_constant_map().get("DEFAULTS", {})
	if not layout_defaults.has("block") or not layout_defaults.has("dodge"):
		push_error("COMBAT_TOUCH_ACTIONS_MISSING: block/dodge layout defaults are required")
		quit(1)
		return

	var required_scripts := [
		"res://PlayerController.gd",
		"res://CombatDirector.gd",
		"res://CombatEnemy.gd",
		"res://CombatProjectile.gd",
		"res://CombatWeapon.gd",
		"res://CombatVFX.gd",
		"res://CombatHUD.gd",
		"res://MapRuntimeLoader.gd"
	]
	for path in required_scripts:
		var script := load(path)
		if script == null:
			push_error("COMBAT_SCRIPT_LOAD_FAILED: " + path)
			quit(1)
			return

	var stage := Node3D.new()
	stage.name = "CombatTestStage"
	root.add_child(stage)

	var weapon := load("res://CombatWeapon.gd").new() as Node3D
	weapon.call("setup", "ichigo")
	stage.add_child(weapon)
	await process_frame
	if weapon.get_child_count() < 4:
		push_error("COMBAT_WEAPON_GEOMETRY_MISSING")
		quit(1)
		return

	var slash := CombatVFX.spawn_slash(stage, Vector3.ZERO, Vector3.FORWARD, Color(0.25, 0.75, 1.0))
	if slash == null or slash.get_child_count() == 0:
		push_error("COMBAT_SLASH_EFFECT_MISSING")
		quit(1)
		return
	var impact := CombatVFX.spawn_impact(stage, Vector3(1, 0, 0), Color(1.0, 0.2, 0.15), 0.8)
	if impact == null or impact.get_child_count() == 0:
		push_error("COMBAT_IMPACT_EFFECT_MISSING")
		quit(1)
		return

	var hud := load("res://CombatHUD.gd").new() as CanvasLayer
	stage.add_child(hud)
	await process_frame
	hud.call("update_health", 75.0, 100.0)
	hud.call("update_objective", 2, 4, 6)
	hud.call("show_message", "COMBAT TEST", Color(0.4, 0.9, 1.0))

	var projectile := load("res://CombatProjectile.gd").new() as Area3D
	projectile.call("configure", Vector3(0, 1, 0), Vector3.FORWARD, "blue", 20.0, Color(0.25, 0.75, 1.0), null)
	stage.add_child(projectile)
	await physics_frame
	if not is_instance_valid(projectile) or projectile.get_node_or_null("EnergyCore") == null:
		push_error("COMBAT_PROJECTILE_VISUAL_MISSING")
		quit(1)
		return

	var player_fighter := DummyFighter.new()
	player_fighter.add_to_group("combat_player")
	stage.add_child(player_fighter)
	var ally_fighter := DummyFighter.new()
	ally_fighter.add_to_group("combat_ally")
	stage.add_child(ally_fighter)
	var enemy_fighter := DummyFighter.new()
	enemy_fighter.add_to_group("combat_enemy")
	stage.add_child(enemy_fighter)
	await process_frame

	var blue_projectile := load("res://CombatProjectile.gd").new() as Area3D
	blue_projectile.call("configure", Vector3.ZERO, Vector3.FORWARD, "blue", 12.0, Color(0.2, 0.7, 1.0), player_fighter)
	stage.add_child(blue_projectile)
	await process_frame
	blue_projectile.call("_on_body_entered", ally_fighter)
	if not is_equal_approx(ally_fighter.health, 100.0):
		push_error("BLUE_PROJECTILE_DAMAGED_ALLY")
		quit(1)
		return
	blue_projectile.call("_on_body_entered", enemy_fighter)
	if not is_equal_approx(enemy_fighter.health, 88.0):
		push_error("BLUE_PROJECTILE_DID_NOT_DAMAGE_ENEMY")
		quit(1)
		return

	var red_projectile := load("res://CombatProjectile.gd").new() as Area3D
	red_projectile.call("configure", Vector3.ZERO, Vector3.FORWARD, "red", 9.0, Color(1.0, 0.2, 0.2), enemy_fighter)
	stage.add_child(red_projectile)
	await process_frame
	red_projectile.call("_on_body_entered", ally_fighter)
	if not is_equal_approx(ally_fighter.health, 91.0):
		push_error("RED_PROJECTILE_DID_NOT_DAMAGE_ALLY")
		quit(1)
		return

	print("COMBAT_SMOKE_OK: scripts, weapon/VFX, HUD, 5v5 team sizing, touch block/dodge config and opposing-team projectile routing.")
	stage.queue_free()
	await process_frame
	quit(0)
