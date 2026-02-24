# 🏏 AI Cricket Fast Bowling Release Analyzer

> **Real-time biomechanical coaching powered by Stream Vision Agents SDK**

Captures live webcam video of a fast bowler, detects the ball-release frame using YOLO pose estimation, computes four key biomechanical metrics, and generates structured AI coaching feedback via Gemini — all in real time with sub-30ms WebRTC latency.

---

## Architecture

```
Browser (React + Stream SDK)
   │  WebRTC via Stream Edge Network
   ▼
Vision Agents Agent (Python)
   ├─ ultralytics.YOLOPoseProcessor  →  Joint extraction (17 keypoints)
   ├─ ReleaseDetector                →  Rolling window, 2-heuristic detection
   ├─ BiomechanicsEngine             →  Elbow, shoulder, knee, spine angles
   ├─ ScoringEngine                  →  0–100 per-metric + weighted overall
   └─ LLMFeedbackModule (Gemini)     →  3–4 sentence coaching feedback
          │ Server-Sent Events (SSE)
          ▼
   React Sidebar (MetricsPanel + FeedbackPanel)
```

---

## Prerequisites

| Tool | Version | Purpose |
|------|---------|---------|
| Python | ≥ 3.12 | Backend runtime |
| [uv](https://docs.astral.sh/uv/) | latest | Python package manager |
| Node.js | ≥ 18 | Frontend build tool |
| npm | ≥ 9 | Frontend package manager |

---

## API Keys Required

| Service | Key | Where to get |
|---------|-----|--------------|
| **Stream** | `STREAM_API_KEY` + `STREAM_API_SECRET` | [getstream.io](https://getstream.io) → Dashboard → Create App |
| **Google AI Studio** | `GOOGLE_API_KEY` | [aistudio.google.com](https://aistudio.google.com) → Get API key |

Both services have **generous free tiers** (Stream: 333k participant-minutes/month).

---

## Installation

### 1. Clone / open project

```bash
cd CricketAnalyzer
```

### 2. Backend setup

```bash
cd backend

# Install uv (if not already installed)
pip install uv

# Install all dependencies
uv sync

# Copy and fill in your API keys
copy .env.example .env
```

Edit `backend/.env`:
```env
STREAM_API_KEY=your_key_here
STREAM_API_SECRET=your_secret_here
GOOGLE_API_KEY=your_gemini_key_here
```

### 3. Frontend setup

```bash
cd ../frontend

npm install

# Copy and fill in your keys
copy .env.example .env
```

Edit `frontend/.env`:
```env
VITE_STREAM_API_KEY=your_key_here
VITE_BACKEND_URL=http://localhost:8000
VITE_CALL_TYPE=default
VITE_CALL_ID=cricket-analysis-001
```

---

## Running

Open **two terminals**:

**Terminal 1 — Backend:**
```bash
cd backend
uv run python main.py
```
Server starts at `http://localhost:8000`.  
On first run, YOLO downloads `yolo11n-pose.pt` (~6 MB) automatically.

**Terminal 2 — Frontend:**
```bash
cd frontend
npm run dev
```
App opens at `http://localhost:5173`.

---

## Usage

1. Open `http://localhost:5173` in Chrome/Edge
2. Click **▶ Start Analysis**
3. Allow webcam access when prompted
4. Face the camera and perform a **full bowling action**
5. The AI agent joins automatically, YOLO detects your pose, and on release:
   - 🟢 **Skeleton overlay** appears on the video
   - 📐 **Biomechanical angles** populate in the sidebar
   - 🏆 **Technique score** and **injury risk** are computed
   - 🧠 **AI coaching feedback** streams in with typewriter animation
6. Repeat for the next delivery — the system auto-resets after each release

---

## Project Structure

```
CricketAnalyzer/
├── backend/
│   ├── main.py                      # FastAPI app + Vision Agents Runner
│   ├── agent.py                     # Vision Agents SDK orchestrator
│   ├── config.py                    # Ideal biomechanical ranges & weights
│   ├── pyproject.toml               # uv dependencies
│   ├── .env.example
│   ├── models/
│   │   └── schemas.py               # Pydantic data models
│   ├── utils/
│   │   └── vector_math.py           # Pure angle/vector math utilities
│   ├── vision/
│   │   └── pose_processor.py        # YOLO → PoseFrame mapping
│   ├── release_detection/
│   │   └── detector.py              # Rolling-window release detector
│   ├── biomechanics/
│   │   └── engine.py                # Elbow, shoulder, knee, spine angles
│   ├── scoring/
│   │   └── engine.py                # Config-driven 0–100 scoring
│   └── llm/
│       └── feedback.py              # Gemini coaching feedback (Vision Agents native)
│
└── frontend/
    ├── index.html
    ├── vite.config.js
    ├── package.json
    ├── .env.example
    └── src/
        ├── main.jsx                 # React entry point
        ├── App.jsx                  # Root layout & state orchestration
        ├── index.css                # Dark cricket-stadium design system
        ├── components/
        │   ├── VideoCall.jsx        # Stream React SDK WebRTC feed
        │   ├── PoseCanvas.jsx       # Canvas skeleton overlay
        │   ├── MetricsPanel.jsx     # Score arc + metric bars
        │   └── FeedbackPanel.jsx    # LLM feedback with typewriter effect
        └── hooks/
            ├── useStreamCall.js     # Stream SDK call lifecycle
            └── useAnalysisResults.js # SSE client for analysis events
```

---

## Biomechanical Metrics

| Metric | Ideal Range | Weight | Description |
|--------|-------------|--------|-------------|
| Elbow Angle | 150–175° | 30% | Arm extension at release |
| Shoulder Rotation | 30–55° | 25% | Chest opening vs. hip alignment |
| Front Knee Angle | 155–175° | 25% | Front leg stiffness at delivery |
| Spine Tilt | 10–30° | 20% | Lateral lean from vertical |

### Scoring Formula
- If within ideal range → **100 points**
- Else → `max(0, 100 − k × deviation)` where k = penalty rate per degree
- Overall = weighted sum; Grade A+ (≥90) to F (<45)
- Injury Risk: Low (≥70), Moderate (45–70), High (<45)

---

## Release Detection Logic

Two heuristics fire in a rolling window of 15 frames:

1. **Wrist-over-Shoulder** (geometric): Bowling wrist X-coordinate crosses the shoulder's X-coordinate
2. **Peak Angular Velocity** (kinematic): Elbow extension rate peaks within the window (arm fastest at release)

First heuristic to fire wins. Detector auto-resets after each release.

---

## Key Technologies

| Technology | Role |
|-----------|------|
| [Stream Vision Agents SDK](https://visionagents.ai) | WebRTC transport, YOLO processor, LLM native API |
| [Stream React SDK](https://getstream.io/video/sdk/react/) | Frontend WebRTC video feed |
| Ultralytics YOLOv11n-Pose | Real-time pose estimation (17 keypoints) |
| Google Gemini 2.0 Flash | LLM coaching feedback generation |
| FastAPI + SSE | Backend API + real-time event streaming |
| React + Vite | Frontend framework |

---

## Troubleshooting

**"Token fetch failed"** → Ensure `backend/.env` has both `STREAM_API_KEY` and `STREAM_API_SECRET`

**"No person detected"** → Stand further back, ensure full body (head to ankle) is visible

**YOLO download hangs** → Check internet connection; model downloads from Ultralytics CDN on first run

**"LLM feedback failed"** → Verify `GOOGLE_API_KEY` is valid and has Gemini API access enabled

**Camera permission denied** → Click the camera icon in the browser address bar and allow access

---

## License

MIT — Built for the Stream Vision Agents Hackathon 2026
