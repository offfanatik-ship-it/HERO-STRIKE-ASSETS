extends CharacterBody3D

var team := 0
var is_player := false
var game
var health := 100.0
var max_health := 100.0
var speed := 7.0
var fire_cooldown := 0.0
var skill_cooldown := 0.0
var respawn_timer := 0.0
var yaw := 0.0
var pitch := -0.12
var camera: Camera3D
var muzzle: Marker3D
var body_mesh: MeshInstance3D
var name_label: Label3D
var target
var ai_timer := 0.0

func _ready():
    _build_character()
    if is_player:
        make_player()

func _build_character():
    var capsule = CapsuleMesh.new()
    capsule.radius = 0.55
    capsule.height = 1.9
    body_mesh = MeshInstance3D.new()
    body_mesh.mesh = capsule
    var mat = StandardMaterial3D.new()
    mat.albedo_color = Color(0.12,0.55,1.0) if team == 0 else Color(1.0,0.18,0.22)
    mat.metallic = 0.35
    mat.roughness = 0.35
    body_mesh.material_override = mat
    body_mesh.position.y = 1.0
    add_child(body_mesh)

    var visor = MeshInstance3D.new()
    var vm = SphereMesh.new()
    vm.radius = 0.36
    vm.height = 0.55
    visor.mesh = vm
    var vmat = StandardMaterial3D.new()
    vmat.albedo_color = Color(0.45,0.95,1) if team == 0 else Color(1,0.65,0.35)
    vmat.emission_enabled = true
    vmat.emission = vmat.albedo_color
    visor.material_override = vmat
    visor.position = Vector3(0,1.55,-0.25)
    add_child(visor)

    var col = CollisionShape3D.new()
    var shape = CapsuleShape3D.new()
    shape.radius = 0.5
    shape.height = 1.9
    col.shape = shape
    col.position.y = 1.0
    add_child(col)

    muzzle = Marker3D.new()
    muzzle.position = Vector3(0,1.35,-0.85)
    add_child(muzzle)

    name_label = Label3D.new()
    name_label.text = ("YOU" if is_player else ("ALLY" if team == 0 else "ENEMY"))
    name_label.position.y = 2.35
    name_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
    name_label.font_size = 32
    name_label.modulate = Color(0.4,0.85,1) if team == 0 else Color(1,0.4,0.4)
    add_child(name_label)

func make_player():
    is_player = true
    camera = Camera3D.new()
    camera.position = Vector3(0,3.2,6.8)
    camera.rotation_degrees.x = -12
    camera.current = true
    add_child(camera)

func rotate_aim(delta: Vector2):
    yaw -= delta.x * 0.003
    pitch = clamp(pitch - delta.y * 0.0025, -0.8, 0.35)
    rotation.y = yaw
    if camera:
        camera.rotation.x = pitch

func _physics_process(delta):
    fire_cooldown = max(0, fire_cooldown-delta)
    skill_cooldown = max(0, skill_cooldown-delta)
    if health <= 0:
        respawn_timer -= delta
        if respawn_timer <= 0:
            _respawn()
        return

    if is_player:
        _player_move(delta)
    else:
        _bot_move(delta)
    move_and_slide()

func _player_move(delta):
    var input_vec = Vector2.ZERO
    input_vec.x = Input.get_action_strength("ui_right") - Input.get_action_strength("ui_left")
    input_vec.y = Input.get_action_strength("ui_down") - Input.get_action_strength("ui_up")
    if game.move_vector.length() > 0.1:
        input_vec = game.move_vector
    var direction = (global_transform.basis * Vector3(input_vec.x,0,input_vec.y)).normalized()
    velocity.x = direction.x * speed
    velocity.z = direction.z * speed
    if Input.is_key_pressed(KEY_SHIFT):
        velocity.x *= 1.25
        velocity.z *= 1.25
    velocity.y -= 22.0 * delta
    if Input.is_key_pressed(KEY_SPACE):
        try_fire()
    if Input.is_key_pressed(KEY_Q):
        use_skill()

