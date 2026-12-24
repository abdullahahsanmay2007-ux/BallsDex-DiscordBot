"""
One-time import of the 100 brainrots listed in brainrots_data/brainrots.json.

- Uses the same regime (and economy) as the existing Tung Tung Sahur.
- Placeholder spawn image, collection card and emoji until real ones are added in the admin panel.
- New brainrots are created disabled so placeholders never spawn; enable them in the admin panel.
- Safe to run again: a brainrot that already exists (same name) is left untouched.
"""

import io
import json
from pathlib import Path

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from bd_models.models import Ball

DATA_FILE = Path(__file__).parent / "brainrots_data" / "brainrots.json"
WILD_PLACEHOLDER = "brainrot_placeholder_wild.png"
CARD_PLACEHOLDER = "brainrot_placeholder_card.png"


def _placeholder_png(size: tuple[int, int], text: str) -> bytes:
    from PIL import Image, ImageDraw

    image = Image.new("RGBA", size, (40, 40, 48, 255))
    draw = ImageDraw.Draw(image)
    w, h = size
    draw.rectangle((8, 8, w - 9, h - 9), outline=(120, 120, 140, 255), width=6)
    box = draw.textbbox((0, 0), text)
    draw.text(((w - (box[2] - box[0])) / 2, (h - (box[3] - box[1])) / 2), text, fill=(220, 220, 230, 255))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


class Command(BaseCommand):
    help = "Import the 100 brainrots (disabled, with placeholder images and emoji)."

    def handle(self, *args, **options):
        entries = json.loads(DATA_FILE.read_text(encoding="utf-8"))

        # the oldest brainrot whose name has "tung" and "sahur" in it (the current Tung Tung Sahur)
        template = Ball.objects.filter(country__icontains="tung").filter(country__icontains="sahur").order_by("pk").first()
        if template is None:
            raise CommandError("Couldn't find the existing Tung Tung Sahur to copy its regime from; nothing imported.")
        self.stdout.write(
            f"Using regime '{template.regime}' and economy '{template.economy}' from '{template.country}' (id {template.pk})."
        )

        for name, size, text in (
            (WILD_PLACEHOLDER, (512, 512), "Spawn image coming soon"),
            (CARD_PLACEHOLDER, (1428, 786), "Card art coming soon"),
        ):
            if not default_storage.exists(name):
                default_storage.save(name, ContentFile(_placeholder_png(size, text)))

        created, skipped = 0, []
        with transaction.atomic():
            for entry in entries:
                if Ball.objects.filter(country__iexact=entry["name"]).exists():
                    skipped.append(entry["name"])
                    continue
                Ball.objects.create(
                    country=entry["name"],
                    health=entry["health"],
                    attack=entry["attack"],
                    rarity=entry["rarity"],
                    emoji_id=template.emoji_id,
                    wild_card=WILD_PLACEHOLDER,
                    collection_card=CARD_PLACEHOLDER,
                    credits="Placeholder",
                    capacity_name=entry["capacity_name"],
                    capacity_description=entry["capacity_description"],
                    short_name=entry["short_name"],
                    catch_names=entry["catch_names"],
                    regime=template.regime,
                    economy=template.economy,
                    enabled=False,
                    tradeable=True,
                )
                created += 1

        self.stdout.write(f"Brainrot import done: {created} created, {len(skipped)} already existed.")
        if skipped:
            self.stdout.write("Already existed (left untouched): " + ", ".join(skipped))
