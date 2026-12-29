extends CanvasLayer
## Mobile-friendly combat HUD for the active battle scene.

var _health_bar: ProgressBar
var _health_text: Label
var _objective: Label
var _kills: Label
var _message: Label
var _message_tween: Tween

func _ready() -> void:
	name = "CombatHUD"
	var root := Control.new()
	root.name = "CombatOverlay"
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)

	var panel := PanelContainer.new()
	panel.name = "CombatStatusPanel"
	panel.position = Vector2(22, 22)
	panel.custom_minimum_size = Vector2(350, 124)
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.012, 0.025, 0.07, 0.78)
	style.border_color = Color(0.18, 0.58, 1.0, 0.9)
	style.set_border_width_all(2)
	style.set_corner_radius_all(12)
	style.set_content_margin_all(12)
	panel.add_theme_stylebox_override("panel", style)
	root.add_child(panel)

	var stack := VBoxContainer.new()
	stack.add_theme_constant_override("separation", 5)
	panel.add_child(stack)
	var title := Label.new()
	title.text = "HERO STRIKE  //  COMBAT"
	title.add_theme_font_size_override("font_size", 15)
	title.add_theme_color_override("font_color", Color(0.48, 0.79, 1.0))
	stack.add_child(title)

	_health_text = Label.new()
	_health_text.text = "ЗДОРОВЬЕ  100 / 100"
	_health_text.add_theme_font_size_override("font_size", 14)
	stack.add_child(_health_text)

	_health_bar = ProgressBar.new()
	_health_bar.min_value = 0
	_health_bar.max_value = 100
	_health_bar.value = 100
	_health_bar.show_percentage = false
	_health_bar.custom_minimum_size = Vector2(0, 15)
	stack.add_child(_health_bar)

	var info := HBoxContainer.new()
	stack.add_child(info)
	_objective = Label.new()
	_objective.text = "ВОЛНА 1  •  ПРОТИВНИКИ: 0"
	_objective.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_objective.add_theme_font_size_override("font_size", 13)
	info.add_child(_objective)
	_kills = Label.new()
	_kills.text = "ПОБЕД: 0"
	_kills.add_theme_font_size_override("font_size", 13)
	_kills.add_theme_color_override("font_color", Color(1.0, 0.75, 0.3))
	info.add_child(_kills)

	_message = Label.new()
	_message.name = "CombatMessage"
	_message.anchor_left = 0.2
	_message.anchor_right = 0.8
	_message.anchor_top = 0.20
	_message.anchor_bottom = 0.32
	_message.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_message.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_message.add_theme_font_size_override("font_size", 30)
	_message.add_theme_color_override("font_color", Color(1.0, 0.88, 0.48))
	_message.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.9))
	_message.add_theme_constant_override("shadow_offset_x", 2)
	_message.add_theme_constant_override("shadow_offset_y", 2)
	_message.modulate.a = 0.0
	_message.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(_message)

func update_health(current: float, maximum: float) -> void:
	if _health_bar == null:
		return
	_health_bar.max_value = maximum
	_health_bar.value = clampf(current, 0.0, maximum)
	_health_text.text = "ЗДОРОВЬЕ  %d / %d" % [roundi(current), roundi(maximum)]
	if current <= maximum * 0.28:
		_health_bar.modulate = Color(1.0, 0.28, 0.24)
	else:
		_health_bar.modulate = Color(0.25, 0.9, 0.62)

func update_objective(wave: int, enemies_alive: int, kills: int) -> void:
	if _objective != null:
		_objective.text = "ВОЛНА %d  •  ПРОТИВНИКИ: %d" % [wave, enemies_alive]
	if _kills != null:
		_kills.text = "ПОБЕД: %d" % kills

func show_message(value: String, color: Color = Color(1.0, 0.88, 0.48)) -> void:
	if _message == null:
		return
	if _message_tween != null and _message_tween.is_running():
		_message_tween.kill()
	_message.text = value
	_message.add_theme_color_override("font_color", color)
	_message.modulate.a = 1.0
	_message_tween = create_tween()
	_message_tween.tween_interval(1.25)
	_message_tween.tween_property(_message, "modulate:a", 0.0, 0.55)
