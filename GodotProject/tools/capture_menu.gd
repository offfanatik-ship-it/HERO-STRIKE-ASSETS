extends SceneTree

const OUTPUT_NAME := "screenshot.png"

func _initialize() -> void:
    call_deferred("_capture_menu")

func _capture_menu() -> void:
    var packed_scene: PackedScene = load("res://MainMenu.tscn")
    if packed_scene == null:
        push_error("Could not load res://MainMenu.tscn")
        quit(1)
        return

    var menu := packed_scene.instantiate()
    root.add_child(menu)

    # Allow layout, theme, textures and at least one rendered frame to settle.
    for frame_index in range(3):
        await process_frame

    RenderingServer.force_draw(false)
    var image: Image = root.get_texture().get_image()
    if image == null or image.is_empty():
        push_error("Viewport capture returned an empty image")
        quit(2)
        return

    var user_path := "user://" + OUTPUT_NAME
    var save_error := image.save_png(user_path)
    if save_error != OK:
        push_error("Could not save screenshot to user://: %s" % error_string(save_error))
        quit(3)
        return

    var workspace := OS.get_environment("GITHUB_WORKSPACE")
    if workspace.is_empty():
        workspace = ProjectSettings.globalize_path("res://..")
    var output_path := workspace.path_join(OUTPUT_NAME)
    var copy_error := DirAccess.copy_absolute(
        ProjectSettings.globalize_path(user_path),
        output_path
    )
    if copy_error != OK:
        push_error("Could not copy screenshot to %s: %s" % [output_path, error_string(copy_error)])
        quit(4)
        return

    print("SCREENSHOT_SAVED=", output_path)
    print("SCREENSHOT_SIZE=", image.get_width(), "x", image.get_height())
    quit(0)
