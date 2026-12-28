extends Node
## Downloads and verifies mandatory character models from the public Git LFS-backed asset store.
## LOW variants are mandatory before the main menu; MEDIUM/ULTRA are optional HD content.

signal progress_changed(message: String)

const MANIFEST_URL := "https://raw.githubusercontent.com/offfanatik-ship-it/HERO-STRIKE-ASSETS/main/cloud/characters/manifest.json"
const ROOT_DIR := "user://resources/characters"

var characters: Array[Dictionary] = []
var manifest: Dictionary = {}
var last_error: String = ""
var hd_installed: bool = false
var _http: HTTPRequest

func _ready() -> void:
    _http = HTTPRequest.new()
    _http.timeout = 600.0
    _http.max_redirects = 8
    _http.body_size_limit = 0
    add_child(_http)

func install_base_models() -> bool:
    characters.clear()
    manifest.clear()
    last_error = ""
    progress_changed.emit("Подключение к облачному хранилищу персонажей…")
    var response := await _request_bytes(MANIFEST_URL)
    if not bool(response.get("ok", false)):
        last_error = "Не удалось получить список моделей: " + str(response.get("error", "ошибка сети"))
        progress_changed.emit(last_error)
        return false
    var parsed: Variant = JSON.parse_string((response["body"] as PackedByteArray).get_string_from_utf8())
    if not parsed is Dictionary:
        last_error = "Облачный манифест персонажей повреждён."
        progress_changed.emit(last_error)
        return false
    manifest = parsed
    var required_count := int(manifest.get("required_character_count", 0))
    var missing: Array[String] = []
    var entries: Variant = manifest.get("characters", [])
    if not entries is Array or required_count < 1:
        last_error = "Манифест не содержит обязательный список персонажей."
        progress_changed.emit(last_error)
        return false
    var available_count := 0
    var unavailable_names: Array[String] = []
    for entry_value in entries:
        if not entry_value is Dictionary:
            continue
        var preflight_entry: Dictionary = entry_value
        if bool(preflight_entry.get("available", true)):
            available_count += 1
        else:
            unavailable_names.append(str(preflight_entry.get("name", preflight_entry.get("id", "Персонаж"))))
    if available_count != required_count:
        last_error = "В облаке доступны только %d из %d обязательных моделей. Не хватает: %s. Меню заблокировано." % [
            available_count, required_count, ", ".join(unavailable_names)
        ]
        progress_changed.emit(last_error)
        return false
    available_count = 0
    for entry_value in entries:
        if not entry_value is Dictionary:
            continue
        var entry: Dictionary = entry_value
        var name := str(entry.get("name", entry.get("id", "Персонаж")))
        if not bool(entry.get("available", true)):
            missing.append(name)
            continue
        var base_value: Variant = entry.get("base", {})
        if not base_value is Dictionary:
            missing.append(name)
            continue
        var base: Dictionary = base_value
        var id := str(entry.get("id", ""))
        if id.is_empty() or not await _ensure_variant(id, "low", base):
            missing.append(name)
            continue
        available_count += 1
        characters.append(entry)
        progress_changed.emit("Загружено базовых персонажей: %d/%d" % [available_count, required_count])
    if available_count != required_count or not missing.is_empty():
        last_error = "Загружено %d из %d. Не хватает моделей: %s. Главное меню пока заблокировано." % [
            available_count, required_count, ", ".join(missing)
        ]
        progress_changed.emit(last_error)
        return false
    progress_changed.emit("Все обязательные модели загружены и проверены.")
    return true

func install_hd_models() -> bool:
    last_error = ""
    var total := characters.size() * 2
    var complete := 0
    for entry in characters:
        var id := str(entry.get("id", ""))
        var hd_value: Variant = entry.get("hd", {})
        if not hd_value is Dictionary:
            last_error = "В манифесте нет HD-вариантов для " + str(entry.get("name", id))
            return false
        var hd: Dictionary = hd_value
        for tier in ["medium", "ultra"]:
            var variant_value: Variant = hd.get(tier, {})
            if not variant_value is Dictionary or not await _ensure_variant(id, tier, variant_value):
                last_error = "Не удалось установить %s-модель: %s" % [tier.to_upper(), str(entry.get("name", id))]
                progress_changed.emit(last_error)
                return false
            complete += 1
            progress_changed.emit("Установка HD-моделей: %d/%d" % [complete, total])
    hd_installed = true
    progress_changed.emit("HD- и ULTRA-модели установлены и проверены.")
    return true

func get_model_path(character_id: String, quality: String = "") -> String:
    var tier := quality.to_lower()
    if tier.is_empty():
        tier = str(Settings.quality).to_lower()
    var requested := ROOT_DIR.path_join(character_id).path_join(tier + ".glb")
    if FileAccess.file_exists(requested):
        return requested
    var low_path := ROOT_DIR.path_join(character_id).path_join("low.glb")
    return low_path if FileAccess.file_exists(low_path) else ""

