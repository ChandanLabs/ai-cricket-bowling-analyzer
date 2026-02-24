/**
 * useAnalysisResults.js — SSE client for receiving real-time analysis events.
 *
 * Connects to the backend /results SSE endpoint and dispatches arriving
 * events into component-friendly state: latest pose keypoints, the most
 * recent full analysis result, a low-confidence flag, and the current
 * bowling phase.
 */

import { useCallback, useEffect, useRef, useState } from 'react'

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000'
const CALL_ID = import.meta.env.VITE_CALL_ID || 'cricket-analysis-001'

/**
 * @typedef {Object} AnalysisState
 * @property {Object|null}  poseKeypoints    - Latest joint coordinates from YOLO
 * @property {Object|null}  analysisResult   - Latest full AnalysisResult from backend
 * @property {boolean}      lowConfidence    - True when pose confidence is too low
 * @property {string}       phase            - Current bowling phase label
 * @property {boolean}      connected        - Whether SSE stream is active
 */

/**
 * Hook that subscribes to the backend SSE /results stream and
 * exposes parsed analysis events as React state.
 *
 * @param {boolean} enabled - Whether to connect (only when call is active).
 * @returns {AnalysisState}
 */
export function useAnalysisResults(enabled = false) {
    const [poseKeypoints, setPoseKeypoints] = useState(null)
    const [analysisResult, setAnalysisResult] = useState(null)
    const [lowConfidence, setLowConfidence] = useState(false)
    const [phase, setPhase] = useState('unknown')
    const [connected, setConnected] = useState(false)

    const esRef = useRef(null)
    const lcTimerRef = useRef(null)

    const handleEvent = useCallback((event) => {
        let payload
        try {
            payload = JSON.parse(event.data)
        } catch {
            return
        }

        switch (payload.type) {
            case 'pose':
                setPoseKeypoints(payload.keypoints)
                setPhase(payload.phase || 'unknown')
                // Clear any lingering low-confidence alerts
                setLowConfidence(false)
                break

            case 'analysis_result':
                setAnalysisResult(payload.data)
                setPoseKeypoints(null)  // Clear live pose; show result state
                break

            case 'low_confidence':
                setLowConfidence(true)
                // Auto-clear after 2 seconds
                clearTimeout(lcTimerRef.current)
                lcTimerRef.current = setTimeout(() => setLowConfidence(false), 2000)
                break

            case 'ping':
                // keep-alive — no action needed
                break

            default:
                break
        }
    }, [])

    useEffect(() => {
        if (!enabled) {
            esRef.current?.close()
            setConnected(false)
            return
        }

        const url = `${BACKEND_URL}/results?session_id=${encodeURIComponent(CALL_ID)}`
        const es = new EventSource(url)
        esRef.current = es

        es.onopen = () => setConnected(true)
        es.onerror = () => {
            setConnected(false)
            // EventSource auto-reconnects after error — no manual retry needed
        }

        // Bind individual event type listeners
        es.addEventListener('pose', handleEvent)
        es.addEventListener('analysis_result', handleEvent)
        es.addEventListener('low_confidence', handleEvent)
        es.addEventListener('ping', handleEvent)
        es.addEventListener('message', handleEvent)  // fallback

        return () => {
            es.close()
            esRef.current = null
            setConnected(false)
            clearTimeout(lcTimerRef.current)
        }
    }, [enabled, handleEvent])

    return { poseKeypoints, analysisResult, lowConfidence, phase, connected }
}
