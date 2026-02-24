"""
main.py — FastAPI application entry point for the Cricket Bowling Analyzer.

Provides:
  - GET  /health           → liveness check
  - POST /token            → generate Stream user token for frontend
  - GET  /results          → SSE stream of analysis results
  - POST /start-agent      → manually trigger agent for a call
  - Lifespan startup: launches Vision Agents Runner in background
"""

import asyncio
import json
import logging
import os
import sys
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

# Ensure backend module root is in sys.path when run as a script
sys.path.insert(0, os.path.dirname(__file__))

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

# Import after load_dotenv so env vars are available
from agent import analysis_queue, build_runner  # noqa: E402

# ─── Lifespan: start Vision Agents Runner ────────────────────────────────────

runner_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    """Start Vision Agents runner on startup; cancel on shutdown."""
    global runner_task
    logger.info("🚀 Starting Vision Agents Runner...")
    runner = build_runner()

    # Run the Vision Agents CLI runner in a background task
    # It listens for Stream call events and launches agents dynamically
    runner_task = asyncio.create_task(_run_agent_server(runner))

    yield  # Application running

    logger.info("🛑 Shutting down Vision Agents Runner...")
    if runner_task and not runner_task.done():
        runner_task.cancel()
        try:
            await runner_task
        except asyncio.CancelledError:
            pass


async def _run_agent_server(runner) -> None:
    """Run the Vision Agents runner perpetually (catches and logs exceptions)."""
    try:
        await runner.run_async()
    except asyncio.CancelledError:
        logger.info("Vision Agents Runner cancelled.")
    except Exception as exc:
        logger.error(f"Vision Agents Runner error: {exc}", exc_info=True)


# ─── App initialisation ──────────────────────────────────────────────────────

app = FastAPI(
    title="Cricket Bowling Analyzer API",
    description="Real-time AI cricket fast bowling release analyzer powered by Stream Vision Agents",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Tighten to your frontend URL in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Request / Response models ───────────────────────────────────────────────

class TokenRequest(BaseModel):
    user_id: str
    user_name: str = "Bowler"


class TokenResponse(BaseModel):
    token: str
    api_key: str
    call_id: str
    call_type: str


class StartAgentRequest(BaseModel):
    call_type: str = "default"
    call_id: str


# ─── Routes ──────────────────────────────────────────────────────────────────

@app.get("/health", tags=["System"])
async def health_check() -> dict:
    """Liveness probe — returns 200 when the server is healthy."""
    return {
        "status": "healthy",
        "service": "cricket-bowling-analyzer",
        "vision_agents": "running" if runner_task and not runner_task.done() else "stopped",
    }


@app.post("/token", response_model=TokenResponse, tags=["Auth"])
async def get_stream_token(request: TokenRequest) -> TokenResponse:
    """
    Generate a Stream Video user token for the requesting client.

    The frontend uses this token to join the analysis call via the Stream SDK.

    Args:
        request: User ID and display name.

    Returns:
        Stream token, API key, and call coordinates for the frontend.
    """
    try:
        from stream_chat import StreamChat  # type: ignore
        client = StreamChat(
            api_key=os.environ["STREAM_API_KEY"],
            api_secret=os.environ["STREAM_API_SECRET"],
        )
        token = client.create_token(request.user_id)

        return TokenResponse(
            token=token,
            api_key=os.environ["STREAM_API_KEY"],
            call_id=os.getenv("CALL_ID", "cricket-analysis-001"),
            call_type=os.getenv("CALL_TYPE", "default"),
        )
    except ImportError:
        # stream-chat not installed — return API key only approach
        logger.warning("stream-chat not installed; returning API key for client-side token gen")
        return TokenResponse(
            token="",
            api_key=os.environ["STREAM_API_KEY"],
            call_id=os.getenv("CALL_ID", "cricket-analysis-001"),
            call_type=os.getenv("CALL_TYPE", "default"),
        )
    except KeyError as exc:
        raise HTTPException(status_code=500, detail=f"Missing env var: {exc}")
    except Exception as exc:
        logger.error(f"Token generation failed: {exc}")
        raise HTTPException(status_code=500, detail="Token generation failed")


@app.get("/results", tags=["Analysis"])
async def stream_results(
    session_id: str = Query(default="cricket-analysis-001", description="Session ID to filter results"),
) -> EventSourceResponse:
    """
    Server-Sent Events stream broadcasting real-time analysis results.

    The frontend connects here once and receives:
      - pose      → per-frame keypoints for skeleton rendering
      - analysis_result → full BiomechanicsMetrics + Scores + Feedback
      - low_confidence → when pose detection confidence drops

    Args:
        session_id: Optional filter to scope results to one session.
    """
    async def event_generator() -> AsyncGenerator[dict, None]:
        logger.info(f"SSE client connected for session: {session_id}")
        subscriber_queue: asyncio.Queue = asyncio.Queue(maxsize=200)

        # Subscribe this client by registering its queue
        _subscribers.add(subscriber_queue)
        try:
            while True:
                try:
                    payload = await asyncio.wait_for(subscriber_queue.get(), timeout=30.0)
                    yield {
                        "event": payload.get("type", "message"),
                        "data": json.dumps(payload),
                    }
                except asyncio.TimeoutError:
                    # Keep-alive ping
                    yield {"event": "ping", "data": '{"alive": true}'}
        except asyncio.CancelledError:
            logger.info("SSE client disconnected.")
        finally:
            _subscribers.discard(subscriber_queue)

    return EventSourceResponse(event_generator())


@app.post("/start-agent", tags=["Analysis"])
async def start_agent(request: StartAgentRequest) -> dict:
    """
    Manually trigger the agent to join a specific Stream call.

    Useful for testing without the Vision Agents CLI auto-launcher.

    Args:
        request: call_type and call_id identifying the Stream call.
    """
    try:
        from agent import create_agent, join_call
        agent = await create_agent(call_id=request.call_id)
        asyncio.create_task(
            join_call(agent, request.call_type, request.call_id)
        )
        return {"status": "agent_joining", "call_id": request.call_id}
    except Exception as exc:
        logger.error(f"start-agent failed: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


# ─── Internal subscriber fan-out ─────────────────────────────────────────────

_subscribers: set[asyncio.Queue] = set()


async def _broadcast_worker() -> None:
    """
    Background worker that fans out analysis_queue messages
    to all active SSE subscriber queues.
    """
    while True:
        payload = await analysis_queue.get()
        dead_subs = set()
        for sub_q in _subscribers:
            try:
                sub_q.put_nowait(payload)
            except asyncio.QueueFull:
                dead_subs.add(sub_q)
        _subscribers.difference_update(dead_subs)


@app.on_event("startup")
async def start_broadcast_worker() -> None:
    """Launch the fan-out broadcast worker alongside the app."""
    asyncio.create_task(_broadcast_worker())


# ─── Dev server entry point ──────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", 8000)),
        reload=False,
        log_level="info",
    )
