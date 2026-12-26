extends Control
## Main menu and temporary navigation panels for HERO STRIKE 5V5.
## Gameplay is intentionally not started in this stage.

const MAPS: Array[Dictionary] = [
	{"id": "golden_pavilion", "title": "ЗОЛОТОЙ ПАВИЛЬОН"},
	{"id": "imperial_china_village", "title": "ИМПЕРСКАЯ ДЕРЕВНЯ"}
]

var _main_panel: VBoxContainer
var _settings_panel: PanelContainer
var _maps_panel: PanelContainer
var _notice_panel: PanelContainer


func _ready() -> void:
	_build_background()
	_build_header()
	_build_main_menu()
	_build_settings_panel()
	_build_maps_panel()
	_build_notice_panel()
	_show_main_menu()


func _build_background() -> void:
	var background := TextureRect.new()
	background.name = "MenuBackground"
	background.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	background.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	background.stretch_mode = TextureRect.STRETCH_SCALE

	var texture := load("res://UI/Backgrounds/menu_bg_raw.png") as Texture2D
	if texture != null:
		background.texture = texture
	else:
		push_error("Menu background not found: res://UI/Backgrounds/menu_bg_raw.png")

	add_child(background)
	move_child(background, 0)

	var tint := ColorRect.new()
	tint.name = "ReadabilityOverlay"
	tint.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	tint.mouse_filter = Control.MOUSE_FILTER_IGNORE
	tint.color = Color(0.018, 0.025, 0.075, 0.16)
	add_child(tint)


func _build_header() -> void:
	var logo := HBoxContainer.new()
	logo.name = "GameLogo"
	logo.add_theme_constant_override("separation", 0)
	logo.anchor_left = 0.035
	logo.anchor_right = 0.035
	logo.anchor_top = 0.055
	logo.anchor_bottom = 0.055
	logo.offset_left = 0
	logo.offset_right = 720
	logo.offset_top = 0
	logo.offset_bottom = 82
	add_child(logo)

	var hero := Label.new()
	hero.name = "LogoHero"
	hero.text = "HERO"
	hero.add_theme_font_size_override("font_size", 68)
	hero.add_theme_color_override("font_color", Color(0.98, 0.98, 1.0))
	hero.add_theme_color_override("font_shadow_color", Color(0.015, 0.01, 0.05, 0.95))
	hero.add_theme_constant_override("shadow_offset_x", 3)
	hero.add_theme_constant_override("shadow_offset_y", 4)
	logo.add_child(hero)

	var strike := Label.new()
	strike.name = "LogoStrike"
	strike.text = " STRIKE"
	strike.add_theme_font_size_override("font_size", 68)
	strike.add_theme_color_override("font_color", Color(0.68, 0.39, 1.0))
	strike.add_theme_color_override("font_shadow_color", Color(0.015, 0.01, 0.05, 0.95))
	strike.add_theme_constant_override("shadow_offset_x", 3)
	strike.add_theme_constant_override("shadow_offset_y", 4)
	logo.add_child(strike)

	var subtitle := Label.new()
	subtitle.name = "LogoSubtitle"
	subtitle.text = "TACTICAL ANIME 5V5"
	subtitle.add_theme_font_size_override("font_size", 22)
	subtitle.add_theme_color_override("font_color", Color(0.78, 0.70, 1.0))
	subtitle.add_theme_constant_override("outline_size", 2)
	subtitle.add_theme_color_override("font_outline_color", Color(0.035, 0.02, 0.09, 0.9))
	subtitle.anchor_left = 0.04
	subtitle.anchor_right = 0.04
	subtitle.anchor_top = 0.135
	subtitle.anchor_bottom = 0.135
	subtitle.offset_left = 4
	subtitle.offset_right = 420
	subtitle.offset_top = 0
	subtitle.offset_bottom = 34
	add_child(subtitle)

	var slogan := Label.new()
	slogan.name = "Slogan"
	slogan.text = "СРАЖАЙСЯ ВМЕСТЕ С ЛЕГЕНДАМИ!"
	slogan.add_theme_font_size_override("font_size", 30)
	slogan.add_theme_color_override("font_color", Color(0.96, 0.91, 1.0))
	slogan.add_theme_color_override("font_shadow_color", Color(0.015, 0.01, 0.05, 0.95))
	slogan.add_theme_constant_override("shadow_offset_x", 2)
	slogan.add_theme_constant_override("shadow_offset_y", 3)
	slogan.anchor_left = 0.04
	slogan.anchor_right = 0.04
	slogan.anchor_top = 0.88
	slogan.anchor_bottom = 0.88
	slogan.offset_left = 0
	slogan.offset_right = 760
	slogan.offset_top = 0
	slogan.offset_bottom = 48
	add_child(slogan)

	var gear := Button.new()
	gear.name = "SettingsShortcut"
	gear.text = "⚙"
	gear.tooltip_text = "Настройки"
	gear.add_theme_font_size_override("font_size", 34)
	gear.custom_minimum_size = Vector2(72, 72)
	gear.anchor_left = 1.0
	gear.anchor_right = 1.0
	gear.anchor_top = 0.045
	gear.anchor_bottom = 0.045
	gear.offset_left = -108
	gear.offset_right = -28
	gear.offset_top = 0
	gear.offset_bottom = 80
	_style_button(gear, "gear")
	gear.pressed.connect(_show_settings)
	add_child(gear)


