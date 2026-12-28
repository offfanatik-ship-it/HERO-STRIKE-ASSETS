extends Control
## Artwork-matched menu with mandatory cloud character installation and character-first flow.

const FINAL_BACKGROUND := "res://UI/Backgrounds/menu_bg_final.png"
const BUTTON_REGIONS := {
    "play": Vector4(0.682, 0.418, 0.964, 0.555),
    "settings": Vector4(0.682, 0.566, 0.964, 0.693),
    "exit": Vector4(0.682, 0.704, 0.964, 0.833),
    "gear": Vector4(0.935, 0.020, 0.972, 0.084)
}

var _artwork: Texture2D
var _artwork_area: Control
var _main_buttons: Array[TextureButton] = []
var _settings_panel: PanelContainer
var _characters_panel: PanelContainer
var _maps_panel: PanelContainer
var _notice_panel: PanelContainer
var _loading_panel: PanelContainer
var _notice_label: Label
var _cloud_status_label: Label
var _hd_status_label: Label
var _character_list: VBoxContainer
var _hd_install_button: Button

func _ready() -> void:
    _artwork = load(FINAL_BACKGROUND) as Texture2D
    if _artwork == null:
        push_error("Required menu artwork is missing: " + FINAL_BACKGROUND)
        return
    CharacterCloud.progress_changed.connect(_on_cloud_progress)
    _build_artwork_canvas()
    _build_artwork_buttons()
    _build_loading_panel()
    _build_settings_panel()
    _build_characters_panel()
    _build_maps_panel()
    _build_notice_panel()
    await _install_required_models()

func _build_artwork_canvas() -> void:
    var aspect := AspectRatioContainer.new()
    aspect.name = "MenuArtworkAspect"
    aspect.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    aspect.ratio = 16.0 / 9.0
    aspect.stretch_mode = AspectRatioContainer.STRETCH_FIT
    aspect.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(aspect)
    _artwork_area = Control.new()
    _artwork_area.name = "ArtworkCoordinateSpace"
    _artwork_area.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    _artwork_area.mouse_filter = Control.MOUSE_FILTER_PASS
    aspect.add_child(_artwork_area)
    var background := TextureRect.new()
    background.name = "FinalMenuBackground"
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
    var bounds: Vector4 = BUTTON_REGIONS[button_id]
    var atlas := AtlasTexture.new()
    atlas.atlas = _artwork
    var image_size := Vector2(_artwork.get_width(), _artwork.get_height())
    var left := bounds.x * image_size.x
    var top := bounds.y * image_size.y
    var right := bounds.z * image_size.x
    var bottom := bounds.w * image_size.y
    atlas.region = Rect2(left, top, right - left, bottom - top)
    var button := TextureButton.new()
    button.name = "ArtworkButton_" + button_id
    button.texture_normal = atlas
    button.texture_hover = atlas
    button.texture_pressed = atlas
    button.texture_focused = atlas
    button.texture_disabled = atlas
    button.ignore_texture_size = true
    button.stretch_mode = TextureButton.STRETCH_SCALE
    button.mouse_filter = Control.MOUSE_FILTER_STOP
    button.focus_mode = Control.FOCUS_ALL
    button.anchor_left = bounds.x
    button.anchor_top = bounds.y
    button.anchor_right = bounds.z
    button.anchor_bottom = bounds.w
    button.offset_left = 0
    button.offset_top = 0
    button.offset_right = 0
    button.offset_bottom = 0
    button.resized.connect(_set_button_pivot.bind(button))
    button.mouse_entered.connect(_animate_button.bind(button, "hover"))
    button.mouse_exited.connect(_animate_button.bind(button, "release"))
    button.button_down.connect(_animate_button.bind(button, "press"))
    button.button_up.connect(_animate_button.bind(button, "release"))
    button.pressed.connect(callback)
    _artwork_area.add_child(button)
    call_deferred("_set_button_pivot", button)
    _main_buttons.append(button)

func _set_button_pivot(button: TextureButton) -> void:
    button.pivot_offset = button.size * 0.5

func _animate_button(button: TextureButton, state: String) -> void:
    var target_scale := Vector2.ONE
    var target_color := Color.WHITE
    var duration := 0.12
    match state:
        "hover":
            target_color = Color(1.15, 1.15, 1.15, 1.0)
            duration = 0.08
        "press":
            target_scale = Vector2(0.97, 0.97)
            target_color = Color(1.25, 1.25, 1.25, 1.0)
            duration = 0.06
        _:
            target_scale = Vector2.ONE
            target_color = Color.WHITE
            duration = 0.12
    var old_tween: Tween = button.get_meta("visual_tween", null)
    if old_tween != null and old_tween.is_running():
        old_tween.kill()
    var tween := create_tween().set_parallel(true)
    tween.set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
    tween.tween_property(button, "scale", target_scale, duration)
    tween.tween_property(button, "modulate", target_color, duration)
    button.set_meta("visual_tween", tween)

