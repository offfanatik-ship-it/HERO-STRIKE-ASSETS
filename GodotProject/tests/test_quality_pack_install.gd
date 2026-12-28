extends SceneTree

func _initialize() -> void:
	call_deferred("_run_test")

func _fail(message: String, code: int = 1) -> void:
	push_error("QUALITY_PACK_TEST_FAILED: " + message)
	quit(code)

func _run_test() -> void:
	var low_pck := OS.get_environment("LOW_PCK_PATH")
	var hd_zip := OS.get_environment("HD_ZIP_PATH")
	var hd_sha := OS.get_environment("HD_SHA256")
	var low_character := OS.get_environment("LOW_CHARACTER_PATH")
	var low_character_dir := OS.get_environment("LOW_CHARACTER_DIR")
	if low_pck.is_empty() or hd_zip.is_empty() or hd_sha.length() != 64 or low_character.is_empty() or low_character_dir.is_empty():
		_fail("Build output paths or HD SHA-256 were not supplied.")
		return
	if not ProjectSettings.load_resource_pack(low_pck, true):
		_fail("Could not mount base LOW map PCK.")
		return
	var scene_path := "res://scenes/maps/Morthea.tscn"
	var low_scene := ResourceLoader.load(scene_path) as PackedScene
	if low_scene == null:
		_fail("LOW PCK does not provide the map entry scene.")
		return
	for character_id in ["saitama", "yuji-itadori", "meliodas", "gabimaru", "ichigo", "albedo", "naruto", "sung-jin-woo"]:
		var low_path := low_character_dir.path_join(character_id + "-low.glb")
		if not FileAccess.file_exists(low_path):
			_fail("LOW model is missing for " + character_id)
			return
		var low_doc := GLTFDocument.new()
		var low_state := GLTFState.new()
		if low_doc.append_from_file(low_path, low_state) != OK:
			_fail("LOW character GLB could not be parsed for " + character_id)
			return
	print("LOW_ROSTER_GLB_PARSE_TEST=PASS count=8")
	var download_dir := ProjectSettings.globalize_path("user://downloads")
	DirAccess.make_dir_recursive_absolute(download_dir)
	var destination := ProjectSettings.globalize_path("user://downloads/hd-resources.zip")
	var source := FileAccess.open(hd_zip, FileAccess.READ)
	if source == null:
		_fail("Could not open generated HD ZIP.")
		return
	var bytes := source.get_buffer(source.get_length())
	source.close()
	var output := FileAccess.open("user://downloads/hd-resources.zip", FileAccess.WRITE)
	if output == null:
		_fail("Could not stage generated HD ZIP.")
		return
	output.store_buffer(bytes)
	output.close()
	var service := root.get_node_or_null("CloudHDResourceService")
	if service == null:
		service = preload("res://HDResourceService.gd").new()
		service.name = "CloudHDResourceService_Test"
		root.add_child(service)
	service.metadata = {"version": "3.0.0", "sha256": hd_sha, "size": bytes.size()}
	if not service._extract_hd_archive():
		_fail("HD installer rejected the generated resource ZIP.")
		return
	if not service.is_installed():
		_fail("Installed HD resources failed their local completeness check.")
		return
	for quality in ["MEDIUM", "ULTRA"]:
		var pack_path: String = service.get_pack_path(quality)
		if pack_path.is_empty() or not ProjectSettings.load_resource_pack(pack_path, true):
			_fail("Could not mount " + quality + " map PCK.")
			return
		var scene := ResourceLoader.load(scene_path) as PackedScene
		if scene == null:
			_fail(quality + " PCK does not provide the map entry scene.")
			return
		var character_path: String = service.get_character_path("sung-jin-woo", quality)
		if character_path.is_empty():
			_fail(quality + " Sung Jin-Woo model is missing from HD package.")
			return
		for character_id in ["saitama", "yuji-itadori", "meliodas", "gabimaru", "ichigo", "albedo", "naruto", "sung-jin-woo"]:
			var roster_path: String = service.get_character_path(character_id, quality)
			if roster_path.is_empty():
				_fail(quality + " model is missing for " + character_id)
				return
			var document := GLTFDocument.new()
			var state := GLTFState.new()
			if document.append_from_file(ProjectSettings.globalize_path(roster_path), state) != OK:
				_fail(quality + " GLB could not be parsed for " + character_id)
				return
			print("QUALITY_PACK_TEST_PASS=", quality, " character=", character_id, " path=", roster_path)
		print("QUALITY_PACK_MAP_PASS=", quality, " pck=", pack_path)
	var settings := root.get_node_or_null("Settings")
	if settings == null:
		settings = preload("res://Settings.gd").new()
		settings.name = "Settings_Test"
		root.add_child(settings)
	settings.call("set_quality", "MEDIUM")
	if str(settings.get("quality")) != "MEDIUM":
		_fail("MEDIUM setting did not activate after HD installation.")
		return
	settings.call("set_quality", "ULTRA")
	if str(settings.get("quality")) != "HIGH":
		_fail("ULTRA setting did not activate after HD installation.")
		return
	settings.call("set_quality", "LOW")
	if str(settings.get("quality")) != "LOW":
		_fail("LOW setting could not be restored.")
		return
	print("QUALITY_PACK_INSTALL_AND_SWITCH_TEST=PASS")
	quit(0)
