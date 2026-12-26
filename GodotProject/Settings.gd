extends Node
## Central settings manager for HERO STRIKE 5V5.
## Registered as the "Settings" Autoload in project.godot.

const SETTINGS_PATH: String = "user://settings.cfg"

const QUALITY_LOW: String = "LOW"
const QUALITY_MEDIUM: String = "MEDIUM"
const QUALITY_HIGH: String = "HIGH"

const FPS_OPTIONS: Array[int] = [60, 90, 120]

var quality: String = QUALITY_MEDIUM
var max_fps: int = 60
var selected_map: String = ""


func _ready() -> void:
	load_settings()
	apply_fps()
	apply_quality()


func load_settings() -> void:
	var config := ConfigFile.new()
	var error: Error = config.load(SETTINGS_PATH)

	if error != OK:
		# A missing settings file is normal on the first launch.
		return

	var saved_quality: String = str(
		config.get_value("graphics", "quality", QUALITY_MEDIUM)
	).to_upper()

	if saved_quality in [QUALITY_LOW, QUALITY_MEDIUM, QUALITY_HIGH]:
		quality = saved_quality
	else:
		quality = QUALITY_MEDIUM

	var saved_fps: int = int(config.get_value("graphics", "max_fps", 60))
	max_fps = saved_fps if saved_fps in FPS_OPTIONS else 60

	selected_map = str(config.get_value("game", "selected_map", ""))


func save_settings() -> void:
	var config := ConfigFile.new()
	config.set_value("graphics", "quality", quality)
	config.set_value("graphics", "max_fps", max_fps)
	config.set_value("game", "selected_map", selected_map)

	var error: Error = config.save(SETTINGS_PATH)
	if error != OK:
		push_error("Settings: could not save settings.cfg (error %d)." % error)


func apply_fps() -> void:
	if max_fps not in FPS_OPTIONS:
		max_fps = 60

	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = max_fps


func apply_quality() -> void:
	var root_viewport: Viewport = get_tree().root

	match quality:
		QUALITY_LOW:
			root_viewport.msaa_2d = Viewport.MSAA_DISABLED
		QUALITY_HIGH:
			root_viewport.msaa_2d = Viewport.MSAA_4X
		_:
			quality = QUALITY_MEDIUM
			root_viewport.msaa_2d = Viewport.MSAA_2X


func set_quality(value: String) -> void:
	var normalized: String = value.to_upper()
	if normalized not in [QUALITY_LOW, QUALITY_MEDIUM, QUALITY_HIGH]:
		push_warning("Settings: unsupported quality preset '%s'." % value)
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
