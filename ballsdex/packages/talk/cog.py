import logging
import re
from typing import TYPE_CHECKING

import discord
from discord import app_commands
from discord.ext import commands

if TYPE_CHECKING:
    from ballsdex.core.bot import BallsDexBot

log = logging.getLogger("ballsdex.packages.talk")

# Only this Discord user can use /talk.
OWNER_ID = 1150466965438214246

MESSAGE_LINK = re.compile(r"discord(?:app)?\.com/channels/(?:\d+|@me)/(\d+)/(\d+)")
COLOR_NAMES = {
    "red": 0xED4245,
    "green": 0x57F287,
    "blue": 0x5865F2,
    "yellow": 0xFEE75C,
    "orange": 0xE67E22,
    "purple": 0x9B59B6,
    "pink": 0xEB459E,
    "white": 0xFFFFFF,
    "black": 0x010101,
    "gold": 0xF1C40F,
}


def parse_color(text: str | None) -> discord.Color | None:
    if not text:
        return None
    text = text.strip().lower()
    if text in COLOR_NAMES:
        return discord.Color(COLOR_NAMES[text])
    text = text.removeprefix("#").removeprefix("0x")
    if re.fullmatch(r"[0-9a-f]{6}", text):
        return discord.Color(int(text, 16))
    raise ValueError


class Talk(commands.Cog):
    """
    Owner-only command to make the bot say something.
    """

    def __init__(self, bot: "BallsDexBot"):
        self.bot = bot

    @app_commands.command()
    # Servers only: installed with the bot in a server, usable in server channels, not in DMs.
    @app_commands.allowed_installs(guilds=True, users=False)
    @app_commands.allowed_contexts(guilds=True, dms=False, private_channels=False)
    @app_commands.describe(
        message="What the bot should say",
        channel="Channel to send it in (defaults to this one)",
        reply_to="Link or ID of a message the bot should reply to",
        image="An image or file to send with the message",
        embed="Send the message inside an embed box",
        title="Embed title (only with embed)",
        color="Embed colour: a name like red, gold, purple or a hex code like #ff8800",
    )
    async def talk(
        self,
        interaction: discord.Interaction["BallsDexBot"],
        message: app_commands.Range[str, 1, 4000] | None = None,
        channel: discord.TextChannel | None = None,
        reply_to: str | None = None,
        image: discord.Attachment | None = None,
        embed: bool = False,
        title: app_commands.Range[str, 1, 256] | None = None,
        color: str | None = None,
    ):
        """
        Make the bot send a message (owner only).
        """
        if interaction.user.id != OWNER_ID:
            await interaction.response.send_message("You can't use this command.", ephemeral=True)
            return
        if not message and not image and not (embed and title):
            await interaction.response.send_message("Give me a message, an image, or an embed title.", ephemeral=True)
            return
        if message and not embed and len(message) > 2000:
            await interaction.response.send_message(
                "Normal messages can be 2000 characters at most. Turn on `embed` for up to 4000.", ephemeral=True
            )
            return
        try:
            embed_color = parse_color(color)
        except ValueError:
            await interaction.response.send_message(
                "I don't know that colour. Use a name like red or gold, or a hex code like #ff8800.", ephemeral=True
            )
            return

        await interaction.response.defer(ephemeral=True, thinking=True)

        target = channel or interaction.channel
        reply_message: discord.Message | None = None
        if reply_to:
            reply_to = reply_to.strip()
            link = MESSAGE_LINK.search(reply_to)
            if link:
                found = self.bot.get_channel(int(link.group(1)))
                if found is None:
                    try:
                        found = await self.bot.fetch_channel(int(link.group(1)))
                    except discord.HTTPException:
                        found = None
                target, message_id = found, int(link.group(2))
            elif reply_to.isdigit():
                message_id = int(reply_to)
            else:
                await interaction.followup.send("That's not a message link or ID.", ephemeral=True)
                return
            if target is None or not hasattr(target, "fetch_message"):
                await interaction.followup.send("I can't find the channel of that message.", ephemeral=True)
                return
            try:
                reply_message = await target.fetch_message(message_id)  # type: ignore
            except discord.NotFound:
                await interaction.followup.send(
                    "I can't find that message. If it's in another channel, paste its full link.", ephemeral=True
                )
                return
            except discord.Forbidden:
                await interaction.followup.send("I'm not allowed to read that channel.", ephemeral=True)
                return

        if target is None or not hasattr(target, "send"):
            await interaction.followup.send("I can't send messages here.", ephemeral=True)
            return

        file: discord.File | None = None
        if image:
            try:
                file = await image.to_file()
            except discord.HTTPException:
                await interaction.followup.send("I couldn't download that file, try again.", ephemeral=True)
                return

        content: str | None = message
        box: discord.Embed | None = None
        if embed:
            content = None
            box = discord.Embed(title=title, description=message, color=embed_color or discord.Color.blurple())
            if file and (image.content_type or "").startswith("image/"):
                box.set_image(url=f"attachment://{file.filename}")

        kwargs = dict(
            content=content,
            embed=box,
            allowed_mentions=discord.AllowedMentions(everyone=False, roles=False, users=True, replied_user=False),
        )
        if file:
            kwargs["file"] = file

        try:
            if reply_message:
                sent = await reply_message.reply(**kwargs)
            else:
                sent = await target.send(**kwargs)  # type: ignore
        except discord.Forbidden:
            await interaction.followup.send(
                f"I don't have permission to send messages in {getattr(target, 'mention', 'that channel')}.",
                ephemeral=True,
            )
            return
        except discord.HTTPException as e:
            log.warning("Failed to send /talk message", exc_info=True)
            await interaction.followup.send(f"Couldn't send the message: {e.text or e}", ephemeral=True)
            return

        await interaction.followup.send(f"Sent ✅ {sent.jump_url}", ephemeral=True)
