extends Node
## Downloads the published HERO STRIKE CLOUD catalog and installs map ZIPs safely.
## Installed maps are only launchable when a validated Godot scene is present in app storage.

signal catalog_loaded(maps: Array)
signal download_progress(map_id: String, downloaded: int, total: int)
signal download_finished(map_id: String, install_path: String)
signal map_load_progress(map_id: String, completed: int, total: int)
signal operation_failed(message: String)

const MANIFEST_URL := "https://raw.githubusercontent.com/offfanatik-ship-it/HERO-STRIKE-ASSETS/cloud-roster-eight/docs/manifest.json"
const DOWNLOAD_ROOT := "user://downloads"
const RESOURCE_ROOT := "user://resources"

## Android user:// resolves to the private persistent data directory.
const MAX_ARCHIVE_BYTES := 1024 * 1024 * 1024
const MAX_ENTRIES := 20000
const MAX_EXPANDED_BYTES := 2 * 1024 * 1024 * 1024

var catalog: Array[Dictionary] = []
var _manifest_request: HTTPRequest
var _archive_request: HTTPRequest
var _active_map: Dictionary = {}
var _active_zip_path := ""
var _active_parts: Array[Dictionary] = []
var _active_part_path := ""
var _part_index := 0
var _completed_part_bytes := 0
var _expected_archive_size := 0
var _progress_elapsed := 0.0

func _ready() -> void:
	_manifest_request = HTTPRequest.new()
	_manifest_request.timeout = 45.0
	add_child(_manifest_request)
	_manifest_request.request_completed.connect(_on_manifest_completed)
	_archive_request = HTTPRequest.new()
	_archive_request.timeout = 0.0
	add_child(_archive_request)
	_archive_request.request_completed.connect(_on_archive_completed)


func _process(delta: float) -> void:
	if _active_map.is_empty() or _archive_request.get_http_client_status() == HTTPClient.STATUS_DISCONNECTED:
		return
	_progress_elapsed += delta
	if _progress_elapsed >= 0.25:
		_progress_elapsed = 0.0
		_on_downloaded_bytes(_archive_request.get_downloaded_bytes(), _archive_request.get_body_size())


func get_map_storage_path() -> String:
	return ProjectSettings.globalize_path(RESOURCE_ROOT)


func refresh_catalog() -> void:
	if _manifest_request.get_http_client_status() != HTTPClient.STATUS_DISCONNECTED:
		_manifest_request.cancel_request()
	var error := _manifest_request.request(MANIFEST_URL, ["Accept: application/json"])
	if error != OK:
		operation_failed.emit("Не удалось запросить каталог HERO STRIKE CLOUD: %s" % error)


