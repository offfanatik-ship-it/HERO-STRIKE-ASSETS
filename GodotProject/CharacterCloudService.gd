extends Node
## Downloads and caches playable character assets from the public HERO STRIKE CLOUD manifest.

signal catalog_ready
signal character_download_progress(character_id: String, downloaded: int, total: int)
signal character_download_finished(character_id: String, local_path: String)
signal character_ready(character_id: String, local_path: String)
signal operation_failed(message: String)

const MANIFEST_URL := "https://offfanatik-ship-it.github.io/HERO-STRIKE-ASSETS/manifest.json"
const RESOURCE_ROOT := "user://resources/characters"
const MAX_CHARACTER_BYTES := 512 * 1024 * 1024

var character_catalog: Array[Dictionary] = []
var _manifest_request: HTTPRequest
var _download_request: HTTPRequest
var _active_character: Dictionary = {}
var _active_path := ""
var _downloading := false
var _catalog_loaded := false
var _manifest_loading := false
var _last_progress_time := 0.0

func _ready() -> void:
    _manifest_request = HTTPRequest.new()
    _manifest_request.timeout = 45.0
    _manifest_request.max_redirects = 8
    add_child(_manifest_request)
    _manifest_request.request_completed.connect(_on_manifest_completed)
    _download_request = HTTPRequest.new()
    _download_request.timeout = 0.0
    _download_request.max_redirects = 12
    add_child(_download_request)
    _download_request.request_completed.connect(_on_download_completed)
    refresh_catalog()

func refresh_catalog() -> void:
    _manifest_loading = true
    if _manifest_request.get_http_client_status() != HTTPClient.STATUS_DISCONNECTED:
        _manifest_request.cancel_request()
    var error := _manifest_request.request(MANIFEST_URL, ["Accept: application/json"])
    if error != OK:
        _manifest_loading = false
        operation_failed.emit("Не удалось запросить каталог персонажей: %s" % error)
        catalog_ready.emit()

