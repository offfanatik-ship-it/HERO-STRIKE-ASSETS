extends Node3D

const BOT_SCRIPT = preload("res://scripts/unit.gd")
var player
var units: Array[Node3D] = []
var score_blue := 0
var score_red := 0
var blue_capture_progress := 0.0
var red_capture_progress := 0.0
var time_left := 600.0
var match_mode := 0
var player_scores: Dictionary = {}
var capture_points: Array[Dictionary] = []
var hud: Label
var crosshair: Label
var fire_button: Button
var skill_button: Button
var stick_origin := Vector2.ZERO
var move_touch := -1
var move_vector := Vector2.ZERO
var firing := false
var match_over := false

func _ready():
    randomize()
    var cfg := ConfigFile.new()
    if cfg.load("user://hero_strike_settings.cfg") == OK:
        match_mode = clampi(int(cfg.get_value("game", "mode", 0)), 0, 2)
    _make_world()
    _make_hud()
    _spawn_match()
    Input.mouse_mode = Input.MOUSE_MODE_CAPTURED

func _make_world():
    var env = WorldEnvironment.new()
    var e = Environment.new()
    e.background_mode = Environment.BG_COLOR
    e.background_color = Color(0.035, 0.055, 0.09)
    e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
    e.ambient_light_color = Color(0.55, 0.65, 0.85)
    e.ambient_light_energy = 0.8
    env.environment = e
    add_child(env)

    var sun = DirectionalLight3D.new()
    sun.rotation_degrees = Vector3(-55, -25, 0)
    sun.light_energy = 1.4
    add_child(sun)

    _box("Arena floor", Vector3(0,-0.5,0), Vector3(46,1,34), Color(0.12,0.17,0.22))
    # Outer walls
    _box("North wall", Vector3(0,1,-17), Vector3(46,3,1), Color(0.12,0.32,0.48))
    _box("South wall", Vector3(0,1,17), Vector3(46,3,1), Color(0.12,0.32,0.48))
    _box("West wall", Vector3(-23,1,0), Vector3(1,3,34), Color(0.12,0.32,0.48))
    _box("East wall", Vector3(23,1,0), Vector3(1,3,34), Color(0.12,0.32,0.48))
    # Cover and central structures
    for p in [Vector3(-8,0,0), Vector3(8,0,0), Vector3(0,0,-7), Vector3(0,0,7),
              Vector3(-14,0,-7), Vector3(14,0,7), Vector3(-14,0,7), Vector3(14,0,-7)]:
        _box("Cover", p + Vector3(0,1,0), Vector3(3.2,2,2.4), Color(0.18,0.29,0.39))
    _box("Center beacon", Vector3(0,1.3,0), Vector3(2.2,2.6,2.2), Color(0.12,0.65,0.9))
    _box("Blue base", Vector3(-19,0.6,0), Vector3(4,1.2,10), Color(0.08,0.28,0.65))
    _box("Red base", Vector3(19,0.6,0), Vector3(4,1.2,10), Color(0.68,0.12,0.18))

func _box(n: String, pos: Vector3, size: Vector3, color: Color):
    var body = StaticBody3D.new()
    body.name = n
    body.position = pos
    var mesh = MeshInstance3D.new()
    var box = BoxMesh.new()
    box.size = size
    mesh.mesh = box
    var mat = StandardMaterial3D.new()
    mat.albedo_color = color
    mat.metallic = 0.25
    mat.roughness = 0.65
    mesh.material_override = mat
    body.add_child(mesh)
    var shape = CollisionShape3D.new()
    var s = BoxShape3D.new()
    s.size = size
    shape.shape = s
    body.add_child(shape)
    add_child(body)

