"""
Database package - SQLite setup and management
"""
from .setup_db import (
    get_db_connection,
    get_schema_description,
    init_database,
    get_table_stats,
    DB_PATH
)

__all__ = [
    'get_db_connection',
    'get_schema_description', 
    'init_database',
    'get_table_stats',
    'DB_PATH'
]
