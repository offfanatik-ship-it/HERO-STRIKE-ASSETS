extends Control
## Reference-matched menu: the artwork (including logo and labels) is baked into
## menu_bg_final.png. Only the four artwork-matched TextureButtons are interactive.

const FINAL_BACKGROUND := "res://UI/Backgrounds/menu_bg_final.png"
const VIDEO_BACKGROUND := "res://assets/ui/menu_background.ogv"
# The Android/Web build workflow converts the uploaded MP4 into this OGV resource before import.
# Hit polygons follow the slanted artwork silhouettes in the approved 1648x928 menu.
# These are normalized to the full background, not rectangular button bounds.
var BUTTON_POLYGONS := {
	"play": PackedVector2Array([
		Vector2(1123.0 / 1648.0, 452.0 / 928.0),
		Vector2(1155.0 / 1648.0, 395.0 / 928.0),
		Vector2(1572.0 / 1648.0, 395.0 / 928.0),
		Vector2(1590.0 / 1648.0, 452.0 / 928.0),
		Vector2(1567.0 / 1648.0, 509.0 / 928.0),
		Vector2(1154.0 / 1648.0, 509.0 / 928.0)
	]),
	"settings": PackedVector2Array([
		Vector2(1123.0 / 1648.0, 592.0 / 928.0),
		Vector2(1155.0 / 1648.0, 538.0 / 928.0),
		Vector2(1571.0 / 1648.0, 538.0 / 928.0),
		Vector2(1588.0 / 1648.0, 592.0 / 928.0),
		Vector2(1565.0 / 1648.0, 646.0 / 928.0),
		Vector2(1153.0 / 1648.0, 646.0 / 928.0)
	]),
	"exit": PackedVector2Array([
		Vector2(1123.0 / 1648.0, 722.0 / 928.0),
		Vector2(1155.0 / 1648.0, 668.0 / 928.0),
		Vector2(1571.0 / 1648.0, 668.0 / 928.0),
		Vector2(1588.0 / 1648.0, 722.0 / 928.0),
		Vector2(1565.0 / 1648.0, 776.0 / 928.0),
		Vector2(1153.0 / 1648.0, 776.0 / 928.0)
	]),
	"gear": PackedVector2Array([
		Vector2(1579.0 / 1648.0, 33.0 / 928.0),
		Vector2(1593.0 / 1648.0, 36.0 / 928.0),
		Vector2(1603.0 / 1648.0, 46.0 / 928.0),
		Vector2(1606.0 / 1648.0, 60.0 / 928.0),
		Vector2(1603.0 / 1648.0, 74.0 / 928.0),
		Vector2(1593.0 / 1648.0, 84.0 / 928.0),
		Vector2(1579.0 / 1648.0, 87.0 / 928.0),
		Vector2(1565.0 / 1648.0, 84.0 / 928.0),
		Vector2(1555.0 / 1648.0, 74.0 / 928.0),
		Vector2(1552.0 / 1648.0, 60.0 / 928.0),
		Vector2(1555.0 / 1648.0, 46.0 / 928.0),
		Vector2(1565.0 / 1648.0, 36.0 / 928.0)
	])
}

class ArtworkHitButton extends Control:
	signal pressed
	var hit_polygon: PackedVector2Array = PackedVector2Array()
	var _pointer_down := false

	func _has_point(point: Vector2) -> bool:
		if size.x <= 0.0 or size.y <= 0.0:
			return false
		return Geometry2D.is_point_in_polygon(point / size, hit_polygon)

	func _draw() -> void:
		if not _pointer_down or hit_polygon.is_empty():
			return
		var points := PackedVector2Array()
		for point in hit_polygon:
			points.append(point * size)
		draw_colored_polygon(points, Color(0.55, 0.82, 1.0, 0.20))
		points.append(points[0])
		draw_polyline(points, Color(0.78, 0.92, 1.0, 0.82), 2.0, true)

	func _gui_input(event: InputEvent) -> void:
		if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
			if event.pressed:
				_pointer_down = true
				queue_redraw()
				accept_event()
			elif _pointer_down:
				_pointer_down = false
				queue_redraw()
				pressed.emit()
				accept_event()
		elif event is InputEventScreenTouch:
			if event.pressed:
				_pointer_down = true
				queue_redraw()
				accept_event()
			elif _pointer_down:
				_pointer_down = false
				queue_redraw()
				pressed.emit()
				accept_event()
		elif event is InputEventKey and event.pressed and not event.echo:
			if event.keycode == KEY_ENTER or event.keycode == KEY_SPACE:
				_pointer_down = true
				queue_redraw()
				pressed.emit()
				_pointer_down = false
				queue_redraw()
				accept_event()


