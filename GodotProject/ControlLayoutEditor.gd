extends Control
## Full-screen touch layout editor: drag a circle, select it, adjust size and opacity.
const KEYS := ["move","jump","crouch","fire"]
const TITLES := {"move":"ДВИЖЕНИЕ","jump":"ПРЫЖОК","crouch":"ПРИСЕСТЬ","fire":"ОГОНЬ"}
var selected := "move"
var handles: Dictionary = {}
var panel: PanelContainer
var size_slider: HSlider
var alpha_slider: HSlider
var _dragging := ""
var _drag_offset := Vector2.ZERO
func _ready() -> void:
 set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
 mouse_filter = Control.MOUSE_FILTER_PASS
 _build()
 _refresh()
func _build() -> void:
 var shade := ColorRect.new()
 shade.color = Color(0.01,0.025,0.06,0.52)
 shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
 shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
 add_child(shade)
 var heading := Label.new()
 heading.text = "НАСТРОЙКА КНОПОК — перетаскивайте круги"
 heading.position = Vector2(24,22)
 heading.add_theme_font_size_override("font_size",24)
 add_child(heading)
 panel = PanelContainer.new()
 panel.position = Vector2(18,70)
 panel.size = Vector2(330,330)
 add_child(panel)
 var box := VBoxContainer.new()
 box.add_theme_constant_override("separation",10)
 panel.add_child(box)
 var name_label := Label.new()
 name_label.name = "SelectedName"
 box.add_child(name_label)
 box.add_child(_label("Размер"))
 size_slider = HSlider.new()
 size_slider.min_value=64; size_slider.max_value=260; size_slider.step=2
 size_slider.value_changed.connect(_on_size_changed)
 box.add_child(size_slider)
 box.add_child(_label("Прозрачность"))
 alpha_slider=HSlider.new()
 alpha_slider.min_value=0.25; alpha_slider.max_value=1.0; alpha_slider.step=0.05
 alpha_slider.value_changed.connect(_on_alpha_changed)
 box.add_child(alpha_slider)
 var reset := Button.new()
 reset.text="СБРОСИТЬ РАСКЛАДКУ"
 reset.pressed.connect(func(): ControlLayout.reset_layout(); _refresh())
 box.add_child(reset)
 var done := Button.new()
 done.text="СОХРАНИТЬ И ЗАКРЫТЬ"
 done.pressed.connect(queue_free)
 box.add_child(done)
 for key in KEYS:
  var handle := Control.new()
  handle.name="Handle_"+key
  handle.mouse_filter=Control.MOUSE_FILTER_STOP
  handle.gui_input.connect(_on_handle_input.bind(key))
  handle.draw.connect(_draw_handle.bind(handle,key))
  add_child(handle)
  handles[key]=handle
func _label(value: String) -> Label:
 var l:=Label.new(); l.text=value; return l
func _draw_handle(handle: Control, key: String) -> void:
 var c:=handle.size*0.5; var r:=minf(handle.size.x,handle.size.y)*0.46
 var alpha:=float(ControlLayout.get_item(key).alpha)
 handle.draw_circle(c,r,Color(0.08,0.32,0.62,alpha))
 handle.draw_arc(c,r,0,TAU,64,Color(0.8,0.92,1,1),3,true)
 var font:=ThemeDB.fallback_font; var fs:=maxi(11,int(r*0.28))
 var title:String=TITLES[key]
 var tw:=font.get_string_size(title,HORIZONTAL_ALIGNMENT_CENTER,-1,fs).x
 handle.draw_string(font,Vector2(c.x-tw/2,c.y+fs*0.35),title,HORIZONTAL_ALIGNMENT_LEFT,-1,fs,Color.WHITE)
func _refresh() -> void:
 var view:=get_viewport_rect().size
 for key in KEYS:
  var d:=ControlLayout.get_item(key); var h:Control=handles[key]
  var s:=float(d.size)
  h.size=Vector2(s,s)
  h.position=Vector2(float(d.x)*view.x-s/2,float(d.y)*view.y-s/2)
  h.queue_redraw()
 var data:=ControlLayout.get_item(selected)
 panel.get_node("VBoxContainer/SelectedName").text=TITLES[selected]
 size_slider.set_value_no_signal(float(data.size))
 alpha_slider.set_value_no_signal(float(data.alpha))
func _on_handle_input(event: InputEvent, key: String) -> void:
 if event is InputEventScreenTouch and event.pressed:
  selected=key; _dragging=key; _drag_offset=handles[key].to_global(event.position)-handles[key].global_position
  _refresh(); get_viewport().set_input_as_handled()
 elif event is InputEventScreenDrag and _dragging==key:
  _move_handle(key,handles[key].to_global(event.position)-_drag_offset); get_viewport().set_input_as_handled()
 elif event is InputEventScreenTouch and not event.pressed and _dragging==key:
  _dragging=""; get_viewport().set_input_as_handled()
 elif event is InputEventMouseButton and event.button_index==MOUSE_BUTTON_LEFT:
  if event.pressed: selected=key; _dragging=key; _drag_offset=event.position-handles[key].global_position; _refresh()
  else: _dragging=""
 elif event is InputEventMouseMotion and _dragging==key:
  _move_handle(key,event.position-_drag_offset)
func _move_handle(key: String, top_left: Vector2) -> void:
 var d:=ControlLayout.get_item(key); var view:=get_viewport_rect().size; var h:Control=handles[key]
 h.position=top_left
 d.x=clampf((top_left.x+h.size.x/2)/view.x,0.04,0.96)
 d.y=clampf((top_left.y+h.size.y/2)/view.y,0.08,0.94)
 ControlLayout.set_item(key,d)
func _on_size_changed(value: float) -> void:
 var d:=ControlLayout.get_item(selected); d.size=value; ControlLayout.set_item(selected,d); _refresh()
func _on_alpha_changed(value: float) -> void:
 var d:=ControlLayout.get_item(selected); d.alpha=value; ControlLayout.set_item(selected,d); _refresh()
