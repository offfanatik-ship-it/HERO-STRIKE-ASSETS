extends Node
## Downloads one verified HD archive containing MEDIUM and ULTRA resource packs.
signal catalog_ready
signal download_progress(downloaded: int, total: int)
signal installed
signal operation_failed(message: String)

const MANIFEST_URL := "https://raw.githubusercontent.com/offfanatik-ship-it/HERO-STRIKE-ASSETS/cloud-roster-eight/docs/manifest.json"
const ROOT := "user://resources/hd"
const ZIP_PATH := "user://downloads/hd-resources.zip"
const MAX_ARCHIVE_BYTES := 2147483648
const MAX_EXPANDED_BYTES := 4294967296
const REQUIRED_CHARACTER_IDS: Array[String] = ["saitama", "yuji-itadori", "meliodas", "gabimaru", "ichigo", "albedo", "naruto", "sung-jin-woo"]
var metadata: Dictionary = {}
var _manifest_request: HTTPRequest
var _download_request: HTTPRequest
var _busy := false

func _ready() -> void:
	_manifest_request = HTTPRequest.new()
	_manifest_request.timeout = 45.0
	add_child(_manifest_request)
	_manifest_request.request_completed.connect(_on_manifest_completed)
	_download_request = HTTPRequest.new()
	_download_request.timeout = 0.0
	add_child(_download_request)
	_download_request.request_completed.connect(_on_download_completed)

func refresh_catalog() -> void:
	var error := _manifest_request.request(MANIFEST_URL, ["Accept: application/json"])
	if error != OK:
		operation_failed.emit("Не удалось проверить каталог HD-ресурсов (%d)." % error)

func _on_manifest_completed(result: int, code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	if result != HTTPRequest.RESULT_SUCCESS or code != 200:
		metadata.clear()
		catalog_ready.emit()
		return
	var parsed: Variant = JSON.parse_string(body.get_string_from_utf8())
	metadata = parsed.get("hd_resources", {}) if parsed is Dictionary and parsed.get("hd_resources", {}) is Dictionary else {}
	catalog_ready.emit()

func is_available() -> bool:
	return str(metadata.get("url", "")).begins_with("https://") and int(metadata.get("size", 0)) > 0 and _valid_hash(str(metadata.get("sha256", "")))

func is_installed() -> bool:
	var marker_path := ROOT.path_join("install.json")
	var package_path := ROOT.path_join("quality_pack.json")
	if not FileAccess.file_exists(marker_path) or not FileAccess.file_exists(package_path):
		return false
	var marker: Variant = JSON.parse_string(FileAccess.get_file_as_string(marker_path))
	var cached_hash := str(marker.get("sha256", "")) if marker is Dictionary else ""
	var catalog_hash := str(metadata.get("sha256", ""))
	return marker is Dictionary and (catalog_hash.is_empty() or cached_hash == catalog_hash) and not get_pack_path("MEDIUM").is_empty() and not get_pack_path("ULTRA").is_empty() and _all_character_variants_present()

func download_hd_resources() -> void:
	if _busy:
		return
	if is_installed():
		installed.emit()
		return
	if not is_available():
		operation_failed.emit("HD-пакет ещё не опубликован в облачном каталоге.")
		return
	var size := int(metadata.get("size", 0))
	if size <= 0 or size > MAX_ARCHIVE_BYTES:
		operation_failed.emit("Размер HD-пакета превышает допустимый лимит.")
		return
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("user://downloads"))
	if FileAccess.file_exists(ZIP_PATH):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(ZIP_PATH))
	_download_request.download_file = ZIP_PATH
	_busy = true
	var error := _download_request.request(str(metadata.get("url", "")))
	if error != OK:
		_busy = false
		_download_request.download_file = ""
		operation_failed.emit("Не удалось начать загрузку HD-пакета (%d)." % error)

