/**
 * PoseCanvas.jsx — Canvas overlay that draws YOLO pose skeleton on the video.
 *
 * Renders a <canvas> element absolutely positioned over the video feed.
 * On every update to `keypoints`, it clears the canvas and redraws all
 * visible joints and bone connections with neon-green styling.
 *
 * COCO skeleton bone pairs (index references in PoseKeypoints object):
 *   Torso, arms, and legs are drawn as connecting line segments.
 */

import { useCallback, useEffect, useRef } from 'react'

// ─── Bone connection definitions ─────────────────────────────────────────────
// Each entry is [joint_a, joint_b] using PoseKeypoints field names
const BONE_PAIRS = [
    // Spine / torso
    ['left_shoulder', 'right_shoulder'],
    ['left_hip', 'right_hip'],
    ['left_shoulder', 'left_hip'],
    ['right_shoulder', 'right_hip'],
    // Right arm (bowling arm)
    ['right_shoulder', 'right_elbow'],
    ['right_elbow', 'right_wrist'],
    // Left arm
    ['left_shoulder', 'left_elbow'],
    ['left_elbow', 'left_wrist'],
    // Right leg
    ['right_hip', 'right_knee'],
    ['right_knee', 'right_ankle'],
    // Left leg (front leg)
    ['left_hip', 'left_knee'],
    ['left_knee', 'left_ankle'],
    // Head
    ['nose', 'left_shoulder'],
    ['nose', 'right_shoulder'],
]

const JOINT_RADIUS = 5
const BONE_LINE_WIDTH = 2.5
const JOINT_COLOR = '#00e676'
const BONE_COLOR = 'rgba(0, 230, 118, 0.65)'
const BOWLING_ARM_COLOR = '#00b0ff'  // highlight bowling arm in blue

const BOWLING_ARM_JOINTS = new Set(['right_shoulder', 'right_elbow', 'right_wrist'])
const BOWLING_ARM_BONES = new Set(['right_shoulder-right_elbow', 'right_elbow-right_wrist'])

/**
 * Extracts (x, y) from a keypoints object by joint name.
 * Returns null if the joint is not present (i.e. low confidence).
 *
 * @param {Object} keypoints - PoseKeypoints dict from backend
 * @param {string} name      - Joint attribute name
 * @param {number} sx        - X scale factor (canvas/video ratio)
 * @param {number} sy        - Y scale factor
 * @returns {{x: number, y: number}|null}
 */
function getJoint(keypoints, name, sx, sy) {
    const j = keypoints?.[name]
    if (!j) return null
    return { x: j.x * sx, y: j.y * sy }
}

/**
 * PoseCanvas — draws the skeleton overlay on top of the video feed.
 *
 * @param {Object}       props
 * @param {HTMLVideoElement|null} props.videoEl   - The source video element (for dimensions)
 * @param {Object|null}           props.keypoints - PoseKeypoints from useAnalysisResults
 */
export function PoseCanvas({ videoEl, keypoints }) {
    const canvasRef = useRef(null)

    const draw = useCallback(() => {
        const canvas = canvasRef.current
        const video = videoEl
        if (!canvas || !video) return

        const { videoWidth, videoHeight, clientWidth, clientHeight } = video
        const cw = clientWidth || canvas.width
        const ch = clientHeight || canvas.height

        // Resize canvas to match display size
        if (canvas.width !== cw || canvas.height !== ch) {
            canvas.width = cw
            canvas.height = ch
        }

        const ctx = canvas.getContext('2d')
        ctx.clearRect(0, 0, cw, ch)

        if (!keypoints) return

        // Scale factors: backend returns pixel coords in the original video frame
        const sx = cw / (videoWidth || cw)
        const sy = ch / (videoHeight || ch)

        // Draw bones
        BONE_PAIRS.forEach(([nameA, nameB]) => {
            const a = getJoint(keypoints, nameA, sx, sy)
            const b = getJoint(keypoints, nameB, sx, sy)
            if (!a || !b) return

            const boneKey = `${nameA}-${nameB}`
            const isBowlArm = BOWLING_ARM_BONES.has(boneKey)

            ctx.beginPath()
            ctx.moveTo(a.x, a.y)
            ctx.lineTo(b.x, b.y)
            ctx.strokeStyle = isBowlArm ? BOWLING_ARM_COLOR : BONE_COLOR
            ctx.lineWidth = isBowlArm ? BONE_LINE_WIDTH + 1 : BONE_LINE_WIDTH
            ctx.lineCap = 'round'
            ctx.stroke()
        })

        // Draw joints
        Object.entries(keypoints).forEach(([name, joint]) => {
            if (!joint) return
            const x = joint.x * sx
            const y = joint.y * sy
            const isBowlArm = BOWLING_ARM_JOINTS.has(name)

            // Outer glow
            ctx.beginPath()
            ctx.arc(x, y, JOINT_RADIUS + 3, 0, Math.PI * 2)
            ctx.fillStyle = isBowlArm
                ? 'rgba(0, 176, 255, 0.18)'
                : 'rgba(0, 230, 118, 0.15)'
            ctx.fill()

            // Joint dot
            ctx.beginPath()
            ctx.arc(x, y, JOINT_RADIUS, 0, Math.PI * 2)
            ctx.fillStyle = isBowlArm ? BOWLING_ARM_COLOR : JOINT_COLOR
            ctx.fill()
        })
    }, [videoEl, keypoints])

    // Redraw whenever keypoints change
    useEffect(() => {
        draw()
    }, [draw])

    // Redraw on window resize
    useEffect(() => {
        const onResize = () => draw()
        window.addEventListener('resize', onResize)
        return () => window.removeEventListener('resize', onResize)
    }, [draw])

    return (
        <canvas
            ref={canvasRef}
            className="pose-canvas-overlay"
            aria-hidden="true"
        />
    )
}
