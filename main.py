## ##
##
##    (!) YOU DON'T HAVE TO CHANGE ANYTHING IN THIS FILE.
##    (!) DON'T CHANGE THIS FILE IF YOU DON'T KNOW WHAT YOU'RE DOING.
##    (!) EVERYTHING YOU NEED TO CHANGE IS IN THE CONFIG.JSON FILE.
##
##    THE TUTORIAL ON HOW TO SETUP THIS IS IN THE GITHUB.
##    https://github.com/Atluzka/account-gen-bot
##
## ##

import discord, json, os, asyncio
from datetime import datetime
from discord import app_commands

from io import StringIO
from typing import List

from src import database
from src import utils
from src import file_stock
from src import private_stock

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.presences = True
bot = discord.Client(intents=intents)
tree = app_commands.CommandTree(bot)
config = json.load(open('config.json'))

# Get private command prefix from config
PRIVATE_COMMAND_PREFIX = config.get('private-command-prefix', '!')

# Get Discord bot token from environment or config as fallback
DISCORD_TOKEN = os.getenv('DISCORD_BOT_TOKEN') or config.get('token', '')
if not DISCORD_TOKEN:
    print(
        "ERROR: Discord bot token not found! Please set DISCORD_BOT_TOKEN environment variable or add token to config.json"
    )
    exit(1)

serviceList = []
serviceList_2 = []
is_everything_ready = False

# Store active stock panels for auto-updating
active_stock_panels = {}
# Store active generation panels for auto-updating when services change
active_gen_panels = []
active_leaderboard_panels = []
# Store legit panel message info
legit_panel_message = None
LEGIT_PANEL_CHANNEL_ID = 1414875337736720395

# Vote counting lock to prevent race conditions
import asyncio

votes_lock = asyncio.Lock()

# Changelog system
CHANGELOG_CHANNEL_ID = 1416505289091584061

# Welcome system
WELCOME_CHANNEL_ID = 1414875280602038272
MEMBER_ROLE_ID = 1414875174657855588


async def send_changelog(change_type: str,
                         title: str,
                         description: str,
                         author=None,
                         color=None):
    """Send changelog embed to the designated changelog channel"""
    try:
        changelog_channel = bot.get_channel(CHANGELOG_CHANNEL_ID)
        if not changelog_channel:
            changelog_channel = await bot.fetch_channel(CHANGELOG_CHANNEL_ID)

        if not changelog_channel:
            print(f"Changelog channel {CHANGELOG_CHANNEL_ID} not found")
            return

        # Set default color based on change type
        if not color:
            color_map = {
                "CREATE": 0x57f287,  # Green
                "UPDATE": 0x5865f2,  # Blue  
                "DELETE": 0xed4245,  # Red
                "MODIFY": 0xfeb019,  # Yellow
                "INFO": 0x99aab5  # Gray
            }
            color = color_map.get(change_type.upper(), 0x5865f2)

        # Create changelog embed
        changelog_embed = discord.Embed(
            title=f"📝 {change_type.upper()}: {title}",
            description=description,
            color=color,
            timestamp=datetime.now())

        # Add author if provided
        if author:
            changelog_embed.set_author(
                name=f"{author.display_name} ({author.name})",
                icon_url=author.display_avatar.url
                if author.display_avatar else None)

        # Add change type emoji based on type
        emoji_map = {
            "CREATE": "🟢",
            "UPDATE": "🔵",
            "DELETE": "🔴",
            "MODIFY": "🟡",
            "INFO": "⚪"
        }

        changelog_embed.add_field(
            name=f"{emoji_map.get(change_type.upper(), '📝')} Change Type",
            value=f"`{change_type.upper()}`",
            inline=True)

        changelog_embed.set_footer(text="Bot Changelog System")

        # Ensure it's a text channel before sending
        if hasattr(changelog_channel, 'send'):
            await changelog_channel.send(embed=changelog_embed)
        print(f"Sent changelog: {change_type} - {title}")

    except Exception as e:
        print(f"Error sending changelog: {e}")


# Welcome system helper
async def send_welcome_message(member: discord.Member):
    """Send fancy welcome message with role assignment for new members"""
    try:
        guild = member.guild

        # Assign member role
        role = guild.get_role(MEMBER_ROLE_ID)
        if role and role not in member.roles:
            try:
                await member.add_roles(role, reason="Auto member role on join")
                print(f"Assigned member role to {member.display_name}")
            except Exception as e:
                print(f"Error adding member role: {e}")

        # Resolve welcome channel
        channel = guild.get_channel(WELCOME_CHANNEL_ID)
        if not channel:
            try:
                channel = await bot.fetch_channel(WELCOME_CHANNEL_ID)
            except:
                print(f"Welcome channel {WELCOME_CHANNEL_ID} not found")
                return

        if channel:
            # Create fancy welcome embed
            embed = discord.Embed(
                title=f"🎉 Welcome to {guild.name}!",
                description=
                f"Hey there {member.mention}! Welcome to our awesome community! 🚀\n\nWe're excited to have you here. Feel free to explore and have fun!",
                color=0x57f287  # Green color
            )

            # Add member info
            embed.add_field(
                name="👤 Member Info",
                value=
                f"**Username:** {member.name}\n**Display Name:** {member.display_name}\n**Joined:** <t:{int(member.joined_at.timestamp())}:F>",
                inline=True)

            # Add server info
            embed.add_field(
                name="📊 Server Stats",
                value=
                f"**Total Members:** {guild.member_count}\n**You are member:** #{guild.member_count}",
                inline=True)

            # Set member's avatar as thumbnail
            if member.display_avatar:
                embed.set_thumbnail(url=member.display_avatar.url)

            # Add footer
            embed.set_footer(
                text=f"Welcome to {guild.name} • Member #{guild.member_count}",
                icon_url=guild.icon.url if guild.icon else None)

            # Set timestamp
            embed.timestamp = datetime.now()

            # Send welcome message with member mention (ensure it's a text channel)
            if hasattr(channel, 'send'):
                await channel.send(content=member.mention, embed=embed)
            print(f"Sent welcome message for {member.display_name}")
    except Exception as e:
        print(f"Error sending welcome message: {e}")


# Vouching system messaging hooks
async def send_vouch_reminder(user_id: str):
    """Send vouch reminder to user via DM"""
    try:
        user = await bot.fetch_user(int(user_id))
        if user:
            reminder_embed = discord.Embed(
                title="⚠️ Reminder: Please vouch!",
                description=
                f"Please go to <#1414875343772450918> and type **Vouch** or **Legit**. You have 10 minutes left before you get blacklisted from generating accounts for 1 hour!",
                color=0xffaa00)
            dm_channel = await user.create_dm()
            await dm_channel.send(embed=reminder_embed)
    except Exception as e:
        print(f"Error sending vouch reminder to DM: {e}")


async def send_optional_vouch_invitation(user_id: str,
                                         service_name: str = None):
    """Send optional vouch invitation to user via DM after 15 seconds"""
    try:
        # Wait 15 seconds after account generation
        await asyncio.sleep(15)

        user = await bot.fetch_user(int(user_id))
        if user:
            # Send optional vouch invitation DM
            invite_embed = discord.Embed(
                title="🎉 Thank you for generating an account!",
                description=
                f"Thanks for generating an account from our services! 🚀\n\n💬 **Optional:** You can vouch with proof in <#1414875343772450918> if your generated account works.\n\n🏆 Vouching will add you to our community leaderboard!",
                color=config['colors']['success'])
            invite_embed.set_footer(text=config['messages']['footer-msg'])
            dm_channel = await user.create_dm()
            await dm_channel.send(embed=invite_embed)

    except Exception as e:
        print(f"Error sending vouch invitation to DM: {e}")


def get_service_emoji(service_name):
    """Get the appropriate emoji for a service based on its name"""
    service_lower = service_name.lower()

    # Service emoji mapping
    emoji_map = {
        "minecraft": "<a:88103minecraftcube:1418907010715484271>",
        "minecraft_bedrock": "<:1340256730713690112:1419275938264252537>",
        "roblox": "<:64126roblox:1418908999406981120>",
        "hotmail_discord": "<:135845discord:1420865603765272616>",
        "hotmails_discord": "<:135845discord:1420865603765272616>",
        "hotmail_roblox": "<:64126roblox:1418908999406981120>",
        "hotmails_roblox": "<:64126roblox:1418908999406981120>",
        "hotmail": "<:Microsoft_logo:1420865958884544592>",
        "hotmails": "<:Microsoft_logo:1420865958884544592>",
        "crunchyroll": "<:7415crunchyroll:1420865481119633538>",
        "steam": "<:1368116576246829146:1418900246389461083>",
        "hbo_max": "<:62970hbomax:1420866675372331079>",
        "xbox": "<:6159xbox:1420866672633577553>",
        "microsoft": "<:Microsoft_logo:1420865958884544592>",
        "discord": "<:135845discord:1420865603765272616>"
    }

    # Check for exact matches first
    if service_lower in emoji_map:
        return emoji_map[service_lower]

    # Check for partial matches, prioritizing longer/more specific keys
    for key, emoji in sorted(emoji_map.items(),
                             key=lambda x: len(x[0]),
                             reverse=True):
        if key in service_lower:
            return emoji

    # Return generic gaming emoji if no match found
    return "🎮"


async def getServiceName(service_name, is_premium=False, get_real_name=False):
    if get_real_name:
        # Use rpartition to handle multi-word services like "world_of_warcraft_free"
        base_name, _, tier = service_name.rpartition("_")
        # If no underscore found, rpartition returns ("", "", original_string)
        return base_name if base_name else service_name

    if is_premium:
        return f"{service_name}_premium"
    else:
        return f"{service_name}_free"


async def create_stock_embed():
    """Create a clean and efficient stock panel"""
    all_services = await file_stock.getServices()
    stock = await file_stock.getStock(all_services)

    if len(stock) <= 0:
        embd = discord.Embed(title="📦 Stock Status",
                             description="⚪ No stock available",
                             color=0x95a5a6)
        return embd

    # Group stock by service
    grouped_stock = {}
    for stk in stock:
        service, count = [s.strip() for s in stk.split(":")]
        base_name, _, tier = service.rpartition("_")
        if base_name not in grouped_stock:
            grouped_stock[base_name] = {"free": 0, "premium": 0}
        if tier in grouped_stock[base_name]:
            grouped_stock[base_name][tier] += int(count)

    # Create embed with timer
    now = datetime.now()
    next_update = int(now.timestamp() + 60)
    embd = discord.Embed(
        title="📦 Stock Status",
        description=
        f"⏰ Auto-updates every 60 seconds • Next update: <t:{next_update}:R>",
        color=0x3498db)

    # Build stock list
    stock_lines = []
    for base_name, counts in sorted(grouped_stock.items()):
        free = counts.get("free", 0)
        premium = counts.get("premium", 0)
        total = free + premium

        service_name = base_name.replace('_', ' ').title()
        service_emoji = get_service_emoji(base_name)

        # Status indicator
        if total == 0:
            indicator = "⚪"
        elif total <= 10:
            indicator = "🔴"
        elif total <= 25:
            indicator = "🟡"
        else:
            indicator = "🟢"

        stock_lines.append(
            f"{indicator} {service_emoji} {service_name}: `{free} Free` `{premium} Premium`"
        )

    # Add to embed in chunks
    chunk_size = 15
    for i in range(0, len(stock_lines), chunk_size):
        chunk = stock_lines[i:i + chunk_size]
        field_name = "Stock Levels" if i == 0 else f"Stock Levels ({i//chunk_size + 1})"
        embd.add_field(name=field_name, value="\n".join(chunk), inline=False)

    # Footer
    total_accounts = sum(
        sum(counts.values()) for counts in grouped_stock.values())
    embd.set_footer(text=f"Total: {total_accounts:,} accounts available")

    return embd


async def stock_panel_updater(message, channel_id):
    """Background task to update stock panel every 60 seconds"""
    while channel_id in active_stock_panels:
        try:
            await asyncio.sleep(60)  # Wait 60 seconds

            if channel_id not in active_stock_panels:
                break

            new_embed = await create_stock_embed()
            await message.edit(embed=new_embed)

        except discord.errors.NotFound:
            # Message was deleted
            if channel_id in active_stock_panels:
                del active_stock_panels[channel_id]
            await remove_stock_panel_info(channel_id)
            break
        except Exception as e:
            print(f"Error updating stock panel: {e}")
            await asyncio.sleep(60)  # Continue trying


async def premium_role_cleanup_task():
    """Background task to remove premium roles from users with expired subscriptions"""
    await bot.wait_until_ready()

    while not bot.is_closed():
        try:
            guild = bot.get_guild(config["guild-id"])
            if not guild:
                await asyncio.sleep(300)  # Wait 5 minutes before trying again
                continue

            PREMIUM_ROLE_ID = 1414875170287652935
            premium_role = guild.get_role(PREMIUM_ROLE_ID)

            if not premium_role:
                print("Premium role not found, skipping role cleanup")
                await asyncio.sleep(300)
                continue

            # Get all members with the premium role
            members_with_premium = [
                member for member in guild.members
                if premium_role in member.roles
            ]

            for member in members_with_premium:
                try:
                    # Check if user's subscription has expired
                    has_premium = await database.has_subscription_left(
                        str(member.id))

                    if not has_premium:
                        # Remove the premium role
                        await member.remove_roles(
                            premium_role,
                            reason="Premium subscription expired")
                        print(
                            f"Removed premium role from {member.display_name} (subscription expired)"
                        )

                        # Optionally send a DM notification
                        try:
                            embed = discord.Embed(
                                title="💎 Premium Subscription Expired",
                                description=
                                "Your premium subscription has expired and your premium role has been removed.\n\nTo get premium access again, redeem a new premium key with `/activate_key`.",
                                color=config['colors']['error'])
                            await member.send(embed=embed)
                        except:
                            # DM failed (DMs closed), that's okay
                            pass

                except Exception as e:
                    print(
                        f"Error checking premium status for {member.display_name}: {e}"
                    )
                    continue

        except Exception as e:
            print(f"Error in premium role cleanup task: {e}")

        # Run this check every 5 minutes
        await asyncio.sleep(300)


async def refresh_gen_panels():
    """Refresh all active generation panels with updated service data"""
    global active_gen_panels

    # Remove panels where messages no longer exist
    panels_to_remove = []

    for panel_info in active_gen_panels[:]:  # Copy list to avoid modification during iteration
        try:
            message = panel_info['message']

            # Create new panel view with updated services
            new_view = AccountPanel()
            await new_view.create_service_select()

            # Get stock information for display
            try:
                stock_info = await database.getStock(serviceList)
                total_services = len(
                    [s for s in stock_info if int(s.split(": ")[1]) > 0])
                total_accounts = sum(
                    [int(s.split(": ")[1]) for s in stock_info])
            except:
                total_services = 0
                total_accounts = 0

            # Create updated fancy embed
            embed = discord.Embed(
                title="🎯 Premium Account Generator Panel",
                description="**🚀 The Ultimate Account Generation Experience**\n"
                +
                "*Select from our premium collection of gaming and streaming accounts!*",
                color=config['colors']['success'],
                timestamp=discord.utils.utcnow())

            # Add fancy header with statistics
            embed.add_field(name="📊 Live Statistics",
                            value=f"🎮 **{total_services}** Active Services\n" +
                            f"📦 **{total_accounts:,}** Total Accounts\n" +
                            f"⚡ **Instant** Delivery\n" + f"🔒 **100%** Secure",
                            inline=True)

            embed.add_field(
                name="💎 Service Tiers",
                value="🧪 **Free Tier**\n" + "├ Basic accounts\n" +
                "├ Standard cooldown\n" + "└ No subscription needed\n\n" +
                "💎 **Premium Tier**\n" + "├ High-quality accounts\n" +
                "├ Reduced cooldown\n" + "└ Subscription required",
                inline=True)

            embed.add_field(
                name="🎯 Features",
                value="✅ **Instant DM Delivery**\n" +
                "✅ **Auto-Stock Updates**\n" + "✅ **24/7 Availability**\n" +
                "✅ **Multi-Service Support**\n" + "✅ **Secure Processing**",
                inline=True)

            # Spacer field
            embed.add_field(name="\u200b", value="\u200b", inline=False)

            embed.add_field(
                name="🎮 How to Generate Accounts",
                value=
                "**Step 1:** 🎯 Select your desired service from the dropdown below\n"
                + "**Step 2:** 💎 Choose between Free or Premium tier\n" +
                "**Step 3:** 📨 Check your DMs for instant delivery\n" +
                "**Step 4:** 🎉 Enjoy your new account!\n\n" +
                "💡 **Pro Tip:** Keep your DMs open for successful delivery!",
                inline=False)

            embed.add_field(
                name="⚠️ Important Information",
                value=
                "🕒 **Cooldowns:** Free accounts have generation cooldowns\n" +
                "💳 **Subscriptions:** Premium accounts require active subscription\n"
                +
                "📞 **Support:** Contact staff if you experience any issues\n" +
                "🔐 **Privacy:** All account data is delivered securely",
                inline=False)

            # Set enhanced visual elements
            embed.set_thumbnail(
                url=bot.user.display_avatar.url if bot.user else None)
            embed.set_footer(
                text=
                f"{config['messages']['footer-msg']} • Updated every 60 seconds",
                icon_url=bot.user.display_avatar.url if bot.user else None)

            # Add a banner image if bot has one
            if bot.user and bot.user.display_avatar:
                embed.set_author(name="Account Generator Service",
                                 icon_url=bot.user.display_avatar.url)

            # Update the message with new view and embed
            await message.edit(embed=embed, view=new_view)

        except discord.errors.NotFound:
            # Message was deleted
            panels_to_remove.append(panel_info)
        except Exception as e:
            print(f"Error refreshing generation panel: {e}")
            panels_to_remove.append(panel_info)

    # Remove invalid panels
    for panel_info in panels_to_remove:
        if panel_info in active_gen_panels:
            active_gen_panels.remove(panel_info)


async def updateServices(service_to_add=None):
    global serviceList, serviceList_2
    if service_to_add:
        serviceList_temp = await file_stock.getServices()
        for service in serviceList_temp:
            if service not in serviceList:
                serviceList.append(str(service))
        serviceList.append(service_to_add)

        for service in serviceList:
            service = await getServiceName(service, get_real_name=True)
            if service not in serviceList_2:
                serviceList_2.append(service)

        return serviceList
    else:
        serviceList = await file_stock.getServices()
        for service in serviceList:
            service = await getServiceName(service, get_real_name=True)
            if service not in serviceList_2:
                serviceList_2.append(service)
    return


async def stage_autcom(interaction: discord.Interaction,
                       current: str) -> List[app_commands.Choice[str]]:
    types = config['subscription-stages']
    return [
        app_commands.Choice(name=service, value=service) for service in types
        if current.lower() in service.lower()
    ]


async def service_autcom(interaction: discord.Interaction,
                         current: str) -> List[app_commands.Choice[str]]:
    types = serviceList_2
    return [
        app_commands.Choice(name=service, value=service) for service in types
        if current.lower() in service.lower()
    ]


subscription = app_commands.Group(name="subscription",
                                  description="Manage subscriptions")
cooldown = app_commands.Group(name="cooldown", description="Manage cooldowns")


@bot.event
async def on_ready():
    global is_everything_ready
    tree.add_command(subscription)
    tree.add_command(cooldown)
    tree.copy_global_to(guild=discord.Object(id=config["guild-id"]))
    await tree.sync(guild=discord.Object(id=config["guild-id"]))
    await database.init_db()

    await updateServices()
    print("Servicelist:", serviceList)

    # Stock panels will be handled by auto_send_stock_panels()

    # Register persistent views so buttons work after restart
    if not getattr(bot, "panel_registered", False):
        # Create multiple persistent panels to handle all possible interactions
        for _ in range(
                5
        ):  # Register multiple instances to handle concurrent interactions
            persistent_panel = AccountPanel()
            await persistent_panel.create_service_select()
            bot.add_view(persistent_panel)

        # Register legit panel as persistent view
        legit_panel = LegitPanel()
        bot.add_view(legit_panel)

        bot.panel_registered = True

    # Wire up vouching system messaging hooks
    from src import vouching
    vouching.send_gen_log = send_gen_log

    # Refresh all active generation panels on startup
    await refresh_gen_panels()

    # Create/recreate the legit panel
    await manage_legit_panel()

    # Auto-send generation panels to gen channels
    await auto_send_gen_panels()

    # Auto-send stock panels to stock channels
    # Auto-send stock panels (handles cleanup and creation)
    await auto_send_stock_panels()

    # Auto-send leaderboard panels to designated channel
    await auto_send_leaderboard_panels()

    # Wire up leaderboard refresh function after it's defined
    vouching.refresh_leaderboard_panels = refresh_leaderboard_panels

    # Start the premium role cleanup background task
    asyncio.create_task(premium_role_cleanup_task())
    print("Started premium role cleanup task")

    # Auto-role functionality disabled - using simplified role system
    print("Auto-role system disabled - using simplified role system")

    is_everything_ready = True
    print("Logged in as {0.user}".format(bot))


@bot.event
async def on_member_join(member: discord.Member):
    await send_welcome_message(member)


