extends Area3D
## Team-aware, visible energy projectile used by the player and enemy AI.

var direction := Vector3.FORWARD
var owner_team := "blue"
var damage := 18.0
var speed := 23.0
var tint := Color(0.25, 0.78, 1.0)
var source: Node
var spawn_origin := Vector3.ZERO
var life_left := 3.0
var _spent := false

func configure(origin: Vector3, travel_direction: Vector3, team: String, damage_amount: float, color: Color, source_node: Node = null) -> void:
	spawn_origin = origin
	direction = travel_direction.normalized()
	if direction.length_squared() < 0.01:
		direction = Vector3.FORWARD
	owner_team = team
	damage = damage_amount
	tint = color
	source = source_node

func _ready() -> void:
	name = "EnergyProjectile"
	global_position = spawn_origin
	collision_layer = 0
	collision_mask = 1
	monitoring = true
	monitorable = false
	body_entered.connect(_on_body_entered)

	var collision := CollisionShape3D.new()
	var sphere_shape := SphereShape3D.new()
	sphere_shape.radius = 0.22
	collision.shape = sphere_shape
	add_child(collision)

	var visual := MeshInstance3D.new()
	visual.name = "EnergyCore"
	var sphere := SphereMesh.new()
	sphere.radius = 0.16
	sphere.height = 0.32
	visual.mesh = sphere
	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.albedo_color = tint
	material.emission_enabled = true
	material.emission = tint
	material.emission_energy_multiplier = 4.0
	visual.material_override = material
	add_child(visual)

	var glow := OmniLight3D.new()
	glow.light_color = tint
	glow.light_energy = 1.3
	glow.omni_range = 3.2
	add_child(glow)

	look_at(global_position + direction, Vector3.UP)

func _physics_process(delta: float) -> void:
	if _spent:
		return
	life_left -= delta
	if life_left <= 0.0:
		_despawn()
		return
	global_position += direction * speed * delta

func _on_body_entered(body: Node3D) -> void:
	if _spent or body == source:
		return
	var target_groups: Array[String] = ["combat_enemy"] if owner_team == "blue" else ["combat_player", "combat_ally"]
	var is_opponent := false
	for group_name in target_groups:
		if body.is_in_group(group_name):
			is_opponent = true
			break
	if is_opponent and body.has_method("receive_damage"):
		body.call("receive_damage", damage, source)
		CombatVFX.spawn_impact(get_parent() as Node3D, global_position, tint, 0.8)
		_despawn()
	elif body is StaticBody3D:
		CombatVFX.spawn_impact(get_parent() as Node3D, global_position, tint, 0.45)
		_despawn()

func _despawn() -> void:
	if _spent:
		return
	_spent = true
	queue_free()
