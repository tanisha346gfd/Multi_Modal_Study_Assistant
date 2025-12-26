"""
SQL Service - Natural Language to SQL + Validation + Execution
Converts English questions to SQL, validates safety, executes on SQLite
"""
import re
import sqlite3
import pandas as pd
from typing import Optional
from dataclasses import dataclass

from services.llm_service import llm_service
from services.dataset_service import (
    has_dataset, 
    get_uploaded_schema_description, 
    get_temp_db_connection,
    get_dataset_info,
    get_current_table_name,
    get_schema_metadata
)


@dataclass
class SQLResult:
    success: bool
    sql: Optional[str] = None
    data: Optional[pd.DataFrame] = None
    row_count: int = 0
    error: Optional[str] = None
    explanation: Optional[str] = None
    learning_tip: Optional[str] = None


class SQLService:
    """
    Service for NL-to-SQL conversion, validation, and execution
    Works with user-uploaded datasets stored in memory
    """
    
    # Dangerous SQL patterns to block
    BLOCKED_PATTERNS = [
        r'\bDELETE\b',
        r'\bDROP\b',
        r'\bTRUNCATE\b',
        r'\bUPDATE\b',
        r'\bINSERT\b',
        r'\bALTER\b',
        r'\bCREATE\b',
        r'\bREPLACE\b',
        r'\bGRANT\b',
        r'\bREVOKE\b',
        r'\bEXEC\b',
        r'\bEXECUTE\b',
        r'--',  # SQL comments (potential injection)
        r';.*;',  # Multiple statements
        r'\bATTACH\b',
        r'\bDETACH\b',
    ]
    
    def __init__(self):
        pass  # Schema loaded dynamically from uploaded dataset
    
    @property
    def schema(self):
        """Get schema from uploaded dataset"""
        return get_uploaded_schema_description()
    
    def validate_sql(self, sql: str) -> tuple[bool, str]:
        """
        Validate SQL query for safety.
        
        Enforces:
        - Only SELECT queries allowed
        - No dangerous operations (DELETE, DROP, etc.)
        - Valid syntax against actual schema
        
        Returns: (is_valid, error_message)
        """
        # Check if dataset is uploaded
        if not has_dataset():
            return False, "No dataset uploaded. Please upload a CSV or Excel file first."
        
        sql_upper = sql.upper().strip()
        
        # Must start with SELECT
        if not sql_upper.startswith('SELECT'):
            return False, "Only SELECT queries are allowed. Modification queries (INSERT, UPDATE, DELETE) are blocked for safety."
        
        # Check for blocked patterns
        for pattern in self.BLOCKED_PATTERNS:
            if re.search(pattern, sql_upper):
                return False, "Query contains blocked operation. Only read-only SELECT queries are permitted."
        
        # Check for valid table names
        # Extract table names from query (simplified check)
        words = re.findall(r'\b\w+\b', sql_upper)
        from_idx = -1
        for i, word in enumerate(words):
            if word == 'FROM':
                from_idx = i
                break
        
        if from_idx == -1:
            return False, "Query must include a FROM clause with a valid table."
        
        # Basic syntax validation via SQLite
        try:
            conn = get_temp_db_connection()
            if conn is None:
                return False, "No dataset uploaded. Please upload a CSV or Excel file first."
            cursor = conn.cursor()
            # Use EXPLAIN to validate without executing
            cursor.execute(f"EXPLAIN {sql}")
            # Don't close - it's a shared in-memory connection
        except sqlite3.Error as e:
            error_str = str(e).lower()
            if 'no such column' in error_str:
                return False, f"Invalid column name in query. {str(e)}"
            elif 'no such table' in error_str:
                table_name = get_current_table_name()
                return False, f"Invalid table name. Only '{table_name}' is available."
            else:
                return False, f"SQL syntax error: {str(e)}"
        
        return True, ""
    
    async def natural_language_to_sql(
        self, 
        question: str,
        difficulty: str = "intermediate"
    ) -> dict:
        """
        Convert natural language question to SQL using Groq.
        
        Strict rules enforced:
        - Only SELECT queries allowed
        - Uses only columns from detected schema
        - Returns error if required columns missing
        - Never hallucinates tables or columns
        """
        if not has_dataset():
            return {"success": False, "error": "No dataset uploaded. Please upload a CSV or Excel file first."}
        
        if not llm_service.is_configured:
            return {"success": False, "error": "LLM service not configured"}
        
        # Get dynamic table name and schema from uploaded dataset
        table_name = get_current_table_name()
        schema_meta = get_schema_metadata()
        
        if not schema_meta:
            return {"success": False, "error": "Dataset schema not available. Please re-upload your file."}
        
        # Extract column names for strict validation
        available_columns = schema_meta.get('columns', [])
        column_names = [col.get('name', '') for col in available_columns]
        column_list = ", ".join(column_names)
        
        # Build column type info for context
        column_info = []
        for col in available_columns:
            col_type = col.get('category', 'text')
            col_name = col.get('name', '')
            if col_type == 'numeric':
                column_info.append(f"  - {col_name}: NUMERIC (can use SUM, AVG, MIN, MAX, COUNT)")
            elif col_type == 'date':
                column_info.append(f"  - {col_name}: DATE (use DATE() for comparisons)")
            elif col_type == 'id':
                column_info.append(f"  - {col_name}: ID/KEY (use for grouping, filtering)")
            else:
                column_info.append(f"  - {col_name}: TEXT (use for filtering, grouping)")
        
        column_details = "\n".join(column_info)
        
        difficulty_hints = {
            "beginner": "Use simple SELECT with WHERE and basic aggregations (COUNT, SUM, AVG).",
            "intermediate": "Use GROUP BY, HAVING, and aggregations. Include ORDER BY for meaningful results.",
            "advanced": "Use subqueries, window functions (ROW_NUMBER, LAG, LEAD), CTEs if beneficial, and complex aggregations."
        }
        
        prompt = f"""You are a precise SQL query generator. Convert the user's question into a valid SQLite SELECT query.

DATABASE SCHEMA:
================
Table: {table_name}
Total rows: {schema_meta.get('row_count', 0):,}

AVAILABLE COLUMNS (USE ONLY THESE):
{column_details}

STRICT RULES - VIOLATION MEANS FAILURE:
1. ONLY generate SELECT queries - absolutely NO INSERT, UPDATE, DELETE, DROP, CREATE, ALTER
2. Use ONLY the table "{table_name}" - this is the ONLY table that exists
3. Use ONLY columns from this list: [{column_list}]
4. NEVER invent, guess, or hallucinate column names that are not listed above
5. If the question requires columns that don't exist, respond with EXACTLY:
   CANNOT_ANSWER: [explanation of what columns are missing]
6. If the question is ambiguous or unclear, respond with EXACTLY:
   CLARIFICATION_NEEDED: [what clarification you need]

SQL SYNTAX RULES:
- For dates: use DATE() function with format 'YYYY-MM-DD'
- Current date: DATE('now')
- Last N months: DATE('now', '-N months')
- Always add ORDER BY for meaningful results
- Limit to 100 rows unless aggregating
- Use double quotes for column names with special characters

DIFFICULTY LEVEL: {difficulty}
{difficulty_hints.get(difficulty, difficulty_hints['intermediate'])}

USER QUESTION: {question}

RESPONSE (SQL query only, no explanations, no markdown):"""

        result = await llm_service.generate(prompt, response_format="text", temperature=0.1)
        
        if not result["success"]:
            return {"success": False, "error": result.get("error", "Failed to generate SQL")}
        
        # Clean the response
        response = result["content"].strip()
        
        # Remove markdown code blocks if present
        response = re.sub(r'^```sql?\n?', '', response)
        response = re.sub(r'\n?```$', '', response)
        response = response.strip()
        
        # Check for CANNOT_ANSWER response
        if response.upper().startswith('CANNOT_ANSWER:'):
            error_msg = response[14:].strip()
            return {
                "success": False, 
                "error": f"Cannot generate query: {error_msg}",
                "type": "missing_columns"
            }
        
        # Check for CLARIFICATION_NEEDED response
        if response.upper().startswith('CLARIFICATION_NEEDED:'):
            clarification = response[21:].strip()
            return {
                "success": False, 
                "error": f"Please clarify your question: {clarification}",
                "type": "clarification_needed"
            }
        
        sql = response
        
        # Validate the generated SQL is SELECT only
        sql_upper = sql.upper().strip()
        if not sql_upper.startswith('SELECT'):
            return {
                "success": False, 
                "error": "Only SELECT queries are allowed. The generated query was rejected for safety.",
                "type": "invalid_query_type"
            }
        
        # Check for dangerous patterns
        for pattern in self.BLOCKED_PATTERNS:
            if re.search(pattern, sql_upper):
                return {
                    "success": False, 
                    "error": "Query contains blocked operations. Only read-only SELECT queries are permitted.",
                    "type": "blocked_pattern"
                }
        
        # Validate column names exist in schema
        validation_result = self._validate_columns_in_query(sql, column_names, table_name)
        if not validation_result["valid"]:
            return {
                "success": False,
                "error": validation_result["error"],
                "type": "invalid_columns"
            }
        
        return {"success": True, "sql": sql}
    
    def _validate_columns_in_query(self, sql: str, valid_columns: list, table_name: str) -> dict:
        """
        Validate that all column references in the SQL exist in the schema.
        Returns: {"valid": bool, "error": str or None}
        """
        # Normalize column names for comparison
        valid_cols_lower = [col.lower() for col in valid_columns]
        
        # Extract potential column references from SQL
        # This is a simplified check - look for words after SELECT, in WHERE, GROUP BY, ORDER BY
        sql_upper = sql.upper()
        sql_lower = sql.lower()
        
        # Remove string literals to avoid false positives
        sql_clean = re.sub(r"'[^']*'", '', sql_lower)
        sql_clean = re.sub(r'"[^"]*"', '', sql_clean)
        
        # Extract words that could be column names
        # Skip SQL keywords
        sql_keywords = {
            'select', 'from', 'where', 'and', 'or', 'not', 'in', 'is', 'null',
            'like', 'between', 'group', 'by', 'order', 'asc', 'desc', 'limit',
            'offset', 'having', 'as', 'on', 'join', 'left', 'right', 'inner',
            'outer', 'cross', 'union', 'all', 'distinct', 'case', 'when', 'then',
            'else', 'end', 'count', 'sum', 'avg', 'min', 'max', 'date', 'now',
            'cast', 'coalesce', 'ifnull', 'nullif', 'round', 'abs', 'length',
            'substr', 'trim', 'upper', 'lower', 'replace', 'instr', 'typeof',
            'total', 'strftime', 'datetime', 'time', 'julianday', 'row_number',
            'rank', 'dense_rank', 'over', 'partition', 'lag', 'lead', 'first_value',
            'last_value', 'nth_value', 'with', 'recursive', 'true', 'false',
            table_name.lower(), 'error'  # Include table name and error column
        }
        
        # Find all word tokens
        words = re.findall(r'\b([a-z_][a-z0-9_]*)\b', sql_clean)
        
        # Check each word that's not a keyword
        invalid_columns = []
        for word in words:
            if word not in sql_keywords and word not in valid_cols_lower:
                # Could be a column name that doesn't exist
                # Only flag if it appears in a column-like context
                if word not in invalid_columns:
                    invalid_columns.append(word)
        
        # If we found potential invalid columns, do a syntax check via SQLite
        if invalid_columns:
            try:
                conn = get_temp_db_connection()
                if conn:
                    cursor = conn.cursor()
                    cursor.execute(f"EXPLAIN {sql}")
                    # If EXPLAIN succeeds, the query is valid
                    return {"valid": True, "error": None}
            except sqlite3.OperationalError as e:
                error_str = str(e).lower()
                if 'no such column' in error_str:
                    # Extract the column name from error
                    match = re.search(r'no such column: (\S+)', error_str)
                    col_name = match.group(1) if match else 'unknown'
                    return {
                        "valid": False,
                        "error": f"Column '{col_name}' does not exist in the dataset. Available columns: {', '.join(valid_columns[:10])}"
                    }
                elif 'no such table' in error_str:
                    return {
                        "valid": False,
                        "error": f"Invalid table reference. Only table '{table_name}' is available."
                    }
        
        return {"valid": True, "error": None}
    
    def execute_sql(self, sql: str) -> SQLResult:
        """
        Execute validated SQL query and return results as DataFrame.
        Only SELECT queries are executed.
        """
        # Check dataset first
        if not has_dataset():
            return SQLResult(success=False, sql=sql, error="No dataset uploaded. Please upload a CSV or Excel file first.")
        
        # Validate first
        is_valid, error = self.validate_sql(sql)
        if not is_valid:
            return SQLResult(success=False, sql=sql, error=error)
        
        try:
            conn = get_temp_db_connection()
            if conn is None:
                return SQLResult(success=False, sql=sql, error="No dataset uploaded.")
            df = pd.read_sql_query(sql, conn)
            # Don't close - it's a shared in-memory connection
            
            return SQLResult(
                success=True,
                sql=sql,
                data=df,
                row_count=len(df)
            )
        except sqlite3.OperationalError as e:
            error_str = str(e)
            if 'no such column' in error_str.lower():
                return SQLResult(success=False, sql=sql, error=f"Column not found: {error_str}")
            elif 'no such table' in error_str.lower():
                table_name = get_current_table_name()
                return SQLResult(success=False, sql=sql, error=f"Table not found. Only '{table_name}' is available.")
            else:
                return SQLResult(success=False, sql=sql, error=f"SQL error: {error_str}")
        except Exception as e:
            return SQLResult(
                success=False,
                sql=sql,
                error=f"Execution error: {str(e)}"
            )
    
    async def explain_sql(self, sql: str, difficulty: str = "intermediate") -> dict:
        """
        Generate educational explanation of the SQL query
        """
        if not llm_service.is_configured:
            return {"success": False, "error": "LLM service not configured"}
        
        difficulty_style = {
            "beginner": "Explain like teaching a complete beginner. Define every keyword (SELECT, FROM, WHERE, etc.). Use simple analogies.",
            "intermediate": "Explain the logic and purpose of each clause. Mention optimization tips.",
            "advanced": "Focus on execution plan implications, index usage, and performance considerations."
        }
        
        prompt = f"""You are a SQL tutor. Explain this SQL query to help the user learn.

SQL QUERY:
{sql}

{difficulty_style.get(difficulty, difficulty_style['intermediate'])}

Respond in JSON format:
{{
    "explanation": "Step-by-step explanation of the query",
    "concepts_used": ["list", "of", "SQL concepts"],
    "learning_tip": "A tip to help understand or improve this type of query",
    "try_this": "A suggested modification to experiment with"
}}"""

        return await llm_service.generate(prompt, response_format="json", temperature=0.3)
    
    async def process_question(
        self,
        question: str,
        difficulty: str = "intermediate",
        explain_query: bool = True
    ) -> SQLResult:
        """
        Full pipeline: NL -> SQL -> Validate -> Execute -> Explain
        """
        # Step 1: Convert to SQL
        sql_result = await self.natural_language_to_sql(question, difficulty)
        if not sql_result["success"]:
            return SQLResult(success=False, error=sql_result.get("error"))
        
        sql = sql_result["sql"]
        
        # Step 2: Validate
        is_valid, error = self.validate_sql(sql)
        if not is_valid:
            return SQLResult(success=False, sql=sql, error=error)
        
        # Step 3: Execute
        result = self.execute_sql(sql)
        
        # Step 4: Get explanation if requested
        if explain_query and result.success:
            explain_result = await self.explain_sql(sql, difficulty)
            if explain_result["success"]:
                content = explain_result["content"]
                if isinstance(content, dict):
                    result.explanation = content.get("explanation")
                    result.learning_tip = content.get("learning_tip")
        
        return result
    
    def get_sample_questions(self) -> list[dict]:
        """Return dynamic sample questions based on uploaded dataset"""
        info = get_dataset_info()
        
        if not info:
            return [
                {
                    "question": "Upload a dataset first to see sample questions",
                    "difficulty": "beginner",
                    "concept": "Upload CSV or Excel file"
                }
            ]
        
        columns = info.get('column_names', [])
        numeric_cols = [c for c, t in info.get('column_types', {}).items() if t in ('INTEGER', 'REAL')]
        text_cols = [c for c, t in info.get('column_types', {}).items() if t == 'TEXT']
        
        questions = []
        
        # Basic count
        questions.append({
            "question": "How many rows are in the dataset?",
            "difficulty": "beginner",
            "concept": "COUNT(*)"
        })
        
        # If we have numeric columns
        if numeric_cols:
            col = numeric_cols[0]
            questions.append({
                "question": f"What is the average {col}?",
                "difficulty": "beginner",
                "concept": "AVG aggregation"
            })
            questions.append({
                "question": f"Show the top 10 rows by {col}",
                "difficulty": "beginner",
                "concept": "ORDER BY with LIMIT"
            })
        
        # If we have text columns
        if text_cols:
            col = text_cols[0]
            questions.append({
                "question": f"Show unique values of {col}",
                "difficulty": "beginner",
                "concept": "DISTINCT"
            })
            if numeric_cols:
                questions.append({
                    "question": f"Show total {numeric_cols[0]} grouped by {col}",
                    "difficulty": "intermediate",
                    "concept": "GROUP BY with SUM"
                })
        
        # Advanced
        if len(numeric_cols) >= 2:
            questions.append({
                "question": f"Show correlation between {numeric_cols[0]} and {numeric_cols[1]}",
                "difficulty": "advanced",
                "concept": "Statistical analysis"
            })
        
        return questions[:6]  # Limit to 6 questions


# Singleton instance
sql_service = SQLService()
