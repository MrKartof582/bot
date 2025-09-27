"""
File-based stock management system
Handles account storage and retrieval from .txt files in the Stock folder
"""

import os
import random
import re
import asyncio
import tempfile
from typing import List, Tuple, Union

# Global locks for per-service concurrency control
_service_locks = {}
_locks_lock = asyncio.Lock()

# Service name validation pattern - only allow alphanumeric and underscores
SERVICE_NAME_PATTERN = re.compile(r'^[a-z0-9_]+$')


def _sanitize_service_name(service_name: str) -> str:
    """
    Sanitize service name to prevent path traversal attacks.
    Only allows alphanumeric characters and underscores.
    """
    if not service_name:
        raise ValueError("Service name cannot be empty")
    
    # Convert to lowercase and validate
    clean_name = service_name.lower().strip()
    
    if not SERVICE_NAME_PATTERN.match(clean_name):
        raise ValueError(f"Invalid service name: {service_name}. Only alphanumeric characters and underscores are allowed.")
    
    # Additional safety checks
    if '..' in clean_name or '/' in clean_name or '\\' in clean_name:
        raise ValueError(f"Service name contains invalid path characters: {service_name}")
    
    return clean_name


async def _get_service_lock(service_name: str) -> asyncio.Lock:
    """Get or create a lock for the specified service"""
    sanitized_name = _sanitize_service_name(service_name)
    
    async with _locks_lock:
        if sanitized_name not in _service_locks:
            _service_locks[sanitized_name] = asyncio.Lock()
        return _service_locks[sanitized_name]


async def _atomic_write_file(file_path: str, content: str) -> None:
    """
    Atomically write content to a file using a temporary file and os.replace.
    This prevents file corruption if the operation is interrupted.
    """
    directory = os.path.dirname(file_path)
    if not os.path.exists(directory):
        os.makedirs(directory, exist_ok=True)
    
    # Create temporary file in the same directory
    with tempfile.NamedTemporaryFile(
        mode='w', 
        encoding='utf-8', 
        dir=directory, 
        delete=False,
        prefix='.tmp_stock_',
        suffix='.txt'
    ) as temp_file:
        temp_file.write(content)
        temp_file.flush()
        os.fsync(temp_file.fileno())  # Ensure data is written to disk
        temp_path = temp_file.name
    
    # Atomically replace the original file
    os.replace(temp_path, file_path)


def _get_stock_file_path(service_name: str) -> str:
    """Get the safe file path for a service"""
    sanitized_name = _sanitize_service_name(service_name)
    return os.path.join("Stock", f"{sanitized_name}.txt")


def ensure_stock_folder():
    """Ensure Stock folder exists"""
    if not os.path.exists("Stock"):
        os.makedirs("Stock")


async def getServices():
    """Get all available services from .txt files in Stock folder"""
    services = []
    stock_folder = "Stock"
    
    if not os.path.exists(stock_folder):
        return services
    
    for filename in os.listdir(stock_folder):
        if filename.endswith('.txt') and not filename.startswith('.tmp_'):
            # Remove .txt extension to get service name
            service_name = filename[:-4]
            # Validate the service name from file
            try:
                _sanitize_service_name(service_name)
                services.append(service_name)
            except ValueError:
                # Skip invalid service names found in directory
                continue
    
    return services


async def deleteService(service_name):
    """Delete a service by removing its .txt file"""
    try:
        file_path = _get_stock_file_path(service_name)
        lock = await _get_service_lock(service_name)
        
        async with lock:
            if os.path.exists(file_path):
                os.remove(file_path)
                return True
            return False
    except ValueError as e:
        print(f"Invalid service name for deletion: {e}")
        return False


async def getAccount(service_name):
    """Get a random account from .txt file and remove it"""
    try:
        file_path = _get_stock_file_path(service_name)
        lock = await _get_service_lock(service_name)
        
        async with lock:
            if not os.path.exists(file_path):
                return False, None
            
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                
                # Filter out empty lines and comments
                accounts = [line.strip() for line in lines if line.strip() and not line.strip().startswith('#')]
                
                if not accounts:
                    return False, None
                
                # Get random account
                selected_account = random.choice(accounts)
                
                # Remove the selected account from the list
                accounts.remove(selected_account)
                
                # Prepare file content
                sanitized_name = _sanitize_service_name(service_name)
                content = f"# This file contains free {sanitized_name.replace('_', ' ').title()} accounts\n"
                content += "# Each line should contain one account in the format: email:password\n"
                content += "# Example:\n"
                content += "# example@email.com:password123\n"
                content += "# user@domain.com:mypass456\n\n"
                
                # Add remaining accounts
                for account in accounts:
                    content += f"{account}\n"
                
                # Atomically write the updated file
                await _atomic_write_file(file_path, content)
                
                return True, selected_account.strip()
            
            except Exception as e:
                print(f"Error getting account from {file_path}: {e}")
                return False, None
                
    except ValueError as e:
        print(f"Invalid service name: {e}")
        return False, None


