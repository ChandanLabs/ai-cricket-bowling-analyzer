"""
llm/feedback.py — LLM coaching feedback via Vision Agents' native Gemini integration.

IMPORTANT: This module uses the Vision Agents SDK native LLM API
(agent.generate_content / agent.simple_response), NOT raw HTTP calls.
Only structured biomechanical summaries are sent — never raw coordinates.

The prompt is carefully engineered to produce short, highly actionable
professional cricket coaching feedback in 3–4 sentences.
"""

import logging
from typing import Optional

from models.schemas import BiomechanicsMetrics, CoachingFeedback, ScoringResult

logger = logging.getLogger(__name__)

# ─── Prompt Templates ────────────────────────────────────────────────────────

_SYSTEM_PROMPT = """You are an elite cricket fast bowling coach with 20+ years of experience 
coaching professional cricketers. You provide concise, highly specific biomechanical coaching 
feedback based on measured data. Your feedback is always:
- Professional and encouraging but direct
- Specific to the measurements provided (always reference actual angles)
- Actionable with clear corrective instructions
- 3-4 sentences maximum total
Never repeat the same advice. Focus on the metric with the highest deviation from ideal."""

_USER_PROMPT_TEMPLATE = """Analyze this fast bowler's release biomechanics and provide coaching feedback:

MEASURED METRICS (at ball release):
- Elbow Angle: {elbow_angle}° (ideal: 150–175°)
- Shoulder Rotation: {shoulder_rotation}° (ideal: 30–55°)
- Front Knee Angle: {front_knee_angle}° (ideal: 155–175°)
- Spine Tilt: {spine_tilt}° (ideal: 10–30°)

SCORES:
- Overall Technique Score: {overall_score}/100 (Grade: {grade})
- Injury Risk: {injury_risk}
- Elbow Score: {elbow_score}/100
- Shoulder Score: {shoulder_score}/100
- Knee Score: {knee_score}/100
- Spine Score: {spine_score}/100

Respond with ONLY a JSON object in this exact format (no markdown, no explanation):
{{
  "summary": "2-3 sentence overall coaching feedback referencing specific angles",
  "primary_correction": "The single most important fix, with specific drill or adjustment",
  "secondary_correction": "Second most important fix (or null if not needed)",
  "positive_aspect": "One thing the bowler is doing well based on the data"
}}"""


def _format_angle(value: Optional[float]) -> str:
    """Format an optional angle value for the prompt."""
    return f"{value:.1f}" if value is not None else "N/A (joint not detected)"


def _build_prompt(metrics: BiomechanicsMetrics, scores: ScoringResult) -> str:
    """
    Assemble the structured coaching prompt from biomechanical data.

    Args:
        metrics: Biomechanical angles at release.
        scores:  Computed scoring result.

    Returns:
        Formatted prompt string ready for LLM consumption.
    """
    return _USER_PROMPT_TEMPLATE.format(
        elbow_angle=_format_angle(metrics.elbow_angle),
        shoulder_rotation=_format_angle(metrics.shoulder_rotation),
        front_knee_angle=_format_angle(metrics.front_knee_angle),
        spine_tilt=_format_angle(metrics.spine_tilt),
        overall_score=f"{scores.overall_score:.1f}",
        grade=scores.grade,
        injury_risk=scores.injury_risk.value.upper(),
        elbow_score=f"{scores.elbow_score.score:.1f}",
        shoulder_score=f"{scores.shoulder_score.score:.1f}",
        knee_score=f"{scores.knee_score.score:.1f}",
        spine_score=f"{scores.spine_score.score:.1f}",
    )


def _parse_llm_response(raw: str) -> CoachingFeedback:
    """
    Parse the JSON coaching feedback from the LLM response string.

    Falls back to a structured default if parsing fails.

    Args:
        raw: Raw LLM response text.

    Returns:
        CoachingFeedback populated from parsed JSON.
    """
    import json
    import re

    # Extract JSON from response (handles cases where LLM adds prose)
    json_match = re.search(r"\{[\s\S]*\}", raw)
    if not json_match:
        logger.warning("LLM response did not contain valid JSON, using fallback.")
        return _fallback_feedback()

    try:
        data = json.loads(json_match.group())
        return CoachingFeedback(
            summary=data.get("summary", "Unable to generate detailed feedback."),
            primary_correction=data.get("primary_correction", "Review overall technique with coach."),
            secondary_correction=data.get("secondary_correction"),
            positive_aspect=data.get("positive_aspect", "Keep working on your overall action."),
        )
    except (json.JSONDecodeError, KeyError) as exc:
        logger.warning(f"LLM JSON parse error: {exc}")
        return _fallback_feedback()


def _fallback_feedback() -> CoachingFeedback:
    """Return a safe fallback when LLM response cannot be parsed."""
    return CoachingFeedback(
        summary="Analysis complete. Feedback temporarily unavailable — please retry.",
        primary_correction="Ensure full body is visible in frame for accurate analysis.",
        secondary_correction=None,
        positive_aspect="Your commitment to improvement is commendable.",
    )


class LLMFeedbackModule:
    """
    Generates structured coaching feedback using Vision Agents' native LLM API.

    This module is called from agent.py and uses the agent's built-in
    Gemini session to avoid extra API calls and maintain sub-30ms latency.
    """

    async def generate(
        self,
        metrics: BiomechanicsMetrics,
        scores: ScoringResult,
        agent_session,  # vision_agents Agent session with active LLM
    ) -> CoachingFeedback:
        """
        Generate 3–4 sentence professional coaching feedback using the native
        Vision Agents LLM API.

        Args:
            metrics:       BiomechanicsMetrics at release frame.
            scores:        ScoringResult from scoring engine.
            agent_session: Active Vision Agents Agent instance with LLM session.

        Returns:
            Parsed CoachingFeedback model.
        """
        prompt = _build_prompt(metrics, scores)

        try:
            # Use Vision Agents' native simple_response — leverages
            # the existing Gemini Realtime session for ultra-low latency
            raw_response: str = await agent_session.simple_response(
                prompt,
                system_prompt=_SYSTEM_PROMPT,
            )
            logger.info("LLM coaching feedback generated successfully.")
            return _parse_llm_response(raw_response)

        except Exception as exc:
            logger.error(f"LLM feedback generation failed: {exc}", exc_info=True)
            return _fallback_feedback()

    def generate_sync(
        self,
        metrics: BiomechanicsMetrics,
        scores: ScoringResult,
    ) -> CoachingFeedback:
        """
        Synchronous fallback that calls the Gemini API directly via google-genai.
        Used when running outside of a Vision Agents call session (e.g. REST endpoint).

        Args:
            metrics: BiomechanicsMetrics at release.
            scores:  ScoringResult.

        Returns:
            CoachingFeedback.
        """
        import os
        try:
            import google.generativeai as genai  # type: ignore
            genai.configure(api_key=os.environ["GOOGLE_API_KEY"])
            model = genai.GenerativeModel(
                model_name="gemini-2.0-flash",
                system_instruction=_SYSTEM_PROMPT,
            )
            prompt = _build_prompt(metrics, scores)
            response = model.generate_content(prompt)
            return _parse_llm_response(response.text)
        except Exception as exc:
            logger.error(f"Sync LLM fallback failed: {exc}", exc_info=True)
            return _fallback_feedback()
