extends Node
## Persistent graphics and gameplay settings for HERO STRIKE 5V5.
## Applies quality profiles to every current and future runtime-loaded scene node.

const SETTINGS_PATH: String = "user://settings.cfg"
const QUALITY_LOW: String = "LOW"
const QUALITY_MEDIUM: String = "MEDIUM"
const QUALITY_HIGH: String = "HIGH" # UI label: ULTRA
const FPS_OPTIONS: Array[int] = [60, 90, 120]

var quality: String = QUALITY_LOW
var max_fps: int = 60
var selected_map: String = ""
var selected_character: String = ""

func _ready() -> void:
	load_settings()
	get_tree().node_added.connect(_on_runtime_node_added)
	apply_fps()
	apply_quality()

func load_settings() -> void:
	var config := ConfigFile.new()
	if config.load(SETTINGS_PATH) != OK:
		return
	var saved_quality := str(config.get_value("graphics", "quality", QUALITY_LOW)).to_upper()
	if saved_quality == "ULTRA":
		saved_quality = QUALITY_HIGH
	quality = saved_quality if saved_quality in [QUALITY_LOW, QUALITY_MEDIUM, QUALITY_HIGH] else QUALITY_LOW
	if quality != QUALITY_LOW and not FileAccess.file_exists("user://resources/hd/install.json"):
		quality = QUALITY_LOW
	var saved_fps := int(config.get_value("graphics", "max_fps", 60))
	max_fps = saved_fps if saved_fps in FPS_OPTIONS else 60
	selected_map = str(config.get_value("game", "selected_map", ""))
	selected_character = str(config.get_value("game", "selected_character", ""))

func save_settings() -> void:
	var config := ConfigFile.new()
	config.set_value("graphics", "quality", quality)
	config.set_value("graphics", "max_fps", max_fps)
	config.set_value("game", "selected_map", selected_map)
	config.set_value("game", "selected_character", selected_character)
	var error := config.save(SETTINGS_PATH)
	if error != OK:
		push_error("Settings: could not save settings.cfg (error %d)." % error)

func apply_fps() -> void:
	if max_fps not in FPS_OPTIONS:
		max_fps = 60
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = max_fps

func apply_quality() -> void:
	var viewport := get_tree().root
	match quality:
		QUALITY_LOW:
			viewport.msaa_2d = Viewport.MSAA_DISABLED
			viewport.msaa_3d = Viewport.MSAA_DISABLED
			viewport.scaling_3d_scale = 0.70
		QUALITY_MEDIUM:
			viewport.msaa_2d = Viewport.MSAA_DISABLED
			viewport.msaa_3d = Viewport.MSAA_2X
			viewport.scaling_3d_scale = 0.85
		_:
			quality = QUALITY_HIGH
			viewport.msaa_2d = Viewport.MSAA_2X
			viewport.msaa_3d = Viewport.MSAA_4X
			viewport.scaling_3d_scale = 1.0
	_apply_quality_recursive(get_tree().root)

func _on_runtime_node_added(node: Node) -> void:
	_apply_quality_to_node(node)

func _apply_quality_recursive(node: Node) -> void:
	_apply_quality_to_node(node)
	for child in node.get_children():
		_apply_quality_recursive(child)

func _apply_quality_to_node(node: Node) -> void:
	var low := quality == QUALITY_LOW
	var ultra := quality == QUALITY_HIGH
	if node is Light3D:
		var light := node as Light3D
		light.shadow_enabled = not low
		if low and light is DirectionalLight3D:
			(light as DirectionalLight3D).directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
	elif node is GeometryInstance3D:
		var geometry := node as GeometryInstance3D
		geometry.lod_bias = 0.55 if low else (0.82 if not ultra else 1.0)
		if low:
			geometry.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		else:
			geometry.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	elif node is Camera3D:
		var camera := node as Camera3D
		camera.far = 450.0 if low else (900.0 if not ultra else 1800.0)
	elif node is WorldEnvironment:
		var world := node as WorldEnvironment
		if world.environment != null:
			var env := world.environment
			_set_env_property(env, "ssao_enabled", not low and ultra)
			_set_env_property(env, "ssil_enabled", ultra)
			_set_env_property(env, "glow_enabled", not low and ultra)
			_set_env_property(env, "volumetric_fog_enabled", ultra)
			_set_env_property(env, "sdfgi_enabled", ultra)

func _set_env_property(target: Object, property_name: String, value: bool) -> void:
	for property_info in target.get_property_list():
		if str(property_info.get("name", "")) == property_name:
			target.set(property_name, value)
			return

func set_quality(value: String) -> void:
	var normalized := value.to_upper()
	if normalized == "ULTRA":
		normalized = QUALITY_HIGH
	if normalized not in [QUALITY_LOW, QUALITY_MEDIUM, QUALITY_HIGH]:
		push_warning("Settings: unsupported quality preset '%s'." % value)
		return
	if normalized != QUALITY_LOW and not FileAccess.file_exists("user://resources/hd/install.json"):
		push_warning("MEDIUM and ULTRA require installed HD resources.")
		return
	quality = normalized
	apply_quality()
	save_settings()

func set_max_fps(value: int) -> void:
	if value not in FPS_OPTIONS:
		push_warning("Settings: FPS must be 60, 90, or 120.")
		return
	max_fps = value
	apply_fps()
	save_settings()

func set_selected_map(map_id: String) -> void:
	selected_map = map_id.strip_edges()
	save_settings()


func set_selected_character(character_id: String) -> void:
	selected_character = character_id.strip_edges()
	save_settings()
