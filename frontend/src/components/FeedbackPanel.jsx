/**
 * FeedbackPanel.jsx — LLM coaching feedback display with typewriter animation.
 *
 * Receives a CoachingFeedback object from the analysisResult and renders:
 *  - Summary paragraph (typewriter animation)
 *  - Primary correction card (blue)
 *  - Secondary correction card (optional)
 *  - Positive aspect card (green)
 */

import { useEffect, useRef, useState } from 'react'

/**
 * TypewriterText — animates text appearing character by character.
 *
 * @param {{ text: string, speed?: number }} props
 */
function TypewriterText({ text, speed = 18 }) {
    const [displayed, setDisplayed] = useState('')
    const timeoutRef = useRef(null)

    useEffect(() => {
        // Reset and reanimate when text changes
        setDisplayed('')
        let i = 0
        function step() {
            if (i < text.length) {
                setDisplayed(text.slice(0, i + 1))
                i++
                timeoutRef.current = setTimeout(step, speed)
            }
        }
        step()
        return () => clearTimeout(timeoutRef.current)
    }, [text, speed])

    const isDone = displayed.length === text.length

    return (
        <span>
            {displayed}
            {!isDone && <span className="typewriter-cursor" aria-hidden="true" />}
        </span>
    )
}

// ─── Public component ────────────────────────────────────────────────────────

/**
 * FeedbackPanel — coaching feedback card.
 *
 * @param {Object}      props
 * @param {Object|null} props.analysisResult - Full AnalysisResult from backend
 */
export function FeedbackPanel({ analysisResult }) {
    const feedback = analysisResult?.feedback

    return (
        <div className="panel-card" style={{ flex: 1 }}>
            <div className="panel-title">AI Coaching Feedback</div>

            {feedback ? (
                <div className="feedback-content fade-in">
                    {/* Summary */}
                    <p className="feedback-summary">
                        <TypewriterText text={feedback.summary} speed={15} />
                    </p>

                    {/* Primary correction */}
                    {feedback.primary_correction && (
                        <div className="feedback-correction">
                            <div className="feedback-correction-label">
                                🎯 Primary Fix
                            </div>
                            <div className="feedback-correction-text">
                                {feedback.primary_correction}
                            </div>
                        </div>
                    )}

                    {/* Secondary correction (optional) */}
                    {feedback.secondary_correction && (
                        <div className="feedback-correction" style={{
                            borderColor: 'rgba(255, 145, 0, 0.2)',
                            background: 'rgba(255, 145, 0, 0.05)',
                        }}>
                            <div className="feedback-correction-label" style={{ color: 'var(--accent-orange)' }}>
                                ⚡ Secondary Fix
                            </div>
                            <div className="feedback-correction-text">
                                {feedback.secondary_correction}
                            </div>
                        </div>
                    )}

                    {/* Positive aspect */}
                    {feedback.positive_aspect && (
                        <div className="feedback-positive">
                            <div className="feedback-positive-label">
                                ✅ Doing Well
                            </div>
                            <div className="feedback-positive-text">
                                {feedback.positive_aspect}
                            </div>
                        </div>
                    )}
                </div>
            ) : (
                <div className="waiting-state">
                    <div className="no-data-icon">🧠</div>
                    <span>AI coaching feedback will appear<br />after your release is analysed</span>
                </div>
            )}
        </div>
    )
}
