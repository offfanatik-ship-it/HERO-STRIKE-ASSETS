extends Control
## Runs before the main menu. The menu scene is not created until cloud resources are ready.

const NEXT_SCENE := "res://MainMenu.tscn"
const REQUIRED_CHARACTER_IDS: Array[String] = ["saitama", "yuji-itadori", "meliodas", "gabimaru", "ichigo", "albedo", "naruto", "sung-jin-woo"]
const REQUIRED_MAP_IDS: Array[String] = ["morthea"]

var _queue: Array[Dictionary] = []
var _index := 0
var _panel: PanelContainer
var _status: Label
var _progress: ProgressBar
var _retry: Button
var _speed: Label
var _last_bytes := 0
var _last_msec := 0
var _speed_bps := 0.0
var _loading_character := false
var _maps_complete := false

func _ready() -> void:
	DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN)
	# Start the APK-bundled soundtrack as soon as resource preparation begins.
	MenuMusic.play_from_start()
	_build_ui()
	CloudMapService.catalog_loaded.connect(_on_catalog_loaded)
	CloudMapService.download_progress.connect(_on_download_progress)
	CloudMapService.download_finished.connect(_on_download_finished)
	CloudMapService.operation_failed.connect(_on_operation_failed)
	CloudCharacterService.character_download_progress.connect(_on_character_download_progress)
	CloudCharacterService.operation_failed.connect(_on_character_operation_failed)
	_status.text = "Подключение к облаку и проверка ресурсов..."
	CloudMapService.refresh_catalog()

func _build_ui() -> void:
	var bg := ColorRect.new()
	bg.color = Color(0.012, 0.016, 0.035, 1.0)
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(bg)
	_panel = PanelContainer.new()
	_panel.anchor_left = 0.5
	_panel.anchor_right = 0.5
	_panel.anchor_top = 0.5
	_panel.anchor_bottom = 0.5
	_panel.offset_left = -340
	_panel.offset_right = 340
	_panel.offset_top = -170
	_panel.offset_bottom = 170
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.035, 0.045, 0.12, 0.97)
	style.border_color = Color(0.30, 0.72, 1.0, 0.98)
	style.set_border_width_all(2)
	style.set_corner_radius_all(14)
	style.set_content_margin_all(24)
	_panel.add_theme_stylebox_override("panel", style)
	add_child(_panel)
	var content := VBoxContainer.new()
	content.add_theme_constant_override("separation", 16)
	_panel.add_child(content)
	var heading := Label.new()
	heading.text = "ПОДГОТОВКА HERO STRIKE"
	heading.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	heading.add_theme_font_size_override("font_size", 28)
	content.add_child(heading)
	_status = Label.new()
	_status.text = "Проверка ресурсов..."
	_status.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	content.add_child(_status)
	_progress = ProgressBar.new()
	_progress.max_value = 100
	_progress.show_percentage = true
	_progress.custom_minimum_size = Vector2(0, 28)
	content.add_child(_progress)
	_speed = Label.new()
	_speed.text = "Скорость: рассчитывается..."
	_speed.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	content.add_child(_speed)
	_retry = Button.new()
	_retry.text = "ПОВТОРИТЬ"
	_retry.custom_minimum_size = Vector2(0, 56)
	_retry.pressed.connect(_retry_loading)
	content.add_child(_retry)
	_retry.hide()

func _on_catalog_loaded(maps: Array) -> void:
	_queue.clear()
	_index = 0
	for required_id in REQUIRED_MAP_IDS:
		var required_map: Dictionary = {}
		for item in maps:
			if item is Dictionary and str(item.get("id", "")) == required_id:
				required_map = item
				break
		if required_map.is_empty():
			_maps_complete = false
			_status.text = "Обязательная базовая карта отсутствует в облачном каталоге: %s. Главное меню заблокировано." % required_id
			_speed.text = "Проверьте подключение и повторите загрузку."
			_retry.show()
			return
		if not CloudMapService.is_map_installed(required_map):
			_queue.append(required_map)
	if _queue.is_empty():
		_maps_complete = true
		_prepare_required_characters()
	else:
		_maps_complete = false
		_start_next()

