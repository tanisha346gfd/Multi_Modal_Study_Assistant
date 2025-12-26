"""
Dataset Service - Handles uploaded CSV/Excel files for SQL Analytics
Stores datasets in memory and creates temporary SQLite tables
"""
import pandas as pd
import numpy as np
import sqlite3
import io
import re
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, asdict
from pathlib import Path
from datetime import datetime

# In-memory storage for uploaded datasets
_uploaded_datasets: Dict[str, pd.DataFrame] = {}
_dataset_info: Dict[str, Any] = {}
_schema_metadata: Dict[str, Any] = {}

# In-memory SQLite database connection (singleton)
_memory_db_connection: Optional[sqlite3.Connection] = None
_current_table_name: str = "uploaded_data"


def _convert_to_native(obj):
    """
    Recursively convert numpy types to native Python types for JSON serialization.
    """
    if isinstance(obj, dict):
        return {k: _convert_to_native(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_convert_to_native(item) for item in obj]
    elif isinstance(obj, (np.bool_,)):
        return bool(obj)
    elif isinstance(obj, (np.integer,)):
        return int(obj)
    elif isinstance(obj, (np.floating,)):
        return float(obj) if not np.isnan(obj) else None
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif pd.isna(obj):
        return None
    else:
        return obj


@dataclass
class ColumnMetadata:
    """Detailed metadata for a single column"""
    name: str
    original_name: str
    sql_type: str
    pandas_dtype: str
    category: str  # 'numeric', 'date', 'text', 'boolean', 'id'
    nullable: bool
    unique_count: int
    null_count: int
    sample_values: list
    min_value: Any = None
    max_value: Any = None
    mean_value: Any = None
    is_primary_key_candidate: bool = False
    is_foreign_key_candidate: bool = False
    date_format: str = None


@dataclass 
class SchemaMetadata:
    """Complete schema metadata for a dataset"""
    filename: str
    table_name: str
    row_count: int
    column_count: int
    columns: List[ColumnMetadata]
    numeric_columns: List[str]
    date_columns: List[str]
    text_columns: List[str]
    id_columns: List[str]
    schema_summary: str
    llm_schema_prompt: str
    

def get_uploaded_dataset() -> Optional[pd.DataFrame]:
    """Get the currently uploaded dataset"""
    return _uploaded_datasets.get("current")


def get_dataset_info() -> Optional[dict]:
    """Get info about the currently uploaded dataset"""
    return _dataset_info.get("current")


def get_schema_metadata() -> Optional[dict]:
    """Get detailed schema metadata for the SQL generation agent"""
    return _schema_metadata.get("current")


def has_dataset() -> bool:
    """Check if a dataset is currently uploaded"""
    return "current" in _uploaded_datasets and _uploaded_datasets["current"] is not None


def clear_dataset():
    """Clear the current dataset and close in-memory database"""
    global _memory_db_connection, _current_table_name
    
    _uploaded_datasets.pop("current", None)
    _dataset_info.pop("current", None)
    _schema_metadata.pop("current", None)
    
    # Close in-memory database connection
    if _memory_db_connection is not None:
        try:
            _memory_db_connection.close()
        except:
            pass
        _memory_db_connection = None
    
    _current_table_name = "uploaded_data"


def _derive_table_name(filename: str) -> str:
    """
    Derive a valid SQL table name from the uploaded filename.
    
    Args:
        filename: Original filename (e.g., "Sales Data 2024.csv")
    
    Returns:
        Clean SQL-safe table name (e.g., "sales_data_2024")
    """
    # Remove file extension
    name = Path(filename).stem
    
    # Convert to lowercase and replace spaces/special chars with underscores
    name = name.lower()
    name = re.sub(r'[^a-z0-9_]', '_', name)
    
    # Remove consecutive underscores
    name = re.sub(r'_+', '_', name)
    
    # Remove leading/trailing underscores
    name = name.strip('_')
    
    # Ensure it doesn't start with a number
    if name and name[0].isdigit():
        name = 'data_' + name
    
    # Default if empty
    if not name:
        name = 'uploaded_data'
    
    return name


def _detect_date_column(series: pd.Series) -> tuple[bool, str]:
    """
    Detect if a column contains date values and determine the format.
    Returns (is_date, format_string)
    """
    if pd.api.types.is_datetime64_any_dtype(series):
        return True, "datetime64"
    
    if series.dtype != 'object':
        return False, None
    
    # Sample non-null values
    sample = series.dropna().head(100)
    if len(sample) == 0:
        return False, None
    
    # Common date patterns
    date_patterns = [
        (r'^\d{4}-\d{2}-\d{2}$', '%Y-%m-%d'),
        (r'^\d{2}/\d{2}/\d{4}$', '%m/%d/%Y'),
        (r'^\d{2}-\d{2}-\d{4}$', '%m-%d-%Y'),
        (r'^\d{4}/\d{2}/\d{2}$', '%Y/%m/%d'),
        (r'^\d{2}\.\d{2}\.\d{4}$', '%d.%m.%Y'),
        (r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$', '%Y-%m-%d %H:%M:%S'),
        (r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}', '%Y-%m-%dT%H:%M:%S'),
    ]
    
    for pattern, fmt in date_patterns:
        matches = sample.astype(str).str.match(pattern).sum()
        if matches / len(sample) > 0.8:  # 80% match threshold
            return True, fmt
    
    return False, None


def _detect_id_column(col_name: str, series: pd.Series) -> bool:
    """Detect if a column is likely an ID column"""
    name_lower = col_name.lower()
    
    # Check name patterns
    id_patterns = ['id', '_id', 'key', 'code', 'number', 'no', 'num']
    if any(p in name_lower for p in id_patterns):
        # Verify it has high uniqueness
        if series.nunique() / len(series) > 0.9:
            return True
    
    return False


def _analyze_column(df: pd.DataFrame, col: str, original_col: str) -> ColumnMetadata:
    """Analyze a single column and extract metadata"""
    series = df[col]
    dtype = series.dtype
    
    # Basic stats
    null_count = series.isnull().sum()
    unique_count = series.nunique()
    nullable = null_count > 0
    
    # Determine category and SQL type
    is_date, date_format = _detect_date_column(series)
    is_id = _detect_id_column(col, series)
    
    if is_date:
        category = 'date'
        sql_type = 'DATE'
    elif pd.api.types.is_bool_dtype(dtype):
        category = 'boolean'
        sql_type = 'BOOLEAN'
    elif pd.api.types.is_integer_dtype(dtype):
        category = 'id' if is_id else 'numeric'
        sql_type = 'INTEGER'
    elif pd.api.types.is_float_dtype(dtype):
        category = 'numeric'
        sql_type = 'REAL'
    elif pd.api.types.is_numeric_dtype(dtype):
        category = 'numeric'
        sql_type = 'REAL'
    else:
        category = 'id' if is_id else 'text'
        sql_type = 'TEXT'
    
    # Sample values (non-null)
    sample_values = series.dropna().head(5).tolist()
    
    # Statistics for numeric columns
    min_val = max_val = mean_val = None
    if category == 'numeric':
        try:
            min_val = float(series.min()) if not pd.isna(series.min()) else None
            max_val = float(series.max()) if not pd.isna(series.max()) else None
            mean_val = round(float(series.mean()), 2) if not pd.isna(series.mean()) else None
        except:
            pass
    elif category == 'date' and is_date:
        try:
            if date_format and date_format != 'datetime64':
                parsed = pd.to_datetime(series, format=date_format, errors='coerce')
            else:
                parsed = pd.to_datetime(series, errors='coerce')
            min_val = str(parsed.min())[:10] if not pd.isna(parsed.min()) else None
            max_val = str(parsed.max())[:10] if not pd.isna(parsed.max()) else None
        except:
            pass
    
    # Primary/Foreign key candidates
    is_pk_candidate = unique_count == len(df) and not nullable
    is_fk_candidate = is_id and unique_count < len(df) * 0.5
    
    return ColumnMetadata(
        name=col,
        original_name=original_col,
        sql_type=sql_type,
        pandas_dtype=str(dtype),
        category=category,
        nullable=nullable,
        unique_count=unique_count,
        null_count=null_count,
        sample_values=sample_values,
        min_value=min_val,
        max_value=max_val,
        mean_value=mean_val,
        is_primary_key_candidate=is_pk_candidate,
        is_foreign_key_candidate=is_fk_candidate,
        date_format=date_format
    )


def _generate_schema_summary(columns: List[ColumnMetadata], row_count: int) -> str:
    """Generate a human-readable schema summary"""
    numeric = [c for c in columns if c.category == 'numeric']
    dates = [c for c in columns if c.category == 'date']
    texts = [c for c in columns if c.category == 'text']
    ids = [c for c in columns if c.category == 'id']
    
    summary = f"📊 Dataset Overview:\n"
    summary += f"• {row_count:,} rows × {len(columns)} columns\n\n"
    
    if numeric:
        summary += f"📈 Numeric Columns ({len(numeric)}):\n"
        for c in numeric:
            stats = f"range: {c.min_value} - {c.max_value}, avg: {c.mean_value}" if c.mean_value else ""
            summary += f"  • {c.name} ({c.sql_type}) {stats}\n"
        summary += "\n"
    
    if dates:
        summary += f"📅 Date Columns ({len(dates)}):\n"
        for c in dates:
            date_range = f"range: {c.min_value} to {c.max_value}" if c.min_value else ""
            summary += f"  • {c.name} {date_range}\n"
        summary += "\n"
    
    if texts:
        summary += f"📝 Text Columns ({len(texts)}):\n"
        for c in texts:
            samples = ", ".join(str(v)[:20] for v in c.sample_values[:3])
            summary += f"  • {c.name} ({c.unique_count} unique) e.g., {samples}\n"
        summary += "\n"
    
    if ids:
        summary += f"🔑 ID/Key Columns ({len(ids)}):\n"
        for c in ids:
            pk = " [Primary Key Candidate]" if c.is_primary_key_candidate else ""
            summary += f"  • {c.name}{pk}\n"
    
    return summary


def _generate_llm_schema_prompt(schema: 'SchemaMetadata') -> str:
    """Generate structured schema prompt for the SQL generation agent"""
    table_name = schema.table_name
    prompt = f"""
DATABASE SCHEMA FOR SQL GENERATION
==================================
Table: {table_name}
Source File: {schema.filename}
Total Rows: {schema.row_count:,}

COLUMNS:
"""
    for col in schema.columns:
        nullable_str = "NULL" if col.nullable else "NOT NULL"
        prompt += f"\n  {col.name} {col.sql_type} {nullable_str}"
        
        if col.category == 'numeric' and col.mean_value is not None:
            prompt += f"\n    → Numeric: min={col.min_value}, max={col.max_value}, avg={col.mean_value}"
        elif col.category == 'date':
            if col.min_value and col.max_value:
                prompt += f"\n    → Date range: {col.min_value} to {col.max_value}"
            if col.date_format:
                prompt += f" (format: {col.date_format})"
        elif col.category == 'text':
            samples = ", ".join(f"'{v}'" for v in col.sample_values[:3])
            prompt += f"\n    → Examples: {samples}"
        
        if col.is_primary_key_candidate:
            prompt += "\n    → [PRIMARY KEY CANDIDATE]"
    
    prompt += f"""

COLUMN CATEGORIES:
- Numeric columns for aggregations (SUM, AVG, COUNT): {', '.join(schema.numeric_columns) or 'None'}
- Date columns for filtering/grouping: {', '.join(schema.date_columns) or 'None'}
- Text columns for grouping/filtering: {', '.join(schema.text_columns) or 'None'}
- ID columns: {', '.join(schema.id_columns) or 'None'}

IMPORTANT: Only query the table '{table_name}'. All column names above are exact.
"""
    return prompt


def load_dataset_from_file(file_content: bytes, filename: str) -> dict:
    """
    Load a dataset from uploaded file content with automatic schema detection.
    
    Args:
        file_content: Raw bytes of the uploaded file
        filename: Original filename (used to detect format)
    
    Returns:
        Dict with success status, dataset info, and schema metadata
    """
    try:
        # Determine file type and read
        filename_lower = filename.lower()
        
        if filename_lower.endswith('.csv'):
            # Try different encodings
            for encoding in ['utf-8', 'latin-1', 'cp1252']:
                try:
                    df = pd.read_csv(io.BytesIO(file_content), encoding=encoding)
                    break
                except UnicodeDecodeError:
                    continue
            else:
                return {"success": False, "error": "Could not decode CSV file. Try saving with UTF-8 encoding."}
                
        elif filename_lower.endswith(('.xlsx', '.xls')):
            try:
                df = pd.read_excel(io.BytesIO(file_content))
            except Exception as e:
                return {"success": False, "error": f"Failed to read Excel file: {str(e)}"}
        else:
            return {"success": False, "error": "Unsupported file format. Please upload CSV or Excel (.xlsx, .xls) file."}
        
        # Validate dataset
        if df.empty:
            return {"success": False, "error": "The uploaded file is empty."}
        
        if len(df.columns) == 0:
            return {"success": False, "error": "No columns found in the file."}
        
        # Store original column names before cleaning
        original_columns = list(df.columns)
        
        # Clean column names (remove spaces, special chars for SQL compatibility)
        df.columns = [
            str(col).strip().replace(' ', '_').replace('-', '_').replace('.', '_')
            for col in df.columns
        ]
        
        # Derive table name from filename (cleaned for SQL)
        table_name = _derive_table_name(filename)
        
        # Store in memory
        _uploaded_datasets["current"] = df
        
        # ===== ENHANCED SCHEMA DETECTION =====
        # Analyze each column
        column_metadata = []
        for clean_col, orig_col in zip(df.columns, original_columns):
            col_meta = _analyze_column(df, clean_col, str(orig_col))
            column_metadata.append(col_meta)
        
        # Categorize columns
        numeric_columns = [c.name for c in column_metadata if c.category == 'numeric']
        date_columns = [c.name for c in column_metadata if c.category == 'date']
        text_columns = [c.name for c in column_metadata if c.category == 'text']
        id_columns = [c.name for c in column_metadata if c.category == 'id']
        
        # Generate schema summary and LLM prompt
        schema_summary = _generate_schema_summary(column_metadata, len(df))
        
        # Create schema metadata object
        schema = SchemaMetadata(
            filename=filename,
            table_name=table_name,
            row_count=len(df),
            column_count=len(df.columns),
            columns=column_metadata,
            numeric_columns=numeric_columns,
            date_columns=date_columns,
            text_columns=text_columns,
            id_columns=id_columns,
            schema_summary=schema_summary,
            llm_schema_prompt=""  # Will be set after
        )
        schema.llm_schema_prompt = _generate_llm_schema_prompt(schema)
        
        # Store schema metadata - convert numpy types to native Python
        _schema_metadata["current"] = _convert_to_native(asdict(schema))
        
        # Build column types dict for backward compatibility
        column_types = {c.name: c.sql_type for c in column_metadata}
        
        # Store dataset info (enhanced) - convert numpy types
        info = _convert_to_native({
            "filename": filename,
            "name": filename,
            "row_count": len(df),
            "column_count": len(df.columns),
            "rows": len(df),
            "columns": len(df.columns),
            "column_names": list(df.columns),
            "column_types": column_types,
            "preview": df.head(5).to_dict(orient='records'),
            "sample_values": {col: df[col].dropna().head(3).tolist() for col in df.columns},
            # Enhanced schema info
            "schema": {
                "numeric_columns": numeric_columns,
                "date_columns": date_columns,
                "text_columns": text_columns,
                "id_columns": id_columns,
                "column_details": [asdict(c) for c in column_metadata],
                "summary": schema_summary
            }
        })
        _dataset_info["current"] = info
        
        # Create in-memory SQLite database with the DataFrame
        _create_sqlite_table(df, table_name)
        
        return {
            "success": True,
            "info": info,
            "schema_metadata": _convert_to_native(asdict(schema))
        }
        
    except Exception as e:
        return {"success": False, "error": f"Failed to process file: {str(e)}"}


def _create_sqlite_table(df: pd.DataFrame, table_name: str = "uploaded_data"):
    """
    Create an in-memory SQLite database and load DataFrame into it.
    
    Args:
        df: The pandas DataFrame to load
        table_name: Name for the table (derived from filename)
    """
    global _memory_db_connection, _current_table_name
    
    # Close existing connection if any
    if _memory_db_connection is not None:
        try:
            _memory_db_connection.close()
        except:
            pass
    
    # Create new in-memory database
    _memory_db_connection = sqlite3.connect(':memory:', check_same_thread=False)
    _current_table_name = table_name
    
    # Write DataFrame to SQLite
    df.to_sql(table_name, _memory_db_connection, index=False, if_exists='replace')
    
    # Create index on commonly queried columns for performance
    cursor = _memory_db_connection.cursor()
    
    # Get column info to create useful indexes
    info = _dataset_info.get("current", {})
    schema = info.get("schema", {})
    
    # Index date columns (often used in WHERE/GROUP BY)
    for date_col in schema.get("date_columns", []):
        try:
            cursor.execute(f'CREATE INDEX IF NOT EXISTS idx_{date_col} ON {table_name}("{date_col}")')
        except:
            pass
    
    # Index ID columns
    for id_col in schema.get("id_columns", []):
        try:
            cursor.execute(f'CREATE INDEX IF NOT EXISTS idx_{id_col} ON {table_name}("{id_col}")')
        except:
            pass
    
    _memory_db_connection.commit()


def get_temp_db_connection() -> Optional[sqlite3.Connection]:
    """
    Get connection to the in-memory SQLite database with uploaded data.
    Returns a new cursor on the shared connection.
    """
    global _memory_db_connection
    
    if not has_dataset() or _memory_db_connection is None:
        return None
    
    # Return the shared in-memory connection
    _memory_db_connection.row_factory = sqlite3.Row
    return _memory_db_connection


def get_current_table_name() -> str:
    """Get the name of the current table in the database"""
    return _current_table_name


def get_uploaded_schema_description() -> str:
    """Get schema description for the uploaded dataset (for LLM prompts)"""
    schema = get_schema_metadata()
    if schema:
        return schema.get('llm_schema_prompt', '')
    
    # Fallback to basic info
    info = get_dataset_info()
    if not info:
        return "No dataset uploaded."
    
    table_name = get_current_table_name()
    schema_text = f"""
DATABASE SCHEMA (Uploaded Dataset: {info['name']}):

TABLE: {table_name}
"""
    for col in info['column_names']:
        col_type = info['column_types'].get(col, 'TEXT')
        sample_vals = info.get('sample_values', {}).get(col, [])
        sample_str = f" (e.g., {', '.join(str(v) for v in sample_vals[:2])})" if sample_vals else ""
        schema_text += f"- {col} ({col_type}){sample_str}\n"
    
    schema_text += f"\nTotal rows: {info['rows']}"
    
    return schema_text