var _artwork: Texture2D
var _artwork_area: Control
var _main_buttons: Array[Control] = []
var _settings_panel: PanelContainer
var _maps_panel: PanelContainer
var _notice_panel: PanelContainer
var _notice_map_label: Label
var _cloud_status_label: Label
var _startup_panel: PanelContainer
var _startup_status_label: Label
var _startup_retry_button: Button
var _startup_progress_bar: ProgressBar
var _startup_speed_label: Label
var _last_progress_bytes := 0
var _last_progress_msec := 0
var _current_speed := 0.0
var _startup_queue: Array[Dictionary] = []
var _startup_index := 0
var _startup_loading := false
var _selected_map_id := ""
var _play_selected_button: Button
var _quality_option: OptionButton
var _hd_install_button: Button
var _hd_status_label: Label
var _character_panel: PanelContainer
var _character_background: TextureRect


func _ready() -> void:
	# Restart the soundtrack from the beginning when the main menu opens.
	MenuMusic.play_from_start()
	_artwork = load(FINAL_BACKGROUND) as Texture2D
	if _artwork == null:
		push_error("Required menu artwork is missing: " + FINAL_BACKGROUND)
		return

	_build_artwork_canvas()
	_build_artwork_buttons()
	_build_settings_panel()
	_build_maps_panel()
	_build_character_selection_panel()
	_build_notice_panel()
	_build_startup_panel()
	# Keep startup dialogs mutually exclusive.
	_settings_panel.hide()
	_maps_panel.hide()
	_notice_panel.show()
	_startup_panel.hide()
	get_viewport().size_changed.connect(_layout_panels)
	_layout_panels()
	CloudMapService.catalog_loaded.connect(_on_cloud_catalog_loaded)
	CloudMapService.download_progress.connect(_on_cloud_progress)
	CloudMapService.download_finished.connect(_on_cloud_download_finished)
	CloudMapService.map_load_progress.connect(_on_map_load_progress)
	CloudMapService.operation_failed.connect(_on_cloud_error)
	CloudCharacterService.character_download_progress.connect(_on_character_download_progress)
	CloudCharacterService.operation_failed.connect(_on_cloud_error)
	CloudHDResourceService.catalog_ready.connect(_refresh_hd_controls)
	CloudHDResourceService.download_progress.connect(_on_hd_download_progress)
	CloudHDResourceService.installed.connect(_on_hd_resources_installed)
	CloudHDResourceService.operation_failed.connect(_on_hd_resource_error)
	CloudHDResourceService.refresh_catalog()
	_on_cloud_catalog_loaded(CloudMapService.catalog)
	_finish_startup_preload()