func _on_manifest_completed(result: int, response_code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
    _manifest_loading = false
    if result != HTTPRequest.RESULT_SUCCESS or response_code != 200:
        _catalog_loaded = false
        operation_failed.emit("Каталог персонажей недоступен (HTTP %d)." % response_code)
        catalog_ready.emit()
        return
    var parsed: Variant = JSON.parse_string(body.get_string_from_utf8())
    if not parsed is Dictionary or not parsed.get("characters", []) is Array:
        _catalog_loaded = false
        operation_failed.emit("В каталоге отсутствует список персонажей.")
        catalog_ready.emit()
        return
    character_catalog.clear()
    for item in parsed.get("characters", []):
        if not item is Dictionary:
            continue
        var character_id := str(item.get("id", ""))
        var url := str(item.get("url", ""))
        var size := int(item.get("size", 0))
        var digest := str(item.get("sha256", ""))
        if _valid_id(character_id) and url.begins_with("https://") and size > 4 and size <= MAX_CHARACTER_BYTES and _valid_sha256(digest) and str(item.get("format", "")).to_lower() == "glb":
            character_catalog.append(item)
    _catalog_loaded = true
    catalog_ready.emit()
    if character_catalog.is_empty():
        operation_failed.emit("В каталоге нет подходящих GLB-персонажей.")
        return
    # Ensure the default playable hero is cached before gameplay is entered.
    await ensure_character("sung-jin-woo")

func ensure_character(character_id: String) -> String:
    if not _catalog_loaded:
        if not _manifest_loading:
            refresh_catalog()
        await catalog_ready
    if not _catalog_loaded:
        operation_failed.emit("Не удалось получить каталог персонажей из облака. Нажмите «ПОВТОРИТЬ».")
        return ""
    var info: Dictionary = {}
    for item in character_catalog:
        if str(item.get("id", "")) == character_id:
            info = item
            break
    if info.is_empty():
        operation_failed.emit("Персонаж отсутствует в облачном каталоге: " + character_id)
        return ""
    var expected_size := int(info.get("size", 0))
    var target := RESOURCE_ROOT.path_join(character_id).path_join("character.glb")
    var absolute_target := ProjectSettings.globalize_path(target)
    if _is_cached_character_valid(info, target):
        var selected_path := get_character_path(character_id)
        character_ready.emit(character_id, selected_path)
        return selected_path
    if _downloading:
        if str(_active_character.get("id", "")) == character_id:
            while _downloading:
                await get_tree().process_frame
            return get_character_path(character_id)
        operation_failed.emit("Загрузка другого персонажа уже выполняется.")
        return ""
    _active_character = info
    _active_path = target
    _downloading = true
    DirAccess.make_dir_recursive_absolute(absolute_target.get_base_dir())
    var partial := target + ".download"
    if FileAccess.file_exists(partial):
        DirAccess.remove_absolute(ProjectSettings.globalize_path(partial))
    _download_request.download_file = partial
    var error := _download_request.request(str(info.get("url", "")), ["User-Agent: HERO-STRIKE-CLOUD/1.0"])
    if error != OK:
        _download_request.download_file = ""
        _downloading = false
        operation_failed.emit("Не удалось начать загрузку персонажа: %s" % error)
        return ""
    while _downloading:
        await get_tree().process_frame
    if FileAccess.file_exists(target):
        var selected_path := get_character_path(character_id)
        character_ready.emit(character_id, selected_path)
        return selected_path
    return ""

func _process(_delta: float) -> void:
    if not _downloading or _download_request.get_http_client_status() == HTTPClient.STATUS_DISCONNECTED:
        return
    var downloaded := _download_request.get_downloaded_bytes()
    var total := int(_active_character.get("size", 0))
    character_download_progress.emit(str(_active_character.get("id", "")), downloaded, total)

func _on_download_completed(result: int, response_code: int, _headers: PackedStringArray, _body: PackedByteArray) -> void:
    var partial := _active_path + ".download"
    _download_request.download_file = ""
    var character_id := str(_active_character.get("id", ""))
    if result != HTTPRequest.RESULT_SUCCESS or response_code != 200 or not FileAccess.file_exists(partial):
        _fail_download("Скачивание персонажа завершилось ошибкой (HTTP %d, код %d)." % [response_code, result], partial)
        return
    var file := FileAccess.open(partial, FileAccess.READ)
    if file == null:
        _fail_download("Не удалось открыть скачанную модель.", partial)
        return
    var actual_size := file.get_length()
    var magic := file.get_buffer(4).get_string_from_ascii()
    file.close()
    if actual_size != int(_active_character.get("size", 0)) or magic != "glTF":
        _fail_download("Модель не прошла проверку размера или GLB-заголовка.", partial)
        return
    var actual_hash := _sha256_file(partial)
    if actual_hash != str(_active_character.get("sha256", "")).to_lower():
        _fail_download("SHA-256 модели не совпадает с облачным каталогом.", partial)
        return
    var final_abs := ProjectSettings.globalize_path(_active_path)
    if FileAccess.file_exists(_active_path):
        DirAccess.remove_absolute(final_abs)
    var rename_error := DirAccess.rename_absolute(ProjectSettings.globalize_path(partial), final_abs)
    if rename_error != OK:
        _fail_download("Не удалось сохранить модель в память приложения Android.", partial)
        return
    var marker := FileAccess.open(_active_path + ".sha256", FileAccess.WRITE)
    if marker != null:
        marker.store_string(str(_active_character.get("sha256", "")).to_lower())
        marker.close()
    _downloading = false
    character_download_finished.emit(character_id, _active_path)
    character_ready.emit(character_id, get_character_path(character_id))

func _fail_download(message: String, partial: String) -> void:
    if FileAccess.file_exists(partial):
        DirAccess.remove_absolute(ProjectSettings.globalize_path(partial))
    _downloading = false
    operation_failed.emit(message)

func _is_cached_character_valid(info: Dictionary, target: String) -> bool:
    if not FileAccess.file_exists(target):
        return false
    var expected_size := int(info.get("size", 0))
    var expected_hash := str(info.get("sha256", "")).to_lower()
    var cached := FileAccess.open(target, FileAccess.READ)
    if cached == null:
        return false
    var valid_header := cached.get_length() == expected_size and cached.get_buffer(4).get_string_from_ascii() == "glTF"
    cached.close()
    if not valid_header:
        return false
    var marker_path := target + ".sha256"
    if FileAccess.file_exists(marker_path):
        if FileAccess.get_file_as_string(marker_path).strip_edges().to_lower() == expected_hash:
            return true
    # Migrate older installs once: verify the existing 123 MB file, then store
    # a tiny checksum marker so subsequent launches never hash/download it again.
    if _sha256_file(target) != expected_hash:
        return false
    var marker := FileAccess.open(marker_path, FileAccess.WRITE)
    if marker != null:
        marker.store_string(expected_hash)
        marker.close()
    return true

func get_character_path(character_id: String) -> String:
    if character_id == "sung-jin-woo" and Settings.quality != Settings.QUALITY_LOW:
        var hd_path := CloudHDResourceService.get_character_path(Settings.quality)
        if not hd_path.is_empty():
            return hd_path
    var path := RESOURCE_ROOT.path_join(character_id).path_join("character.glb")
    if FileAccess.file_exists(path):
        return path
    return ""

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

func _valid_sha256(value: String) -> bool:
    if value.length() != 64:
        return false
    for character in value.to_lower():
        if not "0123456789abcdef".contains(character):
            return false
    return true

func _valid_id(value: String) -> bool:
    if value.is_empty() or value.length() > 64:
        return false
    for character in value:
        if not "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-".contains(character):
            return false
    return true