async def getMultipleAccounts(service_name: str, amount: int):
    """Get multiple random accounts from .txt file and remove them"""
    try:
        file_path = _get_stock_file_path(service_name)
        lock = await _get_service_lock(service_name)
        
        async with lock:
            if not os.path.exists(file_path):
                return False, None
            
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                
                # Filter out empty lines and comments
                accounts = [line.strip() for line in lines if line.strip() and not line.strip().startswith('#')]
                
                if not accounts:
                    return False, None
                
                # Get the requested amount of random accounts (or all if less available)
                amount = min(amount, len(accounts))
                selected_accounts = random.sample(accounts, amount)
                
                # Remove selected accounts from the list
                for account in selected_accounts:
                    accounts.remove(account)
                
                # Prepare file content
                sanitized_name = _sanitize_service_name(service_name)
                content = f"# This file contains free {sanitized_name.replace('_', ' ').title()} accounts\n"
                content += "# Each line should contain one account in the format: email:password\n"
                content += "# Example:\n"
                content += "# example@email.com:password123\n"
                content += "# user@domain.com:mypass456\n\n"
                
                # Add remaining accounts
                for account in accounts:
                    content += f"{account}\n"
                
                # Atomically write the updated file
                await _atomic_write_file(file_path, content)
                
                return True, [account.strip() for account in selected_accounts]
            
            except Exception as e:
                print(f"Error getting multiple accounts from {file_path}: {e}")
                return False, None
                
    except ValueError as e:
        print(f"Invalid service name: {e}")
        return False, None


async def addStock(service_name, stock, remove_capture):
    """Add stock accounts to .txt file, avoiding duplicates"""
    try:
        ensure_stock_folder()
        file_path = _get_stock_file_path(service_name)
        lock = await _get_service_lock(service_name)
        
        async with lock:
            # Read existing accounts
            existing_combos_set = set()
            if os.path.exists(file_path):
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        lines = f.readlines()
                    existing_combos_set = {line.strip() for line in lines if line.strip() and not line.strip().startswith('#')}
                except Exception as e:
                    print(f"Error reading existing accounts from {file_path}: {e}")
            
            added_accounts = []
            duplicate_count = 0
            
            for account in stock:
                try:
                    # For Minecraft services, always preserve full capture information
                    sanitized_name = _sanitize_service_name(service_name)
                    if "minecraft" in sanitized_name:
                        combo = account.strip()  # Keep full capture for Minecraft
                    else:
                        combo = account.split("|")[0].strip() if remove_capture and "|" in account else account.strip()
                except Exception:
                    combo = account.strip()
                
                if combo in existing_combos_set:
                    duplicate_count += 1
                else:
                    added_accounts.append(combo)
                    existing_combos_set.add(combo)
            
            if added_accounts:
                try:
                    # Prepare file content
                    sanitized_name = _sanitize_service_name(service_name)
                    content = f"# This file contains free {sanitized_name.replace('_', ' ').title()} accounts\n"
                    content += "# Each line should contain one account in the format: email:password\n"
                    content += "# Example:\n"
                    content += "# example@email.com:password123\n"
                    content += "# user@domain.com:mypass456\n\n"
                    
                    # Add all accounts (existing + new)
                    for combo in existing_combos_set:
                        content += f"{combo}\n"
                    
                    # Atomically write all accounts to file
                    await _atomic_write_file(file_path, content)
                    
                except Exception as e:
                    print(f"Error writing accounts to {file_path}: {e}")
                    return 0, duplicate_count
            
            return len(added_accounts), duplicate_count
            
    except ValueError as e:
        print(f"Invalid service name: {e}")
        return 0, 0


async def getStock(service_list):
    """Get stock count for each service from .txt files"""
    stock = []
    
    for service in service_list:
        try:
            file_path = _get_stock_file_path(service)
            count = 0
            
            if os.path.exists(file_path):
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        lines = f.readlines()
                    # Count non-empty lines that are not comments
                    count = len([line for line in lines if line.strip() and not line.strip().startswith('#')])
                except Exception as e:
                    print(f"Error reading stock from {file_path}: {e}")
                    count = 0
            
            stock.append(f"{service}: {count}")
            
        except ValueError as e:
            print(f"Invalid service name '{service}': {e}")
            stock.append(f"{service}: ERROR")
    
    return stock