func _spawn_match():
    if match_mode == 1:
        player = _create_unit(0, true, Vector3(-15,0,0))
        for i in range(9):
            var angle := TAU * float(i) / 9.0
            _create_unit(i + 1, false, Vector3(cos(angle) * 15.0, 0, sin(angle) * 11.0))
        for i in range(10):
            player_scores[i] = 0
    else:
        player = _create_unit(0, true, Vector3(-15,0,0))
        for i in range(4):
            _create_unit(0, false, Vector3(-17 + randf_range(-2,2),0, -8 + i*5))
        for i in range(5):
            _create_unit(1, false, Vector3(15 + randf_range(-1,1),0, -8 + i*4))
        if match_mode == 2:
            _make_capture_points()

func _make_capture_points():
    for i in range(3):
        var pos := Vector3(-12.0 + i * 12.0, 0.1, 0)
        var marker := MeshInstance3D.new()
        var mesh := CylinderMesh.new()
        mesh.top_radius = 2.8
        mesh.bottom_radius = 2.8
        mesh.height = 0.12
        marker.mesh = mesh
        var mat := StandardMaterial3D.new()
        mat.albedo_color = Color(0.35, 0.45, 0.55, 0.55)
        mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
        mat.emission_enabled = true
        mat.emission = Color(0.12, 0.55, 0.8)
        marker.material_override = mat
        marker.position = pos
        add_child(marker)
        capture_points.append({"position": pos, "owner": -1, "marker": marker})

func _create_unit(team: int, is_player: bool, pos: Vector3):
    var u = CharacterBody3D.new()
    u.set_script(BOT_SCRIPT)
    u.team = team
    u.is_player = is_player
    u.position = pos
    u.game = self
    add_child(u)
    units.append(u)
    return u

func _make_hud():
    var layer = CanvasLayer.new()
    add_child(layer)
    hud = Label.new()
    hud.position = Vector2(22,16)
    hud.add_theme_font_size_override("font_size", 24)
    hud.add_theme_color_override("font_color", Color.WHITE)
    layer.add_child(hud)
    crosshair = Label.new()
    crosshair.text = "＋"
    crosshair.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
    crosshair.position = Vector2(-12,-22)
    crosshair.add_theme_font_size_override("font_size", 34)
    crosshair.add_theme_color_override("font_color", Color(0.3,0.95,1))
    layer.add_child(crosshair)

    var help = Label.new()
    help.text = "WASD / LEFT STICK: move     MOUSE / RIGHT DRAG: aim     SPACE: fire     Q: pulse"
    help.position = Vector2(22, 58)
    help.add_theme_font_size_override("font_size", 15)
    help.add_theme_color_override("font_color", Color(0.75,0.85,0.95))
    layer.add_child(help)

    var fire = Button.new()
    fire.text = "FIRE"
    fire.size = Vector2(112,72)
    fire.position = Vector2(1120,590)
    fire.add_theme_font_size_override("font_size", 22)
    layer.add_child(fire)
    fire.button_down.connect(func(): firing = true)
    fire.button_up.connect(func(): firing = false)
    fire_button = fire

    var skill = Button.new()
    skill.text = "PULSE"
    skill.size = Vector2(112,64)
    skill.position = Vector2(990,610)
    skill.add_theme_font_size_override("font_size", 17)
    layer.add_child(skill)
    skill.pressed.connect(func(): player.use_skill())
    skill_button = skill

    var stick = Label.new()
    stick.text = "◉"
    stick.position = Vector2(70,570)
    stick.add_theme_font_size_override("font_size", 64)
    stick.add_theme_color_override("font_color", Color(0.5,0.8,1,0.7))
    layer.add_child(stick)

