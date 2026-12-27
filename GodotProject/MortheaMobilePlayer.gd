extends Node
## Attaches mobile FPS controls to the original Morthéa scene after its collision geometry is ready.

const SPAWN_CANDIDATES: Array[Vector3] = [
	Vector3(0, 0, 0), Vector3(5, 0, 0), Vector3(-5, 0, 0),
	Vector3(0, 0, 5), Vector3(0, 0, -5), Vector3(8, 0, 8),
	Vector3(-8, 0, 8), Vector3(8, 0, -8), Vector3(-8, 0, -8),
	Vector3(12, 0, 0), Vector3(-12, 0, 0), Vector3(0, 0, 12), Vector3(0, 0, -12)
]

func install(scene: Node3D) -> bool:
	if scene == null:
		push_error("MORTHEA_PLAYER_SETUP: scene is null")
		return false
	var old_camera := scene.get_node_or_null("CameraLibre") as Camera3D
	if old_camera != null:
		old_camera.current = false
		old_camera.set_process(false)
		old_camera.set_process_input(false)
		old_camera.set_process_unhandled_input(false)
	# CollisionsVille creates the terrain and prop colliders in _ready().
	for frame in range(8):
		await get_tree().process_frame
	var spawn_position := _find_ground_spawn(scene)
	if spawn_position == Vector3.INF:
		push_error("MORTHEA_PLAYER_SETUP: no walkable terrain spawn found")
		return false
	var marker := Marker3D.new()
	marker.name = "PlayerSpawn"
	marker.position = spawn_position
	scene.add_child(marker)
	var player := preload("res://PlayerController.gd").new() as CharacterBody3D
	player.name = "Player"
	player.position = spawn_position
	scene.add_child(player)
	await get_tree().physics_frame
	await get_tree().physics_frame
	# CharacterBody3D resolves its capsule against the terrain during physics.
	# Store the settled body origin as the canonical spawn marker, not the pre-physics ray point.
	marker.global_position = player.global_position
	spawn_position = player.global_position
	var camera := player.get_node_or_null("CameraPivot/PlayerCamera") as Camera3D
	if camera == null or not camera.current:
		push_error("MORTHEA_PLAYER_SETUP: player camera did not become active")
		player.queue_free()
		marker.queue_free()
		return false
	scene.set_meta("mobile_player_controls_installed", true)
	scene.set_meta("player_spawn_position", player.global_position)
	print("MORTHEA_PLAYER_SETUP_OK: spawn=", spawn_position, " camera=", camera.name)
	return true

func _find_ground_spawn(scene: Node3D) -> Vector3:
	var world := scene.get_world_3d()
	if world == null:
		return Vector3.INF
	var space := world.direct_space_state
	for candidate in SPAWN_CANDIDATES:
		var origin := Vector3(candidate.x, 100.0, candidate.z)
		var query := PhysicsRayQueryParameters3D.create(origin, Vector3(candidate.x, -30.0, candidate.z))
		query.collide_with_areas = false
		var hit := space.intersect_ray(query)
		if hit.is_empty():
			continue
		var collider: Object = hit.get("collider")
		if collider == null or not (collider is CollisionObject3D):
			continue
		var collider_name := str((collider as Node).name)
		if not collider_name.contains("Map_Terrain"):
			continue
		var normal: Vector3 = hit.get("normal", Vector3.UP)
		if normal.y < 0.75:
			continue
		var point: Vector3 = hit.get("position", Vector3.ZERO)
		return point + Vector3.UP * 0.12
	return Vector3.INF