async def handle_private_stock_command(message):
    """Handle !stock command for private generation system"""
    try:
        # Get private services and stock
        private_services = await private_stock.getPrivateServices()

        if not private_services:
            embed = discord.Embed(title="📦 Private Stock Status",
                                  description="⚪ No private stock available",
                                  color=0x95a5a6)
            await message.channel.send(embed=embed)
            return

        private_stock_info = await private_stock.getPrivateStock(
            private_services)

        # Group stock by service
        grouped_stock = {}
        for stk in private_stock_info:
            service, count = [s.strip() for s in stk.split(":")]
            base_name, _, tier = service.rpartition("_")
            if not base_name:
                base_name = service
            if base_name not in grouped_stock:
                grouped_stock[base_name] = {
                    "free": 0,
                    "premium": 0,
                    "other": 0
                }
            if tier == "free":
                grouped_stock[base_name]["free"] += int(count)
            elif tier == "premium":
                grouped_stock[base_name]["premium"] += int(count)
            else:
                grouped_stock[base_name]["other"] += int(count)

        # Create embed
        embed = discord.Embed(
            title="🔐 Private Stock Status",
            description="⚡ Private generation system stock levels",
            color=0x9f5fff)

        # Build stock list
        stock_lines = []
        for base_name, counts in sorted(grouped_stock.items()):
            free = counts.get("free", 0)
            premium = counts.get("premium", 0)
            other = counts.get("other", 0)
            total = free + premium + other

            service_name = base_name.replace('_', ' ').title()
            service_emoji = get_service_emoji(base_name)

            # Status indicator
            if total == 0:
                indicator = "⚪"
            elif total <= 10:
                indicator = "🔴"
            elif total <= 25:
                indicator = "🟡"
            else:
                indicator = "🟢"

            if other > 0:
                stock_lines.append(
                    f"{indicator} {service_emoji} {service_name}: `{total} Total`"
                )
            else:
                stock_lines.append(
                    f"{indicator} {service_emoji} {service_name}: `{free} Free` `{premium} Premium`"
                )

        # Add to embed in chunks
        chunk_size = 15
        for i in range(0, len(stock_lines), chunk_size):
            chunk = stock_lines[i:i + chunk_size]
            field_name = "Private Stock Levels" if i == 0 else f"Private Stock Levels ({i//chunk_size + 1})"
            embed.add_field(name=field_name,
                            value="\n".join(chunk),
                            inline=False)

        # Footer
        total_accounts = sum(
            sum(counts.values()) for counts in grouped_stock.values())
        embed.set_footer(
            text=f"Total: {total_accounts:,} private accounts available")

        await message.channel.send(embed=embed)

    except Exception as e:
        print(f"Error in private stock command: {e}")
        error_embed = discord.Embed(
            title="❌ Error",
            description="Failed to retrieve private stock information.",
            color=0xe74c3c)
        await message.channel.send(embed=error_embed)


async def handle_private_help_command(message):
    """Handle !help command for private generation system"""
    try:
        embed = discord.Embed(
            title="THIS IS OUR PRIVATE GEN",
            description=
            "**<:retard:1419246593726615612> Whats the difference you may ask in this gen **\n*Well the difference are that here all accounts are 100% working!*",
            color=0x9f5fff,
            timestamp=discord.utils.utcnow())

        embed.add_field(
            name="<:ChatMod:1419252541291757658> Commands that we have:",
            value=
            "<a:3899gift:1418904863936614471> **`.redeem (key)`** - redeem your license key to gain gen access\n"
            +
            "<a:statusonline:1415092812185210901> **`.gen (service_name)`** - this is gen command for generating 100% working accs\n"
            +
            "<:43565member:1419251582415147110> **`.stock`** - this command show available stock\n"
            + "*More commands coming soon...*",
            inline=False)

        embed.add_field(name="", value="" + "" + "" + "", inline=False)

        embed.add_field(
            name="<a:RedArrowRight:1419276460866142299> How to Use",
            value="**•** **IMPORTANT!** commands work only in https://discord.com/channels/1413617813880438999/1421101223108677642\n" +
            "**•** You need to have License to gen go to https://discord.com/channels/1413617813880438999/1421166382216904866 Check prices and open ticket to buy one\n"
            + "\n" +
            "• More generation features will be added soon",
            inline=False)

        embed.add_field(
            name="🚀 Available Now",
            value=f"• `{PRIVATE_COMMAND_PREFIX}gen [service]` - Generate private accounts\n" +
            f"• `{PRIVATE_COMMAND_PREFIX}bulk [service] [amount]` - Get multiple accounts for verification (admin only)\n" +
            f"• `{PRIVATE_COMMAND_PREFIX}stock` - View available private stock\n" +
            f"• `{PRIVATE_COMMAND_PREFIX}createservice [service]` - Create new private service\n" +
            f"• `{PRIVATE_COMMAND_PREFIX}deleteservice [service]` - Delete private service\n" +
            f"• `{PRIVATE_COMMAND_PREFIX}help` - Show this help message",
            inline=False)
        
        embed.add_field(
            name="🔄 Coming Soon",
            value="• `!cooldown` - Check generation cooldowns\n" +
            "• `!info [service]` - Service information\n" +
            "• Enhanced private features",
            inline=False)

        embed.set_footer(
            text=f"Private Generation System • Use {PRIVATE_COMMAND_PREFIX} prefix for commands",
            icon_url=bot.user.display_avatar.url if bot.user else None)

        if bot.user and bot.user.display_avatar:
            embed.set_author(name="NETHER PRIVATE GEN!",
                             icon_url=bot.user.display_avatar.url)

        await message.channel.send(embed=embed)

    except Exception as e:
        print(f"Error in private help command: {e}")
        error_embed = discord.Embed(
            title="❌ Error",
            description="Failed to display help information.",
            color=0xe74c3c)
        await message.channel.send(embed=error_embed)


