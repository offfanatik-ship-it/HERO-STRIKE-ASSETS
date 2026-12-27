extends SceneTree

func _initialize() -> void:
	call_deferred("_run_runtime_map_test")

func _run_runtime_map_test() -> void:
	var loader := preload("res://MapRuntimeLoader.gd").new()
	root.add_child(loader)
	var map_root: Node3D = await loader.build_map("/tmp/widestreet-stage2")
	if map_root == null:
		push_error("RUNTIME_MAP_LOAD_FAILED: " + loader.last_error)
		quit(1)
		return
	root.add_child(map_root)
	await process_frame
	var mesh_instances := 0
	var collision_shapes := 0
	var active_cameras := 0
	var directional_lights := 0
	var source_markers := 0
	var external_markers := 0
	var lod_mesh_instances := 0
	var player_spawn_markers := 0
	var stack: Array[Node] = [map_root]
	while not stack.is_empty():
		var current: Node = stack.pop_back()
		if current is MeshInstance3D:
			mesh_instances += 1
		if current is Camera3D and (current as Camera3D).current:
			active_cameras += 1
		if current is DirectionalLight3D:
			directional_lights += 1
		if current is Marker3D and str(current.name).begins_with("Source_"):
			source_markers += 1
		if current is Marker3D and str(current.name).begins_with("ExternalDependency_"):
			external_markers += 1
		if current is Marker3D and str(current.name) == "PlayerSpawn":
			player_spawn_markers += 1
		if current is GeometryInstance3D and (current as GeometryInstance3D).visibility_range_begin > 0.0:
			lod_mesh_instances += 1
		if current is CollisionShape3D and current.get_parent().name != "Player":
			collision_shapes += 1
			if current.shape == null:
				push_error("RUNTIME_MAP_NULL_COLLISION_SHAPE")
				quit(1)
				return
		for child in current.get_children():
			stack.append(child)
	print("RUNTIME_MAP_PLACEMENTS=", map_root.get_child_count())
	print("RUNTIME_MAP_MESH_INSTANCES=", mesh_instances)
	print("RUNTIME_MAP_COLLISION_SHAPES=", collision_shapes)
	print("RUNTIME_MAP_ACTIVE_CAMERAS=", active_cameras)
	print("RUNTIME_MAP_DIRECTIONAL_LIGHTS=", directional_lights)
	print("RUNTIME_MAP_SOURCE_MARKERS=", source_markers)
	print("RUNTIME_MAP_EXTERNAL_MARKERS=", external_markers)
	print("RUNTIME_MAP_PLAYER_SPAWN_MARKERS=", player_spawn_markers)
	print("RUNTIME_MAP_RESOLVED_EXTERNAL_DEPENDENCIES=", map_root.get_meta("resolved_external_dependency_count", 0))
	print("RUNTIME_MAP_UNRESOLVED_EXTERNAL_DEPENDENCIES=", map_root.get_meta("missing_external_dependencies", []).size())
	print("RUNTIME_MAP_LOD_INSTANCES=", lod_mesh_instances)
	if active_cameras != 1 or directional_lights < 1 or player_spawn_markers != 1 or int(map_root.get_meta("player_spawn_count", 0)) != 1:
		push_error("RUNTIME_MAP_CAMERA_LIGHT_OR_SPAWN_VALIDATION_FAILED")
		quit(1)
		return
	if active_cameras != 1 or directional_lights < 1:
		push_error("RUNTIME_MAP_CAMERA_LIGHT_VALIDATION_FAILED")
		quit(1)
		return
	if source_markers != int(map_root.get_meta("source_marker_count", -1)) or int(map_root.get_meta("source_marker_warnings", -1)) != 0:
		push_error("RUNTIME_MAP_SOURCE_MARKER_VALIDATION_FAILED")
		quit(1)
		return
	if int(map_root.get_meta("source_placement_count", 0)) <= 0 or int(map_root.get_meta("source_component_count", 0)) <= 0:
		push_error("RUNTIME_MAP_SOURCE_METADATA_MISSING")
		quit(1)
		return
	if external_markers != int(map_root.get_meta("external_dependency_marker_count", -1)) or int(map_root.get_meta("external_dependency_marker_warnings", -1)) != 0:
		push_error("RUNTIME_MAP_EXTERNAL_MARKER_VALIDATION_FAILED")
		quit(1)
		return
	if lod_mesh_instances != int(map_root.get_meta("lod_placement_count", -1)) or lod_mesh_instances <= 0:
		push_error("RUNTIME_MAP_LOD_VALIDATION_FAILED")
		quit(1)
		return
	if external_markers != int(map_root.get_meta("external_dependency_count", 0)) or int(map_root.get_meta("resolved_external_dependency_count", 0)) != external_markers or map_root.get_meta("missing_external_dependencies", []).size() != 0:
		push_error("RUNTIME_MAP_EXTERNAL_DEPENDENCY_COUNT_MISMATCH")
		quit(1)
		return
	var required_model_placements := int(map_root.get_meta("model_placement_count", 0))
	var expected_collision_shapes := int(map_root.get_meta("static_collision_shapes", -1))
	if required_model_placements <= 0 or mesh_instances < required_model_placements:
		push_error("RUNTIME_MAP_MESH_INSTANCE_VALIDATION_FAILED")
		quit(1)
		return
	var expected_total_collisions := int(map_root.get_meta("voxbox_chunk_count", 0)) + int(map_root.get_meta("external_fallback_collision_shapes", 0))
	if collision_shapes != expected_total_collisions or collision_shapes != expected_collision_shapes or collision_shapes < int(map_root.get_meta("voxbox_chunk_count", 0)):
		push_error("RUNTIME_MAP_COLLISION_VALIDATION_FAILED")
		quit(1)
		return
	print("RUNTIME_MAP_MISSING_EXTERNAL_DEPENDENCIES=", map_root.get_meta("missing_external_dependencies", []).size())
	print("RUNTIME_MAP_LOAD_PASS")
	root.remove_child(map_root)
	map_root.free()
	root.remove_child(loader)
	loader.free()
	await process_frame
	quit(0)