func _start_next() -> void:
	if _index >= _queue.size():
		_maps_complete = true
		_prepare_required_characters()
		return
	var item: Dictionary = _queue[_index]
	_last_bytes = 0
	_last_msec = 0
	_speed_bps = 0.0
	_progress.value = 0
	_speed.text = "Скорость: рассчитывается..."
	_status.text = "Автоматическая загрузка ресурсов\n%s\nПакет %d из %d" % [str(item.get("title", item.get("id", "ресурс"))), _index + 1, _queue.size()]
	CloudMapService.download_map(str(item.get("id", "")))

func _on_download_progress(map_id: String, downloaded: int, total: int) -> void:
	var percent := int(float(downloaded) * 100.0 / float(total)) if total > 0 else 0
	_progress.value = percent
	_status.text = "Загрузка %s: %d%% (%s / %s)" % [map_id, percent, String.humanize_size(downloaded), String.humanize_size(total)]
	var now := Time.get_ticks_msec()
	if _last_msec > 0 and now > _last_msec and downloaded >= _last_bytes:
		var elapsed := float(now - _last_msec) / 1000.0
		if elapsed > 0.0:
			_speed_bps = float(downloaded - _last_bytes) / elapsed
	_last_msec = now
	_last_bytes = downloaded
	var line := "Скорость: рассчитывается..."
	if _speed_bps > 1.0:
		line = "Скорость: %s/с" % String.humanize_size(int(_speed_bps))
		if total > downloaded:
			var eta := int(ceil(float(total - downloaded) / _speed_bps))
			line += " • Осталось: %02d:%02d" % [eta / 60, eta % 60]
	_speed.text = line

func _on_download_finished(_map_id: String, _install_path: String) -> void:
	_index += 1
	_start_next()

func _prepare_required_characters() -> void:
	if _loading_character:
		return
	_loading_character = true
	_retry.hide()
	for index in range(REQUIRED_CHARACTER_IDS.size()):
		var character_id := REQUIRED_CHARACTER_IDS[index]
		_progress.value = float(index) * 100.0 / float(REQUIRED_CHARACTER_IDS.size())
		_status.text = "Карта установлена. Проверка базового персонажа %d из %d: %s" % [index + 1, REQUIRED_CHARACTER_IDS.size(), character_id]
		_speed.text = "Проверка файла и SHA-256..."
		var model_path: String = await CloudCharacterService.ensure_character(character_id)
		if model_path.is_empty() or not FileAccess.file_exists(model_path):
			_loading_character = false
			_status.text = "Не удалось установить базовую модель %s. Главное меню заблокировано." % character_id
			_speed.text = "Проверьте интернет и повторите загрузку."
			_retry.show()
			return
	_loading_character = false
	_status.text = "Карта и все 8 базовых персонажей установлены и проверены."
	_progress.value = 100
	_speed.text = "Все обязательные ресурсы готовы."
	await get_tree().process_frame
	_open_menu()
func _on_character_download_progress(character_id: String, downloaded: int, total: int) -> void:
	var percent := int(float(downloaded) * 100.0 / float(total)) if total > 0 else 0
	_progress.value = percent
	_status.text = "Загрузка персонажа %s: %d%% (%s / %s)" % [character_id, percent, String.humanize_size(downloaded), String.humanize_size(total)]

func _on_character_operation_failed(message: String) -> void:
	if _loading_character:
		_status.text = message + "\nГлавное меню не будет открыто без модели. Нажмите «ПОВТОРИТЬ»."
		_retry.show()

func _on_operation_failed(message: String) -> void:
	_status.text = message + "\nПроверьте интернет и нажмите «ПОВТОРИТЬ»."
	_retry.show()

func _retry_loading() -> void:
	_retry.hide()
	if _loading_character or _maps_complete:
		_prepare_required_characters()
	else:
		_status.text = "Повторная проверка обязательной карты в облаке..."
		CloudMapService.refresh_catalog()

func _open_menu() -> void:
	get_tree().change_scene_to_file(NEXT_SCENE)
