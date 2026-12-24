"""
Turns each brainrot's wild card (spawn image) into its emoji automatically.

Every few minutes, for every brainrot with a real wild card image:
- the image is shrunk to a 128x128 application emoji named bd<id>_<image hash> and uploaded,
- the brainrot's emoji_id is set to it,
- the old emoji for that brainrot is deleted when the wild card changes.

So uploading a new wild card in the admin panel is enough; no emoji ID is needed.
"""

import asyncio
import hashlib
import io
import logging
import os
from typing import TYPE_CHECKING

import discord
from discord.ext import commands, tasks

from bd_models.models import Ball

if TYPE_CHECKING:
    from ballsdex.core.bot import BallsDexBot

log = logging.getLogger("ballsdex.packages.autoemoji")

# Placeholder images used by import_brainrots: they never become emojis.
PLACEHOLDER_NAMES = ("brainrot_placeholder_wild",)
EMOJI_SIZE = 128
MAX_EMOJI_BYTES = 256 * 1024


def make_emoji_png(path: str) -> bytes:
    from PIL import Image

    with Image.open(path) as source:
        source.seek(0)
        image = source.convert("RGBA")
    image.thumbnail((EMOJI_SIZE, EMOJI_SIZE), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (EMOJI_SIZE, EMOJI_SIZE), (0, 0, 0, 0))
    canvas.paste(image, ((EMOJI_SIZE - image.width) // 2, (EMOJI_SIZE - image.height) // 2), image)
    for size in (EMOJI_SIZE, 96, 64):
        if size != EMOJI_SIZE:
            canvas = canvas.resize((size, size), Image.Resampling.LANCZOS)
        buffer = io.BytesIO()
        canvas.save(buffer, format="PNG")
        if buffer.tell() <= MAX_EMOJI_BYTES:
            return buffer.getvalue()
    raise ValueError("emoji image too large")


def file_digest(path: str) -> str:
    sha = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            sha.update(chunk)
    return sha.hexdigest()[:10]


class AutoEmoji(commands.Cog):
    def __init__(self, bot: "BallsDexBot"):
        self.bot = bot
        self._digests: dict[tuple[str, int, int], str] = {}
        self.sync.start()

    async def cog_unload(self):
        self.sync.cancel()

    @tasks.loop(minutes=2)
    async def sync(self):
        try:
            await self.sync_emojis()
        except Exception:
            log.exception("Automatic emoji sync failed")

    @sync.before_loop
    async def before_sync(self):
        await self.bot.wait_until_ready()

    async def digest(self, path: str) -> str:
        stat = os.stat(path)
        key = (path, stat.st_mtime_ns, stat.st_size)
        if key not in self._digests:
            self._digests[key] = await asyncio.to_thread(file_digest, path)
        return self._digests[key]

    async def sync_emojis(self):
        app_emojis = {emoji.name: emoji for emoji in await self.bot.fetch_application_emojis()}
        changed = 0

        async for ball in Ball.objects.all():
            wild = ball.wild_card
            if not wild or not wild.name or any(p in wild.name for p in PLACEHOLDER_NAMES):
                continue
            try:
                path = wild.path
            except Exception:
                continue
            if not os.path.isfile(path):
                continue

            prefix = f"bd{ball.pk}_"
            emoji_name = prefix + await self.digest(path)
            emoji = app_emojis.get(emoji_name)

            if emoji is None:
                try:
                    data = await asyncio.to_thread(make_emoji_png, path)
                    emoji = await self.bot.create_application_emoji(name=emoji_name, image=data)
                except (discord.HTTPException, ValueError, OSError):
                    log.exception(f"Couldn't make an emoji from the wild card of {ball.country}")
                    continue
                app_emojis[emoji_name] = emoji
                log.info(f"Made emoji {emoji_name} for {ball.country} from its wild card")

            if ball.emoji_id != emoji.id:
                await Ball.objects.filter(pk=ball.pk).aupdate(emoji_id=emoji.id)
                changed += 1

            # remove this brainrot's older emojis (from previous wild cards)
            for name, old in list(app_emojis.items()):
                if name.startswith(prefix) and name != emoji_name:
                    try:
                        await old.delete()
                    except discord.HTTPException:
                        log.warning(f"Couldn't delete old emoji {name}", exc_info=True)
                    else:
                        del app_emojis[name]

        if changed:
            log.info(f"Updated the emoji of {changed} brainrot(s) from their wild cards; reloading cache.")
            await self.bot.load_cache()