func _build_artwork_canvas() -> void:
	# Full-viewport artwork: no FIT container, therefore no letterbox bars.
	# The complete approved composition remains visible on every aspect ratio.
	_artwork_area = Control.new()
	_artwork_area.name = "ArtworkCoordinateSpace"
	_artwork_area.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_artwork_area.mouse_filter = Control.MOUSE_FILTER_PASS
	add_child(_artwork_area)

	var video_stream := load(VIDEO_BACKGROUND) as VideoStream
	if video_stream != null:
		var video_player := VideoStreamPlayer.new()
		video_player.name = "AnimatedMenuBackground"
		video_player.stream = video_stream
		video_player.expand = true
		video_player.loop = true
		video_player.volume_db = -80.0
		video_player.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		video_player.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_artwork_area.add_child(video_player)
		# Keep looping even if the decoder emits finished at the end of the stream.
		video_player.finished.connect(func() -> void:
			if is_instance_valid(video_player):
				video_player.play()
		)
		video_player.play()
	else:
		push_warning("Animated menu video is unavailable; using static artwork.")
		var background := TextureRect.new()
		background.name = "FinalMenuBackgroundFallback"
		background.texture = _artwork
		background.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		background.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		background.stretch_mode = TextureRect.STRETCH_SCALE
		background.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_artwork_area.add_child(background)


func _build_artwork_buttons() -> void:
	_add_artwork_button("play", _show_maps)
	_add_artwork_button("settings", _show_settings)
	_add_artwork_button("exit", _on_exit_pressed)
	_add_artwork_button("gear", _show_settings)


func _add_artwork_button(button_id: String, callback: Callable) -> void:
	var button := ArtworkHitButton.new()
	button.name = "ArtworkHitArea_" + button_id
	button.hit_polygon = BUTTON_POLYGONS[button_id]
	button.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	button.mouse_filter = Control.MOUSE_FILTER_STOP
	button.focus_mode = Control.FOCUS_ALL
	button.pressed.connect(callback)
	_artwork_area.add_child(button)
	_main_buttons.append(button)

func _build_settings_panel() -> void:
	_settings_panel = _make_panel("SettingsPanel", Vector2(620, 700))
	var content := VBoxContainer.new()
	content.add_theme_constant_override("separation", 16)
	_settings_panel.add_child(content)
	content.add_child(_make_heading("НАСТРОЙКИ"))

	content.add_child(_make_label("Качество графики"))
	var quality := OptionButton.new()
	_quality_option = quality
	quality.name = "QualityOption"
	quality.add_item("LOW", 0)
	quality.add_item("MEDIUM", 1)
	quality.add_item("ULTRA", 2)
	quality.set_item_disabled(1, not CloudHDResourceService.is_installed())
	quality.set_item_disabled(2, not CloudHDResourceService.is_installed())
	quality.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var quality_index := 1
	match Settings.quality:
		"LOW": quality_index = 0
		"HIGH": quality_index = 2
	quality.select(quality_index)
	quality.item_selected.connect(_on_quality_selected)
	content.add_child(quality)

	content.add_child(_make_label("Частота кадров"))
	var fps := OptionButton.new()
	fps.name = "FpsOption"
	for value in [60, 90, 120]:
		fps.add_item("%d FPS" % value, value)
	fps.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var fps_index := [60, 90, 120].find(Settings.max_fps)
	fps.select(maxi(fps_index, 0))
	fps.item_selected.connect(_on_fps_selected.bind(fps))
	content.add_child(fps)

	var controls_editor := _make_panel_button("НАСТРОЙКА КНОПОК")
	controls_editor.name = "OpenControlLayoutEditor"
	controls_editor.pressed.connect(_open_control_layout_editor)
	content.add_child(controls_editor)

	content.add_child(_make_label("Фильтрация текстур"))
	var filtering := OptionButton.new()
	filtering.name = "TextureFilteringOption"
	for value in ["X2", "X4", "X6"]:
		filtering.add_item(value)
	filtering.select(0)
	filtering.disabled = true
	filtering.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	content.add_child(filtering)

	_hd_status_label = _make_label("HD-ресурсы: проверка облачного каталога…")
	_hd_status_label.name = "HDResourceStatus"
	content.add_child(_hd_status_label)
	_hd_install_button = _make_panel_button("УСТАНОВИТЬ HD РЕСУРСЫ")
	_hd_install_button.name = "InstallHDResourcesButton"
	_hd_install_button.pressed.connect(_on_hd_install_pressed)
	content.add_child(_hd_install_button)
	_refresh_hd_controls()

	content.add_child(_make_label("Целевое устройство: Redmi Note 9"))
	var back := _make_panel_button("НАЗАД")
	back.pressed.connect(_show_main_menu)
	content.add_child(back)


