import logging
from typing import TYPE_CHECKING

import discord
from discord import app_commands
from discord.ext import commands

if TYPE_CHECKING:
    from ballsdex.core.bot import BallsDexBot

log = logging.getLogger("ballsdex.packages.talk")

# Only this Discord user can use /talk.
OWNER_ID = 1150466965438214246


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
    )
    async def talk(
        self,
        interaction: discord.Interaction["BallsDexBot"],
        message: app_commands.Range[str, 1, 2000],
        channel: discord.TextChannel | None = None,
    ):
        """
        Make the bot send a message (owner only).
        """
        if interaction.user.id != OWNER_ID:
            await interaction.response.send_message(
                "You can't use this command.", ephemeral=True
            )
            return

        target = channel or interaction.channel
        if target is None or not hasattr(target, "send"):
            await interaction.response.send_message(
                "I can't send messages here.", ephemeral=True
            )
            return

        try:
            await target.send(
                message,
                allowed_mentions=discord.AllowedMentions(
                    everyone=False, roles=False, users=True
                ),
            )
        except discord.Forbidden:
            await interaction.response.send_message(
                f"I don't have permission to send messages in {getattr(target, 'mention', 'that channel')}.",
                ephemeral=True,
            )
            return
        except discord.HTTPException as e:
            log.warning("Failed to send /talk message", exc_info=True)
            await interaction.response.send_message(
                f"Couldn't send the message: {e.text or e}", ephemeral=True
            )
            return

        await interaction.response.send_message("Sent ✅", ephemeral=True)