func instantiate_character(character_id: String, quality: String = "") -> Node:
    var model_path := get_model_path(character_id, quality)
    if model_path.is_empty():
        last_error = "Модель персонажа ещё не скачана: " + character_id
        return null
    var document := GLTFDocument.new()
    var state := GLTFState.new()
    var parse_error := document.append_from_file(ProjectSettings.globalize_path(model_path), state)
    if parse_error != OK:
        last_error = "Не удалось открыть скачанную GLB-модель %s (код %d)." % [character_id, parse_error]
        return null
    var instance := document.generate_scene(state)
    if instance == null:
        last_error = "Не удалось создать сцену персонажа: " + character_id
        return null
    return instance

func _ensure_variant(character_id: String, tier: String, item: Dictionary) -> bool:
    var url := str(item.get("url", ""))
    var expected_hash := str(item.get("sha256", "")).to_lower()
    var expected_size := int(item.get("bytes", 0))
    if url.is_empty() or expected_hash.length() != 64 or expected_size < 1024:
        last_error = "Некорректная запись модели в облачном манифесте: %s/%s" % [character_id, tier]
        return false
    var directory := ROOT_DIR.path_join(character_id)
    var destination := directory.path_join(tier + ".glb")
    if _file_matches(destination, expected_size, expected_hash):
        return true

    var absolute_dir := ProjectSettings.globalize_path(directory)
    var make_error := DirAccess.make_dir_recursive_absolute(absolute_dir)
    if make_error != OK and make_error != ERR_ALREADY_EXISTS:
        last_error = "Не удалось создать каталог ресурсов персонажей."
        return false

    var temp_path := destination + ".part"
    progress_changed.emit("Загрузка %s: %s" % [character_id, tier.to_upper()])
    var response := await _request_file(url, temp_path)
    if not bool(response.get("ok", false)):
        last_error = "Не удалось скачать %s/%s: %s" % [character_id, tier, str(response.get("error", "ошибка сети"))]
        return false
    if not _file_matches(temp_path, expected_size, expected_hash):
        DirAccess.remove_absolute(ProjectSettings.globalize_path(temp_path))
        last_error = "Размер или SHA-256 не совпадает: %s/%s" % [character_id, tier]
        return false

    if FileAccess.file_exists(destination):
        DirAccess.remove_absolute(ProjectSettings.globalize_path(destination))
    var rename_error := DirAccess.rename_absolute(ProjectSettings.globalize_path(temp_path), ProjectSettings.globalize_path(destination))
    if rename_error != OK:
        DirAccess.remove_absolute(ProjectSettings.globalize_path(temp_path))
        last_error = "Не удалось завершить установку модели: " + character_id
        return false
    return true

func _file_matches(path: String, expected_size: int, expected_hash: String) -> bool:
    if not FileAccess.file_exists(path):
        return false
    var file := FileAccess.open(path, FileAccess.READ)
    if file == null:
        return false
    if file.get_length() != expected_size:
        file.close()
        return false
    var header := file.get_buffer(4)
    if header.size() != 4 or header.get_string_from_ascii() != "glTF":
        file.close()
        return false
    file.seek(0)
    var actual_hash := _sha256_file(file)
    file.close()
    return actual_hash == expected_hash

func _request_file(url: String, destination: String) -> Dictionary:
    var absolute_path := ProjectSettings.globalize_path(destination)
    for attempt in range(3):
        if FileAccess.file_exists(destination):
            DirAccess.remove_absolute(absolute_path)
        _http.download_file = absolute_path
        var request_error := _http.request(url)
        if request_error != OK:
            _http.download_file = ""
            if attempt < 2:
                await get_tree().create_timer(float(attempt + 1)).timeout
                continue
            return {"ok": false, "error": "HTTP request error %d" % request_error}

        var result: Array = await _http.request_completed
        _http.download_file = ""
        var request_result := int(result[0])
        var status_code := int(result[1])
        if request_result == HTTPRequest.RESULT_SUCCESS and status_code == 200 and FileAccess.file_exists(destination):
            return {"ok": true}
        if FileAccess.file_exists(destination):
            DirAccess.remove_absolute(absolute_path)
        if attempt < 2:
            await get_tree().create_timer(float(attempt + 1)).timeout
        else:
            return {"ok": false, "error": "HTTP %d (result %d)" % [status_code, request_result]}
    return {"ok": false, "error": "исчерпаны повторные попытки загрузки"}

func _request_bytes(url: String) -> Dictionary:
    var request_error := _http.request(url)
    if request_error != OK:
        return {"ok": false, "error": "HTTP request error %d" % request_error}
    var result: Array = await _http.request_completed
    var request_result := int(result[0])
    var status_code := int(result[1])
    var body: PackedByteArray = result[3]
    if request_result != HTTPRequest.RESULT_SUCCESS or status_code != 200:
        return {"ok": false, "error": "HTTP %d (result %d)" % [status_code, request_result]}
    return {"ok": true, "body": body}

func _sha256(data: PackedByteArray) -> String:
    var context := HashingContext.new()
    if context.start(HashingContext.HASH_SHA256) != OK:
        return ""
    context.update(data)
    return context.finish().hex_encode()

func _sha256_file(file: FileAccess) -> String:
    var context := HashingContext.new()
    if context.start(HashingContext.HASH_SHA256) != OK:
        return ""
    while not file.eof_reached():
        var chunk := file.get_buffer(1024 * 1024)
        if chunk.is_empty():
            break
        context.update(chunk)
    return context.finish().hex_encode()
