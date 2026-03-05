# main.py
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from dto.request import SolverRequest
from dto.response import SolverResponse
from core.optimizer import solve

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Smart Calendar Solver",
    description="Constraint-based timetable generation — OR-Tools CP-SAT",
    version="3.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"status": "healthy", "version": "3.0.0", "constraints_registered": 7}


@app.post("/solve", response_model=SolverResponse)
async def solve_timetable(request: SolverRequest):
    logger.info(
        f"Request: {len(request.config.classes)} classes | "
        f"{len(request.config.teachers)} teachers | "
        f"{len(request.config.rooms)} rooms | "
        f"{len(request.constraints)} constraints"
    )
    result = solve(request)
    logger.info(f"Result: {result.status} | {result.sessions_count} sessions | score={result.score:.1f}")
    return result


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.exception(f"Unhandled: {exc}")
    return JSONResponse(status_code=500, content={"status": "ERROR", "message": str(exc), "timetable": []})