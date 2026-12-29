extends SceneTree
## Headless integration smoke test for the new runtime combat components.

func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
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

	print("COMBAT_SMOKE_OK: scripts, weapon meshes, slash/impact effects, HUD and energy projectile.")
	stage.queue_free()
	await process_frame
	quit(0)
