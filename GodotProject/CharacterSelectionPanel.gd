extends PanelContainer
## Eight real cloud GLB models displayed as animated, automatically framed 3D portraits.

signal confirmed(character_id: String)
signal back_requested

const ROSTER := [
	{"id":"saitama","name":"SAITAMA","series":"ONE PUNCH MAN"},
	{"id":"yuji-itadori","name":"YUJI ITADORI","series":"JUJUTSU KAISEN"},
	{"id":"meliodas","name":"MELIODAS","series":"THE SEVEN DEADLY SINS"},
	{"id":"gabimaru","name":"GABIMARU","series":"HELL'S PARADISE"},
	{"id":"ichigo","name":"ICHIGO KUROSAKI","series":"BLEACH"},
	{"id":"albedo","name":"ALBEDO","series":"OVERLORD"},
	{"id":"naruto","name":"NARUTO UZUMAKI","series":"NARUTO"},
	{"id":"sung-jin-woo","name":"SUNG JIN-WOO","series":"SOLO LEVELING"}
]

const PORTRAIT_HEIGHT := 2.35
const CAMERA_FOV := 34.0

var _selected_id := ""
var _confirm_button: Button
var _status: Label
var _cards: Dictionary = {}

func _ready() -> void:
	name = "CharacterSelectionPanel"
	custom_minimum_size = Vector2(1180, 900)
	anchor_left = 0.5
	anchor_right = 0.5
	anchor_top = 0.5
	anchor_bottom = 0.5
	offset_left = -590
	offset_right = 590
	offset_top = -450
	offset_bottom = 450
	add_theme_stylebox_override("panel", _panel_style())
	_build_ui()
	hide()

func _build_ui() -> void:
	var root := VBoxContainer.new()
	root.add_theme_constant_override("separation", 14)
	add_child(root)
	var heading := Label.new()
	heading.text = "ВЫБЕРИ СВОЕГО БОЙЦА"
	heading.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	heading.add_theme_font_size_override("font_size", 34)
	heading.add_theme_color_override("font_color", Color(1.0, 0.72, 0.32))
	root.add_child(heading)
	_status = Label.new()
	_status.text = "Загружаем настоящие 3D-модели бойцов…"
	_status.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_status.add_theme_font_size_override("font_size", 17)
	root.add_child(_status)
	var grid := GridContainer.new()
	grid.name = "CharacterPortraitGrid"
	grid.columns = 4
	grid.size_flags_vertical = Control.SIZE_EXPAND_FILL
	grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	grid.add_theme_constant_override("h_separation", 14)
	grid.add_theme_constant_override("v_separation", 12)
	root.add_child(grid)
	for entry in ROSTER:
		_add_character_card(grid, entry)
	var footer := HBoxContainer.new()
	footer.add_theme_constant_override("separation", 16)
	root.add_child(footer)
	var back := Button.new()
	back.text = "НАЗАД К КАРТАМ"
	back.custom_minimum_size = Vector2(260, 62)
	back.pressed.connect(func() -> void: back_requested.emit())
	footer.add_child(back)
	var spacer := Control.new()
	spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	footer.add_child(spacer)
	_confirm_button = Button.new()
	_confirm_button.text = "ВЫБРАТЬ ПЕРСОНАЖА"
	_confirm_button.custom_minimum_size = Vector2(360, 62)
	_confirm_button.disabled = true
	_confirm_button.pressed.connect(_confirm_selection)
	footer.add_child(_confirm_button)

