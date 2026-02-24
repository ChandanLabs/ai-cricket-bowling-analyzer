/**
 * App.jsx — Root application component.
 *
 * Layout:
 *   Header (logo + connection badge)
 *   ├── Video Area (left)       — Stream WebRTC feed + PoseCanvas overlay + HUD
 *   └── Sidebar (right)         — MetricsPanel + FeedbackPanel
 *
 * State orchestration:
 *   - useStreamCall  → manages Stream SDK client & call lifecycle
 *   - useAnalysisResults → SSE stream for pose + analysis events
 */

import { useCallback, useRef, useState } from 'react'
import { useStreamCall } from './hooks/useStreamCall.js'
import { useAnalysisResults } from './hooks/useAnalysisResults.js'
import { VideoCall } from './components/VideoCall.jsx'
import { PoseCanvas } from './components/PoseCanvas.jsx'
import { MetricsPanel } from './components/MetricsPanel.jsx'
import { FeedbackPanel } from './components/FeedbackPanel.jsx'

// ─── Phase HUD label ─────────────────────────────────────────────────────────

function PhaseChip({ phase }) {
    const map = {
        run_up: { label: 'RUN UP', cls: 'load' },
        load: { label: 'LOAD', cls: 'load' },
        release: { label: '🏏 RELEASE', cls: 'release' },
        follow_through: { label: 'FOLLOW THROUGH', cls: 'follow' },
        unknown: { label: 'DETECTING…', cls: 'default' },
    }
    const { label, cls } = map[phase] || map.unknown

    return <div className={`hud-chip ${cls}`}>{label}</div>
}

// ─── Root App ────────────────────────────────────────────────────────────────

export default function App() {
    const videoElRef = useRef(null)

    const {
        call, client, status, error, connect, disconnect,
    } = useStreamCall()

    const isConnected = status === 'connected'

    const {
        poseKeypoints,
        analysisResult,
        lowConfidence,
        phase,
        connected: sseConnected,
    } = useAnalysisResults(isConnected)

    // Capture video element reference from VideoCall component
    const handleVideoElement = useCallback((el) => {
        videoElRef.current = el
    }, [])

    const handleToggle = () => {
        if (isConnected) {
            disconnect()
        } else {
            connect()
        }
    }

    return (
        <>
            {/* ── Header ── */}
            <header className="app-header">
                <div className="app-logo">
                    <span className="app-logo-icon">🏏</span>
                    <div>
                        <div className="app-logo-text">Cricket AI Coach</div>
                        <div className="app-logo-sub">Bowling Release Analyzer</div>
                    </div>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                    {/* SSE connection indicator */}
                    {isConnected && (
                        <div className={`connection-badge ${sseConnected ? 'connected' : 'disconnected'}`}>
                            <div className={`status-dot ${sseConnected ? 'pulse' : ''}`} />
                            {sseConnected ? 'Live Analysis' : 'Connecting…'}
                        </div>
                    )}

                    {/* Main CTA */}
                    <button
                        id="start-analysis-btn"
                        className={`btn ${isConnected ? 'btn-secondary' : 'btn-primary'}`}
                        onClick={handleToggle}
                        disabled={status === 'connecting'}
                    >
                        {status === 'connecting' && (
                            <div className="waiting-spinner" style={{ width: 16, height: 16, borderWidth: 2 }} />
                        )}
                        {status === 'idle' && '▶ Start Analysis'}
                        {status === 'connecting' && 'Connecting…'}
                        {status === 'connected' && '⏹ End Session'}
                        {status === 'error' && '↺ Retry'}
                    </button>
                </div>
            </header>

            {/* ── Main content ── */}
            <main className="app-main">

                {/* ── Video area (left) ── */}
                <section className="video-area">
                    <div className="video-container">
                        <VideoCall
                            client={client}
                            call={call}
                            onVideoElement={handleVideoElement}
                        />

                        {/* Skeleton overlay */}
                        <PoseCanvas
                            videoEl={videoElRef.current}
                            keypoints={poseKeypoints}
                        />

                        {/* HUD chips */}
                        {isConnected && (
                            <div className="video-overlay-hud">
                                <PhaseChip phase={phase} />
                                {analysisResult && (
                                    <div className="hud-chip release">
                                        ✅ {analysisResult.scores?.overall_score?.toFixed(1)}/100
                                    </div>
                                )}
                            </div>
                        )}

                        {/* Low confidence strip */}
                        {lowConfidence && (
                            <div className="low-confidence-strip">
                                ⚠ Low pose confidence — ensure your full body is visible
                            </div>
                        )}
                    </div>

                    {/* Error panel under video */}
                    {status === 'error' && (
                        <div style={{
                            padding: '12px 20px',
                            background: 'rgba(255, 82, 82, 0.1)',
                            borderTop: '1px solid rgba(255,82,82,0.25)',
                            color: 'var(--accent-red)',
                            fontSize: '0.82rem',
                        }}>
                            ⚠ {error || 'Connection failed'}. Ensure backend is running and .env keys are set.
                        </div>
                    )}
                </section>

                {/* ── Sidebar (right) ── */}
                <aside className="sidebar">
                    <MetricsPanel
                        analysisResult={analysisResult}
                        phase={phase}
                    />
                    <FeedbackPanel
                        analysisResult={analysisResult}
                    />
                </aside>
            </main>
        </>
    )
}
