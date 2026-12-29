extends Node
## Loads downloaded GLB meshes from user:// using Godot's runtime GLTFDocument API.

signal progress(completed: int, total: int)
var last_error := ""

func _add_collision_shapes(node: Node, parent_transform: Transform3D, collision_body: StaticBody3D, shape_cache: Dictionary) -> int:
	var accumulated := parent_transform
	if node is Node3D:
		accumulated = parent_transform * (node as Node3D).transform
	var added := 0
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		var mesh := (node as MeshInstance3D).mesh
		var cache_key := mesh.get_instance_id()
		if not shape_cache.has(cache_key):
			var generated_shape := mesh.create_trimesh_shape()
			if generated_shape != null:
				shape_cache[cache_key] = generated_shape
		if shape_cache.has(cache_key):
			var collision := CollisionShape3D.new()
			collision.shape = shape_cache[cache_key]
			collision.transform = accumulated
			collision_body.add_child(collision)
			added += 1
	for child in node.get_children():
		added += _add_collision_shapes(child, accumulated, collision_body, shape_cache)
	return added

func _set_visibility_range(node: Node, begin_distance: float, end_distance: float, margin: float) -> void:
	if node is GeometryInstance3D:
		var geometry := node as GeometryInstance3D
		geometry.visibility_range_begin = begin_distance
		geometry.visibility_range_end = end_distance
		geometry.visibility_range_begin_margin = margin
		geometry.visibility_range_end_margin = margin
		geometry.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_DISABLED
	for child in node.get_children():
		_set_visibility_range(child, begin_distance, end_distance, margin)


func _prop_material(color: Color, roughness: float = 0.82, metallic: float = 0.0) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.albedo_color = color
	material.roughness = roughness
	material.metallic = metallic
	return material

func _add_box_prop(parent: Node3D, node_name: String, size: Vector3, offset: Vector3, material: Material) -> void:
	var body := StaticBody3D.new()
	body.name = node_name
	body.position = offset
	var mesh_instance := MeshInstance3D.new()
	var mesh := BoxMesh.new()
	mesh.size = size
	mesh_instance.mesh = mesh
	mesh_instance.material_override = material
	body.add_child(mesh_instance)
	var collision := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = size
	collision.shape = shape
	body.add_child(collision)
	parent.add_child(body)

func _add_cylinder_prop(parent: Node3D, node_name: String, radius: float, height: float, offset: Vector3, material: Material) -> void:
	var body := StaticBody3D.new()
	body.name = node_name
	body.position = offset
	var mesh_instance := MeshInstance3D.new()
	var mesh := CylinderMesh.new()
	mesh.top_radius = radius
	mesh.bottom_radius = radius
	mesh.height = height
	mesh.radial_segments = 12
	mesh_instance.mesh = mesh
	mesh_instance.material_override = material
	body.add_child(mesh_instance)
	var collision := CollisionShape3D.new()
	var shape := CylinderShape3D.new()
	shape.radius = radius
	shape.height = height
	collision.shape = shape
	body.add_child(collision)
	parent.add_child(body)

func _count_collision_shapes(node: Node) -> int:
	var count := 1 if node is CollisionShape3D else 0
	for child in node.get_children():
		count += _count_collision_shapes(child)
	return count