func _process(delta):
    if match_over:
        return
    time_left = max(0.0, time_left - delta)
    if firing and is_instance_valid(player):
        player.try_fire()
    if match_mode == 2:
        _update_capture(delta)
    var mode_name := ["TEAM DEATHMATCH", "FREE FOR ALL", "CAPTURE POINTS"][match_mode]
    if match_mode == 1:
        hud.text = "HERO STRIKE  •  %s     YOUR KILLS %d     TIME %02d:%02d" % [mode_name, int(player_scores.get(0, 0)), int(time_left) / 60, int(time_left) % 60]
    else:
        var suffix := "     A/B/C %s" % _capture_status() if match_mode == 2 else ""
        hud.text = "HERO STRIKE  •  %s     BLUE %d : %d RED     TIME %02d:%02d%s" % [mode_name, score_blue, score_red, int(time_left) / 60, int(time_left) % 60, suffix]
    if time_left <= 0.0:
        match_over = true
        var result := ""
        if match_mode == 1:
            var best := -1
            var leaders: Array[int] = []
            for key in player_scores:
                var value: int = int(player_scores[key])
                if value > best:
                    best = value
                    leaders = [int(key)]
                elif value == best:
                    leaders.append(int(key))
            result = "DRAW — JOINT LEAD" if leaders.size() > 1 else ("YOU WIN" if leaders.has(0) else "BOT WINS")
        else:
            result = "BLUE TEAM WINS" if score_blue > score_red else "RED TEAM WINS" if score_red > score_blue else "DRAW"
        hud.text += "\nMATCH OVER — " + result
        Input.mouse_mode = Input.MOUSE_MODE_VISIBLE

func _update_capture(delta: float) -> void:
    for point in capture_points:
        var blue := 0
        var red := 0
        var pos: Vector3 = point["position"]
        for unit in units:
            if is_instance_valid(unit) and unit.health > 0 and unit.global_position.distance_to(pos) < 4.8:
                if unit.team == 0:
                    blue += 1
                elif unit.team == 1:
                    red += 1
        if blue > 0 and red == 0:
            point["owner"] = 0
        elif red > 0 and blue == 0:
            point["owner"] = 1
        var marker: MeshInstance3D = point["marker"]
        var material: StandardMaterial3D = marker.material_override
        material.emission = Color(0.1, 0.65, 1.0) if point["owner"] == 0 else Color(1.0, 0.2, 0.16) if point["owner"] == 1 else Color(0.12, 0.55, 0.8)
        material.albedo_color = Color(0.12, 0.35, 0.65, 0.55) if point["owner"] == 0 else Color(0.65, 0.16, 0.12, 0.55) if point["owner"] == 1 else Color(0.35, 0.45, 0.55, 0.55)
        if point["owner"] == 0:
            blue_capture_progress += delta
        elif point["owner"] == 1:
            red_capture_progress += delta
    score_blue += int(blue_capture_progress)
    score_red += int(red_capture_progress)
    blue_capture_progress = fmod(blue_capture_progress, 1.0)
    red_capture_progress = fmod(red_capture_progress, 1.0)

func _capture_status() -> String:
    var labels: Array[String] = []
    for i in range(capture_points.size()):
        var owner: int = capture_points[i]["owner"]
        labels.append("%s:%s" % [["A", "B", "C"][i], "B" if owner == 0 else "R" if owner == 1 else "-"])
    return " ".join(labels)

func add_kill(team: int):
    if match_mode == 1:
        player_scores[team] = int(player_scores.get(team, 0)) + 1
    elif match_mode == 0:
        if team == 0:
            score_blue += 1
        else:
            score_red += 1

func get_enemy(team: int, from_pos: Vector3):
    var best = null
    var best_d = 99999.0
    for u in units:
        if is_instance_valid(u) and u.team != team and u.health > 0:
            var d = from_pos.distance_to(u.global_position)
            if d < best_d:
                best_d = d
                best = u
    return best

func _unhandled_input(event):
    if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED and is_instance_valid(player):
        player.rotate_aim(event.relative)
    elif event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_RIGHT:
        Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
    elif event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
        Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
    elif event is InputEventScreenDrag and is_instance_valid(player):
        if event.position.x > get_viewport().size.x * 0.42:
            player.rotate_aim(event.relative * 0.8)
        else:
            move_vector = (event.position - Vector2(150,650)).limit_length(90) / 90.0
    elif event is InputEventScreenTouch:
        if event.pressed and event.position.x < get_viewport().size.x * 0.42:
            move_touch = event.index
        elif not event.pressed and event.index == move_touch:
            move_touch = -1
            move_vector = Vector2.ZERO