async def handle_private_gen_command(message):
    """Handle private generation command"""
    try:
        # Parse the command to get service name
        parts = message.content[len(PRIVATE_COMMAND_PREFIX):].split()
        
        if len(parts) < 2:
            embed = discord.Embed(
                title="❌ Invalid Command",
                description=f"Usage: `{PRIVATE_COMMAND_PREFIX}gen <service_name>`\nExample: `{PRIVATE_COMMAND_PREFIX}gen minecraft`",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            return
        
        service_name = parts[1].lower()
        
        # Check if service exists in private stock
        available_services = await private_stock.getPrivateServices()
        if service_name not in available_services:
            embed = discord.Embed(
                title="❌ Service Not Found",
                description=f"Service `{service_name}` not found in private stock.\nUse `{PRIVATE_COMMAND_PREFIX}stock` to see available services.",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            return
        
        # Get account from private stock
        success, account = await private_stock.getPrivateAccount(service_name)
        
        if not success or not account:
            embed = discord.Embed(
                title="❌ No Stock Available",
                description=f"No accounts available for `{service_name}` in private stock.",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            return
        
        # Try to send account via DM
        try:
            dm_embed = discord.Embed(
                title="🎯 Private Account Generated",
                description=f"**Service:** {service_name.replace('_', ' ').title()}\n**Account:** `{account}`",
                color=0x00ff00,
                timestamp=discord.utils.utcnow()
            )
            dm_embed.add_field(
                name="📋 Important Notes",
                value="• This account is from private stock\n• Change password immediately after use\n• Account is 100% working guaranteed",
                inline=False
            )
            dm_embed.set_footer(
                text="NETHER PRIVATE GEN • Account delivered",
                icon_url=bot.user.display_avatar.url if bot.user else None
            )
            
            await message.author.send(embed=dm_embed)
            
            # Success confirmation in channel
            success_embed = discord.Embed(
                title="✅ Account Sent",
                description=f"Private {service_name.replace('_', ' ').title()} account sent to your DMs!",
                color=0x00ff00
            )
            await message.channel.send(embed=success_embed)
            
        except discord.Forbidden:
            # Return account to stock if DM failed
            await private_stock.addPrivateStock(service_name, [account], False)
            
            embed = discord.Embed(
                title="❌ DM Failed",
                description="Couldn't send you a DM! Please enable DMs from server members.\nThe account has been returned to stock.",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            return
            
    except Exception as e:
        print(f"Error in private gen command: {e}")
        error_embed = discord.Embed(
            title="❌ Error",
            description="An error occurred while generating account.",
            color=0xe74c3c
        )
        await message.channel.send(embed=error_embed)


async def handle_private_deleteservice_command(message):
    """Handle private deleteservice command"""
    try:
        # Check if user has admin permissions
        if not hasattr(message.author, 'roles'):
            embed = discord.Embed(
                title="❌ Access Denied",
                description="This command is only available for server members with admin roles.",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            return
            
        role_ids = [role.id for role in message.author.roles]
        if not any(role_id in config['admin-roles'] for role_id in role_ids):
            embed = discord.Embed(
                title="❌ Access Denied", 
                description="You don't have permission to delete services. Admin role required.",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            return
        # Parse the command to get service name
        parts = message.content[len(PRIVATE_COMMAND_PREFIX):].split()
        
        if len(parts) < 2:
            embed = discord.Embed(
                title="❌ Invalid Command",
                description=f"Usage: `{PRIVATE_COMMAND_PREFIX}deleteservice <service_name>`\nExample: `{PRIVATE_COMMAND_PREFIX}deleteservice minecraft`",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            return
        
        service_name = parts[1].lower()
        
        # Check if service exists in private stock
        available_services = await private_stock.getPrivateServices()
        if service_name not in available_services:
            embed = discord.Embed(
                title="❌ Service Not Found",
                description=f"Service `{service_name}` not found in private stock.",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            return
        
        # Get file path and delete the service file
        import os
        file_path = os.path.join("Private Stock", f"{service_name}.txt")
        
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                
                embed = discord.Embed(
                    title="✅ Service Deleted",
                    description=f"Private service `{service_name.replace('_', ' ').title()}` has been successfully deleted.",
                    color=0x00ff00
                )
                await message.channel.send(embed=embed)
                
                # Send changelog notification
                asyncio.create_task(send_changelog(
                    "DELETE",
                    f"Private Service Deleted: {service_name.replace('_', ' ').title()}",
                    f"Private service `{service_name}` was deleted by {message.author.display_name}",
                    message.author
                ))
            else:
                embed = discord.Embed(
                    title="❌ File Not Found",
                    description=f"Service file for `{service_name}` could not be found.",
                    color=0xe74c3c
                )
                await message.channel.send(embed=embed)
                
        except Exception as e:
            print(f"Error deleting service file: {e}")
            embed = discord.Embed(
                title="❌ Delete Failed",
                description="Failed to delete the service file. Please check permissions.",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            
    except Exception as e:
        print(f"Error in private deleteservice command: {e}")
        error_embed = discord.Embed(
            title="❌ Error",
            description="An error occurred while deleting the service.",
            color=0xe74c3c
        )
        await message.channel.send(embed=error_embed)


async def handle_private_createservice_command(message):
    """Handle private createservice command"""
    try:
        # Check if user has admin permissions
        if not hasattr(message.author, 'roles'):
            embed = discord.Embed(
                title="❌ Access Denied",
                description="This command is only available for server members with admin roles.",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            return
            
        role_ids = [role.id for role in message.author.roles]
        if not any(role_id in config['admin-roles'] for role_id in role_ids):
            embed = discord.Embed(
                title="❌ Access Denied", 
                description="You don't have permission to create services. Admin role required.",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            return
        # Parse the command to get service name
        parts = message.content[len(PRIVATE_COMMAND_PREFIX):].split()
        
        if len(parts) < 2:
            embed = discord.Embed(
                title="❌ Invalid Command",
                description=f"Usage: `{PRIVATE_COMMAND_PREFIX}createservice <service_name>`\nExample: `{PRIVATE_COMMAND_PREFIX}createservice netflix`",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            return
        
        service_name = parts[1].lower()
        
        # Validate service name
        try:
            private_stock._sanitize_private_service_name(service_name)
        except ValueError as e:
            embed = discord.Embed(
                title="❌ Invalid Service Name",
                description=f"Invalid service name: {str(e)}",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            return
        
        # Check if service already exists
        available_services = await private_stock.getPrivateServices()
        if service_name in available_services:
            embed = discord.Embed(
                title="❌ Service Already Exists",
                description=f"Service `{service_name}` already exists in private stock.",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            return
        
        # Create the service file
        import os
        private_stock.ensure_private_stock_folder()
        file_path = os.path.join("Private Stock", f"{service_name}.txt")
        
        try:
            # Create initial file content
            content = f"# This file contains private {service_name.replace('_', ' ').title()} accounts\n"
            content += "# Each line should contain one account in the format: email:password\n"
            content += "# Example:\n"
            content += "# example@email.com:password123\n"
            content += "# user@domain.com:mypass456\n\n"
            content += "# Add your accounts below this line (one per line)\n"
            
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            embed = discord.Embed(
                title="✅ Service Created",
                description=f"Private service `{service_name.replace('_', ' ').title()}` has been successfully created.\nYou can now add accounts to the `{service_name}.txt` file in the Private Stock folder.",
                color=0x00ff00
            )
            embed.add_field(
                name="📝 Next Steps",
                value=f"1. Open `Private Stock/{service_name}.txt`\n2. Add accounts in `email:password` format\n3. Use `{PRIVATE_COMMAND_PREFIX}gen {service_name}` to test",
                inline=False
            )
            await message.channel.send(embed=embed)
            
            # Send changelog notification
            asyncio.create_task(send_changelog(
                "CREATE",
                f"Private Service Created: {service_name.replace('_', ' ').title()}",
                f"New private service `{service_name}` was created by {message.author.display_name}",
                message.author
            ))
            
        except Exception as e:
            print(f"Error creating service file: {e}")
            embed = discord.Embed(
                title="❌ Creation Failed",
                description="Failed to create the service file. Please check permissions.",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            
    except Exception as e:
        print(f"Error in private createservice command: {e}")
        error_embed = discord.Embed(
            title="❌ Error",
            description="An error occurred while creating the service.",
            color=0xe74c3c
        )
        await message.channel.send(embed=error_embed)


async def handle_private_bulk_command(message):
    """Handle private bulk command for getting multiple accounts"""
    try:
        # Check if user has admin permissions
        if not hasattr(message.author, 'roles'):
            embed = discord.Embed(
                title="❌ Access Denied",
                description="This command is only available for server members with admin roles.",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            return
            
        role_ids = [role.id for role in message.author.roles]
        if not any(role_id in config['admin-roles'] for role_id in role_ids):
            embed = discord.Embed(
                title="❌ Access Denied", 
                description="You don't have permission to use bulk commands. Admin role required.",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            return

        # Parse the command to get service name and amount
        parts = message.content[len(PRIVATE_COMMAND_PREFIX):].split()
        
        if len(parts) < 3:
            embed = discord.Embed(
                title="❌ Invalid Command",
                description=f"Usage: `{PRIVATE_COMMAND_PREFIX}bulk <service_name> <amount>`\nExample: `{PRIVATE_COMMAND_PREFIX}bulk minecraft 5`",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            return
        
        service_name = parts[1].lower()
        try:
            amount = int(parts[2])
            if amount <= 0 or amount > 50:
                raise ValueError("Amount must be between 1 and 50")
        except ValueError:
            embed = discord.Embed(
                title="❌ Invalid Amount",
                description="Amount must be a number between 1 and 50.",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            return
        
        # Check if service exists in private stock
        available_services = await private_stock.getPrivateServices()
        if service_name not in available_services:
            embed = discord.Embed(
                title="❌ Service Not Found",
                description=f"Service `{service_name}` not found in private stock.\nUse `{PRIVATE_COMMAND_PREFIX}stock` to see available services.",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            return
        
        # Get multiple accounts from private stock
        accounts = []
        for i in range(amount):
            success, account = await private_stock.getPrivateAccount(service_name)
            if success and account:
                accounts.append(account)
            else:
                break  # No more accounts available
        
        if not accounts:
            embed = discord.Embed(
                title="❌ No Stock Available",
                description=f"No accounts available for `{service_name}` in private stock.",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            return
        
        # Format accounts for DM as requested: "mail - (email)" and "pass" on separate lines
        formatted_accounts = []
        for account in accounts:
            try:
                # Handle different account formats (email:password or email:password|capture)
                if ':' in account:
                    parts = account.split(':', 1)
                    email = parts[0].strip()
                    password_part = parts[1].strip()
                    # Remove capture info if present (after |)
                    password = password_part.split('|')[0].strip()
                    
                    formatted_account = f"{email}:{password}"
                    formatted_accounts.append(formatted_account)
                else:
                    # Fallback for accounts not in expected format
                    formatted_accounts.append(f"Account: {account}")
            except Exception as e:
                print(f"Error formatting account {account}: {e}")
                formatted_accounts.append(f"Account: {account}")

        # Create file content with email:pass format
        file_content = "\n".join(formatted_accounts)
        
        # Try to send account file via DM
        try:
            dm_channel = await message.author.create_dm()
            
            # Create file object
            from io import StringIO
            file_buffer = StringIO(file_content)
            filename = f"{service_name}_accounts_{len(formatted_accounts)}.txt"
            discord_file = discord.File(file_buffer, filename=filename)
            
            # Send file with a message
            dm_message = f"🔍 **Private Bulk Verification - {service_name.replace('_', ' ').title()}**\n"
            dm_message += f"📦 **{len(formatted_accounts)} accounts** for rechecking\n"
            dm_message += "✅ Please verify these accounts are working properly."
            
            await dm_channel.send(content=dm_message, file=discord_file)
            
            # Success confirmation in channel
            embed = discord.Embed(
                title="✅ Private Bulk Accounts File Sent",
                description=f"Successfully sent **{len(formatted_accounts)}** `{service_name.replace('_', ' ').title()}` accounts as a .txt file to your DMs for verification.",
                color=0x00ff00,
                timestamp=discord.utils.utcnow()
            )
            embed.set_footer(
                text="NETHER PRIVATE BULK • Accounts delivered",
                icon_url=bot.user.display_avatar.url if bot.user else None
            )
            await message.channel.send(embed=embed)
            
        except discord.errors.Forbidden:
            # DM failed - accounts are already removed from stock, just inform user
            embed = discord.Embed(
                title="❌ Cannot Send DM",
                description=f"Couldn't send you a DM! Please open your DMs and try again.\n\n⚠️ **Warning:** {len(formatted_accounts)} accounts have been removed from stock.",
                color=0xe74c3c
            )
            await message.channel.send(embed=embed)
            
    except Exception as e:
        print(f"Error in private bulk command: {e}")
        error_embed = discord.Embed(
            title="❌ Error",
            description="An error occurred while processing bulk command.",
            color=0xe74c3c
        )
        await message.channel.send(embed=error_embed)


async def checkPermission(interaction: discord.Interaction,
                          admin_check: bool = False):
    if not is_everything_ready:
        await interaction.response.send_message("Bot is starting.",
                                                ephemeral=True)
        return False

    if admin_check:
        role_ids = [role.id for role in interaction.user.roles]
        if not any(role_id in config['admin-roles'] for role_id in role_ids):
            embed_error = discord.Embed(
                title=f"Error: Access Forbidden",
                description=f"You don't have permission to use this command.",
                color=config['colors']['error'])
            await interaction.response.send_message(embed=embed_error,
                                                    ephemeral=True)
            return False
    return True


def get_user_pfp(user: discord.User):
    try:
        display_url = user.display_avatar
        return display_url
    except:
        return None


async def removeExpiredRoles(interaction: discord.Interaction,
                             user: discord.User = None):
    # Simplified role system: manual role management – no automatic removals
    return


@tree.command(name="gen",
              description="Generate an account of your choice",
              guild=discord.Object(id=config["guild-id"]))
@app_commands.autocomplete(service=service_autcom)
async def gen(interaction: discord.Interaction,
              service: str,
              is_premium: bool = False):

    val = await checkPermission(interaction)
    if not val:
        return
    _user = await database.addUser(str(interaction.user.id))
    if _user.is_blacklisted:
        embed_error = discord.Embed(
            title=f"Error: Access Forbidden",
            description="You're blacklisted from using this service!",
            color=config['colors']['error'])
        return await interaction.response.send_message(embed=embed_error,
                                                       ephemeral=True)

    role_ids = [role.id for role in interaction.user.roles]
    # Check role-based access control for non-admins
    if not any(role_id in config['admin-roles'] for role_id in role_ids):
        if is_premium:
            # For premium generation, ONLY allow the specific premium role ID
            PREMIUM_ROLE_ID = 1414875170287652935
            if PREMIUM_ROLE_ID not in role_ids:
                embed_error = discord.Embed(
                    title=f"Error: Premium Access Required",
                    description=
                    f"You need the Premium Access role to generate premium accounts. Only users with the Premium role can access premium stock.",
                    color=config['colors']['error'])
                return await interaction.response.send_message(
                    embed=embed_error, ephemeral=True)
        else:
            # For free generation, check normal role permissions
            has_access = False
            for role in config["roles"]:
                if role['id'] in role_ids:
                    if "free" in role['gen-access'] or "all" in role[
                            'gen-access']:
                        has_access = True
                        break
            if not has_access:
                embed_error = discord.Embed(
                    title=f"Error: Access Forbidden",
                    description=
                    f"You don't have permission to use free services. Please check your role permissions.",
                    color=config['colors']['error'])
                return await interaction.response.send_message(
                    embed=embed_error, ephemeral=True)

    if service not in serviceList_2:
        embed_error = discord.Embed(
            title=f"Error: Invalid service",
            description=
            f"This service (`{service}`) does not exist, make sure you typed it right.",
            color=config['colors']['error'])
        return await interaction.response.send_message(embed=embed_error,
                                                       ephemeral=True)

    if not any(
            role_id in config['admin-roles']
            for role_id in role_ids) and not interaction.channel_id in config[
                "gen-channels"] and not interaction.channel_id in config[
                    "premium-gen-channels"]:
        channel_list = [f"<#{channel}>" for channel in config["gen-channels"]]
        p_channel_list = [
            f"<#{channel}>" for channel in config["premium-gen-channels"]
        ]
        embed_error = discord.Embed(
            title=f"Error: Wrong channel",
            description=
            f"You don't have permission to use this command in this channel\n\n:smile: **Free channels**: {', '.join(channel_list)}.\n:gem: **Premium channels**: {', '.join(p_channel_list)}.",
            color=config['colors']['error'])
        return await interaction.response.send_message(embed=embed_error,
                                                       ephemeral=True)

    rndm_stage = "Premium" if is_premium else "Free"

    _user_cldw = None
    has_cldw = await database.does_user_have_cooldown(str(interaction.user.id),
                                                      rndm_stage)
    if not any(role_id in config['admin-roles']
               for role_id in role_ids) and not has_cldw:
        _user_cldw = await database.get_role_user_cooldown(
            interaction, role_ids, is_premium)
        if _user_cldw is not None:
            await database.set_user_cooldown(str(interaction.user.id),
                                             rndm_stage, int(_user_cldw))
    elif has_cldw:
        _data = await database.getCooldownData(str(interaction.user.id),
                                               rndm_stage)
        if _data['stillHasCooldown']:
            embd = discord.Embed(
                title="Cooldown",
                description=f':no_entry_sign: {_data["formatedCooldownMsg"]}',
                color=config['colors']['error'])
            return await interaction.response.send_message(embed=embd,
                                                           ephemeral=False)
        elif _data['secondsTillEnd'] == 0:
            _user_cldw = await database.get_role_user_cooldown(
                interaction, role_ids, is_premium)
            if _user_cldw is not None:
                await database.set_user_cooldown(str(interaction.user.id),
                                                 rndm_stage, int(_user_cldw))

    await interaction.response.defer()
    real_service_name = await getServiceName(service, is_premium)
    success, account = await file_stock.getAccount(real_service_name)
    if not success:
        if _user_cldw:
            await database.reset_user_cooldown(str(interaction.user.id),
                                               rndm_stage)
        return await interaction.followup.send(f"There is no stock left.",
                                               ephemeral=False)
    else:
        try:

            await _user.update_gen_count(is_premium=is_premium)

            embd = discord.Embed(
                title=
                f"<a:statusonline:1415092812185210901> Account Generated :label: ",
                description=config['messages']['altsent'] +
                (f"\n||```\n{account}\n```||"
                 if "minecraft" in real_service_name.lower() else
                 f"\n||```yml\n{account}\n```||"),
                color=config['colors']['success'])
            embd2 = discord.Embed(
                title=
                f"<a:statusonline:1415092812185210901> `{service}` generated :label: ",
                description=
                f':incoming_envelope: Check your DMs for the account.',
                color=config['colors']['success'])
            embd2.set_footer(text=config['messages']['footer-msg'],
                             icon_url=get_user_pfp(interaction.user))
            embd2.set_image(url=config["generate-settings"]["gif-img-url"])
            await interaction.followup.send(embed=embd2, ephemeral=False)
            embd.set_footer(text=config['messages']['footer-msg'],
                            icon_url=get_user_pfp(interaction.user))
        except discord.errors.NotFound:
            return await interaction.followup.send(
                content=
                f"{interaction.user.mention}, there was an error with your command execution!",
                ephemeral=True)

    try:
        channel = await interaction.user.create_dm()
        result = await channel.send(embed=embd)

        # Log the account generation after successful DM send
        asyncio.create_task(
            send_gen_log("generation",
                         interaction.user,
                         real_service_name,
                         account=account))

        return result
    except discord.errors.Forbidden:
        await file_stock.addStock(real_service_name, [account],
                                  config['remove-capture-from-stock'])
        await database.reset_user_cooldown(str(interaction.user.id),
                                           rndm_stage)
        return await interaction.followup.send(
            content=
            f"{interaction.user.mention}, couldn't send you a DM, open your DMs!",
            ephemeral=True)


@tree.command(name="addstock",
              description="(admin only)",
              guild=discord.Object(id=config["guild-id"]))
@app_commands.autocomplete(service=service_autcom)
async def addaccounts(interaction: discord.Interaction,
                      service: str,
                      file: discord.Attachment,
                      is_premium: bool = False,
                      is_silent: bool = True):
    global serviceList

    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    real_name = await getServiceName(service, is_premium)
    if real_name not in serviceList:
        await updateServices(real_name)

    try:
        if not str(file.filename).endswith(".txt"):
            return await interaction.response.send_message(
                f'You can only upload files with .txt extension',
                ephemeral=True)
    except:
        return await interaction.response.send_message(
            f'Error when checking file.', ephemeral=True)

    if file.size > config["maximum-file-size"]:
        return await interaction.response.send_message(
            f'Maximum file size: `{config["maximum-file-size"]} bytes`',
            ephemeral=True)
    content = await file.read()

    await interaction.response.defer(ephemeral=is_silent)

    filtered_stock = []
    dec_cont = content.decode('utf-8')
    content = str(dec_cont).split("\n")
    for item in content:
        if len(item) > 2:
            filtered_stock.append(item)
    add_cnt, dupe_cnt = await file_stock.addStock(
        real_name, filtered_stock, config['remove-capture-from-stock'])
    added_acc_embed = discord.Embed(
        title=f"Added stock to `{service}` :gem: ",
        description=
        f"`{add_cnt}` (skipped `{dupe_cnt}`) {'premium ' if is_premium else ''}accounts have been added to `{service}` service.",
        color=config['colors']['stock'])
    added_acc_embed.set_footer(text=config['messages']['footer-msg'],
                               icon_url=get_user_pfp(interaction.user))
    # Send the normal success message
    await interaction.followup.send(embed=added_acc_embed, ephemeral=is_silent)

    # Send restock notification to specific channel when stock is added
    RESTOCK_CHANNEL_ID = 1416158802356600883
    RESTOCK_ROLE_ID = 1416158085839589456

    if add_cnt > 0:
        # Refresh generation panels to show updated stock counts
        await refresh_gen_panels()

        try:
            guild = interaction.guild
            restock_channel = guild.get_channel(RESTOCK_CHANNEL_ID)
            restock_role = guild.get_role(RESTOCK_ROLE_ID)

            if restock_channel and restock_role:
                # Create simple but fancy restock notification embed
                tier_emoji = "💎" if is_premium else "🎮"
                tier_text = "Premium" if is_premium else "Free"
                tier_color = 0x9f5fff if is_premium else 0x00ff00

                # Add service-specific emoji
                service_emoji = get_service_emoji(service)
                service_display = f"{service_emoji} {service.title()}"

                restock_embed = discord.Embed(
                    title=f"🚀 **Stock Alert: {service_display}**",
                    description=
                    f"{tier_emoji} **{add_cnt} new {tier_text} accounts** just arrived!\n✨ Ready for immediate generation",
                    color=tier_color,
                    timestamp=discord.utils.utcnow())

                # Simple statistics field
                success_rate = ((add_cnt / (add_cnt + dupe_cnt)) *
                                100) if (add_cnt + dupe_cnt) > 0 else 100
                restock_embed.add_field(
                    name="📊 **Restock Details**",
                    value=f"**Service:** {service_display}\n" +
                    f"**Tier:** {tier_emoji} {tier_text}\n" +
                    f"**Added:** {add_cnt:,} accounts\n" +
                    f"**Quality:** {success_rate:.0f}% success rate",
                    inline=True)

                # Add simple call-to-action
                restock_embed.add_field(
                    name="🎯 **Quick Generation**",
                    value=f"**Command:** `/gen {service.lower()}`\n" +
                    f"**Panel:** Use dropdown in gen channels\n" +
                    f"**Tip:** {tier_text} tier available now!",
                    inline=True)

                # Simple footer
                restock_embed.set_footer(
                    text=
                    f"Restocked by {interaction.user.display_name} • {config['messages']['footer-msg']}",
                    icon_url=get_user_pfp(interaction.user))

                # Send notification to restock channel with role ping
                await restock_channel.send(content=f"{restock_role.mention}",
                                           embed=restock_embed)
        except Exception as e:
            print(f"Error sending restock notification: {e}")

    return


@tree.command(name="bulkgen",
              description="(admin only)",
              guild=discord.Object(id=config["guild-id"]))
@app_commands.autocomplete(service=service_autcom)
async def usercmd(interaction: discord.Interaction,
                  service: str,
                  amount: int,
                  is_premium: bool,
                  is_silent: bool = True):

    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    if service not in serviceList_2:
        embed_error = discord.Embed(
            title=f"Error: Invalid service",
            description=
            f"This service (`{service}`) does not exist, make sure you typed it right.",
            color=config['colors']['error'])
        return await interaction.response.send_message(embed=embed_error,
                                                       ephemeral=True)

    service_name_rl = await getServiceName(service, is_premium)
    success, accounts = await file_stock.getMultipleAccounts(
        str(service_name_rl), int(amount))
    if not success:
        embed_error = discord.Embed(
            title=f"Error: Out of stock",
            description=
            f"This service doesn't seem to have enough accounts to generate.",
            color=config['colors']['error'])
        return await interaction.response.send_message(embed=embed_error,
                                                       ephemeral=True)

    accounts_in_file = discord.File(fp=StringIO("\n".join(
        [str(account) for account in accounts])),
                                    filename=f"{service}-{amount}.txt")
    return await interaction.response.send_message(
        content=f"Successfully generated `{amount}` accounts for `{service}`",
        file=accounts_in_file,
        ephemeral=True)


@tree.command(name="user",
              description="(admin only)",
              guild=discord.Object(id=config["guild-id"]))
async def usercmd(interaction: discord.Interaction, user: discord.User):

    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    _user = await database.addUser(str(user.id))
    if _user:
        embd = discord.Embed(
            title=f"Found {user.name}",
            description=f"**ID**: `{str(_user.user_id)}`\n" +
            f"**Last Gen**: `{str(_user.last_time_genned)}`\n" +
            f"**Total Genned**: `{str(_user.amount_genned)}`\n" +
            f"**Is Blacklisted**: `{str(_user.is_blacklisted)}`\n" +
            f"**Cooldown end**: `{str(_user.user_cooldown)}`\n" +
            f"**Sub Time Left**: `{str(_user.subscription_time_left)}`\n" +
            f"**Sub Stage**: `{str(_user.subscription_stage)}`\n" +
            f"Notes about user: `{str(_user.notes)}`\n",
            color=int(config['colors']['success']))
        embd.set_footer(text=config['messages']['footer-msg'],
                        icon_url=get_user_pfp(interaction.user))
    else:
        embd = discord.Embed(
            title=f"Error getting user!",
            description=f'This user does not exist in the database.',
            color=int(config['colors']['error']))
        embd.set_footer(text=config['messages']['footer-msg'],
                        icon_url=get_user_pfp(interaction.user))

    return await interaction.response.send_message(embed=embd, ephemeral=True)


@tree.command(name="clearservice",
              description="(admin only)",
              guild=discord.Object(id=config["guild-id"]))
@app_commands.autocomplete(service=service_autcom)
async def clearservice(interaction: discord.Interaction,
                       service: str,
                       is_premium: bool = False):

    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    db_res1 = await file_stock.deleteService(await getServiceName(
        service, is_premium=is_premium))
    if db_res1:
        await updateServices()

    embd = discord.Embed(
        title=f"Delete Service",
        description=
        f'{"Successfully deleted service" if db_res1 else "Error. Service doesnt exist."}',
        color=int(config['colors']['success'])
        if db_res1 else int(config['colors']['error']))
    embd.set_footer(text=config['messages']['footer-msg'],
                    icon_url=get_user_pfp(interaction.user))

    return await interaction.response.send_message(embed=embd, ephemeral=True)


@tree.command(
    name="delete-service",
    description="(admin only) Completely remove a service from the bot",
    guild=discord.Object(id=config["guild-id"]))
@app_commands.autocomplete(service=service_autcom)
async def delete_service(interaction: discord.Interaction,
                         service: str,
                         is_premium: bool = False):

    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    service_name = await getServiceName(service, is_premium=is_premium)

    # Delete the service completely from database
    db_result = await file_stock.deleteService(service_name)

    if db_result:
        # Update service lists to reflect the deletion
        await updateServices()

        # Update any active panels so the service button disappears
        global serviceList
        if service_name in serviceList:
            serviceList.remove(service_name)

        # Refresh all active generation panels
        await refresh_gen_panels()

        # Send changelog
        await send_changelog(
            change_type="DELETE",
            title=f"Service Removed: {service}",
            description=
            f"**Service completely deleted by admin**\n\n🗑️ **Service**: `{service_name}`\n🔄 All generation panels have been updated to remove this service.\n\n⚠️ All associated accounts and data have been permanently removed.",
            author=interaction.user)

    embd = discord.Embed(
        title=f"🗑️ Delete Service",
        description=
        f'{"✅ Successfully deleted service `" + service + "` - it will no longer appear in panels or commands." if db_result else "❌ Error: Service does not exist."}',
        color=config['colors']['success']
        if db_result else config['colors']['error'])
    embd.set_footer(text=config['messages']['footer-msg'],
                    icon_url=get_user_pfp(interaction.user))

    return await interaction.response.send_message(embed=embd, ephemeral=True)


@tree.command(name="create-service",
              description="Create a new service type in the bot (admin only)",
              guild=discord.Object(id=config["guild-id"]))
async def create_service(interaction: discord.Interaction,
                         service_name: str,
                         display_name: str = None):
    """Create a new service type in the bot without adding stock"""

    # Check if user is admin
    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    # Clean up service name (remove spaces, make lowercase)
    clean_service_name = service_name.lower().replace(" ", "_")

    # Use display_name if provided, otherwise use cleaned service_name
    display_name = display_name or service_name.replace("_", " ").title()

    await interaction.response.defer(ephemeral=True)

    # Create both free and premium tiers for the service
    free_service = f"{clean_service_name}_free"
    premium_service = f"{clean_service_name}_premium"

    # Add empty entries to ensure services exist in database
    # This creates the service structure without any accounts
    await file_stock.addStock(free_service, [],
                              config['remove-capture-from-stock'])
    await file_stock.addStock(premium_service, [],
                              config['remove-capture-from-stock'])

    # Update global service list
    global serviceList
    if free_service not in serviceList:
        await updateServices(free_service)
    if premium_service not in serviceList:
        await updateServices(premium_service)

    # Refresh all active generation panels with new service
    await refresh_gen_panels()

    # Send changelog
    await send_changelog(
        change_type="CREATE",
        title=f"New Service: {display_name}",
        description=
        f"**New service created by admin**\n\n🧪 **Free Tier**: `{free_service}`\n💎 **Premium Tier**: `{premium_service}`\n\n🔄 All generation panels have been automatically updated to include this new service.",
        author=interaction.user)

    # Create success embed
    created_embed = discord.Embed(
        title=f"✅ Created New Service: `{display_name}` 🎯",
        description=
        f"**Service Created Successfully!**\n\n🧪 **Free Tier**: `{free_service}`\n💎 **Premium Tier**: `{premium_service}`\n\n📝 Use `/addstock` to add accounts to these tiers.\n🔄 **Generation panels have been automatically updated!**",
        color=config['colors']['success'])
    created_embed.set_footer(text=config['messages']['footer-msg'],
                             icon_url=get_user_pfp(interaction.user))

    await interaction.followup.send(embed=created_embed, ephemeral=True)



async def refresh_gen_panels():
    """Refresh all active generation panels with updated services"""
    global active_gen_panels

    # Remove any invalid/disconnected panels
    valid_panels = []
    for panel_info in active_gen_panels:
        try:
            message = panel_info['message']

            # Create new panel view with updated services
            new_view = AccountPanel()
            await new_view.create_service_select()

            # Create updated embed
            embed = discord.Embed(
                title="🎯 Account Generator Panel",
                description=
                "Select a service from the dropdown below to generate an account.",
                color=config['colors']['success'])
            embed.add_field(
                name="🎮 Available Services",
                value=
                "• **🧪 Free Accounts** - Get free accounts with cooldown\n• **💎 Premium Accounts** - Get premium accounts (subscription required)",
                inline=False)
            embed.add_field(
                name="ℹ️ How it works",
                value=
                "• Select a tier from the dropdown below\n• Your account will be sent via DM\n• Free accounts have cooldowns between generations\n• Premium accounts require subscription\n• Make sure your DMs are open!",
                inline=False)
            embed.set_footer(text=config['messages']['footer-msg'])
            embed.set_thumbnail(
                url=bot.user.display_avatar.url if bot.user else None)

            # Update the message with new view and embed
            await message.edit(embed=embed, view=new_view)
            valid_panels.append(panel_info)

        except discord.errors.NotFound:
            # Message was deleted
            print(f"Generation panel message was deleted")
        except Exception as e:
            print(f"Error refreshing generation panel: {e}")

    # Update the active panels list
    active_gen_panels = valid_panels


async def cleanup_old_stock_panels():
    """Clean up old stock panels from previous bot sessions"""
    global active_stock_panels
    active_stock_panels.clear()

    # Check if we have stored panel info from previous sessions
    try:
        panel_info = await load_stock_panel_info()
        bot_instance = bot

        for channel_id, message_id in panel_info.items():
            try:
                channel = bot_instance.get_channel(int(channel_id))
                if channel:
                    try:
                        # Try to fetch and delete the old message
                        old_message = await channel.fetch_message(
                            int(message_id))
                        await old_message.delete()
                        print(
                            f"Deleted old stock panel in channel {channel_id}")

                        # Create new stock panel automatically
                        stock_embed = await create_stock_embed()
                        new_message = await channel.send(embed=stock_embed)

                        # Store the new panel
                        active_stock_panels[int(channel_id)] = {
                            'message': new_message,
                            'task': None,
                            'channel_id': int(channel_id),
                            'message_id': new_message.id
                        }

                        # Start the background update task
                        task = asyncio.create_task(
                            stock_panel_updater(new_message, int(channel_id)))
                        active_stock_panels[int(channel_id)]['task'] = task

                        # Update stored info with new message ID
                        await store_stock_panel_info(int(channel_id),
                                                     new_message.id)

                        print(
                            f"Created new stock panel in channel {channel_id}")

                    except discord.errors.NotFound:
                        # Old message already deleted or doesn't exist
                        print(
                            f"Old stock panel message not found in channel {channel_id}"
                        )
                    except Exception as e:
                        print(
                            f"Error handling old stock panel in channel {channel_id}: {e}"
                        )
                else:
                    print(
                        f"Channel {channel_id} not found for stock panel cleanup"
                    )
            except Exception as e:
                print(
                    f"Error cleaning up stock panel for channel {channel_id}: {e}"
                )

        # Clear old panel info after cleanup
        await clear_stock_panel_info()

    except Exception as e:
        print(f"Error during stock panel cleanup: {e}")


async def store_stock_panel_info(channel_id, message_id):
    """Store stock panel info for persistence across restarts"""
    try:
        # Simple file-based storage for panel info
        import json
        import os

        panel_file = "stock_panels.json"
        panel_data = {}

        # Load existing data
        if os.path.exists(panel_file):
            try:
                with open(panel_file, 'r') as f:
                    panel_data = json.load(f)
            except:
                panel_data = {}

        # Add/update panel info
        panel_data[str(channel_id)] = str(message_id)

        # Save back to file
        with open(panel_file, 'w') as f:
            json.dump(panel_data, f)

    except Exception as e:
        print(f"Error storing stock panel info: {e}")


async def load_stock_panel_info():
    """Load stock panel info from storage"""
    try:
        import json
        import os

        panel_file = "stock_panels.json"

        if os.path.exists(panel_file):
            with open(panel_file, 'r') as f:
                return json.load(f)
        return {}
    except Exception as e:
        print(f"Error loading stock panel info: {e}")
        return {}


async def remove_stock_panel_info(channel_id):
    """Remove stock panel info for a specific channel"""
    try:
        import json
        import os

        panel_file = "stock_panels.json"

        if os.path.exists(panel_file):
            with open(panel_file, 'r') as f:
                panel_data = json.load(f)

            # Remove channel entry
            if str(channel_id) in panel_data:
                del panel_data[str(channel_id)]

                with open(panel_file, 'w') as f:
                    json.dump(panel_data, f)

    except Exception as e:
        print(f"Error removing stock panel info: {e}")


async def clear_stock_panel_info():
    """Clear all stored stock panel info"""
    try:
        import os
        panel_file = "stock_panels.json"
        if os.path.exists(panel_file):
            os.remove(panel_file)
    except Exception as e:
        print(f"Error clearing stock panel info: {e}")


# Auto-role system will be handled by AutoRoleManager


async def load_legit_votes():
    """Load legit panel individual user votes with concurrency protection"""
    try:
        import json
        import os

        votes_file = "legit_votes.json"

        if os.path.exists(votes_file):
            with open(votes_file, 'r') as f:
                data = json.load(f)
                # Ensure data has correct structure for user votes
                if isinstance(data, dict) and "votes" in data and isinstance(
                        data["votes"], dict):
                    return data
                else:
                    print(f"Invalid vote data structure, resetting to default")
                    return {"votes": {}}
        return {"votes": {}}
    except json.JSONDecodeError as e:
        print(
            f"JSON decode error loading legit votes: {e}. File may be corrupted, using defaults."
        )
        return {"votes": {}}
    except Exception as e:
        print(f"Error loading legit votes: {e}")
        return {"votes": {}}


async def save_legit_votes(votes):
    """Save legit panel vote counts with atomic write"""
    try:
        import json
        import tempfile
        import os

        votes_file = "legit_votes.json"

        # Atomic write: write to temp file, then replace
        with tempfile.NamedTemporaryFile(
                mode='w', delete=False, dir='.',
                prefix='legit_votes_tmp_') as tmp_file:
            json.dump(votes, tmp_file, indent=2)
            tmp_filename = tmp_file.name

        # Atomically replace the original file
        os.replace(tmp_filename, votes_file)

    except Exception as e:
        print(f"Error saving legit votes: {e}")
        # Clean up temp file if it exists
        try:
            if 'tmp_filename' in locals():
                os.unlink(tmp_filename)
        except:
            pass


async def calculate_vote_counts(user_votes):
    """Calculate vote counts from individual user votes"""
    legit_count = sum(1 for vote in user_votes.values() if vote == "legit")
    not_legit_count = sum(1 for vote in user_votes.values()
                          if vote == "not_legit")
    return {"legit": legit_count, "not_legit": not_legit_count}


async def update_user_vote(user_id, vote_type):
    """Atomically update a user's vote with proper locking and vote switching"""
    async with votes_lock:
        try:
            # Load current vote data
            vote_data = await load_legit_votes()
            user_votes = vote_data["votes"]

            # Check if user has already voted for this option
            current_vote = user_votes.get(str(user_id))
            if current_vote == vote_type:
                # User already voted for this option, don't allow duplicate
                counts = await calculate_vote_counts(user_votes)
                return counts, "duplicate"

            # User is switching vote or voting for the first time
            user_votes[str(user_id)] = vote_type

            # Save updated votes atomically
            await save_legit_votes(vote_data)

            # Calculate and return new counts
            counts = await calculate_vote_counts(user_votes)
            action = "switched" if current_vote else "new"
            return counts, action

        except Exception as e:
            print(f"Error updating user vote for {vote_type}: {e}")
            vote_data = await load_legit_votes()
            counts = await calculate_vote_counts(vote_data.get("votes", {}))
            return counts, "error"


async def create_legit_embed(votes):
    """Create the legit panel embed with vote counts"""
    legit_embed = discord.Embed(
        title="🤝 Are We Legit?",
        description=
        "Vote to let others know if we're legitimate or not!\n\nYour vote helps build trust in our community.",
        color=config['colors']['success'])

    legit_embed.add_field(name=f"✅ Legit ({votes['legit']} votes)",
                          value="We provide real accounts and good service",
                          inline=True)

    legit_embed.add_field(name=f"❌ Not Legit ({votes['not_legit']} votes)",
                          value="There are issues with our service",
                          inline=True)

    legit_embed.set_footer(text=config['messages']['footer-msg'])
    legit_embed.set_thumbnail(
        url=bot.user.display_avatar.url if bot.user else None)

    return legit_embed


async def manage_legit_panel():
    """Create or recreate the Are We Legit panel"""
    global legit_panel_message

    try:
        # Get the channel with fallback
        channel = bot.get_channel(LEGIT_PANEL_CHANNEL_ID)
        if not channel:
            try:
                channel = await bot.fetch_channel(LEGIT_PANEL_CHANNEL_ID)
            except discord.errors.NotFound:
                print(
                    f"Legit panel channel {LEGIT_PANEL_CHANNEL_ID} not found")
                return
            except discord.errors.Forbidden:
                print(
                    f"No access to legit panel channel {LEGIT_PANEL_CHANNEL_ID}"
                )
                return

        # Delete old legit panel messages by sweeping channel history
        try:
            deleted_count = 0
            async for message in channel.history(limit=50):
                # Check if it's our bot's message with the legit panel title
                if (message.author == bot.user and len(message.embeds) > 0
                        and message.embeds[0].title == "🤝 Are We Legit?"):
                    await message.delete()
                    deleted_count += 1
                    print(f"Deleted old legit panel message {message.id}")

            if deleted_count == 0:
                print(f"No old legit panel messages found to delete")

        except discord.errors.Forbidden:
            print(
                f"No permission to delete messages in channel {LEGIT_PANEL_CHANNEL_ID}"
            )
        except Exception as e:
            print(f"Error deleting old legit panel messages: {e}")

        # Load current vote data
        vote_data = await load_legit_votes()
        counts = await calculate_vote_counts(vote_data.get("votes", {}))

        # Create the embed with vote counts
        legit_embed = await create_legit_embed(counts)

        # Create and send the panel
        legit_view = LegitPanel()
        legit_panel_message = await channel.send(embed=legit_embed,
                                                 view=legit_view)

        print(f"Created new legit panel in channel {LEGIT_PANEL_CHANNEL_ID}")

    except Exception as e:
        print(f"Error managing legit panel: {e}")


async def auto_send_gen_panels():
    """Automatically send generation panels to gen channels on bot startup"""
    try:
        # Get only the regular gen channels (not premium/stock channels)
        all_gen_channels = config.get("gen-channels", [])

        for channel_id in all_gen_channels:
            try:
                # Get the channel
                channel = bot.get_channel(channel_id)
                if not channel:
                    try:
                        channel = await bot.fetch_channel(channel_id)
                    except discord.errors.NotFound:
                        print(f"Gen channel {channel_id} not found")
                        continue
                    except discord.errors.Forbidden:
                        print(f"No access to gen channel {channel_id}")
                        continue

                # Delete old generation panel messages by sweeping channel history
                try:
                    deleted_count = 0
                    async for message in channel.history(limit=50):
                        # Check if it's our bot's message with the gen panel title
                        if (message.author == bot.user
                                and len(message.embeds) > 0
                                and (message.embeds[0].title
                                     == "🎯 Account Generator Panel"
                                     or message.embeds[0].title
                                     == "🎯 Premium Account Generator Panel")):
                            await message.delete()
                            deleted_count += 1
                            print(
                                f"Deleted old gen panel message {message.id} in channel {channel_id}"
                            )

                    if deleted_count == 0:
                        print(
                            f"No old gen panel messages found in channel {channel_id}"
                        )

                except discord.errors.Forbidden:
                    print(
                        f"No permission to delete messages in gen channel {channel_id}"
                    )
                except Exception as e:
                    print(
                        f"Error deleting old gen panel messages in channel {channel_id}: {e}"
                    )

                # Get stock information for display
                try:
                    stock_info = await database.getStock(serviceList)
                    total_services = len(
                        [s for s in stock_info if int(s.split(": ")[1]) > 0])
                    total_accounts = sum(
                        [int(s.split(": ")[1]) for s in stock_info])
                except:
                    total_services = 0
                    total_accounts = 0

                # Create the enhanced panel embed (same as /send-panel command)
                panel_embed = discord.Embed(
                    title="🎯 Premium Account Generator Panel",
                    description=
                    "**🚀 The Ultimate Account Generation Experience**\n" +
                    "*Select from our premium collection of gaming and streaming accounts!*",
                    color=config['colors']['success'],
                    timestamp=discord.utils.utcnow())

                # Add fancy header with statistics
                panel_embed.add_field(
                    name="📊 Live Statistics",
                    value=f"🎮 **{total_services}** Active Services\n" +
                    f"📦 **{total_accounts:,}** Total Accounts\n" +
                    f"⚡ **Instant** Delivery\n" + f"🔒 **100%** Secure",
                    inline=True)

                panel_embed.add_field(
                    name="💎 Service Tiers",
                    value="🧪 **Free Tier**\n" + "├ Basic accounts\n" +
                    "├ Standard cooldown\n" + "└ No subscription needed\n\n" +
                    "💎 **Premium Tier**\n" + "├ High-quality accounts\n" +
                    "├ Reduced cooldown\n" + "└ Subscription required",
                    inline=True)

                panel_embed.add_field(name="🎯 Features",
                                      value="✅ **Instant DM Delivery**\n" +
                                      "✅ **Auto-Stock Updates**\n" +
                                      "✅ **24/7 Availability**\n" +
                                      "✅ **Multi-Service Support**\n" +
                                      "✅ **Secure Processing**",
                                      inline=True)

                # Spacer field
                panel_embed.add_field(name="\u200b",
                                      value="\u200b",
                                      inline=False)

                panel_embed.add_field(
                    name="🎮 How to Generate Accounts",
                    value=
                    "**Step 1:** 🎯 Select your desired service from the dropdown below\n"
                    + "**Step 2:** 💎 Choose between Free or Premium tier\n" +
                    "**Step 3:** 📨 Check your DMs for instant delivery\n" +
                    "**Step 4:** 🎉 Enjoy your new account!\n\n" +
                    "💡 **Pro Tip:** Keep your DMs open for successful delivery!",
                    inline=False)

                panel_embed.add_field(
                    name="⚠️ Important Information",
                    value=
                    "🕒 **Cooldowns:** Free accounts have generation cooldowns\n"
                    +
                    "💳 **Subscriptions:** Premium accounts require active subscription\n"
                    +
                    "📞 **Support:** Contact staff if you experience any issues\n"
                    + "🔐 **Privacy:** All account data is delivered securely",
                    inline=False)

                # Set enhanced visual elements
                panel_embed.set_thumbnail(
                    url=bot.user.display_avatar.url if bot.user else None)
                panel_embed.set_footer(
                    text=
                    f"{config['messages']['footer-msg']} • Updated every 60 seconds",
                    icon_url=bot.user.display_avatar.url if bot.user else None)

                # Add a banner image if bot has one
                if bot.user and bot.user.display_avatar:
                    panel_embed.set_author(
                        name="Account Generator Service",
                        icon_url=bot.user.display_avatar.url)

                # Create dynamic service view and update it with current services
                view = AccountPanel()
                await view.create_service_select()

                # Send the panel
                message = await channel.send(embed=panel_embed, view=view)

                # Add to active panels list for auto-refresh
                active_gen_panels.append({
                    'message': message,
                    'channel_id': channel_id
                })

                print(f"Auto-sent generation panel to channel {channel_id}")

            except Exception as e:
                print(
                    f"Error auto-sending gen panel to channel {channel_id}: {e}"
                )

    except Exception as e:
        print(f"Error in auto_send_gen_panels: {e}")


async def send_gen_log(log_type: str,
                       user: discord.User,
                       service: str = None,
                       reason: str = None,
                       account: str = None):
    """Send a log message to the gen logs channel"""
    try:
        gen_logs_channel_id = config.get("gen-logs-channel")
        if not gen_logs_channel_id:
            print("Gen logs channel not configured")
            return

        channel = bot.get_channel(gen_logs_channel_id)
        if not channel:
            try:
                channel = await bot.fetch_channel(gen_logs_channel_id)
            except discord.errors.NotFound:
                print(f"Gen logs channel {gen_logs_channel_id} not found")
                return
            except discord.errors.Forbidden:
                print(f"No access to gen logs channel {gen_logs_channel_id}")
                return

        # Create timestamp
        now = datetime.now()
        timestamp = f"<t:{int(now.timestamp())}:f>"

        if log_type == "generation":
            # Account generation log
            embed = discord.Embed(
                title="📋 Account Generated",
                description="A new account has been successfully generated",
                color=config['colors']['success'])
            embed.add_field(name="👤 User", value=user.mention, inline=False)
            embed.add_field(name="🎯 Service",
                            value=f"`{service}`",
                            inline=False)
            if account:
                embed.add_field(name="🔑 Account Details",
                                value=f"||```yml\n{account}\n```||",
                                inline=False)
            embed.add_field(name="⏰ Generated At",
                            value=timestamp,
                            inline=False)
            embed.set_footer(text=f"User ID: {user.id}")

        elif log_type == "vouch_failure":
            # Vouching failure log
            embed = discord.Embed(
                title="⚠️ Vouching Failed",
                description="User failed to vouch for their generated account",
                color=config['colors']['error'])
            embed.add_field(name="👤 User", value=user.mention, inline=False)
            embed.add_field(name="🎯 Service",
                            value=f"`{service}`" if service else "Unknown",
                            inline=False)
            embed.add_field(name="⏰ Failed At", value=timestamp, inline=False)
            if reason:
                embed.add_field(name="📋 Reason", value=reason, inline=False)
            embed.add_field(name="🔒 Action Taken",
                            value="⏰ Temporarily blacklisted for 60 minutes",
                            inline=False)
            embed.set_footer(text=f"User ID: {user.id}")

        elif log_type == "vouch_success":
            # Vouching success log
            embed = discord.Embed(
                title="✅ Vouching Successful",
                description=
                "User successfully vouched for their generated account",
                color=config['colors']['success'])
            embed.add_field(name="👤 User", value=user.mention, inline=False)
            embed.add_field(name="🎯 Service",
                            value=f"`{service}`" if service else "Unknown",
                            inline=False)
            embed.add_field(name="⏰ Vouched At", value=timestamp, inline=False)
            embed.add_field(name="✅ Status",
                            value="User confirmed account legitimacy",
                            inline=False)
            embed.set_footer(text=f"User ID: {user.id}")

        await channel.send(embed=embed)

    except Exception as e:
        print(f"Error sending gen log: {e}")


async def auto_send_stock_panels():
    """Automatically send stock panels to premium gen channels on bot startup"""
    try:
        # Get premium gen channels (stock channels)
        stock_channels = config.get("premium-gen-channels", [])

        for channel_id in stock_channels:
            try:
                # Get the channel
                channel = bot.get_channel(channel_id)
                if not channel:
                    try:
                        channel = await bot.fetch_channel(channel_id)
                    except discord.errors.NotFound:
                        print(f"Stock channel {channel_id} not found")
                        continue
                    except discord.errors.Forbidden:
                        print(f"No access to stock channel {channel_id}")
                        continue

                # Delete old stock panel messages by sweeping channel history
                try:
                    deleted_count = 0
                    async for message in channel.history(limit=50):
                        # Check if it's our bot's message with stock panel indicators
                        if (message.author == bot.user
                                and len(message.embeds) > 0
                                and message.embeds[0].title and
                            ("Stock Monitor" in message.embeds[0].title
                             or "Live Stock" in message.embeds[0].title
                             or "📊" in message.embeds[0].title
                             or "📦 Stock Status" in message.embeds[0].title)):
                            try:
                                await message.delete()
                                deleted_count += 1
                                print(
                                    f"Deleted old stock panel message {message.id} in channel {channel_id}"
                                )
                            except discord.errors.NotFound:
                                # Message already deleted, ignore
                                pass
                            except discord.errors.Forbidden:
                                print(
                                    f"Permission denied deleting stock message {message.id} in channel {channel_id}"
                                )

                    if deleted_count == 0:
                        print(
                            f"No old stock panel messages found in channel {channel_id}"
                        )
                    else:
                        print(
                            f"Deleted {deleted_count} old stock panel messages in channel {channel_id}"
                        )

                except discord.errors.Forbidden:
                    print(
                        f"No permission to delete messages in stock channel {channel_id}"
                    )
                except Exception as e:
                    print(
                        f"Error deleting old stock panel messages in channel {channel_id}: {e}"
                    )

                # Clear any existing active stock panel tracking for this channel
                if channel_id in active_stock_panels:
                    # Cancel existing task if it exists
                    if active_stock_panels[channel_id].get('task'):
                        active_stock_panels[channel_id]['task'].cancel()
                    # Remove from tracking
                    del active_stock_panels[channel_id]
                    print(
                        f"Cleaned up existing stock panel tracking for channel {channel_id}"
                    )

                # Create initial stock embed (same as /send-stock command)
                stock_embed = await create_stock_embed()

                # Send the panel
                message = await channel.send(embed=stock_embed)

                # Store the panel for auto-updating with persistent storage
                active_stock_panels[channel_id] = {
                    'message': message,
                    'task': None,
                    'channel_id': channel_id,
                    'message_id': message.id
                }

                # Store panel info in config for persistence across restarts
                await store_stock_panel_info(channel_id, message.id)

                # Start the background update task
                task = asyncio.create_task(
                    stock_panel_updater(message, channel_id))
                active_stock_panels[channel_id]['task'] = task

                print(f"Auto-sent stock panel to channel {channel_id}")

            except Exception as e:
                print(
                    f"Error auto-sending stock panel to channel {channel_id}: {e}"
                )

    except Exception as e:
        print(f"Error in auto_send_stock_panels: {e}")


@tree.command(name="blacklist",
              description="(admin only)",
              guild=discord.Object(id=config["guild-id"]))
async def blacklistuser(interaction: discord.Interaction,
                        user: discord.User,
                        status: bool = None):

    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    the_user = await database.getUser(str(user.id))
    if the_user:
        bl_status = await database.blacklist_user(str(user.id), status)
        embd = discord.Embed(
            title=f"Blacklist user",
            description=
            f"{user.mention}'s blacklist status has been changed successfully to `{bl_status}`",
            color=int(config['colors']['success']))
        embd.set_footer(text=config['messages']['footer-msg'],
                        icon_url=get_user_pfp(interaction.user))
    else:
        embd = discord.Embed(
            title=f"Error getting user!",
            description=f'`This user does not exist in the database.`',
            color=int(config['colors']['error']))
        embd.set_footer(text=config['messages']['footer-msg'],
                        icon_url=get_user_pfp(interaction.user))

    return await interaction.response.send_message(embed=embd, ephemeral=True)


@tree.command(name="unblacklist",
              description="(admin only)",
              guild=discord.Object(id=config["guild-id"]))
async def unblacklistuser(interaction: discord.Interaction,
                          user: discord.User):

    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    the_user = await database.getUser(str(user.id))
    if the_user:
        bl_status = await database.blacklist_user(str(user.id), False)
        embd = discord.Embed(
            title=f"Unblacklist user",
            description=
            f"{user.mention} has been successfully unblacklisted. Status: `{bl_status}`",
            color=int(config['colors']['success']))
        embd.set_footer(text=config['messages']['footer-msg'],
                        icon_url=get_user_pfp(interaction.user))
    else:
        embd = discord.Embed(
            title=f"Error getting user!",
            description=f'`This user does not exist in the database.`',
            color=int(config['colors']['error']))
        embd.set_footer(text=config['messages']['footer-msg'],
                        icon_url=get_user_pfp(interaction.user))

    await interaction.response.send_message(embed=embd, ephemeral=True)


@tree.command(name="setnote",
              description="(admin only)",
              guild=discord.Object(id=config["guild-id"]))
async def setnote(interaction: discord.Interaction, user: discord.User,
                  note: str):

    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    the_user = await database.getUser(str(user.id))
    if the_user:
        await database.set_user_note(str(user.id), note)
        embd = discord.Embed(
            title=f"Set note",
            description=f"{user.mention}'s note has been changed.",
            color=int(config['colors']['success']))
        embd.set_footer(text=config['messages']['footer-msg'],
                        icon_url=get_user_pfp(interaction.user))
    else:
        embd = discord.Embed(
            title=f"Error getting user!",
            description=f'`This user does not exist in the database.`',
            color=int(config['colors']['error']))
        embd.set_footer(text=config['messages']['footer-msg'],
                        icon_url=get_user_pfp(interaction.user))

    return await interaction.response.send_message(embed=embd, ephemeral=True)


@tree.command(name="stock",
              description="Get the amount of stock",
              guild=discord.Object(id=config["guild-id"]))
async def stock(interaction: discord.Interaction):

    val = await checkPermission(interaction)
    if not val:
        return

    await database.addUser(str(interaction.user.id))

    # Get all services directly from Stock folder to ensure we show everything
    all_services = await file_stock.getServices()
    stock = await file_stock.getStock(all_services)

    if len(stock) <= 0:
        embd = discord.Embed(
            title=f"Stock - 0 services",
            description="There are no services to display",
            color=config["colors"]["stock"],
        )
        embd.set_footer(text=config["messages"]["footer-msg"],
                        icon_url=get_user_pfp(interaction.user))
        return await interaction.response.send_message(embed=embd)

    grouped_stock = {}
    for stk in stock:
        service, count = [s.strip() for s in stk.split(":")]
        base_name, _, tier = service.rpartition("_")
        if base_name not in grouped_stock:
            grouped_stock[base_name] = {"free": 0, "premium": 0}
        if tier in grouped_stock[base_name]:
            grouped_stock[base_name][tier] += int(count)

    filtered_stock = []
    for base_name, counts in grouped_stock.items():
        free_count = counts.get("free", 0)
        premium_count = counts.get("premium", 0)
        service_name = await getServiceName(base_name, get_real_name=True)
        filtered_stock.append(
            f"**{service_name}**: Free: `{free_count}`; Premium: `{premium_count}`"
        )

    embd = discord.Embed(
        title=f"Stock - {len(filtered_stock)}",
        description="\n".join(filtered_stock),
        color=config["colors"]["stock"],
    )
    embd.set_footer(text=config["messages"]["footer-msg"],
                    icon_url=get_user_pfp(interaction.user))

    return await interaction.response.send_message(
        embed=embd, ephemeral=config["stock-command-silent"])


@subscription.command(name="add", description="(admin only)")
async def addsubscription(interaction: discord.Interaction,
                          user: discord.User,
                          time_sec: int,
                          is_silent: bool = False):

    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    _user = await database.getUser(str(user.id))
    if _user:
        await database.add_subscription(_user.user_id, time_sec)
        embd = discord.Embed(
            title=f"Set subscription",
            description=
            f"{user.mention}'s subscription has been extended by `{time_sec}` seconds.",
            color=int(config['colors']['success']))
        embd.set_footer(text=config['messages']['footer-msg'],
                        icon_url=get_user_pfp(interaction.user))
    else:
        embd = discord.Embed(
            title=f"Error getting user!",
            description=f'`This user does not exist in the database.`',
            color=int(config['colors']['error']))
        embd.set_footer(text=config['messages']['footer-msg'],
                        icon_url=get_user_pfp(interaction.user))

    return await interaction.response.send_message(embed=embd,
                                                   ephemeral=is_silent)


@subscription.command(name="massadd", description="(admin only)")
async def massaddsubscription(interaction: discord.Interaction,
                              time_sec: int,
                              is_silent: bool = False):

    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    await interaction.response.send_message(
        content="Updating everyones subscription.. (this might take a while)",
        ephemeral=is_silent)
    amount_of_ppl = await database.mass_add_subscription(time_sec)
    if amount_of_ppl:
        embd = discord.Embed(
            title=f"Set subscription",
            description=
            f"`{amount_of_ppl}` people had their subscription extended by `{time_sec}` seconds.",
            color=int(config['colors']['success']))
        embd.set_footer(text=config['messages']['footer-msg'],
                        icon_url=get_user_pfp(interaction.user))
    else:
        embd = discord.Embed(
            title=f"Error extending subscription!",
            description=f'`There were no users with premium subscription.`',
            color=int(config['colors']['error']))
        embd.set_footer(text=config['messages']['footer-msg'],
                        icon_url=get_user_pfp(interaction.user))

    return await interaction.edit_original_response(content=None, embed=embd)


@subscription.command(name="view", description="View your subscription")
async def viewsubscription(interaction: discord.Interaction,
                           user: discord.User = None,
                           is_silent: bool = False):
    if user and str(user.id).strip() != str(interaction.user.id).strip():
        val = await checkPermission(interaction, admin_check=True)
        if not val:
            return

        await database.has_subscription_left(str(user.id))
        _user = await database.getUser(str(user.id))
        if _user:
            expire = f"<t:{str(int(round(float(_user.subscription_time_left), 0)))}:R>" if _user.subscription_time_left else '`None`'
            embd = discord.Embed(
                title=f"Viewing {user.name}'s subscription",
                description=
                f"**Subscription stage**: `{_user.subscription_stage}`\n" +
                f"**Expiration**: {expire}\n" +
                f"**Custom Cooldown**: \n* **Free**: `{_user.custom_cooldown.get('Free', '`None`')}` seconds\n* **Premium**: `{_user.custom_cooldown.get('Premium', '`None`')}` seconds\n",
                color=int(config['colors']['success']))
            embd.set_footer(text=config['messages']['footer-msg'],
                            icon_url=get_user_pfp(interaction.user))
        else:
            embd = discord.Embed(
                title=f"Error getting user!",
                description=f'This user does not exist in the database.',
                color=int(config['colors']['error']))
            embd.set_footer(text=config['messages']['footer-msg'],
                            icon_url=get_user_pfp(interaction.user))

        return await interaction.response.send_message(embed=embd,
                                                       ephemeral=is_silent)
    else:
        if not is_everything_ready:
            return await interaction.response.send_message("Bot is starting.",
                                                           ephemeral=True)

        has_sub = await database.has_subscription_left(str(interaction.user.id)
                                                       )
        _user = await database.addUser(str(interaction.user.id))

        if not has_sub:
            await removeExpiredRoles(interaction)

        if _user:
            expire = f"<t:{str(int(round(float(_user.subscription_time_left), 0)))}:R>" if _user.subscription_time_left else '`None`'
            embd = discord.Embed(
                title=f"Viewing {interaction.user.name}'s subscription",
                description=
                f"**Subscription stage**: `{_user.subscription_stage}`\n" +
                f"**Expiration**: {expire}\n" +
                f"**Custom Cooldown**: \n* **Free**: `{_user.custom_cooldown.get('Free', '`None`')}` seconds\n* **Premium**: `{_user.custom_cooldown.get('Premium', '`None`')}` seconds\n",
                color=int(config['colors']['success']))
            embd.set_footer(text=config['messages']['footer-msg'],
                            icon_url=get_user_pfp(interaction.user))
        else:
            embd = discord.Embed(
                title=f"Error getting user!",
                description=f'This user does not exist in the database.',
                color=int(config['colors']['error']))
            embd.set_footer(text=config['messages']['footer-msg'],
                            icon_url=get_user_pfp(interaction.user))

        return await interaction.response.send_message(embed=embd,
                                                       ephemeral=is_silent)


@subscription.command(name="set", description="(admin only)")
async def setsubscription(interaction: discord.Interaction,
                          user: discord.User,
                          time_sec: int,
                          is_silent: bool = False):

    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    _user = await database.getUser(str(user.id))
    if _user:
        await database.set_subscription(_user.user_id, time_sec)
        embd = discord.Embed(
            title=f"Set subscription",
            description=
            f"{user.mention}'s subscription has been set for `{time_sec}` seconds.",
            color=int(config['colors']['success']))
        embd.set_footer(text=config['messages']['footer-msg'],
                        icon_url=get_user_pfp(interaction.user))
    else:
        embd = discord.Embed(
            title=f"Error getting user!",
            description=f'`This user does not exist in the database.`',
            color=int(config['colors']['error']))
        embd.set_footer(text=config['messages']['footer-msg'],
                        icon_url=get_user_pfp(interaction.user))

    return await interaction.response.send_message(embed=embd,
                                                   ephemeral=is_silent)


@subscription.command(name="remove", description="(admin only)")
async def setsubscription(interaction: discord.Interaction,
                          user: discord.User,
                          is_silent: bool = False):

    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    _user = await database.getUser(str(user.id))
    if _user:
        await database.set_subscription(_user.user_id, 0, True)
        await removeExpiredRoles(interaction, user)
        embd = discord.Embed(
            title=f"Set subscription",
            description=f"{user.mention}'s subscription has been reset.",
            color=int(config['colors']['success']))
        embd.set_footer(text=config['messages']['footer-msg'],
                        icon_url=get_user_pfp(interaction.user))
    else:
        embd = discord.Embed(
            title=f"Error getting user!",
            description=f'`This user does not exist in the database.`',
            color=int(config['colors']['error']))
        embd.set_footer(text=config['messages']['footer-msg'],
                        icon_url=get_user_pfp(interaction.user))

    return await interaction.response.send_message(embed=embd,
                                                   ephemeral=is_silent)


@cooldown.command(name="set", description="(admin only)")
@app_commands.autocomplete(stage=stage_autcom)
async def setcustomcooldown(interaction: discord.Interaction,
                            user: discord.User,
                            stage: str,
                            time_sec: int = None,
                            is_silent: bool = False):

    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    if stage not in config['subscription-stages']:
        return await interaction.response.send_message(
            "Subscription stage does not exist.", ephemeral=True)

    _user = await database.getUser(str(user.id))
    if _user:
        if time_sec is not None:
            await database.set_user_custom_cooldown(_user.user_id, stage,
                                                    time_sec)
            embd = discord.Embed(
                title=f"Set custom cooldown",
                description=
                f"{user.mention}'s custom cooldown for `{stage}` has been set to `{time_sec}` seconds.",
                color=int(config['colors']['success']))
            embd.set_footer(text=config['messages']['footer-msg'],
                            icon_url=get_user_pfp(interaction.user))
        else:
            await database.reset_user_custom_cooldown(_user.user_id, stage)
            embd = discord.Embed(
                title=f"Set custom cooldown",
                description=f"{user.mention}'s custom cooldown has been reset.",
                color=int(config['colors']['success']))
            embd.set_footer(text=config['messages']['footer-msg'],
                            icon_url=get_user_pfp(interaction.user))
    else:
        embd = discord.Embed(
            title=f"Error getting user!",
            description=f'`This user does not exist in the database.`',
            color=int(config['colors']['error']))
        embd.set_footer(text=config['messages']['footer-msg'],
                        icon_url=get_user_pfp(interaction.user))

    return await interaction.response.send_message(embed=embd,
                                                   ephemeral=is_silent)


@cooldown.command(name="reset", description="(admin only)")
@app_commands.autocomplete(stage=stage_autcom)
async def resetcooldown(interaction: discord.Interaction, user: discord.User,
                        stage: str):

    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    if stage not in config['subscription-stages']:
        return await interaction.response.send_message(
            "Subscription stage does not exist.", ephemeral=True)

    _user = await database.getUser(str(user.id))
    if _user:

        await database.reset_user_cooldown(_user.user_id, stage)
        embd = discord.Embed(
            title=f"Set cooldown",
            description=
            f"{user.mention}'s {str(stage)} cooldown has been reset.",
            color=int(config['colors']['success']))
        embd.set_footer(text=config['messages']['footer-msg'],
                        icon_url=get_user_pfp(interaction.user))
    else:
        embd = discord.Embed(
            title=f"Error getting user!",
            description=f'`This user does not exist in the database.`',
            color=int(config['colors']['error']))
        embd.set_footer(text=config['messages']['footer-msg'],
                        icon_url=get_user_pfp(interaction.user))

    return await interaction.response.send_message(embed=embd, ephemeral=True)


@tree.command(name="panel",
              description="Show bot information and commands",
              guild=discord.Object(id=config["guild-id"]))
async def panel(interaction: discord.Interaction):

    val = await checkPermission(interaction)
    if not val:
        return

    # Check if user is admin
    role_ids = [role.id for role in interaction.user.roles]
    is_admin = any(role_id in config['admin-roles'] for role_id in role_ids)

    # Build command list based on permissions
    user_commands = [
        "🎮 `/gen [service] [is_premium]` - Generate an account",
        "📊 `/stock` - View available stock", "📋 `/panel` - Show this panel"
    ]

    admin_commands = [
        "🔧 `/addstock [service] [file] [is_premium]` - Add accounts to database",
        "⚡ `/bulkgen [service] [amount] [is_premium]` - Generate multiple accounts",
        "👤 `/user [user]` - View user information",
        "🗑️ `/clearservice [service] [is_premium]` - Clear service stock",
        "🚫 `/blacklist [user] [status]` - Blacklist/unblacklist user",
        "📝 `/setnote [user] [note]` - Set user note",
        "⏰ `/subscription add/remove/set/view` - Manage subscriptions",
        "🕒 `/cooldown reset/set` - Manage cooldowns",
        "🚀 `/assign-mega-booster [user]` - Assign Mega Booster role (2+ boosts)",
        "⚡ `/remove-mega-booster [user]` - Remove Mega Booster role"
    ]

    # Get current stock info
    stock_info = await database.getStock(serviceList)
    total_services = len([s for s in stock_info if int(s.split(": ")[1]) > 0])

    embed = discord.Embed(title="🎯 Account Generator Bot Panel",
                          description="**Bot Status**: 🟢 Online and Ready",
                          color=config['colors']['success'])

    embed.add_field(
        name="📈 Statistics",
        value=
        f"**Services Available**: {total_services}\n**Total Commands**: {len(user_commands) + (len(admin_commands) if is_admin else 0)}",
        inline=True)

    embed.add_field(
        name="👤 Your Access Level",
        value="🔑 **Administrator**" if is_admin else "👤 **Regular User**",
        inline=True)

    embed.add_field(name="\u200b", value="\u200b",
                    inline=True)  # Empty field for spacing

    embed.add_field(name="🎮 User Commands",
                    value="\n".join(user_commands),
                    inline=False)

    if is_admin:
        embed.add_field(name="🔧 Admin Commands",
                        value="\n".join(admin_commands),
                        inline=False)

    embed.add_field(
        name="ℹ️ How to Use",
        value=
        "• Use `/gen [service]` to generate free accounts\n• Use `/gen [service] is_premium:True` for premium accounts\n• Check `/stock` to see available services",
        inline=False)

    embed.set_footer(text=config['messages']['footer-msg'],
                     icon_url=get_user_pfp(interaction.user))

    return await interaction.response.send_message(embed=embed, ephemeral=True)


# Interactive Panel View with dynamic buttons
class AccountPanel(discord.ui.View):

    def __init__(self, services=None):
        super().__init__(timeout=None)  # No timeout for persistent view
        self.services = services or []
        # Initialize with placeholder - will be updated when panel is created
        self.clear_items()
        placeholder_select = discord.ui.Select(
            placeholder="Loading services...",
            options=[
                discord.SelectOption(label="Loading...", value="loading")
            ],
            disabled=True,
            custom_id="loading_select")
        self.add_item(placeholder_select)

    @classmethod
    async def create_persistent_view(cls):
        """Create a persistent view for bot restart compatibility"""
        view = cls()
        await view.create_service_select()
        return view

    async def create_service_select(self):
        """Create dynamic service select menu based on database services"""
        # Clear existing items
        self.clear_items()

        # Get current services from database
        try:
            db_services = await file_stock.getServices()

            # Group services by base name and tier
            service_options = []
            seen_services = set()

            for service_name in db_services:
                # Parse service name (e.g., "minecraft_free" or "minecraft_premium")
                if "_" in service_name:
                    base_name, tier = service_name.rsplit("_", 1)
                    tier = tier.lower()
                else:
                    base_name = service_name
                    tier = "free"  # Default to free if no tier specified

                # Create option for this specific service
                display_name = base_name.replace("_", " ").title()

                if tier == "premium":
                    emoji = "💎"
                    tier_display = "Premium"
                    description = f"Generate premium {display_name} account"
                else:
                    emoji = "🧪"
                    tier_display = "Free"
                    description = f"Generate free {display_name} account"

                option_key = f"{base_name}_{tier}"
                if option_key not in seen_services:
                    service_options.append(
                        discord.SelectOption(
                            label=f"{tier_display} {display_name}",
                            description=description,
                            emoji=emoji,
                            value=service_name  # Use full service name as value
                        ))
                    seen_services.add(option_key)

            if not service_options:
                # No services available - show message
                service_options.append(
                    discord.SelectOption(
                        label="No Services Available",
                        description="Contact admin to add services",
                        emoji="❌",
                        value="no_services"))

            select_menu = discord.ui.Select(
                placeholder="Choose a service to generate...",
                options=service_options[:25],  # Discord limit is 25 options
                custom_id="service_select")

            select_menu.callback = self.service_select_callback
            self.add_item(select_menu)

        except Exception as e:
            print(f"Error creating service select: {e}")
            # Fallback - create simple error option
            error_option = discord.SelectOption(
                label="Error Loading Services",
                description="Please try again later",
                emoji="⚠️",
                value="error")

            select_menu = discord.ui.Select(
                placeholder="Error loading services...",
                options=[error_option],
                custom_id="service_select")

            select_menu.callback = self.service_select_callback
            self.add_item(select_menu)

    def get_service_emoji(self, service):
        """Get appropriate emoji for each service"""
        service_emojis = {
            'minecraft': '🎮',
            'steam': '🎯',
            'netflix': '📺',
            'spotify': '🎵',
            'discord': '💬',
            'valorant': '🎯',
            'fortnite': '🎮',
            'origin': '🎮'
        }
        return service_emojis.get(service.lower(), '🎁')

    async def service_select_callback(self, interaction: discord.Interaction):
        """Handle service selection from dropdown"""
        try:
            # Check if the select is our service select
            if interaction.data['custom_id'] != "service_select":
                return await interaction.response.send_message(
                    "Invalid selection.", ephemeral=True)

            selected_service = interaction.data['values'][
                0]  # Full service name like 'minecraft_free'

            # Handle special cases
            if selected_service in ['no_services', 'error']:
                await interaction.response.send_message(
                    "No services are currently available. Please contact an admin.",
                    ephemeral=True)
                return

            # Determine if it's premium based on service name
            is_premium = selected_service.endswith('_premium')

            # Check role-based access control before permissions
            user_roles = getattr(interaction.user, 'roles', [])
            if not user_roles and interaction.guild:
                # Try to fetch member if roles are missing
                try:
                    member = await interaction.guild.fetch_member(
                        interaction.user.id)
                    user_roles = member.roles
                except:
                    user_roles = []

            role_ids = [role.id for role in user_roles] if user_roles else []

            # Check if user is admin - admins bypass role requirements
            is_admin = any(role_id in config['admin-roles']
                           for role_id in role_ids)

            # Check role-based access control for non-admins
            if not is_admin:
                if is_premium:
                    # For premium generation, ONLY allow the specific premium role ID
                    PREMIUM_ROLE_ID = 1414875170287652935
                    if PREMIUM_ROLE_ID not in role_ids:
                        embed_error = discord.Embed(
                            title="💎 Premium Access Required",
                            description=
                            "**You need the Premium Access role to generate premium accounts!**\n\nOnly users with the Premium role can access premium stock from the generation panel.",
                            color=config['colors']['error'])
                        await interaction.response.send_message(
                            embed=embed_error, ephemeral=True)
                        return
                else:
                    # For free generation, use the same logic as /gen command
                    has_access = False
                    for role in config["roles"]:
                        if role['id'] in role_ids:
                            if "free" in role['gen-access'] or "all" in role[
                                    'gen-access']:
                                has_access = True
                                break
                    if not has_access:
                        embed_error = discord.Embed(
                            title=f"Error: Access Forbidden",
                            description=
                            f"You don't have permission to use free services. Please check your role permissions.",
                            color=config['colors']['error'])
                        await interaction.response.send_message(
                            embed=embed_error, ephemeral=True)
                        return

            # Check permissions first (before defer to allow checkPermission to respond)
            val = await checkPermission(interaction)
            if not val:
                return

            # Now defer the interaction to prevent timeout
            await interaction.response.defer(ephemeral=True)

            # Check if user is blacklisted (permanent) - admins bypass this
            _user = await database.addUser(str(interaction.user.id))
            if not is_admin and _user and _user.is_blacklisted:
                embed_error = discord.Embed(
                    title=f"Error: Access Forbidden",
                    description="You're blacklisted from using this service!",
                    color=config['colors']['error'])
                return await interaction.followup.send(embed=embed_error,
                                                       ephemeral=True)

            # Temporary blacklist system removed - vouching is now optional

            # Check channel permissions
            if not any(
                    role_id in config['admin-roles'] for role_id in role_ids
            ) and not interaction.channel_id in config[
                    "gen-channels"] and not interaction.channel_id in config[
                        "premium-gen-channels"]:
                channel_list = [
                    f"<#{channel}>" for channel in config["gen-channels"]
                ]
                p_channel_list = [
                    f"<#{channel}>"
                    for channel in config["premium-gen-channels"]
                ]
                embed_error = discord.Embed(
                    title=f"Error: Wrong channel",
                    description=
                    f"You don't have permission to use this command in this channel\n\n:smile: **Free channels**: {', '.join(channel_list)}.\n:gem: **Premium channels**: {', '.join(p_channel_list)}.",
                    color=config['colors']['error'])
                return await interaction.followup.send(embed=embed_error,
                                                       ephemeral=True)

            # Check cooldown
            tier_name = "Premium" if is_premium else "Free"
            has_cldw = await database.does_user_have_cooldown(
                str(interaction.user.id), tier_name)
            if not any(role_id in config['admin-roles']
                       for role_id in role_ids) and not has_cldw:
                _user_cldw = await database.get_role_user_cooldown(
                    interaction, role_ids, is_premium)
                if _user_cldw is not None:
                    await database.set_user_cooldown(str(interaction.user.id),
                                                     tier_name,
                                                     int(_user_cldw))
            elif has_cldw and not is_admin:  # Admins bypass cooldowns completely
                _data = await database.getCooldownData(
                    str(interaction.user.id), tier_name)
                if _data['stillHasCooldown']:
                    embd = discord.Embed(
                        title="Cooldown",
                        description=
                        f':no_entry_sign: {_data["formatedCooldownMsg"]}',
                        color=config['colors']['error'])
                    await interaction.followup.send(embed=embd, ephemeral=True)

                    # Refresh the dropdown to update it
                    asyncio.create_task(refresh_gen_panels())
                    return

            # Generate account for the selected service
            success, account = await file_stock.getAccount(selected_service)

            if not success:
                await database.reset_user_cooldown(str(interaction.user.id),
                                                   tier_name)
                tier_display = "Premium" if is_premium else "Free"
                return await interaction.followup.send(
                    f"There is no {tier_display}  stock left.", ephemeral=True)

            try:
                # Update user's generation count in database
                db_user = await database.addUser(str(interaction.user.id))
                if db_user:
                    await db_user.update_gen_count(is_premium=is_premium)

                # Get service display info
                if "_" in selected_service:
                    base_name, tier = selected_service.rsplit("_", 1)
                    service_display = base_name.replace("_", " ").title()
                    tier_display = "Premium" if tier == "premium" else "Free"
                else:
                    service_display = selected_service.replace("_",
                                                               " ").title()
                    tier_display = "Free"

                tier_emoji = "💎" if is_premium else "🧪"

                # Create account embed
                embd = discord.Embed(
                    title=
                    f"{tier_emoji} {tier_display} {service_display} Account Generated :label:",
                    description=config['messages']['altsent'] +
                    (f"\n||```\n{account}\n```||"
                     if "minecraft" in selected_service.lower() else
                     f"\n||```yml\n{account}\n```||"),
                    color=config['colors']['success'])
                embd.set_footer(text=config['messages']['footer-msg'],
                                icon_url=get_user_pfp(interaction.user))

                # Send account to DMs
                channel = await interaction.user.create_dm()
                await channel.send(embed=embd)

                # Log the account generation after successful DM send
                asyncio.create_task(
                    send_gen_log("generation",
                                 interaction.user,
                                 selected_service,
                                 account=account))

                # Send confirmation in channel
                confirm_embed = discord.Embed(
                    title=
                    f"{tier_emoji} {tier_display} {service_display} Account Generated! :label:",
                    description=
                    ':incoming_envelope: Check your DMs for the account.',
                    color=config['colors']['success'])
                confirm_embed.set_footer(text=config['messages']['footer-msg'],
                                         icon_url=get_user_pfp(
                                             interaction.user))

                await interaction.followup.send(embed=confirm_embed,
                                                ephemeral=True)

                # Send optional vouch invitation after 15 seconds
                vouch_service = base_name if "_" in selected_service else selected_service
                asyncio.create_task(
                    send_optional_vouch_invitation(str(interaction.user.id),
                                                   vouch_service))

                # Auto-refresh all generation panels after successful generation
                asyncio.create_task(refresh_gen_panels())

            except discord.errors.Forbidden:
                # If DM fails, add account back to stock and reset cooldown
                await file_stock.addStock(selected_service, [account],
                                          config['remove-capture-from-stock'])
                await database.reset_user_cooldown(str(interaction.user.id),
                                                   tier_name)
                return await interaction.followup.send(
                    content=
                    f"{interaction.user.mention}, couldn't send you a DM, open your DMs!",
                    ephemeral=True)

        except Exception as e:
            # Handle any unexpected errors with better logging and user-safe messages
            import traceback
            print(f"Error in service select callback: {e}")
            print(f"Full traceback: {traceback.format_exc()}")

            # Provide user-safe error message without exposing internals
            error_msg = "An error occurred while processing your request. Please try again or contact an admin."

            try:
                if interaction.response.is_done():
                    await interaction.followup.send(f"⚠️ {error_msg}",
                                                    ephemeral=True)
                else:
                    await interaction.response.send_message(f"⚠️ {error_msg}",
                                                            ephemeral=True)
            except:
                pass


# Are We Legit Panel Class
class LegitPanel(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)  # No timeout for persistent view

    @discord.ui.button(label="Legit",
                       emoji="✅",
                       style=discord.ButtonStyle.green,
                       custom_id="legit_vote_yes")
    async def vote_yes(self, interaction: discord.Interaction,
                       button: discord.ui.Button):
        """Handle yes vote (legit) with one-vote-per-user logic"""
        try:
            # Atomically update user's vote with proper locking
            counts, action = await update_user_vote(interaction.user.id,
                                                    "legit")

            # Handle different response types
            if action == "duplicate":
                await interaction.response.send_message(
                    "You've already voted **Legit** ✅", ephemeral=True)
                return
            elif action == "switched":
                message = "Your vote has been switched to: **Legit** ✅"
            elif action == "new":
                message = "You voted: **Legit** ✅"
            else:  # error
                await interaction.response.send_message(
                    "Error processing your vote. Please try again.",
                    ephemeral=True)
                return

            # Update the panel embed with new counts
            updated_embed = await create_legit_embed(counts)
            await interaction.response.edit_message(embed=updated_embed,
                                                    view=self)

            # Send confirmation to user
            await interaction.followup.send(message, ephemeral=True)

            print(
                f"User {interaction.user} voted Legit ({action}). Current counts: {counts}"
            )

        except Exception as e:
            print(f"Error handling legit vote: {e}")
            try:
                if not interaction.response.is_done():
                    await interaction.response.send_message(
                        "Error processing your vote. Please try again.",
                        ephemeral=True)
                else:
                    await interaction.followup.send(
                        "Error processing your vote. Please try again.",
                        ephemeral=True)
            except:
                pass

    @discord.ui.button(label="Not Legit",
                       emoji="❌",
                       style=discord.ButtonStyle.red,
                       custom_id="legit_vote_no")
    async def vote_no(self, interaction: discord.Interaction,
                      button: discord.ui.Button):
        """Handle no vote (not legit) with one-vote-per-user logic"""
        try:
            # Atomically update user's vote with proper locking
            counts, action = await update_user_vote(interaction.user.id,
                                                    "not_legit")

            # Handle different response types
            if action == "duplicate":
                await interaction.response.send_message(
                    "You've already voted **Not Legit** ❌", ephemeral=True)
                return
            elif action == "switched":
                message = "Your vote has been switched to: **Not Legit** ❌"
            elif action == "new":
                message = "You voted: **Not Legit** ❌"
            else:  # error
                await interaction.response.send_message(
                    "Error processing your vote. Please try again.",
                    ephemeral=True)
                return

            # Update the panel embed with new counts
            updated_embed = await create_legit_embed(counts)
            await interaction.response.edit_message(embed=updated_embed,
                                                    view=self)

            # Send confirmation to user
            await interaction.followup.send(message, ephemeral=True)

            print(
                f"User {interaction.user} voted Not Legit ({action}). Current counts: {counts}"
            )

        except Exception as e:
            print(f"Error handling not legit vote: {e}")
            try:
                if not interaction.response.is_done():
                    await interaction.response.send_message(
                        "Error processing your vote. Please try again.",
                        ephemeral=True)
                else:
                    await interaction.followup.send(
                        "Error processing your vote. Please try again.",
                        ephemeral=True)
            except:
                pass

    @discord.ui.button(label="Show Voters",
                       emoji="👁️",
                       style=discord.ButtonStyle.gray,
                       custom_id="show_voters")
    async def show_voters(self, interaction: discord.Interaction,
                          button: discord.ui.Button):
        """Show who voted for legit vs not legit - accessible to all users"""
        try:
            # This button is accessible to everyone - no permission checks needed
            # Load vote data
            vote_data = await load_legit_votes()
            user_votes = vote_data.get("votes", {})

            # Group voters by vote type
            legit_voters = []
            not_legit_voters = []

            for user_id, vote in user_votes.items():
                try:
                    # Try to get user from cache first, then fetch if needed
                    user = bot.get_user(int(user_id))
                    if not user:
                        try:
                            user = await bot.fetch_user(int(user_id))
                        except (discord.NotFound, discord.HTTPException):
                            user = None

                    if user:
                        display_name = f"{user.display_name} ({user.name})"
                        user_mention = f"<@{user_id}> - {display_name}"
                    else:
                        # User not accessible, just show ID
                        user_mention = f"<@{user_id}> - (User ID: {user_id})"

                    if vote == "legit":
                        legit_voters.append(user_mention)
                    elif vote == "not_legit":
                        not_legit_voters.append(user_mention)

                except Exception as ex:
                    print(f"Error processing voter {user_id}: {ex}")
                    # Fallback to just showing the user ID
                    if vote == "legit":
                        legit_voters.append(
                            f"<@{user_id}> - (Error loading user)")
                    elif vote == "not_legit":
                        not_legit_voters.append(
                            f"<@{user_id}> - (Error loading user)")

            # Create embed showing voters
            voters_embed = discord.Embed(
                title="👁️ Vote Results - Who Voted What",
                description="See who voted for each option",
                color=0x5865f2  # Discord blurple
            )

            # Add legit voters field
            if legit_voters:
                voters_list = "\n".join(legit_voters)
                if len(voters_list) > 1024:  # Discord field limit
                    voters_list = voters_list[:1021] + "..."
                voters_embed.add_field(
                    name=f"✅ Legit Voters ({len(legit_voters)})",
                    value=voters_list,
                    inline=False)
            else:
                voters_embed.add_field(name="✅ Legit Voters (0)",
                                       value="No votes yet",
                                       inline=False)

            # Add not legit voters field
            if not_legit_voters:
                voters_list = "\n".join(not_legit_voters)
                if len(voters_list) > 1024:  # Discord field limit
                    voters_list = voters_list[:1021] + "..."
                voters_embed.add_field(
                    name=f"❌ Not Legit Voters ({len(not_legit_voters)})",
                    value=voters_list,
                    inline=False)
            else:
                voters_embed.add_field(name="❌ Not Legit Voters (0)",
                                       value="No votes yet",
                                       inline=False)

            # Add totals
            total_votes = len(legit_voters) + len(not_legit_voters)
            voters_embed.add_field(
                name="📊 Summary",
                value=
                f"**Total Votes:** {total_votes}\n**Legit:** {len(legit_voters)} votes\n**Not Legit:** {len(not_legit_voters)} votes",
                inline=False)

            voters_embed.set_footer(
                text="This information is only visible to you")

            await interaction.response.send_message(embed=voters_embed,
                                                    ephemeral=True)

        except Exception as e:
            print(f"Error showing voters: {e}")
            import traceback
            traceback.print_exc()
            try:
                error_message = f"Error loading voter information: {str(e)}. Please try again."
                if not interaction.response.is_done():
                    await interaction.response.send_message(error_message,
                                                            ephemeral=True)
                else:
                    await interaction.followup.send(error_message,
                                                    ephemeral=True)
            except Exception as follow_error:
                print(f"Error sending error message: {follow_error}")


@tree.command(
    name="lock",
    description=
    "Lock the current channel to prevent regular users from sending messages (admin only)",
    guild=discord.Object(id=config["guild-id"]))
async def lock_channel(interaction: discord.Interaction):

    # Check if user is admin
    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    channel = interaction.channel
    guild = interaction.guild

    # Get the @everyone role
    everyone_role = guild.default_role

    try:
        # Update channel permissions to deny sending messages for @everyone
        await channel.set_permissions(
            everyone_role,
            send_messages=False,
            reason=f"Channel locked by {interaction.user}")

        # Create success embed
        lock_embed = discord.Embed(
            title="🔒 Channel Locked",
            description=
            f"This channel has been locked by {interaction.user.mention}.\nRegular users can no longer send messages.",
            color=config['colors']['error'])

        lock_embed.add_field(
            name="ℹ️ Info",
            value=
            "• Admin users can still send messages\n• Use `/unlock` to unlock the channel",
            inline=False)

        lock_embed.set_footer(text=config['messages']['footer-msg'],
                              icon_url=get_user_pfp(interaction.user))

        await interaction.response.send_message(embed=lock_embed)

    except discord.errors.Forbidden:
        error_embed = discord.Embed(
            title="❌ Permission Error",
            description=
            "I don't have permission to manage channel permissions.",
            color=config['colors']['error'])
        await interaction.response.send_message(embed=error_embed,
                                                ephemeral=True)
    except Exception as e:
        error_embed = discord.Embed(
            title="❌ Error",
            description=
            f"An error occurred while locking the channel: {str(e)}",
            color=config['colors']['error'])
        await interaction.response.send_message(embed=error_embed,
                                                ephemeral=True)


@tree.command(
    name="purge",
    description=
    "Delete a specified number of messages from the current channel (admin only)",
    guild=discord.Object(id=config["guild-id"]))
async def purge_messages(interaction: discord.Interaction, amount: int):

    # Check if user is admin
    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    # Validate amount
    if amount < 1:
        error_embed = discord.Embed(
            title="❌ Invalid Amount",
            description="Please provide a number greater than 0.",
            color=config['colors']['error'])
        return await interaction.response.send_message(embed=error_embed,
                                                       ephemeral=True)

    if amount > 100:
        error_embed = discord.Embed(
            title="❌ Amount Too High",
            description=
            "You can only purge up to 100 messages at once for safety.",
            color=config['colors']['error'])
        return await interaction.response.send_message(embed=error_embed,
                                                       ephemeral=True)

    try:
        channel = interaction.channel

        # Check if bot has manage messages permission
        if not channel.permissions_for(interaction.guild.me).manage_messages:
            error_embed = discord.Embed(
                title="❌ Permission Error",
                description=
                "I don't have permission to manage messages in this channel.",
                color=config['colors']['error'])
            return await interaction.response.send_message(embed=error_embed,
                                                           ephemeral=True)

        await interaction.response.defer(ephemeral=True)

        # Purge messages
        deleted = await channel.purge(limit=amount)
        deleted_count = len(deleted)

        # Send confirmation
        success_embed = discord.Embed(
            title="🗑️ Messages Purged",
            description=
            f"Successfully deleted **{deleted_count}** message{'s' if deleted_count != 1 else ''} from this channel.",
            color=config['colors']['success'])
        success_embed.add_field(
            name="ℹ️ Info",
            value=
            f"• Requested: {amount} messages\n• Actually deleted: {deleted_count} messages\n• Purged by: {interaction.user.mention}",
            inline=False)
        success_embed.set_footer(text=config['messages']['footer-msg'],
                                 icon_url=get_user_pfp(interaction.user))

        await interaction.followup.send(embed=success_embed, ephemeral=True)

    except discord.errors.Forbidden:
        error_embed = discord.Embed(
            title="❌ Permission Error",
            description=
            "I don't have permission to delete messages in this channel.",
            color=config['colors']['error'])
        await interaction.followup.send(embed=error_embed, ephemeral=True)
    except discord.errors.HTTPException as e:
        if "50034" in str(e):  # Cannot delete messages older than 14 days
            error_embed = discord.Embed(
                title="❌ Message Age Error",
                description=
                "Some messages are older than 14 days and cannot be deleted by bots.",
                color=config['colors']['error'])
        else:
            error_embed = discord.Embed(
                title="❌ Error",
                description=
                f"An error occurred while purging messages: {str(e)}",
                color=config['colors']['error'])
        await interaction.followup.send(embed=error_embed, ephemeral=True)
    except Exception as e:
        error_embed = discord.Embed(
            title="❌ Unexpected Error",
            description=f"An unexpected error occurred: {str(e)}",
            color=config['colors']['error'])
        await interaction.followup.send(embed=error_embed, ephemeral=True)


@tree.command(
    name="unlock",
    description=
    "Unlock the current channel to allow regular users to send messages (admin only)",
    guild=discord.Object(id=config["guild-id"]))
async def unlock_channel(interaction: discord.Interaction):

    # Check if user is admin
    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    channel = interaction.channel
    guild = interaction.guild

    # Get the @everyone role
    everyone_role = guild.default_role

    try:
        # Update channel permissions to allow sending messages for @everyone
        await channel.set_permissions(
            everyone_role,
            send_messages=None,
            reason=f"Channel unlocked by {interaction.user}")

        # Create success embed
        unlock_embed = discord.Embed(
            title="🔓 Channel Unlocked",
            description=
            f"This channel has been unlocked by {interaction.user.mention}.\nAll users can now send messages.",
            color=config['colors']['success'])

        unlock_embed.add_field(
            name="ℹ️ Info",
            value=
            "• All users can now send messages\n• Use `/lock` to lock the channel again",
            inline=False)

        unlock_embed.set_footer(text=config['messages']['footer-msg'],
                                icon_url=get_user_pfp(interaction.user))

        await interaction.response.send_message(embed=unlock_embed)

    except discord.errors.Forbidden:
        error_embed = discord.Embed(
            title="❌ Permission Error",
            description=
            "I don't have permission to manage channel permissions.",
            color=config['colors']['error'])
        await interaction.response.send_message(embed=error_embed,
                                                ephemeral=True)
    except Exception as e:
        error_embed = discord.Embed(
            title="❌ Error",
            description=
            f"An error occurred while unlocking the channel: {str(e)}",
            color=config['colors']['error'])
        await interaction.response.send_message(embed=error_embed,
                                                ephemeral=True)


@tree.command(
    name="send-stock",
    description=
    "Send live stock monitor panel that updates every 60 seconds (admin only)",
    guild=discord.Object(id=config["guild-id"]))
async def send_stock_panel(interaction: discord.Interaction):

    # Check if user is admin
    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    channel_id = interaction.channel_id

    # Check if there's already an active stock panel in this channel
    if channel_id in active_stock_panels:
        # Verify the message still exists
        try:
            existing_message = active_stock_panels[channel_id]['message']
            await existing_message.fetch(
            )  # This will throw NotFound if message was deleted

            # Message still exists, show error
            existing_embed = discord.Embed(
                title="⚠️ Stock Panel Already Active",
                description=
                "There's already a live stock panel running in this channel.\nPlease delete the existing panel before creating a new one.",
                color=config['colors']['error'])
            return await interaction.response.send_message(
                embed=existing_embed, ephemeral=True)

        except discord.errors.NotFound:
            # Message was deleted, clean up tracking data
            print(f"Cleaning up deleted stock panel in channel {channel_id}")
            if active_stock_panels[channel_id]['task']:
                active_stock_panels[channel_id]['task'].cancel()
            del active_stock_panels[channel_id]
            await remove_stock_panel_info(channel_id)
            # Continue to create new panel
        except Exception as e:
            print(f"Error verifying stock panel message: {e}")
            # Continue to create new panel in case of other errors

    # Create initial stock embed
    await interaction.response.defer()
    stock_embed = await create_stock_embed()

    # Send the panel
    message = await interaction.followup.send(embed=stock_embed)

    # Store the panel for auto-updating with persistent storage
    active_stock_panels[channel_id] = {
        'message': message,
        'task': None,
        'channel_id': channel_id,
        'message_id': message.id
    }

    # Store panel info in config for persistence across restarts
    await store_stock_panel_info(channel_id, message.id)

    # Start the background update task
    task = asyncio.create_task(stock_panel_updater(message, channel_id))
    active_stock_panels[channel_id]['task'] = task

    # Send confirmation to admin
    confirm_embed = discord.Embed(
        title="✅ Ultra-Premium Stock Control Center Created",
        description=
        "🎆 **Enterprise stock control center is now active!**\n⏰ Updates automatically every 60 seconds\n🚀 Ultra-premium design with executive dashboard and analytics\n📉 Real-time telemetry and predictive insights\n🗑️ Delete the panel message to stop updates",
        color=config['colors']['success'])
    await interaction.followup.send(embed=confirm_embed, ephemeral=True)

    # Send changelog notification
    asyncio.create_task(
        send_changelog(
            "CREATE", "Ultra-Premium Stock Control Center Deployed",
            f"A new enterprise-grade stock control center was deployed by {interaction.user.display_name} with executive dashboard, real-time telemetry, analytics insights, professional matrix display, and predictive monitoring capabilities",
            interaction.user))


@tree.command(
    name="debug-roles",
    description="Debug restock role - shows all roles in server (admin only)",
    guild=discord.Object(id=config["guild-id"]))
async def debug_roles(interaction: discord.Interaction):

    # Check if user is admin
    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    guild = interaction.guild
    roles_list = []

    # Get all roles in the server
    for role in guild.roles:
        if role.name != "@everyone":  # Skip @everyone role
            roles_list.append(
                f"**{role.name}** - ID: `{role.id}` - Mentionable: {role.mentionable}"
            )

    if not roles_list:
        roles_list = ["No roles found (other than @everyone)"]

    # Split into chunks if too long
    chunk_size = 10
    chunks = [
        roles_list[i:i + chunk_size]
        for i in range(0, len(roles_list), chunk_size)
    ]

    for i, chunk in enumerate(chunks):
        embed = discord.Embed(
            title=
            f"🔍 Server Roles Debug {f'(Page {i+1}/{len(chunks)})' if len(chunks) > 1 else ''}",
            description="\n".join(chunk),
            color=config['colors']['stock'])
        embed.add_field(
            name="ℹ️ Instructions",
            value=
            "Copy the ID of your restock role and update the RESTOCK_ROLE_ID in the code.",
            inline=False)
        embed.set_footer(text=config['messages']['footer-msg'])

        await interaction.followup.send(
            embed=embed, ephemeral=True
        ) if i > 0 else await interaction.response.send_message(embed=embed,
                                                                ephemeral=True)


@tree.command(name="send-leaderboard",
              description="(admin only) Send the vouch leaderboard panel",
              guild=discord.Object(id=config["guild-id"]))
async def send_leaderboard(interaction: discord.Interaction):

    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    # Create leaderboard embed
    embed = await create_leaderboard_embed()

    # Send the leaderboard
    await interaction.response.send_message(embed=embed)

    # Store panel info for future refreshing
    message = await interaction.original_response()
    active_leaderboard_panels.append({
        "message": message,
        "channel_id": interaction.channel_id
    })

    print(
        f"Admin {interaction.user.display_name} sent leaderboard panel in {interaction.channel.name}"
    )


@tree.command(name="remove-vouches",
              description="(admin only) Remove vouches from a user",
              guild=discord.Object(id=config["guild-id"]))
async def remove_vouches(interaction: discord.Interaction, user: discord.User,
                         amount: int):
    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    if amount <= 0:
        embed_error = discord.Embed(
            title="❌ Invalid Amount",
            description="Amount must be greater than 0.",
            color=config['colors']['error'])
        return await interaction.response.send_message(embed=embed_error,
                                                       ephemeral=True)

    try:
        # Get user's current vouch count before removal
        current_user = await database.getUser(str(user.id))
        if not current_user:
            current_user = await database.addUser(str(user.id))

        current_vouches = current_user.vouch_count
        new_vouch_count = await database.remove_vouches_from_user(
            str(user.id), amount)

        embed = discord.Embed(title="✅ Vouches Removed",
                              description=f"**User:** {user.mention}\n"
                              f"**Previous vouches:** {current_vouches}\n"
                              f"**Removed:** {amount}\n"
                              f"**New total:** {new_vouch_count}",
                              color=config['colors']['success'])
        embed.set_footer(text=config['messages']['footer-msg'])

        await interaction.response.send_message(embed=embed, ephemeral=True)

        # Refresh leaderboard panels if they exist
        if 'refresh_leaderboard_panels' in globals():
            import asyncio
            asyncio.create_task(refresh_leaderboard_panels())

        print(
            f"Admin {interaction.user.display_name} removed {amount} vouches from {user.display_name}"
        )

    except Exception as e:
        print(f"Error removing vouches: {e}")
        embed_error = discord.Embed(
            title="❌ Error",
            description="An error occurred while removing vouches.",
            color=config['colors']['error'])
        await interaction.response.send_message(embed=embed_error,
                                                ephemeral=True)


@tree.command(name="add-vouches",
              description="(admin only) Add vouches to a user",
              guild=discord.Object(id=config["guild-id"]))
async def add_vouches(interaction: discord.Interaction, user: discord.User,
                      amount: int):
    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    if amount <= 0:
        embed_error = discord.Embed(
            title="❌ Invalid Amount",
            description="Amount must be greater than 0.",
            color=config['colors']['error'])
        return await interaction.response.send_message(embed=embed_error,
                                                       ephemeral=True)

    try:
        # Get user's current vouch count before addition
        current_user = await database.getUser(str(user.id))
        if not current_user:
            current_user = await database.addUser(str(user.id))

        current_vouches = current_user.vouch_count
        new_vouch_count = await database.add_vouches_to_user(
            str(user.id), amount)

        embed = discord.Embed(title="✅ Vouches Added",
                              description=f"**User:** {user.mention}\n"
                              f"**Previous vouches:** {current_vouches}\n"
                              f"**Added:** {amount}\n"
                              f"**New total:** {new_vouch_count}",
                              color=config['colors']['success'])
        embed.set_footer(text=config['messages']['footer-msg'])

        await interaction.response.send_message(embed=embed, ephemeral=True)

        # Refresh leaderboard panels if they exist
        if 'refresh_leaderboard_panels' in globals():
            import asyncio
            asyncio.create_task(refresh_leaderboard_panels())

        print(
            f"Admin {interaction.user.display_name} added {amount} vouches to {user.display_name}"
        )

    except Exception as e:
        print(f"Error adding vouches: {e}")
        embed_error = discord.Embed(
            title="❌ Error",
            description="An error occurred while adding vouches.",
            color=config['colors']['error'])
        await interaction.response.send_message(embed=embed_error,
                                                ephemeral=True)


@tree.command(
    name="stop-stock",
    description="Stop the live stock panel in this channel (admin only)",
    guild=discord.Object(id=config["guild-id"]))
async def stop_stock_panel(interaction: discord.Interaction):

    # Check if user is admin
    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    channel_id = interaction.channel_id

    if channel_id not in active_stock_panels:
        no_panel_embed = discord.Embed(
            title="❌ No Active Stock Panel",
            description="There's no live stock panel running in this channel.",
            color=config['colors']['error'])
        return await interaction.response.send_message(embed=no_panel_embed,
                                                       ephemeral=True)

    # Stop the update task and remove from active panels
    panel_data = active_stock_panels[channel_id]
    if panel_data['task']:
        panel_data['task'].cancel()

    del active_stock_panels[channel_id]

    # Send confirmation
    stop_embed = discord.Embed(
        title="🛑 Stock Panel Stopped",
        description="Live stock monitor has been stopped for this channel.",
        color=config['colors']['success'])
    await interaction.response.send_message(embed=stop_embed, ephemeral=True)


@tree.command(name="server-info",
              description="Display detailed server information and statistics",
              guild=discord.Object(id=config["guild-id"]))
async def server_info(interaction: discord.Interaction):
    val = await checkPermission(interaction)
    if not val:
        return

    guild = interaction.guild
    if not guild:
        embed_error = discord.Embed(
            title="❌ Error",
            description="This command can only be used in a server.",
            color=config['colors']['error'])
        return await interaction.response.send_message(embed=embed_error,
                                                       ephemeral=True)

    # Get server statistics
    total_members = guild.member_count
    online_members = len(
        [m for m in guild.members if m.status != discord.Status.offline])
    text_channels = len(
        [c for c in guild.channels if isinstance(c, discord.TextChannel)])
    voice_channels = len(
        [c for c in guild.channels if isinstance(c, discord.VoiceChannel)])
    total_channels = len(guild.channels)
    total_roles = len(guild.roles)
    total_emojis = len(guild.emojis)

    # Boost information
    boost_level = guild.premium_tier
    boost_count = guild.premium_subscription_count or 0

    # Server creation date
    created_at = guild.created_at
    created_timestamp = int(created_at.timestamp())

    # Build the embed
    embed = discord.Embed(
        title=f"🏰 {guild.name} Server Information",
        description=f"**📊 Complete server statistics and information**",
        color=config['colors']['success'],
        timestamp=discord.utils.utcnow())

    # Server icon
    if guild.icon:
        embed.set_thumbnail(url=guild.icon.url)

    # Basic information
    embed.add_field(
        name="🆔 Server Details",
        value=f"**Name:** {guild.name}\n"
        f"**ID:** `{guild.id}`\n"
        f"**Owner:** {guild.owner.mention if guild.owner else 'Unknown'}\n"
        f"**Created:** <t:{created_timestamp}:F>\n"
        f"**Age:** <t:{created_timestamp}:R>",
        inline=True)

    # Member statistics
    embed.add_field(
        name="👥 Members",
        value=f"**Total:** {total_members:,}\n"
        f"**Online:** {online_members:,}\n"
        f"**Offline:** {total_members - online_members:,}\n"
        f"**Bots:** {len([m for m in guild.members if m.bot]):,}\n"
        f"**Humans:** {len([m for m in guild.members if not m.bot]):,}",
        inline=True)

    # Channel statistics
    embed.add_field(name="📝 Channels",
                    value=f"**Total:** {total_channels}\n"
                    f"**Text:** {text_channels}\n"
                    f"**Voice:** {voice_channels}\n"
                    f"**Categories:** {len(guild.categories)}\n"
                    f"**Threads:** {len(guild.threads)}",
                    inline=True)

    # Server features
    embed.add_field(
        name="⚡ Server Features",
        value=f"**Roles:** {total_roles}\n"
        f"**Emojis:** {total_emojis}/{guild.emoji_limit}\n"
        f"**Boost Level:** {boost_level} ({boost_count} boosts)\n"
        f"**File Size Limit:** {guild.filesize_limit // 1024 // 1024}MB\n"
        f"**Verification:** {guild.verification_level.name.title()}",
        inline=True)

    # Security & Settings
    embed.add_field(
        name="🛡️ Security & Settings",
        value=f"**2FA Required:** {'✅' if guild.mfa_level else '❌'}\n"
        f"**Explicit Filter:** {guild.explicit_content_filter.name.replace('_', ' ').title()}\n"
        f"**Default Notifications:** {guild.default_notifications.name.replace('_', ' ').title()}\n"
        f"**NSFW Level:** {guild.nsfw_level.name.title()}\n"
        f"**Locale:** {guild.preferred_locale}",
        inline=True)

    # Additional features if available
    features_text = ""
    if guild.features:
        premium_features = []
        for feature in guild.features:
            feature_name = feature.replace('_', ' ').title()
            if feature in [
                    'VANITY_URL', 'INVITE_SPLASH', 'BANNER', 'ANIMATED_ICON'
            ]:
                premium_features.append(f"✨ {feature_name}")
            else:
                premium_features.append(f"🔹 {feature_name}")

        if premium_features:
            features_text = "\n".join(
                premium_features[:10])  # Limit to prevent embed length issues
            if len(guild.features) > 10:
                features_text += f"\n*+{len(guild.features) - 10} more features*"

    if features_text:
        embed.add_field(name="🌟 Server Features",
                        value=features_text,
                        inline=False)

    # Footer with bot info
    embed.set_footer(
        text=
        f"{config['messages']['footer-msg']} • Requested by {interaction.user.display_name}",
        icon_url=interaction.user.display_avatar.url)

    await interaction.response.send_message(embed=embed)


@tree.command(name="pfp",
              description="Display a user's profile picture",
              guild=discord.Object(id=config["guild-id"]))
async def pfp(interaction: discord.Interaction, user: discord.User = None):
    val = await checkPermission(interaction)
    if not val:
        return

    # Use the interaction user if no user is specified
    target_user = user or interaction.user

    # Get the user's avatar
    avatar_url = target_user.display_avatar.url

    # Build the embed
    embed = discord.Embed(
        title=f"🖼️ {target_user.display_name}'s Profile Picture",
        color=config['colors']['success'],
        timestamp=discord.utils.utcnow())

    # Set the profile picture as the image
    embed.set_image(url=avatar_url)

    # Add user information
    embed.add_field(
        name="👤 User Info",
        value=f"**Username:** {target_user.name}\n"
        f"**Display Name:** {target_user.display_name}\n"
        f"**ID:** `{target_user.id}`\n"
        f"**Created:** <t:{int(target_user.created_at.timestamp())}:F>",
        inline=False)

    # Add download links
    embed.add_field(
        name="📥 Download Links",
        value=f"[🖼️ Current Avatar]({avatar_url})\n"
        f"[📱 WebP Format]({avatar_url}?size=512)\n"
        f"[🖥️ PNG Format]({avatar_url.replace('.webp', '.png')}?size=1024)\n"
        f"[📋 JPG Format]({avatar_url.replace('.webp', '.jpg')}?size=1024)",
        inline=True)

    # If it's a server member, show server-specific avatar if different
    if interaction.guild:
        member = interaction.guild.get_member(target_user.id)
        if member and member.guild_avatar:
            server_avatar_url = member.guild_avatar.url
            embed.add_field(
                name="🏰 Server Avatar",
                value=f"[🖼️ Server Specific]({server_avatar_url})\n"
                f"[📱 WebP Format]({server_avatar_url}?size=512)\n"
                f"[🖥️ PNG Format]({server_avatar_url.replace('.webp', '.png')}?size=1024)",
                inline=True)

    # Footer
    embed.set_footer(
        text=
        f"{config['messages']['footer-msg']} • Requested by {interaction.user.display_name}",
        icon_url=interaction.user.display_avatar.url)

    await interaction.response.send_message(embed=embed)


# AFK System Commands
@tree.command(name="afk-set",
              description="Set yourself as AFK with an optional message",
              guild=discord.Object(id=config["guild-id"]))
async def afk_set(interaction: discord.Interaction, message: str = None):
    val = await checkPermission(interaction)
    if not val:
        return

    await database.addUser(str(interaction.user.id))

    # Set user as AFK
    await database.set_user_afk(str(interaction.user.id), message)

    # Create fancy embed
    embed = discord.Embed(
        title="😴 AFK Status Set",
        description=f"**{interaction.user.display_name}** is now AFK",
        color=config['colors']['success'],
        timestamp=discord.utils.utcnow())

    embed.add_field(
        name="👤 User",
        value=f"{interaction.user.mention}\n`{interaction.user.id}`",
        inline=True)

    embed.add_field(
        name="⏰ AFK Since",
        value=
        f"<t:{int(discord.utils.utcnow().timestamp())}:F>\n<t:{int(discord.utils.utcnow().timestamp())}:R>",
        inline=True)

    if message:
        embed.add_field(name="💬 AFK Message",
                        value=f"*\"{message}\"*",
                        inline=False)
    else:
        embed.add_field(name="💬 AFK Message",
                        value="*No custom message set*",
                        inline=False)

    embed.set_thumbnail(url=interaction.user.display_avatar.url)
    embed.set_footer(
        text=f"{config['messages']['footer-msg']} • AFK System",
        icon_url=bot.user.display_avatar.url if bot.user else None)

    await interaction.response.send_message(embed=embed)

    # Send changelog notification
    asyncio.create_task(
        send_changelog(
            "INFO", "AFK Status Set",
            f"{interaction.user.display_name} set themselves as AFK" +
            (f" with message: {message}" if message else ""),
            interaction.user))


@tree.command(
    name="afk-remove",
    description="Remove your AFK status or remove someone else's (admin only)",
    guild=discord.Object(id=config["guild-id"]))
async def afk_remove(interaction: discord.Interaction,
                     user: discord.User = None):
    val = await checkPermission(interaction)
    if not val:
        return

    # If no user specified, remove own AFK status
    target_user = user or interaction.user

    # Check if user is admin when trying to remove someone else's AFK
    if user and user != interaction.user:
        role_ids = [role.id for role in interaction.user.roles]
        if not any(role_id in config['admin-roles'] for role_id in role_ids):
            embed_error = discord.Embed(
                title="❌ Error: Permission Denied",
                description=
                "You can only remove your own AFK status unless you're an admin.",
                color=config['colors']['error'])
            return await interaction.response.send_message(embed=embed_error,
                                                           ephemeral=True)

    # Check if user is AFK
    afk_status = await database.get_user_afk_status(str(target_user.id))
    if not afk_status or not afk_status['is_afk']:
        embed_error = discord.Embed(
            title="❌ Not AFK",
            description=f"**{target_user.display_name}** is not currently AFK.",
            color=config['colors']['error'])
        return await interaction.response.send_message(embed=embed_error,
                                                       ephemeral=True)

    # Remove AFK status
    await database.remove_user_afk(str(target_user.id))

    # Calculate AFK duration
    afk_duration = int(
        discord.utils.utcnow().timestamp()) - afk_status['afk_timestamp']

    # Create fancy embed
    embed = discord.Embed(
        title="🌅 Welcome Back!",
        description=f"**{target_user.display_name}** is no longer AFK",
        color=config['colors']['success'],
        timestamp=discord.utils.utcnow())

    embed.add_field(name="👤 User",
                    value=f"{target_user.mention}\n`{target_user.id}`",
                    inline=True)

    embed.add_field(
        name="⏱️ AFK Duration",
        value=
        f"<t:{afk_status['afk_timestamp']}:R>\n({format_time(afk_duration)})",
        inline=True)

    if afk_status['afk_message']:
        embed.add_field(name="💬 Previous AFK Message",
                        value=f"*\"{afk_status['afk_message']}\"*",
                        inline=False)

    embed.set_thumbnail(url=target_user.display_avatar.url)
    embed.set_footer(
        text=f"{config['messages']['footer-msg']} • AFK System",
        icon_url=bot.user.display_avatar.url if bot.user else None)

    await interaction.response.send_message(embed=embed)

    # Send changelog notification
    asyncio.create_task(
        send_changelog(
            "INFO", "AFK Status Removed",
            f"{target_user.display_name}'s AFK status was removed by {interaction.user.display_name}",
            interaction.user))


@tree.command(name="afk-list",
              description="List all users who are currently AFK",
              guild=discord.Object(id=config["guild-id"]))
async def afk_list(interaction: discord.Interaction):
    val = await checkPermission(interaction)
    if not val:
        return

    # Get all AFK users
    afk_users = await database.get_all_afk_users()

    if not afk_users:
        embed = discord.Embed(
            title="😴 AFK Users List",
            description=
            "**No one is currently AFK!**\nEveryone's here and active! 🎉",
            color=config['colors']['success'])
        embed.set_thumbnail(
            url=bot.user.display_avatar.url if bot.user else None)
        embed.set_footer(
            text=f"{config['messages']['footer-msg']} • AFK System")
        return await interaction.response.send_message(embed=embed)

    # Create fancy embed with AFK users
    embed = discord.Embed(
        title="😴 AFK Users List",
        description=
        f"**{len(afk_users)} user{'s' if len(afk_users) != 1 else ''} currently AFK**",
        color=config['colors']['success'],
        timestamp=discord.utils.utcnow())

    afk_list_text = ""
    for i, afk_user in enumerate(afk_users[:10],
                                 1):  # Limit to 10 users to avoid embed limits
        try:
            user = await bot.fetch_user(int(afk_user['user_id']))
            username = user.display_name
            mention = user.mention
        except:
            username = f"User {afk_user['user_id']}"
            mention = f"`{afk_user['user_id']}`"

        afk_since = f"<t:{afk_user['afk_timestamp']}:R>"
        message = afk_user['afk_message'] or "*No message*"

        afk_list_text += f"**{i}.** {mention}\n"
        afk_list_text += f"   ⏰ AFK since: {afk_since}\n"
        afk_list_text += f"   💬 Message: *{message}*\n\n"

    embed.add_field(name="👥 AFK Members",
                    value=afk_list_text or "No AFK users found",
                    inline=False)

    if len(afk_users) > 10:
        embed.add_field(
            name="ℹ️ Note",
            value=f"Showing first 10 of {len(afk_users)} AFK users.",
            inline=False)

    embed.set_thumbnail(url=bot.user.display_avatar.url if bot.user else None)
    embed.set_footer(
        text=f"{config['messages']['footer-msg']} • AFK System",
        icon_url=bot.user.display_avatar.url if bot.user else None)

    await interaction.response.send_message(embed=embed)


@tree.command(name="say",
              description="Send a message through the bot (admin only)",
              guild=discord.Object(id=config["guild-id"]))
async def say_command(interaction: discord.Interaction, message: str):
    """Allow admins to send messages through the bot"""

    # Check if user is admin
    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    # Validate message content
    if not message or not message.strip():
        error_embed = discord.Embed(title="❌ Error",
                                    description="Message cannot be empty.",
                                    color=config['colors']['error'])
        error_embed.set_footer(text=config['messages']['footer-msg'],
                               icon_url=get_user_pfp(interaction.user))
        await interaction.response.send_message(embed=error_embed,
                                                ephemeral=True)
        return

    # Check message length (Discord limit is 2000 characters)
    if len(message) > 2000:
        error_embed = discord.Embed(
            title="❌ Error",
            description=
            f"Message too long. Maximum length is 2000 characters (current: {len(message)}).",
            color=config['colors']['error'])
        error_embed.set_footer(text=config['messages']['footer-msg'],
                               icon_url=get_user_pfp(interaction.user))
        await interaction.response.send_message(embed=error_embed,
                                                ephemeral=True)
        return

    try:
        # Send the message to the current channel with suppressed mentions for security
        await interaction.response.send_message(
            message, allowed_mentions=discord.AllowedMentions.none())

    except Exception as e:
        # Send error message if something goes wrong
        error_embed = discord.Embed(
            title="❌ Error",
            description=f"Failed to send message: {str(e)}",
            color=config['colors']['error'])
        error_embed.set_footer(text=config['messages']['footer-msg'],
                               icon_url=get_user_pfp(interaction.user))
        await interaction.response.send_message(embed=error_embed,
                                                ephemeral=True)


@tree.command(
    name="send-panel",
    description="Send interactive account generation panel (admin only)",
    guild=discord.Object(id=config["guild-id"]))
async def send_panel(interaction: discord.Interaction):

    # Check if user is admin
    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    # Get stock information for display
    try:
        stock_info = await database.getStock(serviceList)
        total_services = len(
            [s for s in stock_info if int(s.split(": ")[1]) > 0])
        total_accounts = sum([int(s.split(": ")[1]) for s in stock_info])
    except:
        total_services = 0
        total_accounts = 0

    # Create simplified but fancy panel embed
    panel_embed = discord.Embed(
        title="🌟 **ELITE ACCOUNT GENERATOR** 🌟",
        description=
        "```ansi\n\u001b[1;35m╔══════════════════════════════╗\n║    🚀 PREMIUM GENERATION    ║\n╚══════════════════════════════╝\u001b[0m\n```\n"
        + "💎 **Instant delivery • Premium quality** 💎",
        color=0x9f5fff,  # Premium purple/magenta
        timestamp=discord.utils.utcnow())

    # Simple stats display
    panel_embed.add_field(name="📊 **STATUS**",
                          value=f"🎮 **Services:** `{total_services}`\n" +
                          f"💎 **Accounts:** `{total_accounts:,}`\n" +
                          f"⚡ **Status:** `🟢 ONLINE`",
                          inline=True)

    panel_embed.add_field(name="💎 **TIERS**",
                          value="🧪 **Free** - 5min cooldown\n" +
                          "💎 **Premium** - 2min cooldown\n" +
                          "🎯 **Both** - Instant delivery",
                          inline=True)

    # Spacer field
    panel_embed.add_field(name="\u200b", value="\u200b", inline=False)

    panel_embed.add_field(name="📨 **HOW TO USE**",
                          value="1. Select service from dropdown\n" +
                          "2. Choose Free or Premium\n" +
                          "3. Check your DMs for account\n" +
                          "\n📞 **Enable DMs** for delivery!",
                          inline=False)

    # Set ultra-premium visual elements
    panel_embed.set_thumbnail(
        url=bot.user.display_avatar.url if bot.user else None)
    panel_embed.set_footer(
        text=
        f"{config['messages']['footer-msg']} • 🔥 Elite VIP Generation System • ⚡ Real-Time Updates • 💎 Premium Quality",
        icon_url=bot.user.display_avatar.url if bot.user else None)

    # Add elite branding with enhanced styling
    if bot.user and bot.user.display_avatar:
        panel_embed.set_author(name="🔥 ✨ ELITE VIP ACCOUNT GENERATOR ✨ 🔥",
                               icon_url=bot.user.display_avatar.url)

    # Simple call to action
    panel_embed.add_field(
        name="\u200b",
        value="🌟 **Ready to generate?** Select your service below! 💎",
        inline=False)

    # Create dynamic service view and update it with current services
    view = AccountPanel()
    await view.create_service_select()

    # Send the enhanced panel
    await interaction.response.send_message(embed=panel_embed, view=view)

    # Get the message object and add to active panels list for auto-refresh
    message = await interaction.original_response()
    active_gen_panels.append({
        'message': message,
        'channel_id': interaction.channel_id
    })

    # Send changelog notification
    asyncio.create_task(
        send_changelog(
            "CREATE", "Ultra-Premium Generation Panel",
            f"A new ultra-premium generation panel was deployed by {interaction.user.display_name} with advanced dashboard, tier comparison, premium features showcase, and enterprise-grade styling",
            interaction.user))


async def check_message_admin_permission(message):
    """Check if message author has admin permissions"""
    if not is_everything_ready:
        embed = discord.Embed(title="Bot is starting.", color=config['colors']['error'])
        await message.channel.send(embed=embed)
        return False
    
    role_ids = [role.id for role in message.author.roles] if hasattr(message.author, 'roles') else []
    if not any(role_id in config['admin-roles'] for role_id in role_ids):
        embed_error = discord.Embed(
            title="❌ Access Denied",
            description="You don't have permission to use this command.",
            color=config['colors']['error'])
        await message.channel.send(embed=embed_error)
        return False
    return True

async def check_message_permission(message):
    """Check basic message permissions"""
    if not is_everything_ready:
        embed = discord.Embed(title="Bot is starting.", color=config['colors']['error'])
        await message.channel.send(embed=embed)
        return False
    return True

async def handle_dollar_generate_key_command(message):
    """Handle $generate_key (duration) command"""
    # Check admin permissions
    if not await check_message_admin_permission(message):
        return
    
    # Parse command parts
    parts = message.content[1:].split()
    if len(parts) < 2:
        embed = discord.Embed(
            title="❌ Invalid Usage",
            description=
            "Usage: `$generate_key <duration>`\n\n**Examples:**\n• `$generate_key 1m` = 1 minute\n• `$generate_key 1h` = 1 hour\n• `$generate_key 1d` = 1 day\n• `$generate_key 1mo` = 1 month\n• `$generate_key 1y` = 1 year",
            color=config['colors']['error'])
        await message.channel.send(embed=embed)
        return
    
    duration = parts[1]
    
    # Parse duration string
    try:
        duration_seconds, original_format = parse_duration(duration)
    except ValueError as e:
        error_embed = discord.Embed(
            title="❌ Invalid Duration Format",
            description=
            f"**Error:** {str(e)}\n\n**Examples:**\n• `1m` = 1 minute\n• `1h` = 1 hour\n• `1d` = 1 day\n• `1mo` = 1 month\n• `1y` = 1 year",
            color=config['colors']['error'])
        await message.channel.send(embed=error_embed)
        return

    # Enforce minimum of 60 seconds
    if duration_seconds < 60:
        error_embed = discord.Embed(
            title="❌ Duration Too Short",
            description=
            f"Keys must be valid for at least 60 seconds. **{original_format}** = {duration_seconds} seconds.\n\n**Minimum examples:**\n• `1m` = 1 minute (60 seconds)\n• `2m` = 2 minutes\n• `1h` = 1 hour",
            color=config['colors']['error'])
        await message.channel.send(embed=error_embed)
        return

    # Create the key using duration in seconds
    key_code = await database.create_premium_key(duration_seconds, str(message.author.id))

    # Format duration for display
    def format_duration(seconds):
        if seconds < 60:
            return f"{seconds} seconds"
        elif seconds < 3600:
            return f"{seconds // 60} minutes"
        elif seconds < 86400:
            return f"{seconds // 3600} hours"
        elif seconds < 2592000:  # 30 days
            return f"{seconds // 86400} days"
        elif seconds < 31536000:  # 365 days
            return f"{seconds // 2592000} months"
        else:
            return f"{seconds // 31536000} years"

    formatted_duration = format_duration(duration_seconds)

    # Create success embed
    embed = discord.Embed(
        title="🔑 Premium Key Generated",
        description=
        f"**Key:** `{key_code}`\n**Duration:** {original_format} ({formatted_duration})\n\n⚠️ **Important:** Save this key somewhere safe! It will only be shown once.",
        color=config['colors']['success'])
    embed.add_field(
        name="📋 How to use",
        value="Share this key with users who can redeem it using `$redeem <key>`",
        inline=False)
    embed.set_footer(text=config['messages']['footer-msg'],
                     icon_url=get_user_pfp(message.author))

    await message.channel.send(embed=embed)

async def handle_dollar_redeem_command(message):
    """Handle $redeem (key) command"""
    # Check basic permissions
    if not await check_message_permission(message):
        return
    
    # Parse command parts
    parts = message.content[1:].split()
    if len(parts) < 2:
        embed = discord.Embed(
            title="❌ Invalid Usage",
            description="Usage: `$redeem <key>`\n\nExample: `$redeem ABC123XYZ`",
            color=config['colors']['error'])
        await message.channel.send(embed=embed)
        return
    
    key = parts[1]
    
    # Add user to database if not exists
    await database.addUser(str(message.author.id))

    # Try to activate the key
    result = await database.activate_premium_key(key.strip(), str(message.author.id))

    if not result["success"]:
        error_embed = discord.Embed(
            title="❌ Key Activation Failed",
            description=
            f"**Error:** {result['error']}\n\nPlease check your key and try again.",
            color=config['colors']['error'])
        error_embed.set_footer(text=config['messages']['footer-msg'],
                               icon_url=get_user_pfp(message.author))
        await message.channel.send(embed=error_embed)
        return

    # Success! Key was activated - now assign the Private Gen Access role
    PRIVATE_GEN_ACCESS_ROLE_ID = 1421558580087357581
    try:
        guild = message.guild
        private_role = guild.get_role(PRIVATE_GEN_ACCESS_ROLE_ID)
        member = guild.get_member(message.author.id)

        if private_role and member and private_role not in member.roles:
            await member.add_roles(
                private_role,
                reason=f"Private gen key activated - {result['duration_seconds']} seconds"
            )
            role_status = "✅ Private Gen Access role assigned!"
        elif private_role in member.roles:
            role_status = "✅ Private Gen Access role already assigned!"
        else:
            role_status = "⚠️ Could not assign role (contact admin)"
    except Exception as e:
        print(f"Error assigning private gen access role: {e}")
        role_status = "⚠️ Role assignment failed (contact admin)"

    # Format duration for display
    def format_duration(seconds):
        if seconds < 60:
            return f"{seconds} seconds"
        elif seconds < 3600:
            return f"{seconds // 60} minutes"
        elif seconds < 86400:
            return f"{seconds // 3600} hours"
        elif seconds < 2592000:  # 30 days
            return f"{seconds // 86400} days"
        elif seconds < 31536000:  # 365 days
            return f"{seconds // 2592000} months"
        else:
            return f"{seconds // 31536000} years"

    formatted_duration = format_duration(result['duration_seconds'])

    success_embed = discord.Embed(
        title="🎉 Key Activated!",
        description=
        f"**Congratulations!** Your key has been activated successfully.\n\n⏰ **Duration:** {formatted_duration}\n📅 **Expires:** <t:{result['expires_at']}:F>\n{role_status}\n\n🔥 You now have access to private generation!",
        color=config['colors']['success'])
    success_embed.set_footer(text=config['messages']['footer-msg'],
                             icon_url=get_user_pfp(message.author))

    await message.channel.send(embed=success_embed)

async def handle_dollar_status_command(message):
    """Handle $status command"""
    # Check basic permissions
    if not await check_message_permission(message):
        return
    
    # Add user to database if not exists
    await database.addUser(str(message.author.id))

    # Get premium status
    status = await database.get_user_premium_status(str(message.author.id))

    if not status["has_premium"]:
        # No premium
        embed = discord.Embed(
            title="📊 Your Subscription Status",
            description=
            "🆓 **Free User**\n\nYou currently don't have premium access.\n\n💡 Get a premium key from an admin and use `$redeem <key>` to upgrade!",
            color=config['colors']['error'])
    else:
        # Has premium
        time_left = status["time_left"]
        days = int(time_left // (24 * 60 * 60))
        hours = int((time_left % (24 * 60 * 60)) // (60 * 60))
        minutes = int((time_left % (60 * 60)) // 60)

        time_display = []
        if days > 0:
            time_display.append(f"{days} days")
        if hours > 0:
            time_display.append(f"{hours} hours")
        if minutes > 0:
            time_display.append(f"{minutes} minutes")

        time_str = ", ".join(time_display) if time_display else "Less than 1 minute"

        embed = discord.Embed(
            title="📊 Your Subscription Status",
            description=
            f"💎 **Premium User**\n\n⏰ **Time Remaining:** {time_str}\n📅 **Expires:** <t:{int(status['expires_at'])}:F>\n\n🔥 You have access to private generation!",
            color=config['colors']['success'])

    embed.set_footer(text=config['messages']['footer-msg'],
                     icon_url=get_user_pfp(message.author))
    await message.channel.send(embed=embed)

@bot.event
async def on_message(message):
    # Ignore messages from bots
    if message.author.bot:
        return

    # Handle private commands with configurable prefix
    if message.content.startswith(PRIVATE_COMMAND_PREFIX):
        # Parse command
        parts = message.content[len(PRIVATE_COMMAND_PREFIX):].split()
        if parts:
            command = parts[0].lower()

            try:
                # Handle !stock command
                if command == 'stock':
                    await handle_private_stock_command(message)
                    return

                # Handle !help command
                elif command == 'help':
                    await handle_private_help_command(message)
                    return
                
                # Handle !gen command
                elif command == 'gen':
                    await handle_private_gen_command(message)
                    return
                
                # Handle !deleteservice command
                elif command == 'deleteservice':
                    await handle_private_deleteservice_command(message)
                    return
                
                # Handle !createservice command
                elif command == 'createservice':
                    await handle_private_createservice_command(message)
                    return
                
                # Handle !bulk command
                elif command == 'bulk':
                    await handle_private_bulk_command(message)
                    return

                # Handle unknown commands
                else:
                    embed = discord.Embed(
                        title="❓ Unknown Private Command",
                        description=
                        f"Command `{PRIVATE_COMMAND_PREFIX}{command}` not found. Use `{PRIVATE_COMMAND_PREFIX}help` to see available commands.",
                        color=0xe74c3c)
                    await message.channel.send(embed=embed)
                    return

            except Exception as e:
                print(f"Error processing private command: {e}")
                error_embed = discord.Embed(
                    title="❌ Command Error",
                    description=
                    "An error occurred while processing your command.",
                    color=0xe74c3c)
                await message.channel.send(embed=error_embed)
                return

    # Handle $ commands (generate_key, redeem, status)
    if message.content.startswith('$'):
        # Parse command
        parts = message.content[1:].split()
        if parts:
            command = parts[0].lower()

            try:
                # Handle $generate_key command
                if command == 'generate_key':
                    await handle_dollar_generate_key_command(message)
                    return
                
                # Handle $redeem command
                elif command == 'redeem':
                    await handle_dollar_redeem_command(message)
                    return
                
                # Handle $status command
                elif command == 'status':
                    await handle_dollar_status_command(message)
                    return

                # Handle unknown $ commands
                else:
                    embed = discord.Embed(
                        title="❓ Unknown Command",
                        description=
                        f"Command `${command}` not found. Available commands: `$generate_key`, `$redeem`, `$status`",
                        color=0xe74c3c)
                    await message.channel.send(embed=embed)
                    return

            except Exception as e:
                print(f"Error processing $ command: {e}")
                import traceback
                traceback.print_exc()
                error_embed = discord.Embed(
                    title="❌ Command Error",
                    description=
                    "An error occurred while processing your command.",
                    color=0xe74c3c)
                await message.channel.send(embed=error_embed)
                return

    # Check for vouching in the designated channel
    VOUCH_CHANNEL_ID = 1414875343772450918
    if message.channel.id == VOUCH_CHANNEL_ID and message.content.strip(
    ).lower() in ["vouch", "legit"]:
        # Handle vouching system
        from src import vouching
        await vouching.handle_vouch_message(str(message.author.id), message)


async def create_leaderboard_embed():
    try:
        # Get top 10 users from leaderboard
        leaderboard_data = await database.get_vouch_leaderboard(10)

        if not leaderboard_data:
            embed = discord.Embed(
                title="🏆 Vouch Leaderboard",
                description=
                "No vouches yet! Be the first to vouch and claim the top spot! 🥇",
                color=config["colors"]["success"])
            embed.add_field(
                name="📝 How to vouch",
                value=
                f"Generate an account and then go to <#1414875343772450918> and type **Vouch** or **Legit** to get on the leaderboard!",
                inline=False)
        else:
            description = "🎉 **Top Community Members by Vouches** 🎉\n\n"

            for i, (user_id, vouch_count) in enumerate(leaderboard_data, 1):
                try:
                    user = await bot.fetch_user(int(user_id))
                    username = user.display_name
                except:
                    username = f"User {user_id}"

                # Add trophy emojis for top 3
                if i == 1:
                    emoji = "🥇"
                elif i == 2:
                    emoji = "🥈"
                elif i == 3:
                    emoji = "🥉"
                else:
                    emoji = f"{i}."

                description += f"{emoji} **{username}** - {vouch_count} vouch{'es' if vouch_count != 1 else ''}\n"

            embed = discord.Embed(title="🏆 Vouch Leaderboard",
                                  description=description,
                                  color=config["colors"]["success"])
            embed.add_field(
                name="📈 Join the leaderboard!",
                value=
                f"Generate accounts and vouch in <#1414875343772450918> to climb the ranks!",
                inline=False)

        embed.set_footer(
            text=f"{config['messages']['footer-msg']} • Updates automatically")
        embed.set_thumbnail(
            url=bot.user.display_avatar.url if bot.user else None)

        return embed

    except Exception as e:
        print(f"Error creating leaderboard embed: {e}")
        # Return error embed
        embed = discord.Embed(
            title="🏆 Vouch Leaderboard",
            description="Error loading leaderboard. Please try again later.",
            color=config["colors"]["error"])
        return embed


async def refresh_leaderboard_panels():
    """Refresh all active leaderboard panels"""
    global active_leaderboard_panels

    valid_panels = []
    for panel_info in active_leaderboard_panels:
        try:
            message = panel_info["message"]

            # Create updated leaderboard embed
            embed = await create_leaderboard_embed()

            # Update the message
            await message.edit(embed=embed)
            valid_panels.append(panel_info)

        except discord.errors.NotFound:
            # Message was deleted
            print(f"Leaderboard panel message was deleted")
        except Exception as e:
            print(f"Error refreshing leaderboard panel: {e}")

    # Update the active panels list
    active_leaderboard_panels = valid_panels


async def auto_send_leaderboard_panels():
    """Automatically send leaderboard panels to designated channel on bot startup"""
    try:
        LEADERBOARD_CHANNEL_ID = 1416491068567978054

        # Get the channel
        channel = bot.get_channel(LEADERBOARD_CHANNEL_ID)
        if not channel:
            try:
                channel = await bot.fetch_channel(LEADERBOARD_CHANNEL_ID)
            except discord.errors.NotFound:
                print(
                    f"Leaderboard channel {LEADERBOARD_CHANNEL_ID} not found")
                return
            except discord.errors.Forbidden:
                print(
                    f"No access to leaderboard channel {LEADERBOARD_CHANNEL_ID}"
                )
                return

        # Delete old leaderboard messages by sweeping channel history
        try:
            deleted_count = 0
            async for message in channel.history(limit=50):
                # Check if its our bots message with the leaderboard title
                if (message.author == bot.user and len(message.embeds) > 0
                        and message.embeds[0].title
                        and "Vouch Leaderboard" in message.embeds[0].title):
                    await message.delete()
                    deleted_count += 1
                    print(
                        f"Deleted old leaderboard panel message {message.id}")

            if deleted_count == 0:
                print(
                    f"No old leaderboard panel messages found in channel {LEADERBOARD_CHANNEL_ID}"
                )

        except discord.errors.Forbidden:
            print(
                f"No permission to delete messages in leaderboard channel {LEADERBOARD_CHANNEL_ID}"
            )
        except Exception as e:
            print(f"Error deleting old leaderboard panel messages: {e}")

        # Create and send new leaderboard
        embed = await create_leaderboard_embed()
        message = await channel.send(embed=embed)

        # Store panel info for future refreshing
        active_leaderboard_panels.append({
            "message": message,
            "channel_id": LEADERBOARD_CHANNEL_ID
        })

        print(
            f"Auto-sent leaderboard panel to channel {LEADERBOARD_CHANNEL_ID}")

    except Exception as e:
        print(f"Error in auto_send_leaderboard_panels: {e}")


# Duration parser function
def parse_duration(duration_str: str) -> tuple[int, str]:
    """
    Parse duration string like '1m', '1h', '1d', '1mo', '1y' and convert to seconds
    Returns tuple of (seconds, original_format)
    Supports case-insensitive input with automatic whitespace trimming
    """
    import re

    # Store original format for display (before cleaning)
    original_format = duration_str.strip()

    # Clean the input - strip whitespace and convert to lowercase
    duration_str = duration_str.strip().lower()

    # Match pattern: number followed by unit (m, h, d, mo, y)
    # Note: 'mo' must be checked before 'm' to avoid conflicts
    match = re.match(r'^(\d+(?:\.\d+)?)(mo|m|h|d|y)$', duration_str)
    if not match:
        raise ValueError(
            "Invalid duration format. Use format like '1m', '1h', '1d', '1mo', '1y' (case-insensitive)"
        )

    value = float(match.group(1))
    unit = match.group(2)

    # Validate value is positive
    if value <= 0:
        raise ValueError("Duration must be greater than 0")

    # Convert to seconds
    if unit == 'm':  # minutes
        seconds = value * 60
    elif unit == 'h':  # hours
        seconds = value * 60 * 60
    elif unit == 'd':  # days
        seconds = value * 24 * 60 * 60
    elif unit == 'mo':  # months (using 30 days for predictability)
        seconds = value * 30 * 24 * 60 * 60
    elif unit == 'y':  # years (using 365 days for predictability)
        seconds = value * 365 * 24 * 60 * 60
    else:
        raise ValueError(
            "Invalid unit. Use 'm' (minutes), 'h' (hours), 'd' (days), 'mo' (months), or 'y' (years)"
        )

    # Set reasonable maximum limits (5 years in seconds)
    max_seconds = 5 * 365 * 24 * 60 * 60  # 5 years in seconds
    if seconds > max_seconds:
        raise ValueError(
            f"Duration too long. Maximum allowed is 5 years")

    return int(seconds), original_format


# Premium Key System Commands
@tree.command(
    name="generate_key",
    description=
    "Generate a premium key with specified duration (e.g., 1s, 40m, 1d, 1y)",
    guild=discord.Object(id=config["guild-id"]))
async def generate_premium_key(interaction: discord.Interaction,
                               duration: str):
    """Generate a premium key with specified duration (e.g., 1s, 40m, 1d, 1y)"""

    # Check admin permissions
    val = await checkPermission(interaction, admin_check=True)
    if not val:
        return

    # Parse duration string
    try:
        days, original_format = parse_duration(duration)
    except ValueError as e:
        error_embed = discord.Embed(
            title="❌ Invalid Duration Format",
            description=
            f"**Error:** {str(e)}\n\n**Examples:**\n• `1m` = 1 minute\n• `1h` = 1 hour\n• `1d` = 1 day\n• `1mo` = 1 month\n• `1y` = 1 year",
            color=config['colors']['error'])
        return await interaction.response.send_message(embed=error_embed,
                                                       ephemeral=True)

    # Additional validation is handled by parse_duration function
    # This check is redundant but kept for extra safety
    max_days = 5 * 365  # 5 years
    if days <= 0 or days > max_days:
        error_embed = discord.Embed(
            title="❌ Invalid Duration",
            description=
            f"Duration must be between 1 minute and 5 years ({max_days} days).\n\n**Examples:**\n• `1m` = 1 minute\n• `1h` = 1 hour\n• `1d` = 1 day\n• `1mo` = 1 month\n• `1y` = 1 year",
            color=config['colors']['error'])
        return await interaction.response.send_message(embed=error_embed,
                                                       ephemeral=True)

    await interaction.response.defer(ephemeral=True)

    # Create the key (round days to integer for database)
    key_code = await database.create_premium_key(int(round(days)),
                                                 str(interaction.user.id))

    # Create success embed
    embed = discord.Embed(
        title="🔑 Premium Key Generated",
        description=
        f"**Key:** `{key_code}`\n**Duration:** {original_format} ({int(round(days))} days)\n\n⚠️ **Important:** Save this key somewhere safe! It will only be shown once.",
        color=config['colors']['success'])
    embed.add_field(
        name="📋 How to use",
        value=
        "Share this key with users who can redeem it using `/activate_key`",
        inline=False)
    embed.set_footer(text=config['messages']['footer-msg'],
                     icon_url=get_user_pfp(interaction.user))

    await interaction.followup.send(embed=embed, ephemeral=True)


@tree.command(name="activate_key",
              description="Activate a premium key to get premium access",
              guild=discord.Object(id=config["guild-id"]))
async def activate_premium_key(interaction: discord.Interaction, key: str):
    """Activate a premium key"""

    val = await checkPermission(interaction)
    if not val:
        return

    # Add user to database if not exists
    await database.addUser(str(interaction.user.id))

    await interaction.response.defer(ephemeral=True)

    # Try to activate the key
    result = await database.activate_premium_key(key.strip(),
                                                 str(interaction.user.id))

    if not result["success"]:
        error_embed = discord.Embed(
            title="❌ Key Activation Failed",
            description=
            f"**Error:** {result['error']}\n\nPlease check your key and try again.",
            color=config['colors']['error'])
        error_embed.set_footer(text=config['messages']['footer-msg'],
                               icon_url=get_user_pfp(interaction.user))
        return await interaction.followup.send(embed=error_embed,
                                               ephemeral=True)

    # Success! Key was activated - now assign the premium Discord role
    PREMIUM_ROLE_ID = 1414875170287652935
    try:
        guild = interaction.guild
        premium_role = guild.get_role(PREMIUM_ROLE_ID)
        member = guild.get_member(interaction.user.id)

        if premium_role and member and premium_role not in member.roles:
            await member.add_roles(
                premium_role,
                reason=f"Premium key activated - {result['duration_seconds']} seconds"
            )
            role_status = "✅ Premium role assigned!"
        elif premium_role in member.roles:
            role_status = "✅ Premium role already assigned!"
        else:
            role_status = "⚠️ Could not assign role (contact admin)"
    except Exception as e:
        print(f"Error assigning premium role: {e}")
        role_status = "⚠️ Role assignment failed (contact admin)"

    # Format duration for display
    def format_duration(seconds):
        if seconds < 60:
            return f"{seconds} seconds"
        elif seconds < 3600:
            return f"{seconds // 60} minutes"
        elif seconds < 86400:
            return f"{seconds // 3600} hours"
        elif seconds < 2592000:  # 30 days
            return f"{seconds // 86400} days"
        elif seconds < 31536000:  # 365 days
            return f"{seconds // 2592000} months"
        else:
            return f"{seconds // 31536000} years"

    formatted_duration = format_duration(result['duration_seconds'])

    success_embed = discord.Embed(
        title="🎉 Premium Activated!",
        description=
        f"**Congratulations!** Your premium key has been activated successfully.\n\n⏰ **Duration:** {formatted_duration}\n📅 **Expires:** <t:{result['expires_at']}:F>\n{role_status}\n\n💎 You now have access to premium account generation!",
        color=config['colors']['success'])
    success_embed.set_footer(text=config['messages']['footer-msg'],
                             icon_url=get_user_pfp(interaction.user))

    await interaction.followup.send(embed=success_embed, ephemeral=True)


@tree.command(name="status",
              description="Check your premium status and time remaining",
              guild=discord.Object(id=config["guild-id"]))
async def check_premium_status(interaction: discord.Interaction):
    """Check user's premium status"""

    val = await checkPermission(interaction)
    if not val:
        return

    # Add user to database if not exists
    await database.addUser(str(interaction.user.id))

    await interaction.response.defer(ephemeral=True)

    # Get premium status
    status = await database.get_user_premium_status(str(interaction.user.id))

    if not status["has_premium"]:
        # No premium
        embed = discord.Embed(
            title="📊 Your Status",
            description=
            "🆓 **Free User**\n\nYou currently don't have premium access.\n\n💡 Get a premium key from an admin and use `/activate_key` to upgrade!",
            color=config['colors']['error'])
    else:
        # Has premium
        time_left = status["time_left"]
        days = int(time_left // (24 * 60 * 60))
        hours = int((time_left % (24 * 60 * 60)) // (60 * 60))
        minutes = int((time_left % (60 * 60)) // 60)

        time_display = []
        if days > 0:
            time_display.append(f"{days} days")
        if hours > 0:
            time_display.append(f"{hours} hours")
        if minutes > 0:
            time_display.append(f"{minutes} minutes")

        time_str = ", ".join(
            time_display) if time_display else "Less than 1 minute"

        embed = discord.Embed(
            title="📊 Your Status",
            description=
            f"💎 **Premium User**\n\n⏰ **Time Remaining:** {time_str}\n📅 **Expires:** <t:{int(status['expires_at'])}:F>\n\n🎮 You have access to premium account generation!",
            color=config['colors']['success'])

    embed.set_footer(text=config['messages']['footer-msg'],
                     icon_url=get_user_pfp(interaction.user))
    await interaction.followup.send(embed=embed, ephemeral=True)


bot.run(DISCORD_TOKEN)