func _build_main_menu() -> void:
	_main_panel = VBoxContainer.new()
	_main_panel.name = "MainMenuButtons"
	_main_panel.alignment = BoxContainer.ALIGNMENT_CENTER
	_main_panel.add_theme_constant_override("separation", 22)
	_main_panel.anchor_left = 0.68
	_main_panel.anchor_right = 0.965
	_main_panel.anchor_top = 0.36
	_main_panel.anchor_bottom = 0.76
	_main_panel.offset_left = 0
	_main_panel.offset_right = 0
	_main_panel.offset_top = 0
	_main_panel.offset_bottom = 0
	add_child(_main_panel)

	_add_menu_button(_main_panel, "ИГРАТЬ", _show_maps, "gold")
	_add_menu_button(_main_panel, "НАСТРОЙКИ", _show_settings, "blue")
	_add_menu_button(_main_panel, "ВЫХОД", _on_exit_pressed, "blue")


func _build_settings_panel() -> void:
	_settings_panel = _make_panel("SettingsPanel", Vector2(620, 560))
	var content := VBoxContainer.new()
	content.add_theme_constant_override("separation", 16)
	_settings_panel.add_child(content)

	content.add_child(_make_heading("НАСТРОЙКИ"))

	content.add_child(_make_label("Качество графики"))
	var quality := OptionButton.new()
	quality.name = "QualityOption"
	quality.add_item("Низкое", 0)
	quality.add_item("Среднее", 1)
	quality.add_item("Высокое", 2)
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

	content.add_child(_make_label("Фильтрация текстур"))
	var filtering := OptionButton.new()
	filtering.name = "TextureFilteringOption"
	filtering.add_item("X2")
	filtering.add_item("X4")
	filtering.add_item("X6")
	filtering.select(0)
	filtering.disabled = true
	filtering.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	content.add_child(filtering)

	content.add_child(_make_label("Целевое устройство: Redmi Note 9"))
	var close := _make_action_button("НАЗАД")
	close.pressed.connect(_show_main_menu)
	content.add_child(close)


func _build_maps_panel() -> void:
	_maps_panel = _make_panel("MapSelectionPanel", Vector2(700, 500))
	var content := VBoxContainer.new()
	content.add_theme_constant_override("separation", 18)
	_maps_panel.add_child(content)

	content.add_child(_make_heading("ВЫБОР КАРТЫ"))
	for map_info in MAPS:
		var map_button := _make_action_button(str(map_info.title))
		map_button.pressed.connect(_on_map_selected.bind(str(map_info.id)))
		content.add_child(map_button)

	var back := _make_action_button("НАЗАД")
	back.pressed.connect(_show_main_menu)
	content.add_child(back)


func _build_notice_panel() -> void:
	_notice_panel = _make_panel("DevelopmentNotice", Vector2(620, 250))
	var content := VBoxContainer.new()
	content.add_theme_constant_override("separation", 20)
	_notice_panel.add_child(content)
	content.add_child(_make_heading("ИГРА В РАЗРАБОТКЕ"))
	content.add_child(_make_label("Выбор карты сохранён. Игровой режим пока не подключён."))
	var close := _make_action_button("ПОНЯТНО")
	close.pressed.connect(_show_maps)
	content.add_child(close)


func _make_panel(node_name: String, panel_size: Vector2) -> PanelContainer:
	var panel := PanelContainer.new()
	panel.name = node_name
	panel.custom_minimum_size = panel_size
	panel.anchor_left = 0.5
	panel.anchor_right = 0.5
	panel.anchor_top = 0.5
	panel.anchor_bottom = 0.5
	panel.offset_left = -panel_size.x / 2.0
	panel.offset_right = panel_size.x / 2.0
	panel.offset_top = -panel_size.y / 2.0
	panel.offset_bottom = panel_size.y / 2.0
	panel.add_theme_stylebox_override("panel", _panel_style())
	add_child(panel)
	return panel


