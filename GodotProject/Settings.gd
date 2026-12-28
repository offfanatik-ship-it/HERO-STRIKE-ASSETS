extends Node
## Central settings manager for HERO STRIKE 5V5.

const SETTINGS_PATH: String = "user://settings.cfg"
const QUALITY_LOW: String = "LOW"
const QUALITY_MEDIUM: String = "MEDIUM"
const QUALITY_ULTRA: String = "ULTRA"
const FPS_OPTIONS: Array[int] = [60, 90, 120]

var quality: String = QUALITY_LOW
var max_fps: int = 60
var selected_map: String = ""
var selected_character: String = ""

func _ready() -> void:
    load_settings()
    apply_fps()
    apply_quality()

func load_settings() -> void:
    var config := ConfigFile.new()
    if config.load(SETTINGS_PATH) != OK:
        return
    var saved_quality := str(config.get_value("graphics", "quality", QUALITY_LOW)).to_upper()
    quality = saved_quality if saved_quality in [QUALITY_LOW, QUALITY_MEDIUM, QUALITY_ULTRA] else QUALITY_LOW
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
    var viewport: Viewport = get_tree().root
    match quality:
        QUALITY_LOW:
            viewport.msaa_2d = Viewport.MSAA_DISABLED
            viewport.msaa_3d = Viewport.MSAA_DISABLED
            viewport.scaling_3d_scale = 0.70
        QUALITY_MEDIUM:
            viewport.msaa_2d = Viewport.MSAA_2X
            viewport.msaa_3d = Viewport.MSAA_2X
            viewport.scaling_3d_scale = 0.85
        QUALITY_ULTRA:
            viewport.msaa_2d = Viewport.MSAA_4X
            viewport.msaa_3d = Viewport.MSAA_4X
            viewport.scaling_3d_scale = 1.0

func set_quality(value: String) -> void:
    var normalized := value.to_upper()
    if normalized not in [QUALITY_LOW, QUALITY_MEDIUM, QUALITY_ULTRA]:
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

func set_selected_character(character_id: String) -> void:
    selected_character = character_id.strip_edges()
    save_settings()