func _build_loading_panel() -> void:
    _loading_panel = PanelContainer.new()
    _loading_panel.name = "RequiredCloudResources"
    _loading_panel.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    _loading_panel.z_index = 100
    var overlay := StyleBoxFlat.new()
    overlay.bg_color = Color(0.008, 0.012, 0.035, 0.985)
    overlay.set_content_margin_all(24)
    _loading_panel.add_theme_stylebox_override("panel", overlay)
    add_child(_loading_panel)
    var center := CenterContainer.new()
    center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    _loading_panel.add_child(center)
    var content := VBoxContainer.new()
    content.custom_minimum_size = Vector2(680, 300)
    content.add_theme_constant_override("separation", 18)
    center.add_child(content)
    content.add_child(_make_heading("ЗАГРУЗКА ОБЯЗАТЕЛЬНЫХ РЕСУРСОВ"))
    _cloud_status_label = _make_label("Подключение к облачному хранилищу…")
    _cloud_status_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    content.add_child(_cloud_status_label)
    var retry := _make_panel_button("ПОВТОРИТЬ ЗАГРУЗКУ")
    retry.pressed.connect(_install_required_models)
    retry.name = "RetryCharacterDownload"
    content.add_child(retry)
    _loading_panel.hide()

func _install_required_models() -> void:
    for button in _main_buttons:
        button.hide()
    _hide_all_panels()
    _loading_panel.show()
    _cloud_status_label.text = "Проверка обязательных моделей…"
    var success: bool = await CharacterCloud.install_base_models()
    if success:
        _build_character_buttons()
        _loading_panel.hide()
        _show_main_menu()
    else:
        _cloud_status_label.text = CharacterCloud.last_error
        _loading_panel.show()
        for button in _main_buttons:
            button.hide()

func _on_cloud_progress(message: String) -> void:
    if is_instance_valid(_cloud_status_label):
        _cloud_status_label.text = message

func _build_settings_panel() -> void:
    _settings_panel = _make_panel("SettingsPanel", Vector2(680, 650))
    var content := VBoxContainer.new()
    content.add_theme_constant_override("separation", 14)
    _settings_panel.add_child(content)
    content.add_child(_make_heading("НАСТРОЙКИ"))
    content.add_child(_make_label("Качество графики"))
    var quality := OptionButton.new()
    quality.name = "QualityOption"
    quality.add_item("LOW", 0)
    quality.add_item("MEDIUM", 1)
    quality.add_item("ULTRA", 2)
    quality.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    var quality_index := ["LOW", "MEDIUM", "ULTRA"].find(Settings.quality)
    quality.select(maxi(quality_index, 0))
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
    content.add_child(_make_label("Фильтрация текстур"))
    var filtering := OptionButton.new()
    filtering.name = "TextureFilteringOption"
    for value in ["X2", "X4", "X6"]:
        filtering.add_item(value)
    filtering.select(0)
    filtering.disabled = true
    filtering.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    content.add_child(filtering)
    content.add_child(_make_label("Целевое устройство: Redmi Note 9"))
    _hd_status_label = _make_label("HD-модели не установлены.")
    content.add_child(_hd_status_label)
    _hd_install_button = _make_panel_button("УСТАНОВИТЬ HD-МОДЕЛИ")
    _hd_install_button.pressed.connect(_install_hd_models)
    content.add_child(_hd_install_button)
    var back := _make_panel_button("НАЗАД")
    back.pressed.connect(_show_main_menu)
    content.add_child(back)
    _settings_panel.hide()

func _install_hd_models() -> void:
    _hd_install_button.disabled = true
    _hd_status_label.text = "Установка MEDIUM и ULTRA-моделей…"
    var success: bool = await CharacterCloud.install_hd_models()
    _hd_status_label.text = "HD-модели установлены." if success else CharacterCloud.last_error
    _hd_install_button.disabled = false

func _build_characters_panel() -> void:
    _characters_panel = _make_panel("CharacterSelectionPanel", Vector2(720, 650))
    var content := VBoxContainer.new()
    content.add_theme_constant_override("separation", 14)
    _characters_panel.add_child(content)
    content.add_child(_make_heading("ВЫБОР ПЕРСОНАЖА"))
    _character_list = VBoxContainer.new()
    _character_list.add_theme_constant_override("separation", 10)
    content.add_child(_character_list)
    var back := _make_panel_button("НАЗАД")
    back.pressed.connect(_show_maps)
    content.add_child(back)
    _characters_panel.hide()

