from __future__ import annotations
import json
from pathlib import Path
from fastapi import APIRouter, HTTPException

router=APIRouter(prefix="/v1/evaluation",tags=["evaluation"])
RESULTS=Path(__file__).resolve().parents[2]/"evaluation/results/offline_summary.json"

@router.get("/summary")
def evaluation_summary():
    if not RESULTS.exists(): raise HTTPException(503,{"code":"EVALUATION_RESULTS_UNAVAILABLE","message":"Run the offline evaluation command first."})
    return json.loads(RESULTS.read_text())
