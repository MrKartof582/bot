#!/usr/bin/env python3
"""
Simple database migration script to add new vouching columns.
Run this once to update existing databases with the new vouching fields.
"""

import sqlite3
import os

def migrate_database():
    """Add new vouching columns to existing database if they don't exist"""
    db_path = "database.db"
    
    if not os.path.exists(db_path):
        print("Database file not found. New database will be created with all columns.")
        return
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Check if new columns exist
    cursor.execute("PRAGMA table_info(users)")
    columns = [column[1] for column in cursor.fetchall()]
    
    # Add missing columns
    new_columns = {
        'temp_blacklist_until': 'INTEGER',
        'vouch_deadline': 'INTEGER', 
        'needs_to_vouch': 'BOOLEAN DEFAULT 0'
    }
    
    for column_name, column_type in new_columns.items():
        if column_name not in columns:
            try:
                cursor.execute(f"ALTER TABLE users ADD COLUMN {column_name} {column_type}")
                print(f"Added column: {column_name}")
            except sqlite3.Error as e:
                print(f"Error adding column {column_name}: {e}")
    
    conn.commit()
    conn.close()
    print("Database migration completed.")

if __name__ == "__main__":
    migrate_database()