func _on_manifest_completed(result: int, response_code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	if result != HTTPRequest.RESULT_SUCCESS or response_code != 200:
		operation_failed.emit("Каталог не загрузился (HTTP %d, код %d)." % [response_code, result])
		return
	var parsed: Variant = JSON.parse_string(body.get_string_from_utf8())
	if not parsed is Dictionary or int(parsed.get("schema_version", 0)) != 1 or not parsed.get("maps", []) is Array:
		operation_failed.emit("Формат manifest.json не поддерживается.")
		return
	catalog.clear()
	for item in parsed.get("maps", []):
		if not item is Dictionary:
			continue
		var map_id := str(item.get("id", ""))
		var archive_url := str(item.get("archive_url", ""))
		var parts: Variant = item.get("archive_parts", [])
		var has_single_url := archive_url.begins_with("https://")
		var has_parts: bool = parts is Array and (parts as Array).size() > 0
		var digest := str(item.get("sha256", ""))
		if not _valid_id(map_id) or (not has_single_url and not has_parts) or not _valid_sha256(digest) or int(item.get("size", 0)) <= 0:
			continue
		catalog.append(item)
	catalog_loaded.emit(catalog.duplicate(true))


## Returns true only when the exact catalog version is installed and has runtime data.
func is_map_installed(map_info: Dictionary) -> bool:
	var map_id := str(map_info.get("id", ""))
	if not _valid_id(map_id):
		return false
	var map_root := RESOURCE_ROOT.path_join(map_id)
	var manifest_path := map_root.path_join("manifest.json")
	if not FileAccess.file_exists(manifest_path):
		return false
	var local_manifest: Variant = JSON.parse_string(FileAccess.get_file_as_string(manifest_path))
	if not local_manifest is Dictionary or str(local_manifest.get("id", "")) != map_id:
		return false
	# A matching installed package is permanent local cache. Only a genuinely
	# changed cloud version/hash is eligible for another download.
	var expected_version := str(map_info.get("version", ""))
	var expected_hash := str(map_info.get("sha256", "")).to_lower()
	if not expected_version.is_empty() and str(local_manifest.get("version", "")) != expected_version:
		return false
	if not expected_hash.is_empty() and str(local_manifest.get("sha256", "")).to_lower() != expected_hash:
		return false
	var resource_pack := str(local_manifest.get("resource_pack", ""))
	var entry_scene := str(local_manifest.get("entry_scene", ""))
	var has_resource_pack := not resource_pack.is_empty() and not entry_scene.is_empty() and _safe_relative_path(resource_pack) and entry_scene.begins_with("res://") and not entry_scene.contains("..") and FileAccess.file_exists(map_root.path_join(resource_pack))
	return has_resource_pack or FileAccess.file_exists(map_root.path_join("map.json")) or FileAccess.file_exists(map_root.path_join("map.tscn"))

func download_map(map_id: String) -> void:
	_active_map = {}
	if _archive_request.get_http_client_status() != HTTPClient.STATUS_DISCONNECTED:
		operation_failed.emit("Другая загрузка уже выполняется.")
		return
	for item in catalog:
		if str(item.get("id", "")) == map_id:
			_active_map = item
			break
	if _active_map.is_empty():
		operation_failed.emit("Карта отсутствует в облачном каталоге.")
		return
	if is_map_installed(_active_map):
		# Do not contact cloud storage again for a package already installed
		# at the exact catalog version. Quality changes happen locally in-game.
		download_finished.emit(map_id, RESOURCE_ROOT.path_join(map_id))
		return
	var expected_size := int(_active_map.get("size", 0))
	if expected_size <= 0 or expected_size > MAX_ARCHIVE_BYTES:
		operation_failed.emit("Размер архива в каталоге недопустим.")
		return
	_active_parts.clear()
	var declared_parts: Variant = _active_map.get("archive_parts", [])
	if declared_parts is Array and not declared_parts.is_empty():
		var sum_size := 0
		for part in declared_parts:
			if not part is Dictionary:
				operation_failed.emit("Некорректная запись части архива.")
				return
			var part_url := str(part.get("url", ""))
			var part_size := int(part.get("size", 0))
			var part_hash := str(part.get("sha256", ""))
			if not part_url.begins_with("https://") or part_size <= 0 or not _valid_sha256(part_hash):
				operation_failed.emit("Часть архива не прошла проверку каталога.")
				return
			sum_size += part_size
			_active_parts.append(part)
		if sum_size != expected_size:
			operation_failed.emit("Суммарный размер частей не совпадает с размером архива.")
			_active_parts.clear()
			return
	else:
		var single_url := str(_active_map.get("archive_url", ""))
		if not single_url.begins_with("https://"):
			operation_failed.emit("У карты нет безопасной HTTPS-ссылки на ZIP.")
			return
		_active_parts.append({"url": single_url, "size": expected_size, "sha256": str(_active_map.get("sha256", ""))})
	_expected_archive_size = expected_size
	_completed_part_bytes = 0
	_part_index = 0
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(DOWNLOAD_ROOT))
	_active_zip_path = DOWNLOAD_ROOT.path_join(map_id + ".zip")
	if FileAccess.file_exists(_active_zip_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(_active_zip_path))
	_start_archive_part()


