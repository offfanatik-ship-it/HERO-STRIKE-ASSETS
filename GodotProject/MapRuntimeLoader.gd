extends Node
## Loads downloaded GLB meshes from user:// using Godot's runtime GLTFDocument API.

signal progress(completed: int, total: int)
var last_error := ""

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
	var placements: Variant = parsed.get("placements", [])
	var boxes: Variant = parsed.get("boxes", [])
	if not mesh_files is Dictionary or not placements is Array or mesh_files.is_empty() or placements.is_empty():
		last_error = "В пакете карты нет моделей или размещений объектов."
		return null

	var mesh_cache: Dictionary = {}
	var mesh_ids: Array = mesh_files.keys()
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
	var placement_positions: Array[Vector3] = []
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
		var instance := (mesh_cache[mesh_id] as Node3D).duplicate() as Node3D
		instance.name = str(placement.get("name", "Object_%d" % index))
		instance.position = Vector3(float(position_data[0]), float(position_data[1]), float(position_data[2]))
		instance.quaternion = Quaternion(float(rotation_data[0]), float(rotation_data[1]), float(rotation_data[2]), float(rotation_data[3])).normalized()
		var object_scale := float(placement.get("scale", 1.0))
		instance.scale = Vector3.ONE * object_scale
		map_root.add_child(instance)
		placement_positions.append(instance.position)
		if index % 32 == 31:
			progress.emit(mesh_ids.size() + index + 1, mesh_ids.size() + placements.size() + boxes.size())
			await get_tree().process_frame

	for index in range(boxes.size()):
		var box_data: Dictionary = boxes[index]
		var box := MeshInstance3D.new()
		box.name = str(box_data.get("name", "VoxBox_%d" % index))
		var box_mesh := BoxMesh.new()
		var size_data: Array = box_data.get("size_m", [1.0, 1.0, 1.0])
		box_mesh.size = Vector3(float(size_data[0]), float(size_data[1]), float(size_data[2]))
		box.mesh = box_mesh
		var material := StandardMaterial3D.new()
		material.albedo_color = Color(0.52, 0.53, 0.55, 1.0)
		material.roughness = 0.92
		box.material_override = material
		var box_position: Array = box_data.get("position", [0.0, 0.0, 0.0])
		var box_rotation: Array = box_data.get("rotation_xyzw", [0.0, 0.0, 0.0, 1.0])
		box.position = Vector3(float(box_position[0]), float(box_position[1]), float(box_position[2]))
		box.quaternion = Quaternion(float(box_rotation[0]), float(box_rotation[1]), float(box_rotation[2]), float(box_rotation[3])).normalized()
		box.set_meta("source_material", str(box_data.get("source_material", "")))
		map_root.add_child(box)

	var center := Vector3.ZERO
	for position in placement_positions:
		center += position
	center /= maxf(1.0, float(placement_positions.size()))
	var camera := Camera3D.new()
	camera.name = "Stage2PreviewCamera"
	camera.position = center + Vector3(0.0, 45.0, 65.0)
	camera.look_at(center, Vector3.UP)
	camera.current = true
	map_root.add_child(camera)
	var light := DirectionalLight3D.new()
	light.name = "Stage2PreviewLight"
	light.rotation_degrees = Vector3(-48.0, -28.0, 0.0)
	light.light_energy = 1.4
	map_root.add_child(light)
	return map_root
