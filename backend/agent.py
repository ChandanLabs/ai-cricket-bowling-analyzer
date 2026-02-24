"""
agent.py — Vision Agents SDK orchestrator for cricket bowling analysis.

This is the heart of the system. It wires together:
  - Stream's edge network (WebRTC transport)
  - Ultralytics YOLO Pose processor (joint detection)
  - Gemini Realtime LLM (coaching feedback)
  - Custom pipeline: release detection → biomechanics → scoring → LLM

The Agent broadcasts analysis results to connected frontend clients
via a shared asyncio Queue (consumed by the SSE /results endpoint).
"""

import asyncio
import logging
import os
import uuid
from typing import Optional

from dotenv import load_dotenv

from vision_agents.core import Agent, AgentLauncher, User, Runner  # type: ignore
from vision_agents.plugins import getstream, gemini, ultralytics   # type: ignore

from biomechanics.engine import BiomechanicsEngine
from llm.feedback import LLMFeedbackModule
from models.schemas import (
    AnalysisResult,
    BowlingPhase,
    LowConfidenceNotification,
    PoseFrame,
)
from release_detection.detector import ReleaseDetector
from scoring.engine import ScoringEngine
from vision.pose_processor import extract_pose_frame, select_primary_person

load_dotenv()
logger = logging.getLogger(__name__)

# ─── Shared state broadcast queue ───────────────────────────────────────────
# FastAPI SSE endpoint subscribes to this queue for pushing analysis events
analysis_queue: asyncio.Queue = asyncio.Queue(maxsize=100)


# ─── Pipeline components (module-level singletons) ──────────────────────────
_release_detector = ReleaseDetector()
_biomechanics_engine = BiomechanicsEngine()
_scoring_engine = ScoringEngine()
_llm_module = LLMFeedbackModule()

# Frame counter
_frame_counter: int = 0


async def _process_pose_frame(
    raw_results: list,
    timestamp_ms: float,
    agent_session,
    session_id: str,
) -> None:
    """
    Full pipeline: YOLO results → pose frame → release detection →
    biomechanics → scoring → LLM → broadcast.

    Args:
        raw_results:   YOLO model output list (from ultralytics processor).
        timestamp_ms:  Current frame timestamp.
        agent_session: Active Vision Agents Agent for LLM calls.
        session_id:    Unique session identifier for result labelling.
    """
    global _frame_counter
    _frame_counter += 1
    frame_id = _frame_counter

    # 1. Select primary person (bowler) from YOLO detections
    detection = select_primary_person(raw_results)
    if detection is None:
        logger.debug(f"Frame {frame_id}: No person detected")
        return

    kps_xy, kps_conf = detection

    # 2. Build structured PoseFrame
    pose_frame: PoseFrame = extract_pose_frame(
        raw_keypoints=kps_xy,
        raw_confidences=kps_conf,
        frame_id=frame_id,
        timestamp_ms=timestamp_ms,
    )

    # 3. Low-confidence guard — notify frontend but don't abort
    if not pose_frame.is_high_confidence:
        notification = LowConfidenceNotification(
            frame_id=frame_id,
            confidence=pose_frame.overall_confidence,
        )
        await _safe_broadcast({"type": "low_confidence", "data": notification.model_dump()})
        return

    # 4. Release detection — phase labelling
    pose_frame = _release_detector.update(pose_frame)

    # 5. Only run the heavy pipeline on the release frame
    if pose_frame.phase != BowlingPhase.RELEASE:
        # Broadcast lightweight pose-only update for skeleton rendering
        await _safe_broadcast({
            "type": "pose",
            "frame_id": frame_id,
            "phase": pose_frame.phase.value,
            "keypoints": pose_frame.keypoints.model_dump(),
            "confidence": pose_frame.overall_confidence,
        })
        return

    logger.info(f"🏏 Release frame {frame_id} → running full analysis pipeline")

    # 6. Biomechanics computation
    metrics = _biomechanics_engine.compute(pose_frame)

    # 7. Scoring
    scores = _scoring_engine.score(metrics)

    # 8. LLM coaching feedback (native Vision Agents API)
    try:
        feedback = await _llm_module.generate(metrics, scores, agent_session)
    except Exception as exc:
        logger.warning(f"LLM async failed, falling back to sync: {exc}")
        feedback = _llm_module.generate_sync(metrics, scores)

    # 9. Assemble and broadcast full result
    result = AnalysisResult(
        session_id=session_id,
        metrics=metrics,
        scores=scores,
        feedback=feedback,
        release_detected=True,
    )

    await _safe_broadcast({"type": "analysis_result", "data": result.model_dump()})
    logger.info(
        f"✅ Analysis broadcast — score={scores.overall_score:.1f} "
        f"risk={scores.injury_risk.value}"
    )

    # Reset detector for the next delivery in the same session
    _release_detector.reset()


