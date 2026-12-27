extends CharacterBody3D
## Split touch FPS-style movement: left joystick only moves, right touch only rotates view.

const MOVE_SPEED := 5.2
const GRAVITY := 18.0
const LOOK_SENSITIVITY := 0.0032
const MAX_PITCH := deg_to_rad(72.0)

var _move_input := Vector2.ZERO
var _camera_pivot: Node3D
var _camera: Camera3D
var _joystick: Control
var _camera_finger := -1
var _last_camera_touch := Vector2.ZERO
var _look_mouse_active := false

func _ready() -> void:
	name = "Player"
	_add_collision()
	_add_visual()
	_add_camera()
	_add_touch_controls()
	_camera.current = true

func _add_collision() -> void:
	var collision := CollisionShape3D.new()
	var capsule := CapsuleShape3D.new()
	capsule.radius = 0.38
	capsule.height = 1.8
	collision.shape = capsule
	collision.position.y = 0.9
	add_child(collision)

func _add_visual() -> void:
	var body := MeshInstance3D.new()
	body.name = "PlayerBody"
	var mesh := CapsuleMesh.new()
	mesh.radius = 0.36
	mesh.height = 1.75
	body.mesh = mesh
	body.position.y = 0.9
	var material := StandardMaterial3D.new()
	material.albedo_color = Color(0.12, 0.48, 0.92)
	material.roughness = 0.72
	body.material_override = material
	add_child(body)

func _add_camera() -> void:
	_camera_pivot = Node3D.new()
	_camera_pivot.name = "CameraPivot"
	_camera_pivot.position = Vector3(0.0, 1.55, 0.0)
	add_child(_camera_pivot)
	_camera = Camera3D.new()
	_camera.name = "PlayerCamera"
	_camera.position = Vector3(0.0, 0.15, 5.2)
	_camera.look_at_from_position(_camera.position, Vector3(0.0, 0.0, 0.0), Vector3.UP)
	_camera_pivot.add_child(_camera)

func _add_touch_controls() -> void:
	var layer := CanvasLayer.new()
	layer.name = "TouchControls"
	layer.layer = 20
	add_child(layer)
	var safe_area := Control.new()
	safe_area.name = "TouchOverlay"
	safe_area.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	safe_area.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layer.add_child(safe_area)
	_joystick = preload("res://VirtualJoystick.gd").new()
	_joystick.name = "MovementJoystick"
	_joystick.anchor_left = 0.0
	_joystick.anchor_top = 1.0
	_joystick.anchor_right = 0.0
	_joystick.anchor_bottom = 1.0
	_joystick.offset_left = 26.0
	_joystick.offset_top = -246.0
	_joystick.offset_right = 246.0
	_joystick.offset_bottom = -26.0
	safe_area.add_child(_joystick)

func _physics_process(delta: float) -> void:
	var input_vector: Vector2 = _joystick.call("get_value") if is_instance_valid(_joystick) else Vector2.ZERO
	var forward := -global_transform.basis.z
	var right := global_transform.basis.x
	var direction := (right * input_vector.x + forward * -input_vector.y).normalized()
	velocity.x = direction.x * MOVE_SPEED
	velocity.z = direction.z * MOVE_SPEED
	if not is_on_floor():
		velocity.y -= GRAVITY * delta
	else:
		velocity.y = -0.15
	move_and_slide()

func _input(event: InputEvent) -> void:
	var half_width := get_viewport().get_visible_rect().size.x * 0.5
	if event is InputEventScreenTouch:
		if event.pressed and event.position.x >= half_width and _camera_finger == -1:
			_camera_finger = event.index
			_last_camera_touch = event.position
		elif not event.pressed and event.index == _camera_finger:
			_camera_finger = -1
	elif event is InputEventScreenDrag and event.index == _camera_finger:
		_rotate_camera(event.relative)
	elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		_look_mouse_active = event.pressed and event.position.x >= half_width
	elif event is InputEventMouseMotion and _look_mouse_active:
		_rotate_camera(event.relative)

func _rotate_camera(delta: Vector2) -> void:
	# This handler accepts only right-half touches; joystick events never reach it.
	rotate_y(-delta.x * LOOK_SENSITIVITY)
	_camera_pivot.rotation.x = clampf(
		_camera_pivot.rotation.x - delta.y * LOOK_SENSITIVITY,
		-MAX_PITCH,
		MAX_PITCH
	)
