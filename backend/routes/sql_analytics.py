"""
SQL Analytics Routes - API endpoints for NL-to-SQL feature
"""
from fastapi import APIRouter, HTTPException, UploadFile, File
from pydantic import BaseModel, Field
from typing import Optional

from services.sql_service import sql_service, SQLResult
from services.analytics_service import analytics_service
from services.dataset_service import (
    load_dataset_from_file, 
    has_dataset, 
    clear_dataset, 
    get_dataset_info,
    get_schema_metadata,
    get_current_table_name
)

router = APIRouter()


# ========================
# Request/Response Models
# ========================

class QueryRequest(BaseModel):
    question: str = Field(..., description="Natural language question about the data")
    difficulty: str = Field(default="intermediate", description="beginner/intermediate/advanced")
    generate_chart: bool = Field(default=True, description="Generate visualization")
    explain_sql: bool = Field(default=True, description="Include SQL explanation")


class SQLValidateRequest(BaseModel):
    sql: str = Field(..., description="SQL query to validate")


class SQLExecuteRequest(BaseModel):
    sql: str = Field(..., description="SQL query to execute")
    generate_chart: bool = Field(default=True)


# ========================
# Endpoints
# ========================

@router.post("/upload-dataset")
async def upload_dataset(file: UploadFile = File(...)):
    """
    Upload a CSV or Excel file as the dataset for SQL queries.
    This MUST be called before any SQL queries can be made.
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")
    
    # Check file extension
    filename = file.filename.lower()
    if not (filename.endswith('.csv') or filename.endswith('.xlsx') or filename.endswith('.xls')):
        raise HTTPException(
            status_code=400, 
            detail="Invalid file type. Please upload a CSV (.csv) or Excel (.xlsx, .xls) file."
        )
    
    # Read file content
    try:
        content = await file.read()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read file: {str(e)}")
    
    # Load dataset
    result = load_dataset_from_file(content, file.filename)
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result.get("error", "Failed to load dataset"))
    
    return {
        "success": True,
        "message": f"Dataset '{file.filename}' uploaded successfully",
        "info": result["info"],
        "schema": result.get("schema_metadata")
    }


@router.get("/dataset-status")
async def dataset_status():
    """Check if a dataset has been uploaded with full schema info"""
    if has_dataset():
        info = get_dataset_info()
        schema = get_schema_metadata()
        return {
            "has_dataset": True,
            "info": info,
            "schema": schema
        }
    return {
        "has_dataset": False,
        "info": None
    }


@router.delete("/clear-dataset")
async def clear_uploaded_dataset():
    """Clear the uploaded dataset"""
    clear_dataset()
    return {
        "success": True,
        "message": "Dataset cleared successfully"
    }


@router.get("/status")
async def sql_analytics_status():
    """Get SQL Analytics module status"""
    dataset_loaded = has_dataset()
    info = get_dataset_info() if dataset_loaded else None
    table_name = get_current_table_name() if dataset_loaded else None
    
    return {
        "service": "sql_analytics",
        "status": "operational",
        "dataset": {
            "loaded": dataset_loaded,
            "info": info,
            "table_name": table_name
        },
        "features": {
            "nl_to_sql": True,
            "sql_validation": True,
            "analytics": True,
            "charts": True
        }
    }


@router.get("/schema")
async def get_schema():
    """Get dataset schema description"""
    if not has_dataset():
        return {
            "schema": "No dataset uploaded. Please upload a CSV or Excel file first.",
            "tables": []
        }
    
    info = get_dataset_info()
    return {
        "schema": info.get("schema_description", ""),
        "tables": ["uploaded_data"],
        "columns": info.get("column_names", []),
        "column_types": info.get("column_types", {}),
        "row_count": info.get("row_count", 0)
    }


@router.get("/sample-questions")
async def get_sample_questions():
    """Get sample questions to help users get started"""
    return {
        "questions": sql_service.get_sample_questions()
    }


@router.post("/query")
async def process_query(request: QueryRequest):
    """
    Main endpoint: Natural language → SQL → Execute → Analyze → Insight
    
    This is the full pipeline for the SQL Analytics feature.
    Requires a dataset to be uploaded first.
    """
    # Check if dataset is uploaded
    if not has_dataset():
        raise HTTPException(
            status_code=400,
            detail="No dataset uploaded. Please upload a CSV or Excel file first."
        )
    
    # Step 1: Convert NL to SQL
    sql_result = await sql_service.natural_language_to_sql(
        request.question,
        request.difficulty
    )
    
    if not sql_result["success"]:
        raise HTTPException(
            status_code=400,
            detail=f"Failed to generate SQL: {sql_result.get('error', 'Unknown error')}"
        )
    
    sql = sql_result["sql"]
    
    # Step 2: Validate SQL
    is_valid, error = sql_service.validate_sql(sql)
    if not is_valid:
        raise HTTPException(
            status_code=400,
            detail=f"SQL validation failed: {error}"
        )
    
    # Step 3: Execute SQL
    exec_result = sql_service.execute_sql(sql)
    if not exec_result.success:
        raise HTTPException(
            status_code=400,
            detail=f"SQL execution failed: {exec_result.error}"
        )
    
    # Step 4: Run analytics
    analytics_result = await analytics_service.analyze(
        exec_result.data,
        request.question,
        generate_chart=request.generate_chart
    )
    
    # Step 5: Get SQL explanation if requested
    sql_explanation = None
    learning_tip = None
    if request.explain_sql:
        explain_result = await sql_service.explain_sql(sql, request.difficulty)
        if explain_result["success"]:
            content = explain_result["content"]
            if isinstance(content, dict):
                sql_explanation = content.get("explanation")
                learning_tip = content.get("learning_tip")
    
    # Build response
    response = {
        "success": True,
        "question": request.question,
        "sql": sql,
        "row_count": exec_result.row_count,
        "data": exec_result.data.head(100).to_dict(orient='records') if exec_result.data is not None else [],
        "columns": list(exec_result.data.columns) if exec_result.data is not None else [],
        "analytics": {
            "summary": analytics_result.summary,
            "insight": analytics_result.insights,
            "chart": analytics_result.chart
        },
        "learning": {
            "sql_explanation": sql_explanation,
            "learning_tip": learning_tip,
            "difficulty": request.difficulty
        }
    }
    
    return response


@router.post("/validate-sql")
async def validate_sql(request: SQLValidateRequest):
    """Validate a SQL query without executing"""
    is_valid, error = sql_service.validate_sql(request.sql)
    
    return {
        "valid": is_valid,
        "error": error if not is_valid else None,
        "sql": request.sql
    }


@router.post("/execute-sql")
async def execute_sql(request: SQLExecuteRequest):
    """Execute a SQL query directly (after validation)"""
    # Check if dataset is uploaded
    if not has_dataset():
        raise HTTPException(
            status_code=400,
            detail="No dataset uploaded. Please upload a CSV or Excel file first."
        )
    
    # Validate first
    is_valid, error = sql_service.validate_sql(request.sql)
    if not is_valid:
        raise HTTPException(status_code=400, detail=error)
    
    # Execute
    result = sql_service.execute_sql(request.sql)
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)
    
    # Run analytics
    analytics_result = await analytics_service.analyze(
        result.data,
        f"SQL Query: {request.sql[:100]}",
        generate_chart=request.generate_chart
    )
    
    return {
        "success": True,
        "sql": request.sql,
        "row_count": result.row_count,
        "data": result.data.head(100).to_dict(orient='records') if result.data is not None else [],
        "columns": list(result.data.columns) if result.data is not None else [],
        "analytics": {
            "summary": analytics_result.summary,
            "insight": analytics_result.insights,
            "chart": analytics_result.chart
        }
    }


@router.post("/generate-sql")
async def generate_sql_only(request: QueryRequest):
    """Generate SQL from natural language without executing"""
    result = await sql_service.natural_language_to_sql(
        request.question,
        request.difficulty
    )
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result.get("error"))
    
    sql = result["sql"]
    
    # Validate the generated SQL
    is_valid, error = sql_service.validate_sql(sql)
    
    # Get explanation if requested
    explanation = None
    if request.explain_sql:
        explain_result = await sql_service.explain_sql(sql, request.difficulty)
        if explain_result["success"]:
            explanation = explain_result["content"]
    
    return {
        "success": True,
        "question": request.question,
        "sql": sql,
        "valid": is_valid,
        "validation_error": error if not is_valid else None,
        "explanation": explanation
    }