func _build_external_fallback(parent: Node3D, asset_ref: String) -> String:
	var ref := asset_ref.to_lower()
	var wood := _prop_material(Color(0.25, 0.13, 0.075))
	var dark_wood := _prop_material(Color(0.105, 0.065, 0.04))
	var fabric := _prop_material(Color(0.34, 0.29, 0.22))
	var fabric_light := _prop_material(Color(0.58, 0.49, 0.36))
	var metal := _prop_material(Color(0.12, 0.14, 0.16), 0.42, 0.72)
	var shade := _prop_material(Color(0.16, 0.18, 0.19), 0.5, 0.45)
	if ref.contains("bedroom_oldie_set"):
		# Original-style low-poly bedroom set: timber bed, mattress, pillows and nightstands.
		var mattress := _prop_material(Color(0.68, 0.64, 0.55))
		var linen := _prop_material(Color(0.78, 0.75, 0.67))
		_add_box_prop(parent, "Bed_Frame", Vector3(1.75, 0.22, 2.05), Vector3(0, 0.42, 0), wood)
		_add_box_prop(parent, "Mattress", Vector3(1.62, 0.22, 1.9), Vector3(0, 0.63, -0.02), mattress)
		_add_box_prop(parent, "Bed_Headboard", Vector3(1.8, 0.95, 0.12), Vector3(0, 0.88, -0.98), dark_wood)
		_add_box_prop(parent, "Pillow_Left", Vector3(0.62, 0.13, 0.38), Vector3(-0.43, 0.79, -0.63), linen)
		_add_box_prop(parent, "Pillow_Right", Vector3(0.62, 0.13, 0.38), Vector3(0.43, 0.79, -0.63), linen)
		for side in [-1.0, 1.0]:
			_add_box_prop(parent, "Nightstand_%s" % str(side), Vector3(0.48, 0.62, 0.48), Vector3(side * 1.18, 0.31, -0.68), wood)
			_add_box_prop(parent, "Nightstand_Top_%s" % str(side), Vector3(0.54, 0.07, 0.54), Vector3(side * 1.18, 0.66, -0.68), dark_wood)
		return "procedural_bedroom_furniture"
	if ref.contains("livingroom_oldie_set"):
		# Sofa, cushions, coffee table and a compact media cabinet.
		var sofa_fabric := _prop_material(Color(0.28, 0.24, 0.19))
		var cushion := _prop_material(Color(0.46, 0.39, 0.29))
		_add_box_prop(parent, "Sofa_Base", Vector3(2.15, 0.42, 0.88), Vector3(0, 0.36, 0), sofa_fabric)
		_add_box_prop(parent, "Sofa_Back", Vector3(2.15, 0.82, 0.2), Vector3(0, 0.91, -0.34), sofa_fabric)
		_add_box_prop(parent, "Sofa_Arm_Left", Vector3(0.22, 0.72, 0.88), Vector3(-0.97, 0.72, 0), wood)
		_add_box_prop(parent, "Sofa_Arm_Right", Vector3(0.22, 0.72, 0.88), Vector3(0.97, 0.72, 0), wood)
		for side in [-1.0, 0.0, 1.0]:
			_add_box_prop(parent, "Sofa_Cushion_%s" % str(side), Vector3(0.62, 0.14, 0.65), Vector3(side * 0.62, 0.66, 0.02), cushion)
		_add_box_prop(parent, "Coffee_Table_Top", Vector3(1.15, 0.12, 0.68), Vector3(0, 0.48, 1.05), wood)
		for x in [-0.46, 0.46]:
			for z in [0.82, 1.28]:
				_add_box_prop(parent, "Coffee_Table_Leg", Vector3(0.08, 0.42, 0.08), Vector3(x, 0.21, z), dark_wood)
		_add_box_prop(parent, "Media_Cabinet", Vector3(1.55, 0.62, 0.42), Vector3(0, 0.31, -1.35), dark_wood)
		_add_box_prop(parent, "Media_Cabinet_Top", Vector3(1.62, 0.08, 0.48), Vector3(0, 0.66, -1.35), wood)
		return "procedural_livingroom_furniture"
	if ref.contains("floor_lamp_parking_lot_single"):
		# Industrial outdoor lamp with steel pole, wide base, housing and warm emissive lens.
		var base_mat := _prop_material(Color(0.075, 0.085, 0.09), 0.48, 0.8)
		var pole_mat := _prop_material(Color(0.19, 0.21, 0.22), 0.4, 0.78)
		var lens := StandardMaterial3D.new()
		lens.albedo_color = Color(1.0, 0.78, 0.42)
		lens.emission_enabled = true
		lens.emission = Color(1.0, 0.62, 0.22)
		lens.emission_energy_multiplier = 1.8
		_add_cylinder_prop(parent, "Lamp_Base", 0.24, 0.12, Vector3(0, 0.06, 0), base_mat)
		_add_cylinder_prop(parent, "Lamp_Pole", 0.065, 4.8, Vector3(0, 2.46, 0), pole_mat)
		_add_box_prop(parent, "Lamp_Arm", Vector3(0.85, 0.07, 0.08), Vector3(0.36, 4.78, 0), pole_mat)
		_add_box_prop(parent, "Lamp_Housing", Vector3(0.62, 0.16, 0.34), Vector3(0.68, 4.68, 0), base_mat)
		_add_box_prop(parent, "Lamp_Lens", Vector3(0.48, 0.025, 0.24), Vector3(0.68, 4.585, 0), lens)
		var light := OmniLight3D.new()
		light.name = "Lamp_Warm_Light"
		light.position = Vector3(0.68, 4.48, 0)
		light.light_color = Color(1.0, 0.76, 0.48)
		light.light_energy = 1.1
		light.omni_range = 10.0
		parent.add_child(light)
		return "procedural_parking_lamp"
	return ""

