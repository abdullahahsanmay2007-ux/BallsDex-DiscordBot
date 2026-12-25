"""
Copy BallsDex's built-in images (shiny.png, regime backgrounds, ...) into the media folder when missing.

The Docker build leaves admin_panel/media out, so on Railway these files never reach the media volume,
and cards that use them (like Shiny specials) fail to render. Safe to run on every start: existing files
are never overwritten.
"""

from pathlib import Path

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand

SOURCE = Path(__file__).parent / "default_media"


class Command(BaseCommand):
    help = "Restore BallsDex's built-in images into the media folder if they are missing."

    def handle(self, *args, **options):
        restored = []
        for file in sorted(SOURCE.glob("*.png")):
            if not default_storage.exists(file.name):
                default_storage.save(file.name, ContentFile(file.read_bytes()))
                restored.append(file.name)
        if restored:
            self.stdout.write("Restored default media: " + ", ".join(restored))
        else:
            self.stdout.write("Default media already present.")