func _process(_delta: float) -> void:
	if _busy:
		download_progress.emit(_download_request.get_downloaded_bytes(), _download_request.get_body_size())

func _on_download_completed(result: int, code: int, _headers: PackedStringArray, _body: PackedByteArray) -> void:
	_download_request.download_file = ""
	_busy = false
	if result != HTTPRequest.RESULT_SUCCESS or code != 200:
		operation_failed.emit("Загрузка HD-пакета завершилась ошибкой (HTTP %d)." % code)
		return
	var file := FileAccess.open(ZIP_PATH, FileAccess.READ)
	if file == null:
		operation_failed.emit("Не удалось прочитать загруженный HD-пакет.")
		return
	var size := file.get_length()
	file.close()
	if size != int(metadata.get("size", -1)) or _sha256_file(ZIP_PATH) != str(metadata.get("sha256", "")).to_lower():
		operation_failed.emit("HD-пакет не прошёл проверку размера или SHA-256.")
		return
	if _extract_hd_archive():
		installed.emit()

func _extract_hd_archive() -> bool:
	var reader := ZIPReader.new()
	if reader.open(ZIP_PATH) != OK:
		operation_failed.emit("HD ZIP повреждён или не читается.")
		return false
	var staging := ROOT + ".installing"
	var staging_abs := ProjectSettings.globalize_path(staging)
	_remove_tree(staging_abs)
	DirAccess.make_dir_recursive_absolute(staging_abs)
	var total := 0
	var entries := reader.get_files()
	if entries.is_empty() or entries.size() > 30000:
		reader.close()
		_remove_tree(staging_abs)
		operation_failed.emit("В HD-пакете недопустимое количество файлов.")
		return false
	for entry in entries:
		if not _safe_path(entry):
			reader.close()
			_remove_tree(staging_abs)
			operation_failed.emit("В HD-пакете обнаружен небезопасный путь.")
			return false
		var bytes := reader.read_file(entry)
		total += bytes.size()
		if total > MAX_EXPANDED_BYTES:
			reader.close()
			_remove_tree(staging_abs)
			operation_failed.emit("Распакованный HD-пакет слишком велик.")
			return false
		if entry.ends_with("/"):
			DirAccess.make_dir_recursive_absolute(staging_abs.path_join(entry))
			continue
		var destination := staging_abs.path_join(entry)
		DirAccess.make_dir_recursive_absolute(destination.get_base_dir())
		var output := FileAccess.open(destination, FileAccess.WRITE)
		if output == null:
			reader.close()
			_remove_tree(staging_abs)
			operation_failed.emit("Не удалось сохранить файл HD-пакета.")
			return false
		output.store_buffer(bytes)
		output.close()
	reader.close()
	var package_manifest := staging.path_join("quality_pack.json")
	if not FileAccess.file_exists(package_manifest):
		_remove_tree(staging_abs)
		operation_failed.emit("В HD-пакете отсутствует quality_pack.json.")
		return false
	var package: Variant = JSON.parse_string(FileAccess.get_file_as_string(package_manifest))
	if not package is Dictionary:
		_remove_tree(staging_abs)
		operation_failed.emit("Манифест HD-пакета имеет неверный формат.")
		return false
	for key in ["medium_pck", "ultra_pck"]:
		var relative := str(package.get(key, ""))
		if not _safe_path(relative) or not FileAccess.file_exists(staging.path_join(relative)):
			_remove_tree(staging_abs)
			operation_failed.emit("В HD-пакете отсутствует вариант графики: " + key)
			return false
	var character_variants: Variant = package.get("characters", {})
	if not character_variants is Dictionary:
		_remove_tree(staging_abs)
		operation_failed.emit("В HD-пакете отсутствует каталог вариантов персонажей.")
		return false
	for character_id in REQUIRED_CHARACTER_IDS:
		var variants: Variant = character_variants.get(character_id, {})
		if not variants is Dictionary:
			_remove_tree(staging_abs)
			operation_failed.emit("В HD-пакете отсутствует персонаж: " + character_id)
			return false
		for quality in ["medium", "ultra"]:
			var relative := str(variants.get(quality, ""))
			if not _safe_path(relative) or not FileAccess.file_exists(staging.path_join(relative)):
				_remove_tree(staging_abs)
				operation_failed.emit("В HD-пакете отсутствует %s-модель персонажа %s." % [quality, character_id])
				return false
	var marker := FileAccess.open(staging.path_join("install.json"), FileAccess.WRITE)
	if marker == null:
		_remove_tree(staging_abs)
		operation_failed.emit("Не удалось записать маркер установки HD.")
		return false
	marker.store_string(JSON.stringify({"version": str(metadata.get("version", "1")), "sha256": str(metadata.get("sha256", "")).to_lower()}))
	marker.close()
	var target_abs := ProjectSettings.globalize_path(ROOT)
	_remove_tree(target_abs)
	var rename_error := DirAccess.rename_absolute(staging_abs, target_abs)
	if rename_error != OK:
		_remove_tree(staging_abs)
		operation_failed.emit("Не удалось завершить установку HD-пакета (%d)." % rename_error)
		return false
	DirAccess.remove_absolute(ProjectSettings.globalize_path(ZIP_PATH))
	return true