func build_map(map_directory: String) -> Node3D:
	last_error = ""
	var map_json_path := map_directory.path_join("map.json")
	if not FileAccess.file_exists(map_json_path):
		last_error = "В пакете карты отсутствует map.json."
		return null
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(map_json_path))
	if not parsed is Dictionary or str(parsed.get("format", "")) != "hero-strike-runtime-map-v1":
		last_error = "Формат runtime-карты не поддерживается."
		return null
	var mesh_files: Variant = parsed.get("mesh_files", {})
	var placements: Variant = parsed.get("placements", []).duplicate(true)
	var external_model_placements: Variant = parsed.get("external_model_placements", [])
	if external_model_placements is Array:
		placements.append_array(external_model_placements)
	var boxes: Variant = parsed.get("boxes", [])
	var voxbox_chunk_ids: Variant = parsed.get("voxbox_chunk_mesh_ids", [])
	var source_placements: Variant = parsed.get("source_placements", [])
	var source_components: Variant = parsed.get("source_components", [])
	var external_dependency_records: Variant = parsed.get("external_dependency_records", [])
	if not mesh_files is Dictionary or not placements is Array or mesh_files.is_empty() or placements.is_empty():
		last_error = "В пакете карты нет моделей или размещений объектов."
		return null
	if not boxes is Array or not voxbox_chunk_ids is Array or not source_placements is Array or not source_components is Array or not external_dependency_records is Array:
		last_error = "Некорректные исходные данные компонентов карты."
		return null

	var mesh_cache: Dictionary = {}
	# Load only meshes required by the active profile. LOW loads simplified LOD
	# meshes instead of their full-detail counterparts to reduce RAM and GPU load.
	var required_mesh_ids: Dictionary = {}
	for placement in placements:
		if not placement is Dictionary:
			continue
		var base_id := str(placement.get("mesh_id", ""))
		var lod_id := str(placement.get("lod_mesh_id", ""))
		if Settings.quality == Settings.QUALITY_LOW and not lod_id.is_empty():
			required_mesh_ids[lod_id] = true
		else:
			required_mesh_ids[base_id] = true
			if Settings.quality == Settings.QUALITY_MEDIUM and not lod_id.is_empty():
				required_mesh_ids[lod_id] = true
	for chunk_id in voxbox_chunk_ids:
		required_mesh_ids[str(chunk_id)] = true
	var combined_voxbox_id := str(parsed.get("voxbox_mesh_id", ""))
	if not combined_voxbox_id.is_empty():
		required_mesh_ids[combined_voxbox_id] = true
	for dependency in external_dependency_records:
		if dependency is Dictionary:
			var replacement_id := str(dependency.get("replacement_mesh_id", ""))
			if not replacement_id.is_empty():
				required_mesh_ids[replacement_id] = true
	var mesh_ids: Array = required_mesh_ids.keys()
	mesh_ids.sort()
	for index in range(mesh_ids.size()):
		var mesh_id := str(mesh_ids[index])
		var relative_path := str(mesh_files[mesh_id])
		if relative_path.begins_with("/") or relative_path.contains("..") or relative_path.contains("\\"):
			last_error = "В map.json обнаружен небезопасный путь модели: " + relative_path
			return null
		var glb_path := map_directory.path_join(relative_path)
		if not FileAccess.file_exists(glb_path):
			last_error = "Не найден GLB-файл модели: " + relative_path
			return null
		var document := GLTFDocument.new()
		var state := GLTFState.new()
		var parse_error: Error = document.append_from_file(glb_path, state)
		if parse_error != OK:
			last_error = "Godot не смог разобрать GLB %s (код %d)." % [relative_path, parse_error]
			return null
		var source_scene := document.generate_scene(state)
		if source_scene == null:
			last_error = "Godot не смог создать сцену из GLB: " + relative_path
			return null
		mesh_cache[mesh_id] = source_scene
		progress.emit(index + 1, mesh_ids.size())
		if index % 4 == 3:
			await get_tree().process_frame

	var map_root := Node3D.new()
	map_root.name = str(parsed.get("title", "Widestreet")).replace(" ", "_")
	map_root.set_meta("map_id", str(parsed.get("id", "")))
	map_root.set_meta("missing_external_dependencies", parsed.get("missing_external_dependencies", []))
	map_root.set_meta("resolved_external_dependency_count", int(parsed.get("resolved_external_dependency_count", external_model_placements.size())))
	map_root.set_meta("voxbox_holes", parsed.get("holes", []))
	map_root.set_meta("voxbox_chunk_count", voxbox_chunk_ids.size())
	map_root.set_meta("unsupported_voxboxes", parsed.get("unsupported_voxboxes", []))
	map_root.set_meta("source_placements", source_placements)
	map_root.set_meta("source_components", source_components)
	map_root.set_meta("source_placement_count", source_placements.size())
	map_root.set_meta("source_component_count", source_components.size())
	map_root.set_meta("source_placement_kind_counts", parsed.get("source_placement_kind_counts", {}))
	map_root.set_meta("source_marker_count", 0)
	map_root.set_meta("source_marker_warnings", 0)
	map_root.set_meta("external_dependency_records", external_dependency_records)
	map_root.set_meta("external_dependency_count", external_dependency_records.size())
	map_root.set_meta("external_dependency_marker_count", 0)
	map_root.set_meta("external_dependency_marker_warnings", 0)
	map_root.set_meta("static_collision_shapes", 0)
	map_root.set_meta("model_placement_count", placements.size())
	map_root.set_meta("lod_placement_count", 0)
	map_root.set_meta("lod_distance_m", float(parsed.get("lod_distance_m", 100.0)))
	var placement_positions: Array[Vector3] = []
	var collision_body := StaticBody3D.new()
	collision_body.name = "Widestreet_Static_Collision"
	map_root.add_child(collision_body)
	var collision_shape_cache: Dictionary = {}
	var collision_shape_count := 0
	for index in range(placements.size()):
		var placement: Variant = placements[index]
		if not placement is Dictionary:
			last_error = "Некорректная запись размещения №%d." % index
			map_root.free()
			return null
		var mesh_id := str(placement.get("mesh_id", ""))
		if not mesh_cache.has(mesh_id):
			last_error = "Размещение ссылается на отсутствующую модель: " + mesh_id
			map_root.free()
			return null
		var position_data: Array = placement.get("position", [])
		var rotation_data: Array = placement.get("rotation_xyzw", [])
		if position_data.size() != 3 or rotation_data.size() != 4:
			last_error = "Неверная трансформация объекта: " + str(placement.get("name", index))
			map_root.free()
			return null
		var lod_mesh_id := str(placement.get("lod_mesh_id", ""))
		var use_low_lod := Settings.quality == Settings.QUALITY_LOW and not lod_mesh_id.is_empty()
		var selected_mesh_id := lod_mesh_id if use_low_lod else mesh_id
		if not mesh_cache.has(selected_mesh_id):
			last_error = "Не загружена модель профиля качества: " + selected_mesh_id
			map_root.free()
			return null
		var instance := (mesh_cache[selected_mesh_id] as Node3D).duplicate() as Node3D
		instance.name = str(placement.get("name", "Object_%d" % index))
		instance.position = Vector3(float(position_data[0]), float(position_data[1]), float(position_data[2]))
		instance.quaternion = Quaternion(float(rotation_data[0]), float(rotation_data[1]), float(rotation_data[2]), float(rotation_data[3])).normalized()
		var object_scale := float(placement.get("scale", 1.0))
		instance.scale = Vector3.ONE * object_scale
		if Settings.quality == Settings.QUALITY_MEDIUM and not lod_mesh_id.is_empty():
			if not mesh_cache.has(lod_mesh_id):
				last_error = "Не загружена LOD-модель: " + lod_mesh_id
				map_root.free()
				return null
			var lod_distance := float(placement.get("lod_distance_m", parsed.get("lod_distance_m", 100.0))) * 0.8
			_set_visibility_range(instance, 0.0, lod_distance, 8.0)
			map_root.add_child(instance)
			var lod_instance := (mesh_cache[lod_mesh_id] as Node3D).duplicate() as Node3D
			lod_instance.name = str(placement.get("name", "Object_%d" % index)) + "_LOD"
			lod_instance.position = instance.position
			lod_instance.quaternion = instance.quaternion
			lod_instance.scale = Vector3.ONE * object_scale * float(placement.get("lod_scale", 1.0))
			_set_visibility_range(lod_instance, lod_distance, 0.0, 8.0)
			map_root.add_child(lod_instance)
			map_root.set_meta("lod_placement_count", int(map_root.get_meta("lod_placement_count", 0)) + 1)
		else:
			map_root.add_child(instance)
			if use_low_lod:
				map_root.set_meta("lod_placement_count", int(map_root.get_meta("lod_placement_count", 0)) + 1)
		placement_positions.append(instance.position)
		if index % 8 == 7:
			progress.emit(mesh_ids.size() + index + 1, mesh_ids.size() + placements.size() + voxbox_chunk_ids.size())
			await get_tree().process_frame

	if not voxbox_chunk_ids.is_empty():
		for chunk_index in range(voxbox_chunk_ids.size()):
			var chunk_mesh_id := str(voxbox_chunk_ids[chunk_index])
			if not mesh_cache.has(chunk_mesh_id):
				last_error = "Не загружена геометрия voxel-чанка: " + chunk_mesh_id
				map_root.free()
				return null
			var chunk_instance := (mesh_cache[chunk_mesh_id] as Node3D).duplicate() as Node3D
			chunk_instance.name = "Widestreet_VoxBox_Chunk_%04d" % chunk_index
			map_root.add_child(chunk_instance)
			collision_shape_count += _add_collision_shapes(chunk_instance, Transform3D.IDENTITY, collision_body, collision_shape_cache)
			if chunk_index % 4 == 3:
				progress.emit(mesh_ids.size() + placements.size() + chunk_index + 1, mesh_ids.size() + placements.size() + voxbox_chunk_ids.size())
				await get_tree().process_frame
	else:
		var voxbox_mesh_id := str(parsed.get("voxbox_mesh_id", ""))
		if not voxbox_mesh_id.is_empty():
			if not mesh_cache.has(voxbox_mesh_id):
				last_error = "Не загружена объединённая геометрия voxbox."
				map_root.free()
				return null
			var terrain_instance := (mesh_cache[voxbox_mesh_id] as Node3D).duplicate() as Node3D
			terrain_instance.name = "Widestreet_VoxBox_Terrain"
			map_root.add_child(terrain_instance)
			collision_shape_count += _add_collision_shapes(terrain_instance, Transform3D.IDENTITY, collision_body, collision_shape_cache)

	# Preserve non-rendered source records as lightweight transform markers.
	# Spawnpoint markers are descriptive only; no source point is promoted to a player spawn here.
	var source_marker_count := 0
	var source_marker_warnings := 0
	for index in range(source_placements.size()):
		var source_placement: Variant = source_placements[index]
		if not source_placement is Dictionary:
			source_marker_warnings += 1
			continue
		var source_transform: Variant = source_placement.get("source_world_transform", {})
		if not source_transform is Dictionary:
			source_marker_warnings += 1
			continue
		var source_position: Variant = source_transform.get("pos", [])
		var source_rotation: Variant = source_transform.get("rot_quaternion_xyzw", [])
		if not source_position is Array or source_position.size() != 3 or not source_rotation is Array or source_rotation.size() != 4:
			source_marker_warnings += 1
			continue
		var source_kind := str(source_placement.get("kind", "unknown"))
		var source_marker := Marker3D.new()
		source_marker.name = "Source_%s_%04d" % [source_kind, index]
		source_marker.position = Vector3(float(source_position[0]), float(source_position[1]), float(source_position[2]))
		source_marker.quaternion = Quaternion(float(source_rotation[0]), float(source_rotation[1]), float(source_rotation[2]), float(source_rotation[3])).normalized()
		source_marker.set_meta("source_kind", source_kind)
		source_marker.set_meta("source_xml", str(source_placement.get("source", "")))
		source_marker.set_meta("source_attributes", source_placement.get("attributes", {}))
		map_root.add_child(source_marker)
		source_marker_count += 1
	map_root.set_meta("source_marker_count", source_marker_count)

	var player_spawn_data: Variant = parsed.get("player_spawn", {})
	if not player_spawn_data is Dictionary or player_spawn_data.is_empty():
		last_error = "В карте не определена безопасная точка PlayerSpawn."
		map_root.free()
		return null
	var player_spawn_position: Variant = player_spawn_data.get("position", [])
	var player_spawn_rotation: Variant = player_spawn_data.get("rotation_xyzw", [])
	if not player_spawn_position is Array or player_spawn_position.size() != 3 or not player_spawn_rotation is Array or player_spawn_rotation.size() != 4:
		last_error = "Трансформация PlayerSpawn некорректна."
		map_root.free()
		return null
	var player_spawn := Marker3D.new()
	player_spawn.name = "PlayerSpawn"
	player_spawn.position = Vector3(float(player_spawn_position[0]), float(player_spawn_position[1]), float(player_spawn_position[2]))
	player_spawn.quaternion = Quaternion(float(player_spawn_rotation[0]), float(player_spawn_rotation[1]), float(player_spawn_rotation[2]), float(player_spawn_rotation[3])).normalized()
	player_spawn.set_meta("source", str(player_spawn_data.get("source", "")))
	player_spawn.set_meta("selection_rule", str(player_spawn_data.get("selection_rule", "")))
	map_root.add_child(player_spawn)
	map_root.set_meta("player_spawn_count", 1)
	map_root.set_meta("player_spawn_source", str(player_spawn_data.get("source", "")))
	map_root.set_meta("source_marker_warnings", source_marker_warnings)

	# Missing built-in assets are explicitly marked at their source transforms.
	# These markers do not fabricate replacement geometry.
	var external_marker_count := 0
	var external_marker_warnings := 0
	var generated_external_replacement_count := 0
	for index in range(external_dependency_records.size()):
		var dependency: Variant = external_dependency_records[index]
		if not dependency is Dictionary:
			external_marker_warnings += 1
			continue
		var dependency_transform: Variant = dependency.get("source_world_transform", {})
		if not dependency_transform is Dictionary:
			external_marker_warnings += 1
			continue
		var dependency_position: Variant = dependency_transform.get("pos", [])
		var dependency_rotation: Variant = dependency_transform.get("rot_quaternion_xyzw", [])
		if not dependency_position is Array or dependency_position.size() != 3 or not dependency_rotation is Array or dependency_rotation.size() != 4:
			external_marker_warnings += 1
			continue
		var external_marker := Marker3D.new()
		external_marker.name = "ExternalDependency_%04d" % index
		external_marker.position = Vector3(float(dependency_position[0]), float(dependency_position[1]), float(dependency_position[2]))
		external_marker.quaternion = Quaternion(float(dependency_rotation[0]), float(dependency_rotation[1]), float(dependency_rotation[2]), float(dependency_rotation[3])).normalized()
		external_marker.set_meta("external_ref", str(dependency.get("ref", "")))
		external_marker.set_meta("source_xml", str(dependency.get("source", "")))
		external_marker.set_meta("source_attributes", dependency.get("attributes", {}))
		var replacement_mesh_id := str(dependency.get("replacement_mesh_id", ""))
		var replacement_kind := ""
		if not replacement_mesh_id.is_empty():
			replacement_kind = "cc0_external_glb:" + replacement_mesh_id
		else:
			replacement_kind = _build_external_fallback(external_marker, str(dependency.get("ref", "")))
		# Procedural fallback props own their StaticBody3D collision shapes;
		# include them in the map-wide collision validation metadata.
		collision_shape_count += _count_collision_shapes(external_marker)
		external_marker.set_meta("replacement_kind", replacement_kind)
		if not replacement_kind.is_empty():
			generated_external_replacement_count += 1
		map_root.add_child(external_marker)
		external_marker_count += 1
	map_root.set_meta("external_dependency_marker_count", external_marker_count)
	map_root.set_meta("generated_external_replacement_count", generated_external_replacement_count)
	map_root.set_meta("external_dependency_marker_warnings", external_marker_warnings)

	# The source GLB roots are only templates; all placements now own duplicates.
	# Free the temporary roots explicitly while shared Mesh resources remain held by instances.
	for cached_scene in mesh_cache.values():
		if is_instance_valid(cached_scene):
			cached_scene.free()
	mesh_cache.clear()

	var center := Vector3.ZERO
	for position in placement_positions:
		center += position
	center /= maxf(1.0, float(placement_positions.size()))
	# Spawn a controllable player instead of the old static preview camera.
	var player := preload("res://PlayerController.gd").new() as CharacterBody3D
	player.name = "Player"
	player.position = player_spawn.position
	player.quaternion = player_spawn.quaternion
	map_root.add_child(player)

	# Launch a real battle loop on the active runtime map: roster-based AI enemies,
	# melee attacks, projectiles, health and wave progression.
	var combat_director := preload("res://CombatDirector.gd").new() as Node3D
	combat_director.name = "CombatDirector"
	combat_director.call("setup", player)
	map_root.add_child(combat_director)

	var base_collision_shapes := int(map_root.get_meta("model_placement_count", 0)) + int(map_root.get_meta("voxbox_chunk_count", 0))
	map_root.set_meta("external_fallback_collision_shapes", maxi(0, collision_shape_count - base_collision_shapes))
	map_root.set_meta("static_collision_shapes", collision_shape_count)
	map_root.set_meta("collision_shape_cache_entries", collision_shape_cache.size())
	var light := DirectionalLight3D.new()
	light.name = "Stage2PreviewLight"
	light.rotation_degrees = Vector3(-48.0, -28.0, 0.0)
	light.light_energy = 1.4
	map_root.add_child(light)
	return map_root
