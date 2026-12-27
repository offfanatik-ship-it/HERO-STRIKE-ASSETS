extends Control
## Fullscreen startup movie. The original MP4 is converted to Ogg Theora/Vorbis
## by CI so Godot's built-in VideoStreamPlayer can play video and audio.

const STARTUP_VIDEO := "res://assets/video/startup_logo.ogv"
const NEXT_SCENE := "res://ResourceLoading.tscn"

var _player: VideoStreamPlayer
var _transition_started := false


func _ready() -> void:
	DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN)
	_player = VideoStreamPlayer.new()
	_player.name = "StartupVideo"
	_player.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_player.expand = true
	_player.loop = false
	_player.autoplay = false
	_player.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_player)
	_player.finished.connect(_on_video_finished)

	if not FileAccess.file_exists(STARTUP_VIDEO):
		push_warning("Startup video is not imported in this editor session; opening resource loader.")
		_open_main_menu()
		return
	var stream := load(STARTUP_VIDEO) as VideoStream
	if stream == null:
		push_warning("Startup video could not be decoded; opening resource loader.")
		_open_main_menu()
		return
	_player.stream = stream
	_player.play()
	if not _player.is_playing():
		_open_main_menu()


func _on_video_finished() -> void:
	_open_main_menu()


func _open_main_menu() -> void:
	if _transition_started:
		return
	_transition_started = true
	call_deferred("_change_to_menu")


func _change_to_menu() -> void:
	if is_inside_tree():
		get_tree().change_scene_to_file(NEXT_SCENE)
