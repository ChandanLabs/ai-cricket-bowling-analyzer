/**
 * VideoCall.jsx — Stream WebRTC video feed with local camera preview.
 *
 * Renders the local participant's camera feed using Stream React SDK
 * and exposes the underlying video element ref for PoseCanvas overlay.
 */

import { useEffect, useRef } from 'react'
import {
    StreamVideo,
    StreamCall,
    useCall,
    useCallStateHooks,
} from '@stream-io/video-react-sdk'

// ─── Inner component (must be inside <StreamCall>) ──────────────────────────

function LocalVideoRenderer({ onVideoElement }) {
    const call = useCall()
    const { useLocalParticipant } = useCallStateHooks()
    const localParticipant = useLocalParticipant()
    const videoRef = useRef(null)

    // Bind the local video stream to the <video> element
    useEffect(() => {
        const videoEl = videoRef.current
        if (!videoEl || !localParticipant?.videoStream) return

        videoEl.srcObject = localParticipant.videoStream
        videoEl.play().catch(() => { })

        return () => {
            videoEl.srcObject = null
        }
    }, [localParticipant?.videoStream])

    // Expose video element to parent for PoseCanvas overlay
    useEffect(() => {
        if (onVideoElement) onVideoElement(videoRef.current)
    }, [onVideoElement])

    if (!localParticipant) {
        return (
            <div className="video-placeholder">
                <div className="video-placeholder-icon">🎥</div>
                <p>Awaiting camera access…</p>
            </div>
        )
    }

    return (
        <video
            ref={videoRef}
            id="local-camera-feed"
            autoPlay
            playsInline
            muted
            style={{ width: '100%', height: '100%', objectFit: 'cover' }}
        />
    )
}

// ─── Public VideoCall component ──────────────────────────────────────────────

/**
 * VideoCall — wraps Stream SDK providers and renders local camera feed.
 *
 * @param {Object}   props
 * @param {import('@stream-io/video-react-sdk').StreamVideoClient} props.client
 * @param {import('@stream-io/video-react-sdk').Call}              props.call
 * @param {(el: HTMLVideoElement|null) => void}                    props.onVideoElement
 */
export function VideoCall({ client, call, onVideoElement }) {
    if (!client || !call) {
        return (
            <div className="video-placeholder">
                <div className="video-placeholder-icon">🏏</div>
                <p>Press <strong>Start Analysis</strong> to connect</p>
                <p style={{ fontSize: '0.78rem', marginTop: 4 }}>
                    Camera access required
                </p>
            </div>
        )
    }

    return (
        <StreamVideo client={client}>
            <StreamCall call={call}>
                <LocalVideoRenderer onVideoElement={onVideoElement} />
            </StreamCall>
        </StreamVideo>
    )
}