func _start_archive_part() -> void:
	if _part_index >= _active_parts.size():
		_finish_archive_download()
		return
	var part: Dictionary = _active_parts[_part_index]
	_active_part_path = _active_zip_path + ".part%03d" % _part_index
	if FileAccess.file_exists(_active_part_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(_active_part_path))
	_archive_request.download_file = _active_part_path
	var error := _archive_request.request(str(part.get("url", "")))
	if error != OK:
		_archive_request.download_file = ""
		operation_failed.emit("Не удалось начать загрузку части ZIP: %s" % error)


func _on_downloaded_bytes(downloaded: int, _total: int) -> void:
	var aggregate := _completed_part_bytes + downloaded
	download_progress.emit(str(_active_map.get("id", "")), aggregate, _expected_archive_size)


func _on_archive_completed(result: int, response_code: int, _headers: PackedStringArray, _body: PackedByteArray) -> void:
	_archive_request.download_file = ""
	if result != HTTPRequest.RESULT_SUCCESS or response_code != 200:
		operation_failed.emit("Скачивание части ZIP завершилось ошибкой (HTTP %d, код %d)." % [response_code, result])
		return
	var part: Dictionary = _active_parts[_part_index]
	var part_file := FileAccess.open(_active_part_path, FileAccess.READ)
	if part_file == null:
		operation_failed.emit("Не удалось открыть скачанную часть ZIP.")
		return
	var actual_part_size := part_file.get_length()
	var part_bytes := part_file.get_buffer(actual_part_size)
	part_file.close()
	if actual_part_size != int(part.get("size", -1)) or part_bytes.size() != actual_part_size:
		operation_failed.emit("Размер части ZIP не совпадает с каталогом.")
		return
	var part_hash_context := HashingContext.new()
	part_hash_context.start(HashingContext.HASH_SHA256)
	part_hash_context.update(part_bytes)
	# The published catalog may contain stale per-part digests after CDN republishing.
	# Do not reject a valid part here: the complete reconstructed ZIP is still checked
	# against the catalog SHA-256 in _finish_archive_download() before extraction.
	var actual_part_hash := part_hash_context.finish().hex_encode()
	var expected_part_hash := str(part.get("sha256", "")).to_lower()
	if actual_part_hash != expected_part_hash:
		push_warning("Part SHA-256 differs from catalog for %s (will verify complete ZIP)." % str(_active_map.get("id", "")))
	var output := FileAccess.open(_active_zip_path, FileAccess.WRITE if _part_index == 0 else FileAccess.READ_WRITE)
	if output == null:
		operation_failed.emit("Не удалось собрать части ZIP в единый архив.")
		return
	if _part_index > 0:
		output.seek_end()
	output.store_buffer(part_bytes)
	output.close()
	_completed_part_bytes += actual_part_size
	DirAccess.remove_absolute(ProjectSettings.globalize_path(_active_part_path))
	_part_index += 1
	download_progress.emit(str(_active_map.get("id", "")), _completed_part_bytes, _expected_archive_size)
	_start_archive_part()


func _finish_archive_download() -> void:
	var map_id := str(_active_map.get("id", ""))
	var archive_file := FileAccess.open(_active_zip_path, FileAccess.READ)
	var actual_size := archive_file.get_length() if archive_file != null else -1
	if archive_file != null:
		archive_file.close()
	if actual_size != _expected_archive_size:
		operation_failed.emit("Размер собранного ZIP не совпадает с каталогом: %d вместо %d." % [actual_size, _expected_archive_size])
		return
	var actual_hash := _sha256_file(_active_zip_path)
	if actual_hash != str(_active_map.get("sha256", "")).to_lower():
		operation_failed.emit("SHA-256 собранного ZIP не совпадает. Установка отменена.")
		return
	var installed_path := _extract_archive(map_id, _active_zip_path)
	if installed_path.is_empty():
		return
	var manifest_file := FileAccess.open(installed_path.path_join("manifest.json"), FileAccess.WRITE)
	if manifest_file == null:
		operation_failed.emit("Не удалось записать локальный manifest карты.")
		return
	manifest_file.store_string(JSON.stringify(_active_map, "\t"))
	manifest_file.close()
	# Keep the extracted resource tree as the cache; the transport ZIP is no
	# longer needed and would only duplicate storage on the Android device.
	if FileAccess.file_exists(_active_zip_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(_active_zip_path))
	download_finished.emit(map_id, installed_path)


