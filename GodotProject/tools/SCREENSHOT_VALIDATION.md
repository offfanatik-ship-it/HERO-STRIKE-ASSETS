# Screenshot artifact validation

The workflow checks the PNG signature and reads the IHDR width and height
with Python's standard library. This keeps validation independent of optional
ImageMagick packages on the GitHub-hosted runner.
