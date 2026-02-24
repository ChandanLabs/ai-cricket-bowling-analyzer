/**
 * useStreamCall.js — Stream Video SDK call management hook.
 *
 * Handles:
 *  - Fetching a user token from the backend /token endpoint
 *  - Initialising the StreamVideoClient
 *  - Creating and joining the analysis call
 *  - Providing call state to consumers
 */

import { useEffect, useRef, useState, useCallback } from 'react'
import { StreamVideoClient } from '@stream-io/video-react-sdk'

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000'
const CALL_TYPE = import.meta.env.VITE_CALL_TYPE || 'default'
const CALL_ID = import.meta.env.VITE_CALL_ID || 'cricket-analysis-001'

/**
 * Generate a stable guest user ID from the browser session.
 * @returns {string} Unique user ID.
 */
function getGuestUserId() {
    let id = sessionStorage.getItem('cricket_user_id')
    if (!id) {
        id = `bowler_${Math.random().toString(36).slice(2, 9)}`
        sessionStorage.setItem('cricket_user_id', id)
    }
    return id
}

/**
 * @typedef {Object} StreamCallState
 * @property {import('@stream-io/video-react-sdk').Call|null} call    - Active call object
 * @property {import('@stream-io/video-react-sdk').StreamVideoClient|null} client - SDK client
 * @property {'idle'|'connecting'|'connected'|'error'} status         - Connection state
 * @property {string|null} error                                        - Error message
 * @property {() => void} connect                                       - Initiate connection
 * @property {() => Promise<void>} disconnect                           - Leave and disconnect
 */

/**
 * Hook that manages a Stream Video call lifecycle.
 *
 * @returns {StreamCallState}
 */
export function useStreamCall() {
    const [call, setCall] = useState(null)
    const [client, setClient] = useState(null)
    const [status, setStatus] = useState('idle')        // idle | connecting | connected | error
    const [error, setError] = useState(null)

    const clientRef = useRef(null)
    const callRef = useRef(null)

    const connect = useCallback(async () => {
        if (status === 'connecting' || status === 'connected') return

        setStatus('connecting')
        setError(null)

        const userId = getGuestUserId()
        const userName = 'Bowler'

        try {
            // 1. Fetch Stream token + API key from backend
            const res = await fetch(`${BACKEND_URL}/token`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ user_id: userId, user_name: userName }),
            })

            if (!res.ok) throw new Error(`Token fetch failed: ${res.status}`)
            const { token, api_key, call_id, call_type } = await res.json()

            // 2. Initialise StreamVideoClient
            const videoClient = new StreamVideoClient({
                apiKey: api_key || import.meta.env.VITE_STREAM_API_KEY,
                user: { id: userId, name: userName, type: 'guest' },
                token,
            })

            clientRef.current = videoClient

            // 3. Create / get the call object
            const callObj = videoClient.call(call_type || CALL_TYPE, call_id || CALL_ID)
            callRef.current = callObj

            // 4. Join the call — camera ON, mic OFF (analysis-only)
            await callObj.join({
                create: true,
                data: {
                    settings_override: {
                        video: { enabled: true },
                        audio: { noise_cancellation: { mode: 'disabled' } },
                    },
                },
            })

            setClient(videoClient)
            setCall(callObj)
            setStatus('connected')

            // 5. Tell backend to join the same call with the AI agent
            await fetch(`${BACKEND_URL}/start-agent`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ call_type: call_type || CALL_TYPE, call_id: call_id || CALL_ID }),
            }).catch(err => console.warn('start-agent request failed (non-fatal):', err))

        } catch (err) {
            console.error('Stream call connection failed:', err)
            setError(err.message || 'Connection failed')
            setStatus('error')
        }
    }, [status])

    const disconnect = useCallback(async () => {
        try {
            await callRef.current?.leave()
            await clientRef.current?.disconnectUser()
        } catch (err) {
            console.warn('Disconnect error (non-fatal):', err)
        } finally {
            setCall(null)
            setClient(null)
            setStatus('idle')
            callRef.current = null
            clientRef.current = null
        }
    }, [])

    // Cleanup on unmount
    useEffect(() => {
        return () => {
            disconnect()
        }
    }, [disconnect])

    return { call, client, status, error, connect, disconnect }
}