func _add_character_card(grid: GridContainer, entry: Dictionary) -> void:
	var card := Button.new()
	card.name = "Character_" + str(entry.id)
	card.custom_minimum_size = Vector2(260, 345)
	card.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	card.focus_mode = Control.FOCUS_ALL
	card.text = ""
	card.add_theme_stylebox_override("normal", _card_style(false))
	card.add_theme_stylebox_override("hover", _card_style(true))
	card.add_theme_stylebox_override("pressed", _card_style(true))
	card.pressed.connect(_select_character.bind(str(entry.id)))
	grid.add_child(card)
	var layout := VBoxContainer.new()
	layout.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	layout.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layout.add_theme_constant_override("separation", 5)
	card.add_child(layout)
	var preview := SubViewportContainer.new()
	preview.name = "PortraitViewportContainer"
	preview.custom_minimum_size = Vector2(0, 270)
	preview.size_flags_vertical = Control.SIZE_EXPAND_FILL
	preview.stretch = true
	preview.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layout.add_child(preview)
	var viewport := SubViewport.new()
	viewport.size = Vector2i(420, 520)
	viewport.transparent_bg = true
	viewport.own_world_3d = true
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	preview.add_child(viewport)
	var stage := Node3D.new()
	stage.name = "PortraitStage"
	viewport.add_child(stage)
	var camera := Camera3D.new()
	camera.name = "PortraitCamera"
	camera.fov = CAMERA_FOV
	camera.current = true
	stage.add_child(camera)
	var key_light := DirectionalLight3D.new()
	key_light.rotation_degrees = Vector3(-22, -28, 0)
	key_light.light_energy = 1.8
	stage.add_child(key_light)
	var fill := OmniLight3D.new()
	fill.position = Vector3(-2, 1.4, 2.5)
	fill.light_energy = 0.9
	stage.add_child(fill)
	var rim := OmniLight3D.new()
	rim.position = Vector3(1.8, 2.2, -1.5)
	rim.light_energy = 1.25
	stage.add_child(rim)
	var name_label := Label.new()
	name_label.text = str(entry.name)
	name_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	name_label.add_theme_font_size_override("font_size", 18)
	name_label.add_theme_color_override("font_color", Color(1.0, 0.88, 0.68))
	layout.add_child(name_label)
	var series_label := Label.new()
	series_label.text = str(entry.series)
	series_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	series_label.add_theme_font_size_override("font_size", 12)
	series_label.add_theme_color_override("font_color", Color(0.65, 0.82, 1.0))
	layout.add_child(series_label)
	_cards[str(entry.id)] = {"button":card,"viewport":viewport,"stage":stage,"camera":camera,"loaded":false,"loading":false}

func load_portraits() -> void:
	for character_id in _cards.keys():
		var entry: Dictionary = _cards[character_id]
		if not bool(entry.loaded) and not bool(entry.loading):
			_load_character_portrait(str(character_id), entry.viewport, entry.stage, entry.camera)

func _load_character_portrait(character_id: String, viewport: SubViewport, stage: Node3D, camera: Camera3D) -> void:
	_cards[character_id].loading = true
	var model_path := CloudCharacterService.get_character_path(character_id)
	if model_path.is_empty() or not FileAccess.file_exists(model_path):
		_status.text = "Портрет %s недоступен: базовая модель не найдена." % character_id
		_cards[character_id].loading = false
		return
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	var error := document.append_from_file(ProjectSettings.globalize_path(model_path), state)
	if error != OK:
		_status.text = "Ошибка чтения модели %s (код %d)." % [character_id, error]
		_cards[character_id].loading = false
		return
	var model := document.generate_scene(state) as Node3D
	if model == null:
		_status.text = "Модель %s не создала 3D-сцену." % character_id
		_cards[character_id].loading = false
		return
	model.name = "Actual_" + character_id
	stage.add_child(model)
	await get_tree().process_frame
	var bounds := _collect_model_bounds(model)
	if bounds.size.length() <= 0.001 or bounds.size.y <= 0.001:
		_status.text = "У модели %s не найдена геометрия для портрета." % character_id
		model.queue_free()
		_cards[character_id].loading = false
		return
	# Normalize model origin and scale so every hero fits the same portrait stage.
	var scale_factor := PORTRAIT_HEIGHT / bounds.size.y
	var center_x := bounds.position.x + bounds.size.x * 0.5
	var center_z := bounds.position.z + bounds.size.z * 0.5
	model.scale = Vector3.ONE * scale_factor
	model.position = Vector3(-center_x * scale_factor, -bounds.position.y * scale_factor, -center_z * scale_factor)
	var normalized_width := bounds.size.x * scale_factor
	var normalized_height := bounds.size.y * scale_factor
	var vertical_half_fov := deg_to_rad(CAMERA_FOV * 0.5)
	var aspect := float(viewport.size.x) / maxf(1.0, float(viewport.size.y))
	var horizontal_half_fov := atan(tan(vertical_half_fov) * aspect)
	var distance_for_height := (normalized_height * 0.5) / tan(vertical_half_fov)
	var distance_for_width := (normalized_width * 0.5) / maxf(0.01, tan(horizontal_half_fov))
	var camera_distance := maxf(distance_for_height, distance_for_width) * 1.22
	var target := Vector3(0.0, normalized_height * 0.49, 0.0)
	camera.position = target + Vector3(0.0, 0.0, camera_distance)
	camera.look_at(target, Vector3.UP)
	_start_portrait_idle(model)
	_cards[character_id].loaded = true
	_cards[character_id].loading = false
	_update_selection_state()