func _build_character_buttons() -> void:
    for child in _character_list.get_children():
        child.queue_free()
    for entry in CharacterCloud.characters:
        var character_id := str(entry.get("id", ""))
        var display_name := str(entry.get("name", character_id))
        var button := _make_panel_button(display_name)
        button.pressed.connect(_on_character_selected.bind(character_id))
        _character_list.add_child(button)

func _build_maps_panel() -> void:
    _maps_panel = _make_panel("MapSelectionPanel", Vector2(700, 500))
    var content := VBoxContainer.new()
    content.add_theme_constant_override("separation", 18)
    _maps_panel.add_child(content)
    content.add_child(_make_heading("ВЫБОР КАРТЫ"))
    var maps := _load_downloaded_maps()
    if maps.is_empty():
        content.add_child(_make_label("Карты не загружены. Скачайте ресурсы."))
    else:
        for map_info in maps:
            var map_button := _make_panel_button(str(map_info.get("title", map_info.get("id", "Карта"))))
            map_button.pressed.connect(_on_map_selected.bind(str(map_info.get("id", ""))))
            content.add_child(map_button)
    var back := _make_panel_button("НАЗАД")
    back.pressed.connect(_show_main_menu)
    content.add_child(back)
    _maps_panel.hide()

func _load_downloaded_maps() -> Array[Dictionary]:
    var found: Array[Dictionary] = []
    var directory := DirAccess.open("user://resources")
    if directory == null:
        return found
    for map_id in directory.get_directories():
        var manifest_path := "user://resources".path_join(map_id).path_join("manifest.json")
        if not FileAccess.file_exists(manifest_path):
            continue
        var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(manifest_path))
        if parsed is Dictionary and str(parsed.get("id", "")) == map_id:
            found.append(parsed)
    found.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
        return str(a.get("title", a.get("id", ""))) < str(b.get("title", b.get("id", ""))))
    return found

func _build_notice_panel() -> void:
    _notice_panel = _make_panel("DevelopmentNotice", Vector2(640, 310))
    var content := VBoxContainer.new()
    content.add_theme_constant_override("separation", 16)
    _notice_panel.add_child(content)
    content.add_child(_make_heading("ИГРА В РАЗРАБОТКЕ"))
    _notice_label = _make_label("")
    content.add_child(_notice_label)
    var understood := _make_panel_button("ПОНЯТНО")
    understood.pressed.connect(_show_characters)
    content.add_child(understood)
    var back := _make_panel_button("НАЗАД")
    back.pressed.connect(_show_characters)
    content.add_child(back)
    _notice_panel.hide()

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
    panel.add_theme_stylebox_override("panel", _panel_style())
    add_child(panel)
    return panel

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

func _hide_all_panels() -> void:
    _settings_panel.hide()
    _characters_panel.hide()
    _maps_panel.hide()
    _notice_panel.hide()
    _loading_panel.hide()

func _show_main_menu() -> void:
    _hide_all_panels()
    for button in _main_buttons:
        button.show()

func _show_settings() -> void:
    for button in _main_buttons:
        button.hide()
    _hide_all_panels()
    _settings_panel.show()

func _show_characters() -> void:
    for button in _main_buttons:
        button.hide()
    _hide_all_panels()
    _characters_panel.show()

func _show_maps() -> void:
    for button in _main_buttons:
        button.hide()
    _hide_all_panels()
    _maps_panel.show()

func _on_character_selected(character_id: String) -> void:
    Settings.set_selected_character(character_id)
    var selected_map := Settings.selected_map
    _notice_label.text = "Персонаж: %s\nКарта: %s\nИгровая сцена ещё не подключена." % [
        _character_display_name(character_id), selected_map
    ]
    _hide_all_panels()
    _notice_panel.show()

func _on_quality_selected(index: int) -> void:
    var values: Array[String] = ["LOW", "MEDIUM", "ULTRA"]
    Settings.set_quality(values[index])

func _on_fps_selected(index: int, option: OptionButton) -> void:
    Settings.set_max_fps(int(option.get_item_id(index)))

func _on_map_selected(map_id: String) -> void:
    Settings.set_selected_map(map_id)
    _show_characters()

func _character_display_name(character_id: String) -> String:
    for entry in CharacterCloud.characters:
        if str(entry.get("id", "")) == character_id:
            return str(entry.get("name", character_id))
    return character_id

func _on_exit_pressed() -> void:
    get_tree().quit()