func _build_maps_panel() -> void:
	_maps_panel = _make_panel("NewMapSelectionPanel", Vector2(760, 600))
	var content := VBoxContainer.new()
	content.add_theme_constant_override("separation", 14)
	_maps_panel.add_child(content)
	content.add_child(_make_heading("ВЫБОР КАРТЫ"))
	_cloud_status_label = _make_label("Выберите карту")
	content.add_child(_cloud_status_label)
	var scroll := ScrollContainer.new()
	scroll.name = "MapListScroll"
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	content.add_child(scroll)
	var list := VBoxContainer.new()
	list.name = "MapList"
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(list)
	_play_selected_button = _make_panel_button("ИГРАТЬ")
	_play_selected_button.disabled = true
	_play_selected_button.pressed.connect(_on_play_selected_map)
	content.add_child(_play_selected_button)
	var back := _make_panel_button("НАЗАД")
	back.pressed.connect(_show_main_menu)
	content.add_child(back)
	_rebuild_map_buttons(list)


func _add_map_card(content: VBoxContainer, map_info: Dictionary, installed: bool) -> void:
	var map_id := str(map_info.get("id", ""))
	var title := str(map_info.get("title", map_id))
	var card := _make_panel_button("🗺   " + title + ("\nУСТАНОВЛЕНА" if installed else "\nДОСТУПНА ДЛЯ ЗАГРУЗКИ"))
	card.name = ("InstalledMap_" if installed else "DownloadMap_") + map_id
	card.custom_minimum_size = Vector2(0, 94)
	if installed:
		card.pressed.connect(_on_map_card_selected.bind(map_id))
	else:
		card.pressed.connect(CloudMapService.download_map.bind(map_id))
	content.add_child(card)


func _rebuild_map_buttons(content: VBoxContainer) -> void:
	for child in content.get_children():
		content.remove_child(child)
		child.queue_free()
	_selected_map_id = ""
	_play_selected_button.disabled = true
	var installed := _load_downloaded_maps()
	var seen := {}
	for map_info in installed:
		var local_id := str(map_info.get("id", ""))
		if local_id.is_empty() or seen.has(local_id):
			continue
		seen[local_id] = true
		_add_map_card(content, map_info, true)
	for map_info in CloudMapService.catalog:
		var map_id := str(map_info.get("id", ""))
		if map_id.is_empty() or seen.has(map_id):
			continue
		seen[map_id] = true
		_add_map_card(content, map_info, false)
	if content.get_child_count() == 0:
		content.add_child(_make_label("Карты пока не установлены. Подключитесь к сети, чтобы получить каталог."))


func _on_map_card_selected(map_id: String) -> void:
	_selected_map_id = map_id
	_play_selected_button.disabled = false
	_cloud_status_label.text = "Выбрана карта: %s. Нажмите «ИГРАТЬ»." % map_id


func _on_play_selected_map() -> void:
	if _selected_map_id.is_empty():
		return
	await _on_map_selected(_selected_map_id)

func _on_cloud_catalog_loaded(maps: Array) -> void:
	_cloud_status_label.text = "Установлено: %d  •  Доступно в облаке: %d" % [_load_downloaded_maps().size(), maps.size()]
	_rebuild_map_buttons(_maps_panel.get_node("VBoxContainer/MapListScroll/MapList"))