async def _safe_broadcast(payload: dict) -> None:
    """Push to the analysis queue without blocking if full."""
    try:
        analysis_queue.put_nowait(payload)
    except asyncio.QueueFull:
        logger.warning("Analysis queue full — dropping frame broadcast")


# ─── Vision Agents Entry Points ─────────────────────────────────────────────

async def create_agent(**kwargs) -> Agent:
    """
    Factory function called by Vision Agents AgentLauncher on each new call.

    Configures the Agent with:
      - Stream edge network for WebRTC transport
      - Gemini Realtime LLM at 10 fps
      - Ultralytics YOLO Pose processor for real-time joint detection
    """
    session_id = kwargs.get("call_id", str(uuid.uuid4()))

    agent = Agent(
        edge=getstream.Edge(
            api_key=os.environ["STREAM_API_KEY"],
            api_secret=os.environ["STREAM_API_SECRET"],
        ),
        agent_user=User(
            name="Cricket AI Coach",
            id="cricket-coach-agent",
        ),
        instructions=(
            "You are an expert AI cricket fast bowling coach. "
            "Analyze bowling technique in real time and provide actionable feedback. "
            "Be concise, specific, and encouraging."
        ),
        llm=gemini.Realtime(
            fps=10,  # Sample 10 frames/sec for pose — high enough for motion capture
            model="gemini-2.0-flash",
        ),
        processors=[
            ultralytics.YOLOPoseProcessor(
                model_path=os.getenv("YOLO_MODEL", "yolo11n-pose.pt"),
                # Callback fires on every processed frame with YOLO results
                on_results=lambda results, ts: asyncio.ensure_future(
                    _process_pose_frame(results, ts, agent, session_id)
                ),
            )
        ],
    )

    # Reset per-call state
    _release_detector.reset()
    global _frame_counter
    _frame_counter = 0

    logger.info(f"Cricket Bowling Agent created for session: {session_id}")
    return agent


async def join_call(
    agent: Agent,
    call_type: str,
    call_id: str,
    **kwargs,
) -> None:
    """
    Join a Stream call and run the analysis session until the call ends.

    Called by Vision Agents AgentLauncher when a new call is established.

    Args:
        agent:     The configured Agent instance.
        call_type: Stream call type (e.g. "default").
        call_id:   Unique call identifier matching the frontend.
    """
    logger.info(f"Joining call: type={call_type} id={call_id}")

    call = await agent.create_call(call_type, call_id)

    async with agent.join(call):
        # Send welcome message via audio (uses Gemini TTS if configured)
        await agent.simple_response(
            "Cricket AI Coach is connected and ready. "
            "Please start your bowling action when ready. "
            "I will analyze your release technique in real time."
        )
        # Hold the call open — YOLO processor fires on every frame automatically
        await agent.finish()


# ─── Runner bootstrap ────────────────────────────────────────────────────────

def build_runner() -> Runner:
    """Build the Vision Agents Runner (used by main.py on startup)."""
    return Runner(
        AgentLauncher(
            create_agent=create_agent,
            join_call=join_call,
        )
    )
