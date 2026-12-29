extends Node3D
class_name CombatWeapon
## Runtime-crafted lightweight weapon silhouettes, tinted per fighter.

var character_id := ""
var weapon_tint := Color(0.25, 0.75, 1.0)

func setup(hero_id: String) -> void:
	character_id = hero_id
	weapon_tint = _color_for_hero(hero_id)
	_build_weapon()

func _build_weapon() -> void:
	var dark := _material(Color(0.055, 0.075, 0.11), 0.72, 0.25)
	var metal := _material(Color(0.72, 0.82, 0.92), 0.24, 0.78)
	var energy := _material(weapon_tint, 0.22, 0.3)
	energy.emission_enabled = true
	energy.emission = weapon_tint
	energy.emission_energy_multiplier = 1.8

	if character_id == "saitama":
		_add_sphere("HeroGauntlet", 0.19, metal, Vector3(0, 0.02, 0))
		_add_box("GloveBand", Vector3(0.28, 0.12, 0.22), energy, Vector3(0, -0.1, 0))
		return

	var blade_height := 0.86
	var blade_width := 0.105
	if character_id == "ichigo":
		blade_height = 1.24
		blade_width = 0.19
	elif character_id == "albedo":
		blade_height = 1.42
		blade_width = 0.16
	elif character_id in ["yuji-itadori", "gabimaru", "naruto", "sung-jin-woo"]:
		blade_height = 0.62
		blade_width = 0.085

	_add_cylinder("WeaponGrip", 0.035, 0.30, dark, Vector3(0, -0.15, 0))
	_add_cylinder("WeaponPommel", 0.065, 0.08, energy, Vector3(0, -0.32, 0))
	_add_box("WeaponGuard", Vector3(0.34, 0.065, 0.09), energy, Vector3(0, 0.015, 0))
	_add_box("WeaponBlade", Vector3(blade_width, blade_height, 0.055), metal, Vector3(0, blade_height * 0.52 + 0.045, 0))
	_add_box("BladeEdgeGlow", Vector3(0.022, blade_height * 0.88, 0.061), energy, Vector3(-blade_width * 0.34, blade_height * 0.52 + 0.045, 0))

	if character_id == "albedo":
		_add_box("HalberdBlade", Vector3(0.43, 0.28, 0.075), energy, Vector3(0.10, blade_height * 0.91, 0))
	elif character_id == "gabimaru" or character_id == "sung-jin-woo":
		var second := Node3D.new()
		second.name = "OffhandDagger"
		second.position = Vector3(-0.2, -0.12, 0.08)
		second.rotation.z = deg_to_rad(18.0)
		add_child(second)
		var dagger := MeshInstance3D.new()
		var dagger_mesh := BoxMesh.new()
		dagger_mesh.size = Vector3(0.065, 0.48, 0.045)
		dagger.mesh = dagger_mesh
		dagger.material_override = metal
		dagger.position.y = 0.25
		second.add_child(dagger)

func _add_box(part_name: String, dimensions: Vector3, material: Material, offset: Vector3) -> void:
	var part := MeshInstance3D.new()
	part.name = part_name
	var mesh := BoxMesh.new()
	mesh.size = dimensions
	part.mesh = mesh
	part.material_override = material
	part.position = offset
	add_child(part)

func _add_cylinder(part_name: String, radius: float, height: float, material: Material, offset: Vector3) -> void:
	var part := MeshInstance3D.new()
	part.name = part_name
	var mesh := CylinderMesh.new()
	mesh.top_radius = radius
	mesh.bottom_radius = radius
	mesh.height = height
	mesh.radial_segments = 10
	part.mesh = mesh
	part.material_override = material
	part.position = offset
	add_child(part)

func _add_sphere(part_name: String, radius: float, material: Material, offset: Vector3) -> void:
	var part := MeshInstance3D.new()
	part.name = part_name
	var mesh := SphereMesh.new()
	mesh.radius = radius
	mesh.height = radius * 2.0
	part.mesh = mesh
	part.material_override = material
	part.position = offset
	add_child(part)

func _material(color: Color, roughness: float, metallic: float) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.albedo_color = color
	material.roughness = roughness
	material.metallic = metallic
	return material

func _color_for_hero(hero_id: String) -> Color:
	match hero_id:
		"saitama": return Color(1.0, 0.48, 0.12)
		"yuji-itadori": return Color(0.8, 0.16, 0.22)
		"meliodas": return Color(0.22, 0.72, 0.42)
		"gabimaru": return Color(0.95, 0.28, 0.14)
		"ichigo": return Color(0.98, 0.35, 0.12)
		"albedo": return Color(0.7, 0.82, 1.0)
		"naruto": return Color(1.0, 0.58, 0.12)
		"sung-jin-woo": return Color(0.45, 0.25, 1.0)
		_: return Color(0.25, 0.75, 1.0)
