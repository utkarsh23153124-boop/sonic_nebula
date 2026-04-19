# 🌌 Sonic Nebula: AI Video Podcast Engine

Sonic Nebula is a powerful, multi-modal AI platform that transforms static content (YouTube videos or PDF documents) into dynamic, cinematic experiences. Whether you need a quick summary, an interactive chat with your data, or a fully synthesized 2-person video podcast, Sonic Nebula handles it all in minutes.

![Project Preview](https://image.pollinations.ai/prompt/cinematic%20futuristic%20podcast%20studio%20with%20neon%20lights%20and%20ai%20avatars?width=1280&height=400&nologo=true)

## 🚀 Key Features

- **Multi-Source Ingestion**: Paste a YouTube URL or drop a PDF—Sonic Nebula parses the context instantly.
- **AI-Powered Modes**:
    - 💬 **Chat**: Deep dive into your content with an intelligent AI assistant.
    - ⚖️ **Debate**: Challenge your assumptions with AI-driven counter-arguments.
    - 📝 **Summary**: Get a structured, 5-point bulleted breakdown.
    - 🎙️ **Audio Podcast**: High-quality TTS dialogue between two hosts (Alex & Sam).
    - 🎬 **Video Podcast**: A cinematic MP4 output with AI voices, dynamic imagery, and captions.
- **Cinematic Production**: Uses **Groq (Llama 3.1 8B)** for lightning-fast scripts and **Edge-TTS** for human-like voices.

## 🛠️ Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React, Vite, Axios, Lucide Icons, Custom CSS (Glassmorphism) |
| **Backend** | Python, FastAPI, Uvicorn |
| **AI / LLM** | Groq (Llama 3.1 8B), LangChain, FAISS (Vector DB) |
| **Visuals** | Pollinations AI (Image Gen), MoviePy (Video Assembly) |
| **Audio** | Edge-TTS (Microsoft Neural Voices) |

## 📦 Installation & Setup

### 1. Prerequisites
- Python 3.10+
- Node.js & npm
- [ImageMagick](https://imagemagick.org/) (Required for Video captions)

### 2. Backend Setup
```bash
cd backend
pip install -r requirements.txt
# If requirements.txt is missing:
pip install fastapi uvicorn langchain-groq langchain-community sentence-transformers faiss-cpu edge-tts pdfplumber moviepy
```

### 3. Frontend Setup
```bash
cd web-ui
npm install
```

## 🏃 Running locally

### Start the Backend
```bash
cd backend
python -m uvicorn main:app --reload --port 8000
```
*Note: The first run may take 2-3 minutes to download the HuggingFace embeddings model.*

### Start the Frontend
```bash
cd web-ui
npm run dev
```
Open [http://localhost:5173](http://localhost:5173) in your browser.

## 📂 Project Structure

```text
podcast_project/
├── backend/
│   └── main.py              # FastAPI server & RAG logic
├── web-ui/
│   ├── src/
│   │   ├── App.jsx          # React Core
│   │   └── index.css        # Premium Design System
├── podcast_video_engine.py  # Core Video Synthesis Engine
├── static_output/           # Generated Assets (MP3/MP4)
└── README.md                # Project Documentation
```

## ⚠️ Important Notes

- **API Limits**: The project uses Groq's free tier. If you hit rate limits, wait a few minutes or switch API keys in `main.py`.
- **ImageMagick**: On Windows, ensure ImageMagick is installed and its path is added to MoviePy's configuration for text overlays to work in video mode.
- **Port Conflict**: Ensure port `8000` is free before starting the backend.

---
Developed with ❤️ by [Utkarsh]