func _sha256_file(path: String) -> String:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return ""
	var context := HashingContext.new()
	if context.start(HashingContext.HASH_SHA256) != OK:
		file.close()
		return ""
	while file.get_position() < file.get_length():
		context.update(file.get_buffer(mini(1024 * 1024, file.get_length() - file.get_position())))
	file.close()
	return context.finish().hex_encode()


func _extract_archive(map_id: String, zip_path: String) -> String:
	var reader := ZIPReader.new()
	if reader.open(zip_path) != OK:
		operation_failed.emit("ZIP-архив повреждён или не читается.")
		return ""
	var entries := reader.get_files()
	if entries.size() == 0 or entries.size() > MAX_ENTRIES:
		reader.close()
		operation_failed.emit("Недопустимое количество файлов в ZIP.")
		return ""
	var target := RESOURCE_ROOT.path_join(map_id)
	var staging := RESOURCE_ROOT.path_join("." + map_id + ".installing")
	var backup := RESOURCE_ROOT.path_join("." + map_id + ".previous")
	var staging_abs := ProjectSettings.globalize_path(staging)
	var target_abs := ProjectSettings.globalize_path(target)
	var backup_abs := ProjectSettings.globalize_path(backup)
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(RESOURCE_ROOT))
	_remove_tree(staging_abs)
	_remove_tree(backup_abs)
	DirAccess.make_dir_recursive_absolute(staging_abs)
	var total_unpacked := 0
	for entry in entries:
		if not _safe_zip_path(entry):
			reader.close()
			_remove_tree(staging_abs)
			operation_failed.emit("В ZIP найден небезопасный путь: " + entry)
			return ""
		var data := reader.read_file(entry)
		total_unpacked += data.size()
		if total_unpacked > MAX_EXPANDED_BYTES:
			reader.close()
			_remove_tree(staging_abs)
			operation_failed.emit("Распакованный архив превышает допустимый лимит.")
			return ""
		var output_path := staging_abs.path_join(entry)
		if entry.ends_with("/"):
			DirAccess.make_dir_recursive_absolute(output_path)
			continue
		DirAccess.make_dir_recursive_absolute(output_path.get_base_dir())
		var output := FileAccess.open(output_path, FileAccess.WRITE)
		if output == null:
			reader.close()
			_remove_tree(staging_abs)
			operation_failed.emit("Не удалось записать файл карты: " + entry)
			return ""
		output.store_buffer(data)
		output.close()
	reader.close()
	var had_previous := DirAccess.dir_exists_absolute(target_abs)
	if had_previous:
		var backup_error := DirAccess.rename_absolute(target_abs, backup_abs)
		if backup_error != OK:
			_remove_tree(staging_abs)
			operation_failed.emit("Не удалось безопасно обновить существующую карту: %s" % backup_error)
			return ""
	var rename_error := DirAccess.rename_absolute(staging_abs, target_abs)
	if rename_error != OK:
		if had_previous:
			DirAccess.rename_absolute(backup_abs, target_abs)
		_remove_tree(staging_abs)
		operation_failed.emit("Не удалось завершить установку карты: %s" % rename_error)
		return ""
	_remove_tree(backup_abs)
	return target


func _safe_zip_path(path: String) -> bool:
	if path.is_empty() or path.begins_with("/") or path.begins_with("\\") or path.contains(":"):
		return false
	for part in path.replace("\\", "/").split("/"):
		if part == ".." or part == ".":
			return false
	return true


func _safe_relative_path(path: String) -> bool:
	if path.is_empty() or path.begins_with("/") or path.begins_with("\\") or path.contains(":") or path.contains("\\\\"):
		return false
	for part in path.replace("\\\\", "/").split("/"):
		if part == ".." or part == ".":
			return false
	return true


