extends CanvasLayer
## Visible menu artwork controls layered above the animated background.
## Existing MainMenu.gd hit areas remain responsible for input.

class MenuButtonArtwork extends Control:
	var caption := ""
	var shape := PackedVector2Array()
	var is_gear := false

	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	func _draw() -> void:
		if shape.is_empty():
			return
		var points := PackedVector2Array()
		for p in shape:
			points.append(Vector2(p.x * size.x, p.y * size.y))
		# Dark translucent violet glass, with the blue-violet beveled edge
		draw_colored_polygon(points, Color(0.025, 0.035, 0.13, 0.82))
		var outline := points.duplicate()
		outline.append(points[0])
		draw_polyline(outline, Color(0.55, 0.40, 1.0, 0.98), 3.0, true)
		var inner := PackedVector2Array()
		var center := Vector2.ZERO
		for p in points:
			center += p
		center /= float(points.size())
		for p in points:
			inner.append(center.lerp(p, 0.91))
		inner.append(inner[0])
		draw_polyline(inner, Color(0.30, 0.78, 1.0, 0.72), 1.5, true)
		if is_gear:
			draw_string(ThemeDB.fallback_font, center + Vector2(-14, 11), "⚙", HORIZONTAL_ALIGNMENT_LEFT, -1, 28, Color(0.95, 0.88, 1.0))
		else:
			var font_size := clampi(int(size.y * 0.043), 18, 34)
			var width := ThemeDB.fallback_font.get_string_size(caption, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x
			draw_string(ThemeDB.fallback_font, center + Vector2(-width * 0.5, font_size * 0.34), caption, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, Color(0.97, 0.94, 1.0))

func _process(_delta: float) -> void:
	var menu := get_parent()
	var modal_open := false
	for panel_name in ["SettingsPanel", "NewMapSelectionPanel", "DevelopmentNotice", "StartupResourcePreloader"]:
		var panel := menu.get_node_or_null(panel_name)
		if panel is Control and panel.visible:
			modal_open = true
			break
	visible = not modal_open

func _ready() -> void:
	layer = 30
	var overlay := Control.new()
	overlay.name = "VisibleMenuButtonOverlay"
	overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(overlay)
	var buttons := [
		{"id":"play", "caption":"ИГРАТЬ", "points":[[1123.0/1648.0,452.0/928.0],[1155.0/1648.0,395.0/928.0],[1572.0/1648.0,395.0/928.0],[1590.0/1648.0,452.0/928.0],[1567.0/1648.0,509.0/928.0],[1154.0/1648.0,509.0/928.0]]},
		{"id":"settings", "caption":"НАСТРОЙКИ", "points":[[1123.0/1648.0,592.0/928.0],[1155.0/1648.0,538.0/928.0],[1571.0/1648.0,538.0/928.0],[1588.0/1648.0,592.0/928.0],[1565.0/1648.0,646.0/928.0],[1153.0/1648.0,646.0/928.0]]},
		{"id":"exit", "caption":"ВЫХОД", "points":[[1123.0/1648.0,722.0/928.0],[1155.0/1648.0,668.0/928.0],[1571.0/1648.0,668.0/928.0],[1588.0/1648.0,722.0/928.0],[1565.0/1648.0,776.0/928.0],[1153.0/1648.0,776.0/928.0]]},
		{"id":"gear", "caption":"", "points":[[1579.0/1648.0,33.0/928.0],[1593.0/1648.0,36.0/928.0],[1603.0/1648.0,46.0/928.0],[1606.0/1648.0,60.0/928.0],[1603.0/1648.0,74.0/928.0],[1593.0/1648.0,84.0/928.0],[1579.0/1648.0,87.0/928.0],[1565.0/1648.0,84.0/928.0],[1555.0/1648.0,74.0/928.0],[1552.0/1648.0,60.0/928.0],[1555.0/1648.0,46.0/928.0],[1565.0/1648.0,36.0/928.0]]}
	]
	for data in buttons:
		var item := MenuButtonArtwork.new()
		item.name = "Visible_" + str(data.id)
		item.caption = str(data.caption)
		item.is_gear = data.id == "gear"
		for pair in data.points:
			item.shape.append(Vector2(float(pair[0]), float(pair[1])))
		overlay.add_child(item)
