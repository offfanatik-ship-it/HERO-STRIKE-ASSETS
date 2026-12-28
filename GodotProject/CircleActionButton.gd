extends Control
signal action_pressed(action: String)
signal action_released(action: String)
var action := ""
var caption := ""
var fill := Color(0.04, 0.13, 0.25, 0.9)
var _held := false
func _ready() -> void:
 mouse_filter = Control.MOUSE_FILTER_STOP
 custom_minimum_size = Vector2(64,64)
 queue_redraw()
func _draw() -> void:
 var c := size * 0.5
 var r := minf(size.x,size.y) * 0.46
 draw_circle(c,r, Color(fill.r,fill.g,fill.b,fill.a * (1.0 if _held else 0.88)))
 draw_arc(c,r,0,TAU,64,Color(0.72,0.88,1.0,0.95),3.0,true)
 draw_circle(c, r*0.78, Color(0.35,0.62,0.9,0.16))
 var font := ThemeDB.fallback_font
 var fs := maxi(13, int(minf(size.x,size.y)*0.20))
 var tw := font.get_string_size(caption, HORIZONTAL_ALIGNMENT_CENTER, -1, fs).x
 draw_string(font, Vector2(c.x-tw*0.5,c.y+fs*0.35),caption,HORIZONTAL_ALIGNMENT_LEFT,-1,fs,Color.WHITE)
func _gui_input(event: InputEvent) -> void:
 if event is InputEventScreenTouch:
  if event.pressed and not _held:
   _held=true; action_pressed.emit(action); queue_redraw(); accept_event()
  elif not event.pressed and _held:
   _held=false; action_released.emit(action); queue_redraw(); accept_event()
 elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
  if event.pressed and not _held:
   _held=true; action_pressed.emit(action); queue_redraw()
  elif not event.pressed and _held:
   _held=false; action_released.emit(action); queue_redraw()