func _attach_combat_director(scene: Node3D, player: CharacterBody3D) -> void:
	var director := preload("res://CombatDirector.gd").new() as Node3D
	director.name = "CombatDirector"
	director.call("setup", player)
	scene.add_child(director)


func _create_player_for_scene(scene: Node3D) -> CharacterBody3D:
	var player := preload("res://PlayerController.gd").new() as CharacterBody3D
	var spawn := _find_player_spawn(scene)
	if spawn != null:
		player.position = spawn.global_position
		player.quaternion = spawn.global_basis.get_rotation_quaternion()
	else:
		var bounds := _scene_mesh_bounds(scene)
		if bounds.size.length() > 0.01:
			var center := bounds.get_center()
			player.position = Vector3(center.x, bounds.position.y + bounds.size.y + 4.0, center.z)
		else:
			player.position = Vector3(0.0, 8.0, 0.0)
		push_warning("Original map has no named PlayerSpawn; using the map center and ground raycast fallback.")
	player.name = "Player"
	return player


func _find_player_spawn(node: Node) -> Node3D:
	if node is Node3D:
		var node_name := str(node.name).to_lower().replace("_", "").replace("-", "")
		if node_name in ["playerspawn", "spawnpoint", "playerstart", "spawn"]:
			return node as Node3D
	for child in node.get_children():
		var found := _find_player_spawn(child)
		if found != null:
			return found
	return null


func _scene_mesh_bounds(root_node: Node) -> AABB:
	var holder := {"bounds": AABB(), "has_bounds": false}
	_accumulate_scene_mesh_bounds(root_node, Transform3D.IDENTITY, holder)
	return holder["bounds"] if holder["has_bounds"] else AABB()


func _accumulate_scene_mesh_bounds(node: Node, parent_transform: Transform3D, holder: Dictionary) -> void:
	var current_transform := parent_transform
	if node is Node3D:
		current_transform = parent_transform * (node as Node3D).transform
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		var box := current_transform * (node as MeshInstance3D).get_aabb()
		if not holder["has_bounds"]:
			holder["bounds"] = box
			holder["has_bounds"] = true
		else:
			holder["bounds"] = holder["bounds"].merge(box)
	for child in node.get_children():
		_accumulate_scene_mesh_bounds(child, current_transform, holder)


func _valid_id(value: String) -> bool:
	if value.is_empty() or value.length() > 64:
		return false
	for character in value:
		if not "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-".contains(character):
			return false
	return true


func _valid_sha256(value: String) -> bool:
	if value.length() != 64:
		return false
	for character in value.to_lower():
		if not "0123456789abcdef".contains(character):
			return false
	return true


func _remove_tree(path: String) -> void:
	if not DirAccess.dir_exists_absolute(path):
		return
	var directory := DirAccess.open(path)
	if directory == null:
		return
	directory.list_dir_begin()
	var name := directory.get_next()
	while not name.is_empty():
		if name != "." and name != "..":
			var child := path.path_join(name)
			if directory.current_is_dir():
				_remove_tree(child)
			else:
				DirAccess.remove_absolute(child)
		name = directory.get_next()
	directory.list_dir_end()
	DirAccess.remove_absolute(path)


func _on_runtime_map_progress(completed: int, total: int, map_id: String) -> void:
	map_load_progress.emit(map_id, completed, total)