func _on_cloud_progress(map_id: String, downloaded: int, total: int) -> void:
	var percent := 0
	if total > 0:
		percent = int(float(downloaded) * 100.0 / float(total))
	var now_msec := Time.get_ticks_msec()
	if _last_progress_msec > 0 and now_msec > _last_progress_msec and downloaded >= _last_progress_bytes:
		var elapsed_seconds := float(now_msec - _last_progress_msec) / 1000.0
		if elapsed_seconds > 0.0:
			_current_speed = float(downloaded - _last_progress_bytes) / elapsed_seconds
	_last_progress_msec = now_msec
	_last_progress_bytes = downloaded
	var message := "Загрузка %s: %d%% (%s / %s)" % [map_id, percent, String.humanize_size(downloaded), String.humanize_size(total)]
	_cloud_status_label.text = message
	if _startup_loading:
		_startup_status_label.text = message
		_startup_progress_bar.value = percent
		var speed_text := "Скорость: рассчитывается..."
		if _current_speed > 1.0:
			speed_text = "Скорость: %s/с" % String.humanize_size(int(_current_speed))
			if total > downloaded:
				var eta_seconds := int(ceil(float(total - downloaded) / _current_speed))
				speed_text += " • Осталось: %02d:%02d" % [eta_seconds / 60, eta_seconds % 60]
		_startup_speed_label.text = speed_text

func _on_cloud_download_finished(map_id: String, _install_path: String) -> void:
	_cloud_status_label.text = "Карта %s установлена. Нажмите «ВЫБРАТЬ», чтобы запустить её." % map_id
	_rebuild_map_buttons(_maps_panel.get_node("VBoxContainer/MapListScroll/MapList"))

func _on_map_load_progress(map_id: String, completed: int, total: int) -> void:
	var percent := 0
	if total > 0:
		percent = int(float(completed) * 100.0 / float(total))
	_cloud_status_label.text = "Подготовка %s: %d%% (%d / %d)" % [map_id, percent, completed, total]
	if _startup_panel.visible:
		_startup_status_label.text = "Загрузка игровой карты: %s" % map_id
		_startup_progress_bar.value = percent


func _on_cloud_error(message: String) -> void:
	_cloud_status_label.text = message
	if _startup_panel != null and _startup_panel.visible:
		_startup_status_label.text = message

func _on_character_download_progress(character_id: String, downloaded: int, total: int) -> void:
	var percent := int(float(downloaded) * 100.0 / float(total)) if total > 0 else 0
	_startup_status_label.text = "Загрузка персонажа %s: %d%% (%s / %s)" % [character_id, percent, String.humanize_size(downloaded), String.humanize_size(total)]
	_startup_progress_bar.value = percent
	_startup_speed_label.text = "Сохранение модели в памяти Android…"


func _load_downloaded_maps() -> Array[Dictionary]:
	var found: Array[Dictionary] = []
	var resources_path := "user://resources"
	var directory := DirAccess.open(resources_path)
	if directory == null:
		return found
	for map_id in directory.get_directories():
		var manifest_path := resources_path.path_join(map_id).path_join("manifest.json")
		if not FileAccess.file_exists(manifest_path):
			continue
		var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(manifest_path))
		if parsed is Dictionary and str(parsed.get("id", "")) == map_id:
			found.append(parsed)
	found.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		return str(a.get("title", a.get("id", ""))) < str(b.get("title", b.get("id", ""))))
	return found


func _build_startup_panel() -> void:
	_startup_panel = _make_panel("StartupResourcePreloader", Vector2(720, 380))
	var content := VBoxContainer.new()
	content.add_theme_constant_override("separation", 18)
	_startup_panel.add_child(content)
	content.add_child(_make_heading("ПОДГОТОВКА HERO STRIKE"))
	_startup_status_label = _make_label("Проверка ресурсов...")
	_startup_status_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	content.add_child(_startup_status_label)
	_startup_progress_bar = ProgressBar.new()
	_startup_progress_bar.name = "ResourceDownloadProgress"
	_startup_progress_bar.min_value = 0
	_startup_progress_bar.max_value = 100
	_startup_progress_bar.value = 0
	_startup_progress_bar.show_percentage = true
	_startup_progress_bar.custom_minimum_size = Vector2(0, 28)
	_startup_progress_bar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	content.add_child(_startup_progress_bar)
	_startup_speed_label = _make_label("Скорость: рассчитывается...")
	_startup_speed_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	content.add_child(_startup_speed_label)
	_startup_retry_button = _make_panel_button("ПОВТОРИТЬ")
	_startup_retry_button.pressed.connect(_retry_startup_preload)
	content.add_child(_startup_retry_button)
	_startup_retry_button.hide()
	_startup_panel.hide()