func get_pack_path(quality: String) -> String:
	var manifest_path := ROOT.path_join("quality_pack.json")
	if not FileAccess.file_exists(manifest_path):
		return ""
	var package: Variant = JSON.parse_string(FileAccess.get_file_as_string(manifest_path))
	if not package is Dictionary:
		return ""
	var key := "ultra_pck" if quality.to_upper() in ["ULTRA", "HIGH"] else "medium_pck"
	var relative := str(package.get(key, ""))
	if not _safe_path(relative):
		return ""
	var path := ROOT.path_join(relative)
	return path if FileAccess.file_exists(path) else ""

func get_character_path(character_id: String, quality: String) -> String:
	var manifest_path := ROOT.path_join("quality_pack.json")
	if not FileAccess.file_exists(manifest_path):
		return ""
	var package: Variant = JSON.parse_string(FileAccess.get_file_as_string(manifest_path))
	if not package is Dictionary:
		return ""
	var characters: Variant = package.get("characters", {})
	if not characters is Dictionary:
		return ""
	var variants: Variant = characters.get(character_id, {})
	if not variants is Dictionary:
		return ""
	var key := "ultra" if quality.to_upper() in ["ULTRA", "HIGH"] else "medium"
	var relative := str(variants.get(key, ""))
	if not _safe_path(relative):
		return ""
	var path := ROOT.path_join(relative)
	return path if FileAccess.file_exists(path) else ""

func _all_character_variants_present() -> bool:
	var manifest_path := ROOT.path_join("quality_pack.json")
	if not FileAccess.file_exists(manifest_path):
		return false
	var package: Variant = JSON.parse_string(FileAccess.get_file_as_string(manifest_path))
	if not package is Dictionary:
		return false
	for character_id in REQUIRED_CHARACTER_IDS:
		if get_character_path(character_id, "MEDIUM").is_empty() or get_character_path(character_id, "ULTRA").is_empty():
			return false
	return true

func _sha256_file(path: String) -> String:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return ""
	var context := HashingContext.new()
	context.start(HashingContext.HASH_SHA256)
	while file.get_position() < file.get_length():
		context.update(file.get_buffer(mini(1048576, file.get_length() - file.get_position())))
	file.close()
	return context.finish().hex_encode()

func _valid_hash(value: String) -> bool:
	if value.length() != 64:
		return false
	for character in value.to_lower():
		if not "0123456789abcdef".contains(character):
			return false
	return true

func _safe_path(path: String) -> bool:
	if path.is_empty() or path.begins_with("/") or path.contains(":"):
		return false
	for part in path.split("/"):
		if part == ".." or part == ".":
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