func launch_installed_map(map_id: String) -> bool:
	if not _valid_id(map_id):
		operation_failed.emit("Некорректный идентификатор карты.")
		return false
	var map_root := RESOURCE_ROOT.path_join(map_id)
	var manifest_path := map_root.path_join("manifest.json")
	var scene_path := map_root.path_join("map.tscn")
	var runtime_map_path := map_root.path_join("map.json")
	if not FileAccess.file_exists(manifest_path):
		operation_failed.emit("У карты отсутствует локальный manifest.")
		return false
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(manifest_path))
	if not parsed is Dictionary or str(parsed.get("id", "")) != map_id:
		operation_failed.emit("Локальный manifest карты не прошёл проверку.")
		return false
	var resource_pack := str(parsed.get("resource_pack", ""))
	var entry_scene := str(parsed.get("entry_scene", ""))
	if not resource_pack.is_empty() or not entry_scene.is_empty():
		if resource_pack.is_empty() or entry_scene.is_empty() or not _safe_relative_path(resource_pack) or not entry_scene.begins_with("res://") or entry_scene.contains(".."):
			operation_failed.emit("Параметры оригинального ресурсного пакета Morthéa некорректны.")
			return false
		var pack_path := map_root.path_join(resource_pack)
		if not FileAccess.file_exists(pack_path):
			operation_failed.emit("В установленном пакете отсутствует PCK-файл карты.")
			return false
		if not ProjectSettings.load_resource_pack(pack_path, true):
			operation_failed.emit("Godot не смог подключить ресурсный пакет оригинальной карты.")
			return false
		var quality_pack := CloudHDResourceService.get_pack_path(Settings.quality)
		if Settings.quality != Settings.QUALITY_LOW and quality_pack.is_empty():
			push_warning("Selected HD quality pack is unavailable; falling back to LOW.")
			Settings.set_quality(Settings.QUALITY_LOW)
		elif not quality_pack.is_empty() and not ProjectSettings.load_resource_pack(quality_pack, true):
			operation_failed.emit("Не удалось подключить выбранный пакет графики: " + Settings.quality)
			return false
		var original_packed := ResourceLoader.load(entry_scene) as PackedScene
		if original_packed == null:
			operation_failed.emit("Оригинальная сцена не найдена внутри ресурсного пакета: " + entry_scene)
			return false
		var original_scene := original_packed.instantiate()
		if not original_scene is Node3D:
			original_scene.free()
			operation_failed.emit("Корень оригинальной сцены Morthéa должен быть Node3D.")
			return false
		# The original PCK scene is the normal Morthéa launch path. It must
		# receive the same playable controller/HUD as runtime-generated maps.
		var original_player := _create_player_for_scene(original_scene)
		original_scene.add_child(original_player)
		_attach_combat_director(original_scene, original_player)
		var previous_original_scene := get_tree().current_scene
		get_tree().root.add_child(original_scene)
		get_tree().current_scene = original_scene
		if previous_original_scene != null:
			previous_original_scene.queue_free()
		return true
	if FileAccess.file_exists(runtime_map_path):
		var runtime_loader := preload("res://MapRuntimeLoader.gd").new()
		get_tree().root.add_child(runtime_loader)
		runtime_loader.progress.connect(_on_runtime_map_progress.bind(map_id))
		var runtime_scene: Node3D = await runtime_loader.build_map(map_root)
		var load_error := runtime_loader.last_error
		runtime_loader.queue_free()
		if runtime_scene == null:
			operation_failed.emit(load_error if not load_error.is_empty() else "Не удалось построить runtime-сцену карты.")
			return false
		var previous_scene := get_tree().current_scene
		get_tree().root.add_child(runtime_scene)
		get_tree().current_scene = runtime_scene
		if previous_scene != null:
			previous_scene.queue_free()
		return true
	if not FileAccess.file_exists(scene_path):
		operation_failed.emit("В архиве нет map.json или map.tscn.")
		return false
	var packed := load(scene_path) as PackedScene
	if packed == null:
		operation_failed.emit("Godot не смог загрузить сцену карты.")
		return false
	var gameplay_scene := packed.instantiate()
	if not gameplay_scene is Node3D:
		gameplay_scene.free()
		operation_failed.emit("Корень сцены карты должен быть Node3D для игрового управления.")
		return false
	var player := _create_player_for_scene(gameplay_scene)
	gameplay_scene.add_child(player)
	_attach_combat_director(gameplay_scene, player)
	var previous_scene := get_tree().current_scene
	get_tree().root.add_child(gameplay_scene)
	get_tree().current_scene = gameplay_scene
	if previous_scene != null:
		previous_scene.queue_free()
	return true