func _collect_model_bounds(root: Node3D) -> AABB:
	var result := AABB()
	var has_bounds := false
	var pending: Array[Node] = [root]
	while not pending.is_empty():
		var current: Node = pending.pop_back()
		if current is MeshInstance3D:
			var mesh_instance := current as MeshInstance3D
			if mesh_instance.mesh != null:
				var relative := root.global_transform.affine_inverse() * mesh_instance.global_transform
				var transformed := mesh_instance.get_aabb() * relative
				result = transformed if not has_bounds else result.merge(transformed)
				has_bounds = true
		for child in current.get_children():
			pending.append(child)
	return result if has_bounds else AABB()

func _start_portrait_idle(model: Node3D) -> void:
	var pending: Array[Node] = [model]
	var animation_player: AnimationPlayer
	while not pending.is_empty():
		var node: Node = pending.pop_back()
		if node is AnimationPlayer and animation_player == null:
			animation_player = node as AnimationPlayer
		for child in node.get_children():
			pending.append(child)
	if animation_player != null:
		var chosen := ""
		for animation_name in animation_player.get_animation_list():
			var lowered := animation_name.to_lower()
			if lowered.contains("idle") or lowered.contains("stand") or lowered.contains("breath"):
				chosen = animation_name
				break
		if chosen.is_empty():
			var names := animation_player.get_animation_list()
			if not names.is_empty():
				chosen = names[0]
		if not chosen.is_empty():
			animation_player.play(chosen)
			return
	# Models without an idle clip still get a subtle live turntable presentation.
	var tween := model.create_tween().set_loops()
	tween.tween_property(model, "rotation:y", 0.12, 2.4).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	tween.tween_property(model, "rotation:y", -0.12, 2.4).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)

func _select_character(character_id: String) -> void:
	if not _cards.has(character_id) or not bool(_cards[character_id].loaded):
		_status.text = "Персонаж ещё загружается. Выбор недоступен."
		return
	_selected_id = character_id
	for id in _cards.keys():
		var card: Button = _cards[id].button
		card.add_theme_stylebox_override("normal", _card_style(id == character_id))
	_update_selection_state()

func _update_selection_state() -> void:
	var loaded_count := 0
	for id in _cards:
		if bool(_cards[id].loaded):
			loaded_count += 1
	_confirm_button.disabled = _selected_id.is_empty()
	if loaded_count == ROSTER.size():
		_status.text = "Выбери бойца. Выбрано: %s" % _selected_id.to_upper() if not _selected_id.is_empty() else "Выбери одного из 8 бойцов."
	else:
		_status.text = "Подготовлено 3D-портретов: %d / %d" % [loaded_count, ROSTER.size()]

func _confirm_selection() -> void:
	if not _selected_id.is_empty():
		confirmed.emit(_selected_id)

func _panel_style() -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.025, 0.035, 0.085, 0.97)
	style.border_color = Color(0.12, 0.28, 0.95, 1.0)
	style.set_border_width_all(3)
	style.set_corner_radius_all(18)
	style.set_content_margin_all(18)
	return style

func _card_style(selected: bool) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.035, 0.055, 0.12, 0.96)
	style.border_color = Color(0.18, 0.30, 1.0, 1.0) if selected else Color(0.12, 0.19, 0.58, 0.9)
	style.set_border_width_all(3 if selected else 2)
	style.set_corner_radius_all(10)
	style.set_content_margin_all(7)
	return style
