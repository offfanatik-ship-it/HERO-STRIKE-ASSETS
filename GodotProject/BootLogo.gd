extends Control
## Fullscreen startup movie. The original MP4 is converted to Ogg Theora/Vorbis
## by CI so Godot's built-in VideoStreamPlayer can play video and audio.

const STARTUP_VIDEO := "res://assets/video/startup_logo.ogv"
const NEXT_SCENE := "res://MainMenu.tscn"

var _player: VideoStreamPlayer
var _transition_started := false


func _ready() -> void:
	_player = VideoStreamPlayer.new()
	_player.name = "StartupVideo"
	_player.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_player.expand = true
	_player.loop = false
	_player.autoplay = false
	_player.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_player)
	_player.finished.connect(_on_video_finished)

	var stream := load(STARTUP_VIDEO) as VideoStream
	if stream == null:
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