func _show_startup(message: String) -> void:
	_startup_loading = true
	_startup_status_label.text = message
	_startup_retry_button.hide()
	for button in _main_buttons:
		button.hide()
	_settings_panel.hide()
	_maps_panel.hide()
	_notice_panel.hide()
	_startup_panel.show()


func _start_next_startup_download() -> void:
	if _startup_index >= _startup_queue.size():
		_finish_startup_preload()
		return
	var map_info: Dictionary = _startup_queue[_startup_index]
	var title := str(map_info.get("title", map_info.get("id", "ресурс")))
	_last_progress_bytes = 0
	_last_progress_msec = 0
	_current_speed = 0.0
	_startup_progress_bar.value = 0
	_startup_speed_label.text = "Скорость: рассчитывается..."
	_show_startup("Автоматическая загрузка ресурсов\n%s\nПакет %d из %d" % [title, _startup_index + 1, _startup_queue.size()])
	CloudMapService.download_map(str(map_info.get("id", "")))


func _finish_startup_preload() -> void:
	_startup_loading = false
	_startup_panel.hide()
	# Show only the development notice after all resources are ready.
	for button in _main_buttons:
		button.hide()
	_settings_panel.hide()
	_maps_panel.hide()
	_notice_panel.show()


func _retry_startup_preload() -> void:
	_startup_retry_button.hide()
	_show_startup("Повторная проверка восьми базовых персонажей…")
	if CloudCharacterService.character_catalog.is_empty():
		CloudCharacterService.refresh_catalog()
	for character_id in ["saitama", "yuji-itadori", "meliodas", "gabimaru", "ichigo", "albedo", "naruto", "sung-jin-woo"]:
		var character_path: String = await CloudCharacterService.ensure_character(character_id)
		if character_path.is_empty() or not FileAccess.file_exists(character_path):
			_startup_loading = false
			_startup_status_label.text = "Не удалось установить базовую модель %s. Нажмите «ПОВТОРИТЬ»." % character_id
			_startup_retry_button.show()
			return
	_finish_startup_preload()


func _build_notice_panel() -> void:
	_notice_panel = _make_panel("DevelopmentNotice", Vector2(640, 310))
	var content := VBoxContainer.new()
	content.add_theme_constant_override("separation", 16)
	_notice_panel.add_child(content)
	content.add_child(_make_heading("ИГРА В РАЗРАБОТКЕ"))
	_notice_map_label = _make_label("Выбранная карта: " + Settings.selected_map)
	content.add_child(_notice_map_label)
	var understood := _make_panel_button("ПОНЯТНО")
	understood.pressed.connect(_show_main_menu)
	content.add_child(understood)

func _make_panel(node_name: String, panel_size: Vector2) -> PanelContainer:
	var panel := PanelContainer.new()
	panel.name = node_name
	panel.custom_minimum_size = panel_size
	panel.anchor_left = 0.5
	panel.anchor_right = 0.5
	panel.anchor_top = 0.5
	panel.anchor_bottom = 0.5
	panel.offset_left = -panel_size.x * 0.5
	panel.offset_right = panel_size.x * 0.5
	panel.offset_top = -panel_size.y * 0.5
	panel.offset_bottom = panel_size.y * 0.5
	panel.pivot_offset = panel_size * 0.5
	panel.add_theme_stylebox_override("panel", _panel_style())
	add_child(panel)
	return panel


