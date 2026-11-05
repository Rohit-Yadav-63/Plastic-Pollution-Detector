from fastapi import APIRouter, HTTPException, status
from typing import List, Dict, Any

from ..db.database import (
    get_recent_analyses,
    get_analysis_by_id,
    delete_analysis_record,
    clear_all_analyses,
)

router = APIRouter(prefix="/history", tags=["History"])

@router.get("", response_model=List[Dict[str, Any]])
async def list_history(limit: int = 50):
    """Retrieve saved analyses from SQLite database."""
    return get_recent_analyses(limit=limit)

@router.get("/{analysis_id}")
async def get_history_item(analysis_id: str):
    """Retrieve a single saved analysis by ID."""
    item = get_analysis_by_id(analysis_id)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Analysis with ID '{analysis_id}' not found.",
        )
    return item

@router.delete("/{analysis_id}")
async def delete_history_item(analysis_id: str):
    """Delete an analysis record from the database."""
    deleted = delete_analysis_record(analysis_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Analysis with ID '{analysis_id}' not found.",
        )
    return {"message": f"Analysis '{analysis_id}' successfully removed."}

@router.delete("")
async def clear_history():
    """Clear all analysis history in the database."""
    clear_all_analyses()
    return {"message": "All analysis records successfully cleared."}

