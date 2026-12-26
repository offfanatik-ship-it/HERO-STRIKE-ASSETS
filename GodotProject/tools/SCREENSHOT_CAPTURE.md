# Rendered menu screenshot

The `capture_menu.gd` SceneTree script instantiates `MainMenu.tscn`, waits
for three process frames, captures the rendered root viewport, saves it as
`user://screenshot.png`, and copies it to `$GITHUB_WORKSPACE/screenshot.png`.

The `godot-screenshot.yml` workflow runs the capture with Godot 4.8's
OpenGL Compatibility renderer under Xvfb. The capture invocation deliberately
does not use `--headless`; headless mode is used only for the preceding
resource import step.