func _bot_move(delta):
    ai_timer -= delta
    if ai_timer <= 0 or not is_instance_valid(target) or target.health <= 0:
        target = game.get_enemy(team, global_position)
        ai_timer = randf_range(0.3,0.7)
    if is_instance_valid(target):
        var to = target.global_position - global_position
        to.y = 0
        var dist = to.length()
        if dist > 10:
            var dir = to.normalized()
            velocity.x = dir.x * speed * 0.72
            velocity.z = dir.z * speed * 0.72
            look_at(Vector3(target.global_position.x, global_position.y, target.global_position.z), Vector3.UP)
        else:
            velocity.x = move_toward(velocity.x,0,delta*12)
            velocity.z = move_toward(velocity.z,0,delta*12)
            look_at(Vector3(target.global_position.x, global_position.y, target.global_position.z), Vector3.UP)
            if dist < 27:
                try_fire()
    else:
        velocity.x = move_toward(velocity.x,0,delta*8)
        velocity.z = move_toward(velocity.z,0,delta*8)
    velocity.y -= 22.0 * delta

func try_fire():
    if fire_cooldown > 0 or health <= 0:
        return
    fire_cooldown = 0.22
    var origin = global_position + Vector3(0,1.35,0)
    var dir: Vector3
    if is_player and camera:
        origin = camera.global_position
        dir = -camera.global_transform.basis.z
    elif is_instance_valid(target):
        dir = (target.global_position + Vector3(0,1,0) - origin).normalized()
    else:
        dir = -global_transform.basis.z
    var query = PhysicsRayQueryParameters3D.create(origin, origin + dir * 32)
    query.exclude = [self]
    var hit = get_world_3d().direct_space_state.intersect_ray(query)
    if hit and hit.collider is CharacterBody3D and hit.collider.team != team:
        hit.collider.take_damage(18, team)
    _muzzle_flash()

func _muzzle_flash():
    var flash = MeshInstance3D.new()
    var sphere = SphereMesh.new()
    sphere.radius = 0.13
    sphere.height = 0.26
    flash.mesh = sphere
    var mat = StandardMaterial3D.new()
    mat.albedo_color = Color(0.2,0.9,1) if team == 0 else Color(1,0.35,0.15)
    mat.emission_enabled = true
    mat.emission = mat.albedo_color
    flash.material_override = mat
    flash.position = muzzle.position
    add_child(flash)
    var tween = create_tween()
    tween.tween_property(flash,"scale",Vector3.ZERO,0.08)
    tween.tween_callback(flash.queue_free)

func take_damage(amount: float, attacker_team: int):
    if health <= 0:
        return
    health -= amount
    if health <= 0:
        health = 0
        game.add_kill(attacker_team)
        respawn_timer = 4.0
        visible = false

func _respawn():
    health = max_health
    visible = true
    set_physics_process(true)
    if game.match_mode == 1:
        var angle := randf_range(0.0, TAU)
        global_position = Vector3(cos(angle) * randf_range(10.0, 18.0), 0, sin(angle) * randf_range(7.0, 13.0))
    elif team == 0:
        global_position = Vector3(-16,0,randf_range(-7,7))
    else:
        global_position = Vector3(16,0,randf_range(-7,7))
    velocity = Vector3.ZERO

func use_skill():
    if skill_cooldown > 0 or health <= 0:
        return
    skill_cooldown = 8.0
    # Short-range pulse damages nearby enemies.
    for u in game.units:
        if is_instance_valid(u) and u.team != team and u.health > 0 and global_position.distance_to(u.global_position) < 6.5:
            u.take_damage(35, team)
    var ring = MeshInstance3D.new()
    var mesh = TorusMesh.new()
    mesh.inner_radius = 4.5
    mesh.outer_radius = 4.8
    ring.mesh = mesh
    ring.position.y = 0.2
    var mat = StandardMaterial3D.new()
    mat.albedo_color = Color(0.1,0.8,1,0.7) if team == 0 else Color(1,0.2,0.2,0.7)
    mat.emission_enabled = true
    mat.emission = mat.albedo_color
    ring.material_override = mat
    add_child(ring)
    var tw = create_tween()
    tw.tween_property(ring,"scale",Vector3(1.5,1.5,1.5),0.25)
    tw.tween_callback(ring.queue_free)
