/**
 * MetricsPanel.jsx — Real-time biomechanical metrics and score visualisation.
 *
 * Displays:
 *  - Animated semicircle arc for global technique score
 *  - Per-metric angle values with progress bars
 *  - Injury risk badge
 */

import { useEffect, useRef } from 'react'

// ─── Score Arc (SVG semicircle) ──────────────────────────────────────────────

const ARC_RADIUS = 62
const ARC_CX = 70
const ARC_CY = 70
const CIRCUMFERENCE = Math.PI * ARC_RADIUS  // semicircle

function getArcColor(score) {
    if (score >= 75) return '#00e676'
    if (score >= 50) return '#ff9100'
    return '#ff5252'
}

/**
 * ScoreArc — SVG semicircle gauge.
 * @param {{ score: number, grade: string }} props
 */
function ScoreArc({ score = 0, grade = '—' }) {
    const svgRef = useRef(null)

    useEffect(() => {
        const arc = svgRef.current?.querySelector('#score-arc-path')
        if (!arc) return
        const progress = (score / 100) * CIRCUMFERENCE
        arc.style.strokeDashoffset = CIRCUMFERENCE - progress
    }, [score])

    const color = getArcColor(score)

    return (
        <div className="score-display">
            <div className="score-arc-wrapper">
                <svg
                    ref={svgRef}
                    className="score-arc-svg"
                    viewBox="0 0 140 80"
                    fill="none"
                    xmlns="http://www.w3.org/2000/svg"
                    aria-label={`Technique score ${score}`}
                >
                    {/* Track arc */}
                    <path
                        d={`M 8,70 A ${ARC_RADIUS},${ARC_RADIUS} 0 0 1 132,70`}
                        stroke="rgba(255,255,255,0.07)"
                        strokeWidth="8"
                        strokeLinecap="round"
                        fill="none"
                    />
                    {/* Filled arc */}
                    <path
                        id="score-arc-path"
                        d={`M 8,70 A ${ARC_RADIUS},${ARC_RADIUS} 0 0 1 132,70`}
                        stroke={color}
                        strokeWidth="8"
                        strokeLinecap="round"
                        fill="none"
                        strokeDasharray={CIRCUMFERENCE}
                        strokeDashoffset={CIRCUMFERENCE}
                        style={{
                            transition: 'stroke-dashoffset 1s cubic-bezier(0.4,0,0.2,1), stroke 0.5s ease',
                            filter: `drop-shadow(0 0 6px ${color}88)`,
                        }}
                    />
                </svg>

                <div className="score-value-label">
                    <div className="score-number" style={{ color }}>
                        {score > 0 ? score.toFixed(1) : '—'}
                    </div>
                </div>
            </div>

            <div className="score-grade" style={{ color }}>
                Grade&nbsp;<strong>{grade}</strong>
            </div>
        </div>
    )
}

// ─── Single metric row ───────────────────────────────────────────────────────

function getBarClass(score) {
    if (score >= 75) return 'good'
    if (score >= 50) return 'moderate'
    return 'poor'
}

function MetricRow({ label, value, unit = '°', score = 0, idealRange }) {
    const display = value != null ? `${value.toFixed(1)}${unit}` : '—'

    return (
        <>
            <div className="metric-row">
                <span className="metric-label">{label}</span>
                <span className="metric-value">{display}</span>
            </div>
            <div className="metric-row" style={{ marginTop: '-4px', marginBottom: '4px' }}>
                <span style={{ fontSize: '0.68rem', color: 'var(--text-muted)' }}>
                    Ideal: {idealRange}
                </span>
                <span style={{ fontSize: '0.68rem', color: 'var(--text-muted)' }}>
                    {score > 0 ? `${score.toFixed(0)}/100` : ''}
                </span>
            </div>
            <div className="metric-bar-track" style={{ marginBottom: '12px' }}>
                <div
                    className={`metric-bar-fill ${getBarClass(score)}`}
                    style={{ width: `${Math.max(score, 0)}%` }}
                />
            </div>
        </>
    )
}

// ─── Public component ────────────────────────────────────────────────────────

/**
 * MetricsPanel — sidebar panel displaying scores and per-metric angles.
 *
 * @param {Object}      props
 * @param {Object|null} props.analysisResult - Full AnalysisResult from backend
 * @param {string}      props.phase          - Current bowling phase
 */
export function MetricsPanel({ analysisResult, phase }) {
    const scores = analysisResult?.scores
    const metrics = analysisResult?.metrics
    const risk = scores?.injury_risk || null

    return (
        <>
            {/* Overall score */}
            <div className="panel-card">
                <div className="panel-title">Technique Score</div>
                {scores ? (
                    <ScoreArc score={scores.overall_score} grade={scores.grade} />
                ) : (
                    <div className="waiting-state">
                        {phase !== 'unknown' && phase !== 'run_up' ? (
                            <>
                                <div className="waiting-spinner" />
                                <span>Awaiting release frame…</span>
                            </>
                        ) : (
                            <>
                                <div className="no-data-icon">🏏</div>
                                <span>Start bowling to see your score</span>
                            </>
                        )}
                    </div>
                )}

                {risk && (
                    <div style={{ display: 'flex', justifyContent: 'center', marginTop: 14 }}>
                        <span className={`risk-badge ${risk}`}>
                            {risk === 'low' ? '🟢' : risk === 'moderate' ? '🟡' : '🔴'}
                            &nbsp;{risk.toUpperCase()} INJURY RISK
                        </span>
                    </div>
                )}
            </div>

            {/* Per-metric details */}
            <div className="panel-card">
                <div className="panel-title">Release Biomechanics</div>
                {metrics ? (
                    <div className="metrics-grid">
                        <MetricRow
                            label="Elbow Extension"
                            value={metrics.elbow_angle}
                            score={scores?.elbow_score?.score}
                            idealRange="150–175°"
                        />
                        <MetricRow
                            label="Shoulder Rotation"
                            value={metrics.shoulder_rotation}
                            score={scores?.shoulder_score?.score}
                            idealRange="30–55°"
                        />
                        <MetricRow
                            label="Front Knee Angle"
                            value={metrics.front_knee_angle}
                            score={scores?.knee_score?.score}
                            idealRange="155–175°"
                        />
                        <MetricRow
                            label="Spine Tilt"
                            value={metrics.spine_tilt}
                            score={scores?.spine_score?.score}
                            idealRange="10–30°"
                        />
                    </div>
                ) : (
                    <div className="waiting-state">
                        <div className="no-data-icon">📐</div>
                        <span>Metrics appear after<br />release is detected</span>
                    </div>
                )}
            </div>
        </>
    )
}
