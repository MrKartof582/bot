import asyncio
import time
from src.database import Session, User, addUser
from sqlalchemy.future import select

# Vouching system functions
async def set_user_vouch_requirement(user_id: str, vouch_deadline: int, service_name: str = None):
    """Set that a user needs to vouch by a certain deadline"""
    async with Session() as session:
        user = (await session.execute(select(User).filter_by(user_id=user_id))).scalars().first()
        if not user:
            await addUser(user_id)
            user = (await session.execute(select(User).filter_by(user_id=user_id))).scalars().first()
        
        user.needs_to_vouch = True
        user.vouch_deadline = vouch_deadline
        user.vouch_service = service_name
        await session.commit()

async def clear_vouch_requirement(user_id: str):
    """Clear vouch requirement after user vouches"""
    async with Session() as session:
        user = (await session.execute(select(User).filter_by(user_id=user_id))).scalars().first()
        if user:
            user.needs_to_vouch = False
            user.vouch_deadline = None
            user.vouch_service = None
            await session.commit()

async def set_temp_blacklist(user_id: str, blacklist_until: int):
    """Temporarily blacklist a user until a timestamp"""
    async with Session() as session:
        user = (await session.execute(select(User).filter_by(user_id=user_id))).scalars().first()
        if not user:
            await addUser(user_id)
            user = (await session.execute(select(User).filter_by(user_id=user_id))).scalars().first()
        
        user.temp_blacklist_until = blacklist_until
        user.needs_to_vouch = False
        user.vouch_deadline = None
        user.vouch_service = None
        await session.commit()

async def is_temp_blacklisted(user_id: str):
    """Check if user is currently temporarily blacklisted"""
    async with Session() as session:
        user = (await session.execute(select(User).filter_by(user_id=user_id))).scalars().first()
        if user and user.temp_blacklist_until:
            current_time = int(time.time())
            if current_time < user.temp_blacklist_until:
                return True
            else:
                # Clear expired temp blacklist
                user.temp_blacklist_until = None
                await session.commit()
        return False

async def get_blacklist_time_remaining(user_id: str):
    """Get remaining blacklist time in seconds, returns None if not blacklisted"""
    async with Session() as session:
        user = (await session.execute(select(User).filter_by(user_id=user_id))).scalars().first()
        if user and user.temp_blacklist_until:
            current_time = int(time.time())
            if current_time < user.temp_blacklist_until:
                return user.temp_blacklist_until - current_time
            else:
                # Clear expired temp blacklist
                user.temp_blacklist_until = None
                await session.commit()
        return None

async def get_user_vouch_status(user_id: str):
    """Get user's vouch status"""
    async with Session() as session:
        user = (await session.execute(select(User).filter_by(user_id=user_id))).scalars().first()
        if user:
            return {
                'needs_to_vouch': user.needs_to_vouch,
                'vouch_deadline': user.vouch_deadline,
                'temp_blacklist_until': user.temp_blacklist_until,
                'vouch_service': user.vouch_service
            }
        return None

# Active vouch timers (user_id -> task)
active_vouch_timers = {}

async def start_vouching_system(user_id: str, service_name: str):
    """Start the vouching timer system for a user"""
    # Cancel any existing timer for this user
    if user_id in active_vouch_timers:
        active_vouch_timers[user_id].cancel()
    
    # Create timer task
    task = asyncio.create_task(vouching_timer(user_id, service_name))
    active_vouch_timers[user_id] = task

async def vouching_timer(user_id: str, service_name: str):
    """Handle the vouching timer logic"""
    try:
        # Wait 15 seconds after account generation
        await asyncio.sleep(15)
        
        # Set vouch requirement (10 minutes from now)
        current_time = int(time.time())
        vouch_deadline = current_time + (10 * 60)  # 10 minutes
        await set_user_vouch_requirement(user_id, vouch_deadline, service_name)
        
        # Send reminder message
        await send_vouch_reminder(user_id)
        
        # Wait for the 10-minute deadline
        await asyncio.sleep(10 * 60)  # 10 minutes
        
        # Check if user still needs to vouch
        status = await get_user_vouch_status(user_id)
        if status and status['needs_to_vouch']:
            # User failed to vouch - this is now handled by the optional system
            # No longer blacklisting users as vouching is optional
            print(f"User {user_id} didn't vouch in time, but vouching is now optional")
        
        # Clean up timer
        if user_id in active_vouch_timers:
            del active_vouch_timers[user_id]
            
    except asyncio.CancelledError:
        # Timer was cancelled (user vouched in time)
        if user_id in active_vouch_timers:
            del active_vouch_timers[user_id]

async def handle_vouch_message(user_id: str, message):
    """Handle when user sends vouch message - now optional leaderboard system"""
    import discord
    from src import database
    
    try:
        # First, check if user has generated any accounts
        user = await database.getUser(user_id)
        if not user:
            # Add user to database if they don't exist
            user = await database.addUser(user_id)
        
        # Check if user has generated at least one account (free or premium)
        if (user.amount_genned or 0) == 0 and (user.prem_amount_genned or 0) == 0:
            # User hasn't generated any accounts, reject their vouch
            try:
                dm_embed = discord.Embed(
                    title="❌ Vouch Not Counted",
                    description="**You need to generate at least one account before you can vouch!**\n\nGenerate an account first, then come back to vouch and join the leaderboard! 🏆",
                    color=0xff0000
                )
                dm_channel = await message.author.create_dm()
                await dm_channel.send(embed=dm_embed)
            except Exception as e:
                print(f"Error sending vouch rejection message: {e}")
            return
        
        # User has generated accounts, proceed with vouching
        new_vouch_count = await database.increment_vouch_count(user_id)
        
        # Log the successful vouch
        try:
            if send_gen_log:
                import asyncio
                asyncio.create_task(send_gen_log("vouch_success", message.author, f"Vouch #{new_vouch_count}"))
        except Exception as e:
            print(f"Error logging vouch success: {e}")
        
        # Send confirmation to DM
        try:
            dm_embed = discord.Embed(
                title="🏆 Vouch Added to Leaderboard!",
                description=f"Thank you for vouching! 🎉\n\n**Your total vouches:** {new_vouch_count}\n\nYou've been added to our community leaderboard! Keep vouching to climb higher! 📈",
                color=0x00ff00
            )
            dm_channel = await message.author.create_dm()
            await dm_channel.send(embed=dm_embed)
        except Exception as e:
            print(f"Error sending vouch confirmation: {e}")
        
        # Refresh leaderboard panels
        if refresh_leaderboard_panels:
            import asyncio
            asyncio.create_task(refresh_leaderboard_panels())
            
    except Exception as e:
        print(f"Error handling vouch message: {e}")

# These functions will be injected from main.py
send_gen_log = None
refresh_leaderboard_panels = None