extends Control
## Left-side virtual joystick. It tracks one finger and never sends camera input.

const RADIUS := 88.0
const KNOB_RADIUS := 36.0
const BASE_COLOR := Color(0.025, 0.045, 0.075, 0.78)
const BASE_BORDER := Color(0.72, 0.86, 1.0, 0.92)
const KNOB_COLOR := Color(0.12, 0.48, 0.92, 0.96)
var _finger := -1
var _value := Vector2.ZERO
var _knob_offset := Vector2.ZERO

func _ready() -> void:
	custom_minimum_size = Vector2(220.0, 220.0)
	size = Vector2(220.0, 220.0)
	mouse_filter = Control.MOUSE_FILTER_STOP
	focus_mode = Control.FOCUS_NONE
	visible = true
	z_index = 20
	queue_redraw()

func get_value() -> Vector2:
	return _value

func _gui_input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		if event.pressed and _finger == -1:
			_finger = event.index
			_update_stick(make_input_local(event).position)
			accept_event()
		elif not event.pressed and event.index == _finger:
			_finger = -1
			_value = Vector2.ZERO
			_knob_offset = Vector2.ZERO
			queue_redraw()
			accept_event()
	elif event is InputEventScreenDrag and event.index == _finger:
		_update_stick(make_input_local(event).position)
		accept_event()
	elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		if event.pressed:
			_finger = -2
			_update_stick(event.position)
		else:
			_finger = -1
			_value = Vector2.ZERO
			_knob_offset = Vector2.ZERO
			queue_redraw()
	elif event is InputEventMouseMotion and _finger == -2:
		_update_stick(event.position)

func _update_stick(local_position: Vector2) -> void:
	var center := size * 0.5
	var offset := local_position - center
	if offset.length() > RADIUS:
		offset = offset.normalized() * RADIUS
	_knob_offset = offset
	_value = Vector2(offset.x / RADIUS, offset.y / RADIUS).limit_length(1.0)
	queue_redraw()

func _draw() -> void:
	var center := size * 0.5
	draw_circle(center, RADIUS, BASE_COLOR)
	draw_arc(center, RADIUS, 0.0, TAU, 64, BASE_BORDER, 4.0, true)
	draw_circle(center + _knob_offset, KNOB_RADIUS, KNOB_COLOR)
	draw_arc(center + _knob_offset, KNOB_RADIUS, 0.0, TAU, 48, Color(0.96, 0.99, 1.0, 1.0), 3.0, true)
	# Direction ticks make the movement control unmistakable even while idle.
	draw_line(center + Vector2(0, -RADIUS + 14), center + Vector2(0, -RADIUS + 28), BASE_BORDER, 3.0)
	draw_line(center + Vector2(0, RADIUS - 14), center + Vector2(0, RADIUS - 28), BASE_BORDER, 3.0)
	draw_line(center + Vector2(-RADIUS + 14, 0), center + Vector2(-RADIUS + 28, 0), BASE_BORDER, 3.0)
	draw_line(center + Vector2(RADIUS - 14, 0), center + Vector2(RADIUS - 28, 0), BASE_BORDER, 3.0)
