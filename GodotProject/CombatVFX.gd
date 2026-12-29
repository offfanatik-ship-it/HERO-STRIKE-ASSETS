extends RefCounted
class_name CombatVFX
## Lightweight combat effects built from runtime meshes for mobile performance.

static func spawn_slash(parent: Node3D, world_position: Vector3, direction: Vector3, tint: Color) -> Node3D:
	var effect := Node3D.new()
	effect.name = "CombatSlashEffect"
	parent.add_child(effect)
	effect.global_position = world_position
	var forward := direction.normalized()
	if forward.length_squared() < 0.01:
		forward = Vector3.FORWARD
	effect.look_at(world_position + forward, Vector3.UP)

	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.cull_mode = BaseMaterial3D.CULL_DISABLED
	material.albedo_color = tint
	material.emission_enabled = true
	material.emission = tint
	material.emission_energy_multiplier = 2.8

	var arc := ImmediateMesh.new()
	arc.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP, material)
	for index in range(25):
		var angle := lerpf(-1.25, 1.25, float(index) / 24.0)
		var inner := Vector3(sin(angle) * 0.52, cos(angle) * 0.52, 0.0)
		var outer := Vector3(sin(angle) * 1.18, cos(angle) * 1.18, 0.0)
		arc.surface_add_vertex(inner)
		arc.surface_add_vertex(outer)
	arc.surface_end()
	var mesh_instance := MeshInstance3D.new()
	mesh_instance.name = "EnergyArc"
	mesh_instance.mesh = arc
	effect.add_child(mesh_instance)

	var tween := effect.create_tween()
	tween.set_parallel(true)
	tween.tween_property(effect, "scale", Vector3(1.18, 1.18, 1.18), 0.24)
	tween.tween_property(material, "albedo_color", Color(tint.r, tint.g, tint.b, 0.0), 0.27)
	tween.chain().tween_callback(Callable(effect, "queue_free"))
	return effect


static func spawn_impact(parent: Node3D, world_position: Vector3, tint: Color, strength: float = 1.0) -> Node3D:
	var effect := Node3D.new()
	effect.name = "CombatImpactEffect"
	parent.add_child(effect)
	effect.global_position = world_position

	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.albedo_color = Color(tint.r, tint.g, tint.b, 0.88)
	material.emission_enabled = true
	material.emission = tint
	material.emission_energy_multiplier = 3.5

	var mesh_instance := MeshInstance3D.new()
	var sphere := SphereMesh.new()
	sphere.radius = 0.32 * strength
	sphere.height = 0.64 * strength
	mesh_instance.mesh = sphere
	mesh_instance.material_override = material
	effect.add_child(mesh_instance)

	var light := OmniLight3D.new()
	light.light_color = tint
	light.light_energy = 1.6 * strength
	light.omni_range = 4.0 * strength
	effect.add_child(light)

	var tween := effect.create_tween()
	tween.set_parallel(true)
	tween.tween_property(effect, "scale", Vector3.ONE * (2.5 * strength), 0.28)
	tween.tween_property(material, "albedo_color", Color(tint.r, tint.g, tint.b, 0.0), 0.3)
	tween.tween_property(light, "light_energy", 0.0, 0.24)
	tween.chain().tween_callback(Callable(effect, "queue_free"))
	return effect


static func spawn_ground_burst(parent: Node3D, world_position: Vector3, tint: Color) -> Node3D:
	var effect := Node3D.new()
	effect.name = "CombatGroundBurst"
	parent.add_child(effect)
	effect.global_position = world_position + Vector3.UP * 0.08

	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.albedo_color = Color(tint.r, tint.g, tint.b, 0.8)
	material.emission_enabled = true
	material.emission = tint
	material.emission_energy_multiplier = 2.0

	var ring := MeshInstance3D.new()
	var torus := TorusMesh.new()
	torus.inner_radius = 0.55
	torus.outer_radius = 0.68
	ring.mesh = torus
	ring.material_override = material
	effect.add_child(ring)
	ring.rotation.x = deg_to_rad(90.0)

	var tween := effect.create_tween()
	tween.set_parallel(true)
	tween.tween_property(effect, "scale", Vector3(4.0, 4.0, 4.0), 0.42)
	tween.tween_property(material, "albedo_color", Color(tint.r, tint.g, tint.b, 0.0), 0.42)
	tween.chain().tween_callback(Callable(effect, "queue_free"))
	return effect
