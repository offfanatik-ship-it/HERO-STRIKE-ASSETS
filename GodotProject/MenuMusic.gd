extends Node
## Persistent, APK-bundled music player for startup resource loading and the main menu.

const TRACK_PATH := "res://assets/music/soudmenu.mp3"

var _player: AudioStreamPlayer


func _ready() -> void:
	_player = AudioStreamPlayer.new()
	_player.name = "HeroStrikeMenuMusic"
	_player.bus = "Master"
	add_child(_player)
	var stream := load(TRACK_PATH) as AudioStreamMP3
	if stream == null:
		push_error("Bundled menu soundtrack is missing or could not be loaded: " + TRACK_PATH)
		return
	stream.loop = true
	_player.stream = stream
	_player.finished.connect(_on_track_finished)


func play_from_start() -> void:
	if _player == null or _player.stream == null:
		return
	_player.stop()
	_player.play()


func _on_track_finished() -> void:
	if _player != null and _player.stream != null:
		_player.play()
