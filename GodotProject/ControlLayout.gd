extends Node
## Persistent per-device layout for mobile touch controls.
const PATH := "user://control_layout.cfg"
const DEFAULTS := {
 "move": {"x": 0.145, "y": 0.79, "size": 220.0, "alpha": 0.82},
 "jump": {"x": 0.82, "y": 0.70, "size": 92.0, "alpha": 0.90},
 "crouch": {"x": 0.70, "y": 0.84, "size": 82.0, "alpha": 0.90},
 "fire": {"x": 0.91, "y": 0.86, "size": 108.0, "alpha": 0.96},
 "block": {"x": 0.57, "y": 0.69, "size": 76.0, "alpha": 0.94},
 "dodge": {"x": 0.57, "y": 0.85, "size": 76.0, "alpha": 0.94}
}
var items: Dictionary = {}
func _ready() -> void: load_layout()
func load_layout() -> void:
 items = DEFAULTS.duplicate(true)
 var cfg := ConfigFile.new()
 if cfg.load(PATH) != OK: return
 for key in DEFAULTS:
  var saved: Variant = cfg.get_value("controls", key, {})
  if saved is Dictionary:
   for prop in ["x", "y", "size", "alpha"]:
    if saved.has(prop): items[key][prop] = saved[prop]
func save_layout() -> void:
 var cfg := ConfigFile.new()
 for key in items: cfg.set_value("controls", key, items[key])
 var err := cfg.save(PATH)
 if err != OK: push_error("Could not save control layout: %d" % err)
func get_item(key: String) -> Dictionary:
 return (items.get(key, DEFAULTS.get(key, {})) as Dictionary).duplicate(true)
func set_item(key: String, value: Dictionary) -> void:
 if not items.has(key): return
 items[key] = value.duplicate(true)
 save_layout()
func reset_layout() -> void:
 items = DEFAULTS.duplicate(true)
 save_layout()