func _panel_style() -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.035, 0.045, 0.12, 0.96)
	style.border_color = Color(0.30, 0.72, 1.0, 0.95)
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


func _add_menu_button(parent: VBoxContainer, value: String, callback: Callable, style_kind: String) -> void:
	var button := _make_action_button(value, style_kind)
	button.custom_minimum_size = Vector2(0, 84)
	button.pressed.connect(callback)
	parent.add_child(button)


func _make_action_button(value: String, style_kind: String = "blue") -> Button:
	var button := Button.new()
	button.text = value
	button.custom_minimum_size = Vector2(0, 62)
	button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	button.add_theme_font_size_override("font_size", 23)
	_style_button(button, style_kind)
	return button


func _style_button(button: Button, style_kind: String) -> void:
	var normal := StyleBoxFlat.new()
	var hover := StyleBoxFlat.new()
	var pressed := StyleBoxFlat.new()

	if style_kind == "gold":
		normal.bg_color = Color(0.88, 0.59, 0.12, 0.97)
		normal.border_color = Color(1.0, 0.86, 0.39, 1.0)
		hover.bg_color = Color(1.0, 0.76, 0.20, 1.0)
		hover.border_color = Color(1.0, 0.94, 0.64, 1.0)
		pressed.bg_color = Color(0.68, 0.40, 0.07, 1.0)
		pressed.border_color = Color(1.0, 0.82, 0.30, 1.0)
		button.add_theme_color_override("font_color", Color(0.10, 0.065, 0.025, 1.0))
		button.add_theme_color_override("font_hover_color", Color(0.08, 0.045, 0.015, 1.0))
	else:
		normal.bg_color = Color(0.025, 0.075, 0.16, 0.94)
		normal.border_color = Color(0.28, 0.76, 1.0, 1.0)
		hover.bg_color = Color(0.055, 0.19, 0.31, 0.98)
		hover.border_color = Color(0.62, 0.91, 1.0, 1.0)
		pressed.bg_color = Color(0.025, 0.12, 0.23, 1.0)
		pressed.border_color = Color(0.42, 0.82, 1.0, 1.0)
		button.add_theme_color_override("font_color", Color(0.91, 0.97, 1.0))
		button.add_theme_color_override("font_hover_color", Color.WHITE)

	for style in [normal, hover, pressed]:
		style.set_border_width_all(2)
		style.set_corner_radius_all(9)
		style.set_content_margin_all(12)

	if style_kind == "gear":
		normal.bg_color = Color(0.02, 0.055, 0.12, 0.55)
		normal.border_color = Color(0.28, 0.76, 1.0, 0.9)
		hover.bg_color = Color(0.06, 0.18, 0.30, 0.92)
		hover.border_color = Color(0.65, 0.92, 1.0, 1.0)
		pressed.bg_color = hover.bg_color
		pressed.border_color = hover.border_color
		button.add_theme_color_override("font_color", Color(0.90, 0.96, 1.0))

	button.add_theme_stylebox_override("normal", normal)
	button.add_theme_stylebox_override("hover", hover)
	button.add_theme_stylebox_override("pressed", pressed)
	button.add_theme_color_override("font_focus_color", Color.WHITE)


func _show_main_menu() -> void:
	_main_panel.show()
	_settings_panel.hide()
	_maps_panel.hide()
	_notice_panel.hide()


func _show_settings() -> void:
	_main_panel.hide()
	_settings_panel.show()
	_maps_panel.hide()
	_notice_panel.hide()


func _show_maps() -> void:
	_main_panel.hide()
	_settings_panel.hide()
	_maps_panel.show()
	_notice_panel.hide()


func _on_quality_selected(index: int) -> void:
	var values: Array[String] = ["LOW", "MEDIUM", "HIGH"]
	Settings.set_quality(values[index])


func _on_fps_selected(index: int, option: OptionButton) -> void:
	Settings.set_max_fps(int(option.get_item_id(index)))


func _on_map_selected(map_id: String) -> void:
	Settings.set_selected_map(map_id)
	_main_panel.hide()
	_settings_panel.hide()
	_maps_panel.hide()
	_notice_panel.show()


func _on_exit_pressed() -> void:
	get_tree().quit()
