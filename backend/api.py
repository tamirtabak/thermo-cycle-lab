"""FastAPI wrapper around the solver.

Run:  uvicorn api:app --reload --port 8000   (from backend/)
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from thermo import SOLVERS, InputError, solve

app = FastAPI(title="Thermo Cycle Lab")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class SolveRequest(BaseModel):
    cycle: str
    inputs: dict = {}


@app.get("/api/cycles")
def cycles() -> list[str]:
    return list(SOLVERS)


@app.post("/api/solve")
def api_solve(req: SolveRequest) -> dict:
    try:
        return solve(req.cycle, req.inputs)
    except InputError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except ValueError as e:  # CoolProp out-of-range
        raise HTTPException(status_code=422, detail=f"Property lookup failed: {e}")


# Serve the built front end when present (frontend/dist)
_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if _dist.exists():
    app.mount("/", StaticFiles(directory=_dist, html=True), name="app")
