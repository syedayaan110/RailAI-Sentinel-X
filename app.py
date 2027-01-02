"""Vercel-compatible FastAPI app for RailAI Sentinel X v7.0."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field

# Load the local package when the server runs directly from a source checkout.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from sentinelx import SAFETY_NOTICE, __version__
from sentinelx.corridor import random_scenario, simulate
from sentinelx.drift import run_drift_experiment
from sentinelx.fusion import fuse_readings
from sentinelx.live import router as live_router
from sentinelx.passenger import router as passenger_router
from sentinelx.research import router as research_router
from sentinelx.service import REAL_MODEL_PATH, benchmark_summary, model_status, predict_journey

ROOT = Path(__file__).resolve().parent

app = FastAPI(
    title="RailAI Sentinel X", version=__version__, description=SAFETY_NOTICE, docs_url="/docs"
)


app.include_router(live_router, prefix="/api")
app.include_router(live_router, prefix="/api/v7")
app.include_router(passenger_router)
app.include_router(research_router)
app.add_middleware(GZipMiddleware, minimum_size=1200)


@app.exception_handler(RequestValidationError)
async def validation_failure(request: Request, error: RequestValidationError):
    """Expose field locations and error categories without echoing submitted data."""
    return JSONResponse(
        status_code=422,
        content={
            "detail": [
                {"loc": e["loc"], "type": e["type"], "msg": "Invalid value"} for e in error.errors()
            ]
        },
        headers={"Cache-Control": "no-store"},
    )


@app.middleware("http")
async def response_policy(request: Request, call_next):
    if request.method == "POST" and request.url.path in (
        "/api/live/track",
        "/api/v7/live/track",
        "/api/live/names",
        "/api/v7/live/names",
    ):
        if request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse({"detail": "Open the tracker to request a live report."}, 403)
        if (
            request.headers.get("content-type", "").split(";")[0].strip().lower()
            != "application/json"
        ):
            return JSONResponse({"detail": "Send a JSON request."}, 415)
        length = request.headers.get("content-length", "")
        if not length:
            length = str(len(await request.body()))
        if not length.isascii() or not length.isdigit() or len(length) > 6 or int(length) > 2048:
            return JSONResponse({"detail": "Request too large."}, 413)
    result = await call_next(request)
    result.headers["X-Content-Type-Options"] = "nosniff"
    result.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith(("/api/live/", "/api/v7/live/", "/api/research/")):
        result.headers["Cache-Control"] = "private, no-store"
    return result


class JourneyInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    distance_km: float = Field(ge=0, le=1000)
    weather: Literal["Clear", "Rain", "Fog", "Storm"] = "Clear"
    day_of_week: str = Field(default="Unknown", max_length=40)
    time_of_day: Literal["Day", "Evening", "Night", "Peak"] = "Day"
    train_type: Literal["Express", "Passenger", "Local", "Freight"] = "Express"
    congestion: Literal["Low", "Medium", "High", "Severe"] = "Medium"
    visibility_km: float = Field(default=20, ge=0.1, le=100)
    upstream_delay_min: float = Field(default=0, ge=-30, le=240)
    initial_delay_min: float = Field(default=0, ge=-30, le=240)
    scheduled_eta: datetime | None = None


class ReadingInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: str = Field(min_length=1, max_length=40)
    speed_kmh: float
    age_min: float = Field(ge=0, le=1440)
    confidence: float = Field(gt=0, le=1)


class FusionInput(BaseModel):
    readings: list[ReadingInput] = Field(min_length=1, max_length=12)


class TrainSlot(BaseModel):
    model_config = ConfigDict(extra="forbid")
    train_id: str = Field(min_length=1, max_length=12)
    train_type: Literal["Express", "Passenger", "Local", "Freight"]
    arrival_min: float = Field(ge=0, le=600)
    run_min: float = Field(gt=0, le=240)
    weight: float = Field(gt=0, le=10)


class CorridorInput(BaseModel):
    trains: list[TrainSlot] = Field(min_length=1, max_length=8)


class DriftInput(BaseModel):
    seed: int = Field(default=9, ge=0, le=100000)
    length: int = Field(default=500, ge=50, le=1200)
    shift_at: int = Field(default=260, ge=20, le=1199)


@app.get("/", include_in_schema=False)
async def home() -> FileResponse:
    return FileResponse(ROOT / "public" / "index.html")


@app.get("/lab", include_in_schema=False)
def lab() -> RedirectResponse:
    # Vercel serves public/ directly, outside the Python function bundle.
    return RedirectResponse("/lab.html")


@app.get("/lab.html", include_in_schema=False)
def lab_page() -> FileResponse:
    return FileResponse(ROOT / "public" / "lab.html")


@app.get("/tracker/{asset}", include_in_schema=False)
def tracker_asset(asset: str) -> FileResponse:
    if asset not in {
        "tracker.js",
        "client.js",
        "journey.js",
        "trip.js",
        "assistant.js",
        "questions.js",
        "assistant.css",
        "tracker.css",
        "express.svg",
        "india.svg",
        "sample.json",
        "passenger.js",
        "passenger.css",
        "onboard.css",
        "onboard.js",
        "research.css",
        "research.js",
        "icon.svg",
        "192.png",
        "512.png",
    }:
        raise HTTPException(404)
    return FileResponse(ROOT / "public" / "tracker" / asset)


@app.get("/admin.html", include_in_schema=False)
def admin() -> FileResponse:
    return FileResponse(ROOT / "public" / "admin.html")


@app.get("/sw.js", include_in_schema=False)
def sw() -> FileResponse:
    return FileResponse(ROOT / "public" / "sw.js", media_type="text/javascript")


@app.get("/manifest.webmanifest", include_in_schema=False)
def manifest() -> FileResponse:
    return FileResponse(
        ROOT / "public" / "manifest.webmanifest", media_type="application/manifest+json"
    )


@app.get("/RailAI-7-Android.apk", include_in_schema=False)
def android() -> FileResponse:
    apk = ROOT / "public" / "RailAI-7-Android.apk"
    if not apk.is_file():
        raise HTTPException(404, "Build the Android package first")
    return FileResponse(apk, media_type="application/vnd.android.package-archive")


@app.get("/api/health")
async def health() -> dict[str, str]:
    active = model_status(REAL_MODEL_PATH)
    environment = "user-dataset-model" if active.get("status") == "ready" else "synthetic-demo"
    return {
        "status": "ok",
        "version": __version__,
        "environment": environment,
        "next_halt": "v7-passenger-model",
        "safety": SAFETY_NOTICE,
    }


@app.get("/api/model/status")
async def get_model_status() -> dict:
    return model_status(REAL_MODEL_PATH)


@app.post("/api/predict")
async def predict(payload: JourneyInput) -> dict:
    try:
        return predict_journey(payload.model_dump())
    except Exception as exc:
        raise HTTPException(
            status_code=422, detail=f"Prediction could not be computed: {type(exc).__name__}"
        ) from exc


@app.post("/api/fusion")
async def fusion(payload: FusionInput) -> dict:
    try:
        return fuse_readings([x.model_dump() for x in payload.readings])
    except Exception as exc:
        raise HTTPException(
            status_code=422, detail=f"Fusion could not be computed: {type(exc).__name__}"
        ) from exc


@app.post("/api/corridor")
async def corridor(payload: CorridorInput) -> dict:
    try:
        return simulate([x.model_dump() for x in payload.trains])
    except Exception as exc:
        raise HTTPException(
            status_code=422, detail=f"Scenario could not be computed: {type(exc).__name__}"
        ) from exc


@app.get("/api/corridor/sample")
async def corridor_sample(seed: int = 17) -> dict:
    try:
        trains = random_scenario(seed=seed)
        return {"trains": trains, **simulate(trains)}
    except Exception as exc:
        raise HTTPException(
            status_code=422, detail=f"Scenario could not be computed: {type(exc).__name__}"
        ) from exc


@app.post("/api/drift")
async def drift(payload: DriftInput) -> dict:
    if payload.shift_at >= payload.length:
        raise HTTPException(status_code=422, detail="shift_at must be less than length")
    try:
        return run_drift_experiment(payload.seed, payload.length, payload.shift_at)
    except Exception as exc:
        raise HTTPException(
            status_code=422, detail=f"Experiment could not be computed: {type(exc).__name__}"
        ) from exc


@app.get("/api/benchmarks")
async def benchmarks() -> dict:
    try:
        return benchmark_summary()
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"Benchmark baseline unavailable: {type(exc).__name__}"
        ) from exc