func _layout_panels() -> void:
	var viewport_size := get_viewport_rect().size
	if viewport_size.x <= 0.0 or viewport_size.y <= 0.0:
		return
	var panels: Array[Control] = [_settings_panel, _maps_panel, _notice_panel, _startup_panel, _character_panel]
	for panel in panels:
		if not is_instance_valid(panel):
			continue
		var base_size := panel.custom_minimum_size
		if base_size.x <= 0.0 or base_size.y <= 0.0:
			continue
		var available_width := maxf(1.0, viewport_size.x - 24.0)
		var available_height := maxf(1.0, viewport_size.y - 24.0)
		var scale_factor := minf(1.0, minf(available_width / base_size.x, available_height / base_size.y))
		panel.scale = Vector2.ONE * scale_factor


func _panel_style() -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.035, 0.045, 0.12, 0.97)
	style.border_color = Color(0.30, 0.72, 1.0, 0.98)
	style.set_border_width_all(2)
	style.set_corner_radius_all(14)
	style.set_content_margin_all(28)
	return style


func _make_heading(value: String) -> Label:
	var label := _make_label(value)
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.add_theme_font_size_override("font_size", 30)
	return label


func _make_label(value: String) -> Label:
	var label := Label.new()
	label.text = value
	label.add_theme_font_size_override("font_size", 20)
	label.add_theme_color_override("font_color", Color(0.94, 0.96, 1.0))
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	return label


func _make_panel_button(value: String) -> Button:
	var button := Button.new()
	button.text = value
	button.custom_minimum_size = Vector2(0, 62)
	button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	button.add_theme_font_size_override("font_size", 23)
	var normal := StyleBoxFlat.new()
	normal.bg_color = Color(0.025, 0.075, 0.16, 0.98)
	normal.border_color = Color(0.28, 0.76, 1.0, 1.0)
	var hover := StyleBoxFlat.new()
	hover.bg_color = Color(0.055, 0.19, 0.31, 1.0)
	hover.border_color = Color(0.62, 0.91, 1.0, 1.0)
	var pressed := StyleBoxFlat.new()
	pressed.bg_color = Color(0.025, 0.12, 0.23, 1.0)
	pressed.border_color = Color(0.42, 0.82, 1.0, 1.0)
	for style in [normal, hover, pressed]:
		style.set_border_width_all(2)
		style.set_corner_radius_all(9)
		style.set_content_margin_all(12)
	button.add_theme_stylebox_override("normal", normal)
	button.add_theme_stylebox_override("hover", hover)
	button.add_theme_stylebox_override("pressed", pressed)
	button.add_theme_color_override("font_color", Color(0.91, 0.97, 1.0))
	button.add_theme_color_override("font_hover_color", Color.WHITE)
	return button


func _show_main_menu() -> void:
	for button in _main_buttons:
		button.show()
	_settings_panel.hide()
	_maps_panel.hide()
	_notice_panel.hide()
	_startup_panel.hide()


func _show_settings() -> void:
	for button in _main_buttons:
		button.hide()
	_settings_panel.show()
	_maps_panel.hide()
	_notice_panel.hide()
	_startup_panel.hide()


func _show_maps() -> void:
	for button in _main_buttons:
		button.hide()
	_settings_panel.hide()
	_maps_panel.show()
	_notice_panel.hide()
	_startup_panel.hide()



func _refresh_hd_controls() -> void:
	if _hd_status_label == null or _hd_install_button == null:
		return
	var installed := CloudHDResourceService.is_installed()
	var available := CloudHDResourceService.is_available()
	if installed:
		_hd_status_label.text = "HD-ресурсы установлены. Доступны MEDIUM и ULTRA."
		_hd_install_button.text = "HD-РЕСУРСЫ УСТАНОВЛЕНЫ"
		_hd_install_button.disabled = true
	else:
		_hd_status_label.text = "HD-пакет доступен для загрузки." if available else "HD-пакет ещё не опубликован в облачном каталоге."
		_hd_install_button.text = "УСТАНОВИТЬ HD РЕСУРСЫ"
		_hd_install_button.disabled = not available
	if _quality_option != null:
		_quality_option.set_item_disabled(1, not installed)
		_quality_option.set_item_disabled(2, not installed)
		if not installed:
			_quality_option.select(0)
			if Settings.quality != Settings.QUALITY_LOW:
				Settings.set_quality(Settings.QUALITY_LOW)

