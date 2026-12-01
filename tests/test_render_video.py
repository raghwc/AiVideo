import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import render_video


class RenderSceneTests(unittest.TestCase):
    def test_missing_or_empty_photos_directory_uses_scene_color(self):
        scene = {"color": "#0d1117", "duration": 1}

        with tempfile.TemporaryDirectory() as temporary, \
                patch.object(render_video, "run") as run, \
                patch.object(render_video, "binary", return_value="ffmpeg"):
            for index, exists in enumerate((False, True), start=1):
                photos_dir = Path(temporary) / f"photos-{index}"
                if exists:
                    photos_dir.mkdir()
                plan = {
                    "width": 1080,
                    "height": 1920,
                    "fps": 30,
                    "photos_directory": str(photos_dir),
                }
                render_video.render_scene(scene.copy(), index, plan, Path(temporary))

        self.assertEqual(run.call_count, 2)
        for call in run.call_args_list:
            self.assertIn("color=c=#0d1117:s=1080x1920:r=30", call.args[0])

    def test_caption_uses_png_overlay_without_drawtext(self):
        scene = {
            "color": "#0d1117",
            "duration": 1,
            "text": "Gold price today",
            "transform": {"text_size": 24, "text_color": "#ffd700"},
        }
        plan = {
            "width": 320,
            "height": 180,
            "fps": 30,
            "photos_directory": "assets/backgrounds/nonexistent-test-directory",
        }

        with tempfile.TemporaryDirectory() as temporary, \
                patch.object(render_video, "run") as run, \
                patch.object(render_video, "binary", return_value="ffmpeg"), \
                patch.object(render_video, "ffmpeg_has_drawtext", return_value=False):
            render_video.render_scene(scene, 1, plan, Path(temporary))

            command = run.call_args.args[0]
            graph = command[command.index("-filter_complex") + 1]
            self.assertIn("overlay=0:0", graph)
            self.assertNotIn("drawtext", graph)
            image_inputs = [
                Path(command[index + 1])
                for index, value in enumerate(command)
                if value == "-i"
            ]
            from PIL import Image

            with Image.open(image_inputs[-1]) as image:
                self.assertEqual(image.size, (320, 180))
                self.assertIsNotNone(image.getchannel("A").getbbox())


if __name__ == "__main__":
    unittest.main()
