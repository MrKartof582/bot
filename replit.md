# Account Generator Bot - Discord Bot

## Overview
This is a Discord bot for managing and distributing account credentials through a database. The bot provides commands for users to generate accounts and administrators to manage stock, subscriptions, and user permissions.

## Project Architecture
- **Language**: Python 3.11
- **Framework**: discord.py 2.4.0
- **Database**: SQLite with SQLAlchemy ORM (async)
- **Dependencies**: 
  - discord.py - Discord API wrapper
  - SQLAlchemy - Database ORM
  - aiosqlite - Async SQLite driver

## Key Features
- Account generation with free/premium tiers
- User subscription management
- Cooldown system for commands
- Admin controls for stock management
- Blacklist functionality
- Database-driven persistence

## File Structure
- `main.py` - Main bot file with Discord commands
- `src/database.py` - Database models and operations
- `src/utils.py` - Utility functions
- `config.json` - Configuration file (needs Discord bot token)

## Setup Requirements
1. Discord Bot Token - Required for bot to connect to Discord
2. Guild ID - Discord server where bot will operate
3. Channel IDs - Channels where gen commands can be used
4. Role IDs - Admin roles and user permission roles

## Current State
- Python 3.11 installed with all dependencies
- Project structure organized
- Ready for configuration and deployment

## Recent Changes
- 2024-12-19: Initial setup completed, dependencies installed
- Project imported from GitHub repository
- Environment configured for Replit deployment
- 2025-09-12: Enhanced Discord bot with dynamic panel system and vouching features:
  - Removed non-working $purge command
  - Implemented dynamic panel system that auto-generates buttons based on available services
  - Added comprehensive vouching system with 15-second delay, 20-minute vouch window
  - Added temporary blacklisting (60 minutes) for users who fail to vouch
  - Added database migration for new vouching fields
  - Integrated vouch monitoring in channel 1414875343772450918
  - Added automatic restock notifications to channel 1416158802356600883 with role ping 1416158085839589456
  - Added /delete-service command for complete service removal from the bot
- 2025-09-13: Transformed vouching system from mandatory to optional leaderboard-based:
  - **MAJOR CHANGE**: Removed mandatory vouching requirements from account generation
  - Replaced punitive vouching system with positive incentive-based leaderboard
  - Added vouch_count tracking to user database with migration
  - Created /send-leaderboard command for admins to deploy leaderboard panels
  - Implemented auto-refresh leaderboard functionality with designated channel support (1416491068567978054)
  - Updated vouch handler to increment leaderboard scores instead of clearing requirements
  - Removed temporary blacklisting and vouch timer penalties
  - Account generation now includes optional vouch invitation instead of mandatory requirements
  - Leaderboard displays top 10 users with trophy emojis and encourages community participation
- 2025-09-13: Added comprehensive welcome system:
  - Implemented automatic welcome messages for new members
  - Auto-assign member role (1414875174657855588) on server join
  - Fancy welcome embeds with user profile pictures and server stats
  - Welcome messages sent to dedicated channel (1414875280602038272)
  - Professional greeting system with member mentions and timestamps
- 2025-09-18: Fixed critical bot functionality issues:
  - Fixed Show Voters button in legit panel with improved user fetching and error handling
  - Enhanced stock panel auto-deletion and recreation on bot restart
  - Fixed /stock command to scan Stock folder directly instead of relying on serviceList
  - All stock files in Stock folder now properly displayed by /stock command
- 2025-09-19: Major permission and tracking improvements:
  - **SECURITY FIX**: Premium generation now strictly limited to role ID 1414875170287652935 only
  - Project successfully configured for Replit environment
- 2025-09-22: Complete removal of invite tracking system:
  - **SYSTEM CLEANUP**: Removed entire invite tracking system as requested
  - Removed /invite, /reset-invites, and /invited commands
  - Removed invite_count database column and related functions
  - Removed invite cache system from auto-roles functionality
  - Cleaned up invite-related event handlers and global variables
  - Bot now runs without any invite tracking dependencies
- 2025-09-22: Added admin /say command:
  - **NEW FEATURE**: Implemented /say command for admins to send messages through the bot
  - Admin-only permissions with proper security checks
  - Message validation (empty message and 2000 character limit checks)
  - Mention suppression to prevent @everyone/@here/@role abuse
  - Consistent error handling following established codebase patterns
- 2025-09-24: Premium Key System Implementation:
  - **NEW FEATURE**: Comprehensive premium key system for time-limited premium access
  - Added PremiumKey database table with tracking fields (key_code, duration_days, is_used, created_by, redeemed_by, timestamps)
  - Implemented /generate_key command (admin-only) with duration parameter (1-365 days)
  - Created /activate_key command for users to redeem premium keys
  - Added /status command to check remaining premium time
  - Atomic key redemption system prevents race conditions during concurrent activations
  - Full integration with existing subscription system and premium role management
  - Secure ephemeral key display and proper admin permission enforcement
  - **ENHANCEMENT**: Enhanced /generate_key command with flexible duration formats:
    - Support for time unit formats: "1s" (seconds), "40m" (minutes), "1d" (days), "1y" (years)
    - Case-insensitive input with automatic whitespace trimming
    - Comprehensive validation (positive values, maximum 5 years)
    - Improved error messages with examples
    - Original input format preserved in success messages
- 2025-09-25: Premium Role Management System:
  - **ROLE INTEGRATION**: Complete Discord role integration with premium key system
  - /activate_key command now automatically assigns premium Discord role (ID: 1414875170287652935)
  - Implemented premium_role_cleanup_task() background system running every 5 minutes
  - Automatic role removal for users with expired subscriptions
  - DM notifications sent to users when premium role is removed
  - Background task prevents duplicate starts and includes comprehensive error handling
  - System successfully tested - logs show 7 users with expired subscriptions had roles automatically removed
  - Full integration ensures Discord roles stay synchronized with database subscription status

## User Preferences
- None set yet

## Notes
- This is a Discord bot application (not a web frontend)
- Runs as a persistent service when deployed
- Uses SQLite database for local storage