func _on_hd_install_pressed() -> void:
	_hd_install_button.disabled = true
	_hd_status_label.text = "Подготовка загрузки HD-ресурсов…"
	CloudHDResourceService.download_hd_resources()

func _on_hd_download_progress(downloaded: int, total: int) -> void:
	var percent := int(float(downloaded) * 100.0 / float(total)) if total > 0 else 0
	_hd_status_label.text = "Загрузка HD-ресурсов: %d%% (%s / %s)" % [percent, String.humanize_size(downloaded), String.humanize_size(total)]

func _on_hd_resources_installed() -> void:
	_refresh_hd_controls()
	_hd_status_label.text = "HD-ресурсы установлены. Теперь доступны MEDIUM и ULTRA."

func _on_hd_resource_error(message: String) -> void:
	_refresh_hd_controls()
	_hd_status_label.text = message

func _on_quality_selected(index: int) -> void:
	var values: Array[String] = ["LOW", "MEDIUM", "ULTRA"]
	if index > 0 and not CloudHDResourceService.is_installed():
		if _quality_option != null:
			_quality_option.select(0)
		return
	Settings.set_quality(values[index])


func _on_fps_selected(index: int, option: OptionButton) -> void:
	Settings.set_max_fps(int(option.get_item_id(index)))


func _build_character_selection_panel() -> void:
	# The final main-menu buttons are baked into menu_bg_final.png. Replace the
	# complete artwork layer with the clean background while selecting a hero.
	_character_background = TextureRect.new()
	_character_background.name = "CharacterSelectionBackground"
	_character_background.texture = load("res://UI/Backgrounds/menu_bg_raw.png") as Texture2D
	_character_background.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_character_background.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_character_background.stretch_mode = TextureRect.STRETCH_SCALE
	_character_background.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_character_background)
	move_child(_character_background, 0)
	_character_background.hide()
	_character_panel = preload("res://CharacterSelectionPanel.gd").new()
	_character_panel.confirmed.connect(_on_character_confirmed)
	_character_panel.back_requested.connect(_on_character_back)
	add_child(_character_panel)
	_character_panel.hide()
	_layout_panels()


func _on_character_back() -> void:
	if _character_panel != null:
		_character_panel.hide()
	if is_instance_valid(_character_background):
		_character_background.hide()
	_artwork_area.show()
	for button in _main_buttons:
		button.hide()
	_maps_panel.show()


func _on_map_selected(map_id: String) -> void:
	if _startup_loading:
		return
	Settings.set_selected_map(map_id)
	_artwork_area.hide()
	if is_instance_valid(_character_background):
		_character_background.show()
	for button in _main_buttons:
		button.hide()
	_maps_panel.hide()
	_settings_panel.hide()
	_notice_panel.hide()
	_startup_panel.hide()
	_character_panel.show()
	_character_panel.load_portraits()


func _on_character_confirmed(character_id: String) -> void:
	if character_id.is_empty() or _startup_loading:
		return
	Settings.set_selected_character(character_id)
	_character_panel.hide()
	await _launch_selected_map()


func _launch_selected_map() -> void:
	var map_id := Settings.selected_map
	if map_id.is_empty():
		_maps_panel.show()
		return
	_show_startup("Открываем карту %s с бойцом %s…" % [map_id, Settings.selected_character])
	var launched: bool = await CloudMapService.launch_installed_map(map_id)
	_startup_loading = false
	if not launched:
		_startup_panel.hide()
		_maps_panel.show()
		_cloud_status_label.text = "Карта не запустилась. Повторного скачивания не выполнялось."

func _on_exit_pressed() -> void:
	get_tree().quit()

func _open_control_layout_editor() -> void:
	var editor = preload("res://ControlLayoutEditor.gd").new()
	editor.name = "ControlLayoutEditor"
	editor.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(editor)
