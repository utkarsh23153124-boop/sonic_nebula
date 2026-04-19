from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import sys, os, asyncio, shutil, io

# --- Imports from notebook logic ---
from youtube_transcript_api import YouTubeTranscriptApi
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
import edge_tts

# Add parent dir for video engine
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from podcast_video_engine import VideoPodcastEngine

# ─── Setup Dirs ──────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_DIR = os.path.join(BASE_DIR, "static_output")
os.makedirs(STATIC_DIR, exist_ok=True)

app = FastAPI(title="Sonic Nebula API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files so frontend can stream audio/video
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# ─── AI Components ────────────────────────────────────────────────────────────
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "your_groq_api_key_here")
embeddings = HuggingFaceEmbeddings(model_name="BAAI/bge-small-en")
# Using Llama 3.1 8B (Faster and higher rate limits)
llm = ChatGroq(model="llama-3.1-8b-instant", groq_api_key=GROQ_API_KEY, temperature=0)

# ─── App State ────────────────────────────────────────────────────────────────
class AppState:
    vector_store = None
    full_text = ""
    source_label = ""
    loaded_url = ""

state = AppState()

# ─── Helpers ─────────────────────────────────────────────────────────────────
def get_video_id(url: str):
    import re
    p = r"(?:v=|v%3D|youtu\.be\/|shorts\/)([A-Za-z0-9_-]{11})"
    m = re.search(p, url)
    return m.group(1) if m else None


def ingest_youtube(url: str):
    vid = get_video_id(url)
    if not vid:
        raise ValueError("Invalid YouTube URL — could not extract video ID.")
    try:
        # Try finding transcript using newer/instance API structure first
        try:
            transcript_list = YouTubeTranscriptApi().list(vid)
            try:
                transcript = transcript_list.find_transcript(['en', 'en-US', 'en-GB', 'hi', 'hi-IN'])
            except Exception:
                # If preferred languages fail, get the very first transcript available
                transcript = next(iter(transcript_list))
            data = transcript.fetch()
        except Exception:
            # Fallback to standard class-level API
            try:
                data = YouTubeTranscriptApi.get_transcript(vid)
            except AttributeError:
                data = YouTubeTranscriptApi().fetch(vid)

        if not data:
            raise ValueError("Transcript is empty or unobtainable.")

        # Extract text robustly depending on the returned object type
        if hasattr(data[0], 'text'):
            text = " ".join([t.text for t in data])
        elif isinstance(data[0], dict) and 'text' in data[0]:
            text = " ".join([t["text"] for t in data])
        else:
            text = " ".join([str(t) for t in data])

    except Exception as e:
        raise ValueError(f"Could not retrieve transcript: {str(e)}")

    _build_vector_store(text, f"YouTube: {vid}", url)


def ingest_pdf_bytes(data: bytes, filename: str):
    try:
        import pdfplumber
    except ImportError:
        raise ImportError("pdfplumber not installed. Run: pip install pdfplumber")
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        text = "\n".join(p.extract_text() or "" for p in pdf.pages)
    if not text.strip():
        raise ValueError("PDF appears to be empty or image-only (no extractable text).")
    _build_vector_store(text, f"PDF: {filename}", filename)


def _build_vector_store(text: str, label: str, source_key: str):
    state.full_text = text
    state.source_label = label
    state.loaded_url = source_key
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)
    chunks = splitter.create_documents([text])
    state.vector_store = FAISS.from_documents(chunks, embeddings)


# ─── Models ───────────────────────────────────────────────────────────────────
class TextRequest(BaseModel):
    url: str = ""
    mode: str
    user_message: str = ""


# ─── Endpoints ───────────────────────────────────────────────────────────────

@app.get("/")
def home():
    return {"status": "Nebula Core Online", "loaded": state.source_label or "None"}


@app.post("/ingest-pdf")
async def ingest_pdf(file: UploadFile = File(...)):
    """Ingest a PDF file for subsequent generation calls."""
    data = await file.read()
    try:
        ingest_pdf_bytes(data, file.filename)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "ok", "label": state.source_label}


@app.post("/generate")
async def handle_action(req: TextRequest):
    # Re-ingest YouTube if URL changed or nothing loaded
    url = req.url.strip()
    if url and url != state.loaded_url:
        try:
            ingest_youtube(url)
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))

    if not state.vector_store:
        raise HTTPException(
            status_code=400,
            detail="No source loaded. Provide a YouTube URL or upload a PDF first.",
        )

    mode = req.mode

    # ── 1. Chat ──────────────────────────────────────────────────────────────
    if mode == "chat":
        query = req.user_message or "Give a brief overview."
        docs = state.vector_store.similarity_search(query, k=4)
        context = "\n\n".join(d.page_content for d in docs)
        prompt = ChatPromptTemplate.from_messages([
            ("system",
             "You are a helpful AI assistant. Answer ONLY using this context:\n\n"
             "{context}\n\nReply in the same language the user used."),
            ("human", "{question}"),
        ])
        chain = prompt | llm | StrOutputParser()
        res = chain.invoke({"context": context, "question": query})
        return {"type": "text", "content": res}

    # ── 2. Debate ─────────────────────────────────────────────────────────────
    elif mode == "debate":
        query = req.user_message or "What are the key controversies in this content?"
        docs = state.vector_store.similarity_search(query, k=4)
        context = "\n\n".join(d.page_content for d in docs)
        prompt = ChatPromptTemplate.from_messages([
            ("system",
             "You are an intellectual debate partner. Challenge the user's view with well-reasoned "
             "counter-arguments drawn strictly from this context:\n\n{context}"),
            ("human", "{question}"),
        ])
        chain = prompt | llm | StrOutputParser()
        res = chain.invoke({"context": context, "question": query})
        return {"type": "text", "content": res}

    # ── 3. Summary ────────────────────────────────────────────────────────────
    elif mode == "summary":
        prompt = ChatPromptTemplate.from_template(
            "Summarize the following document into exactly 5 clear bullet points. "
            "Be concise and informative:\n\n{text}"
        )
        chain = prompt | llm | StrOutputParser()
        res = chain.invoke({"text": state.full_text[:8000]})
        return {"type": "text", "content": res}

    # ── 4. Audio Podcast ──────────────────────────────────────────────────────
    elif mode == "audio":
        # Generate a 2-person dialogue script
        script_prompt = ChatPromptTemplate.from_template(
            "You are a podcast script writer. Convert the following content into a natural, "
            "engaging 2-minute spoken dialogue between two hosts: Alex (analytical, male) and Sam (curious, female). "
            "Format STRICTLY as:\nAlex: ...\nSam: ...\nAlex: ...\n\nContent:\n{text}"
        )
        chain = script_prompt | llm | StrOutputParser()
        script = chain.invoke({"text": state.full_text[:6000]})

        # Parse lines and generate TTS for each
        import re
        lines = [l.strip() for l in script.split("\n") if l.strip()]
        segments = []
        for line in lines:
            m = re.match(r"^(Alex|Sam):\s*(.+)$", line, re.IGNORECASE)
            if m:
                segments.append((m.group(1).capitalize(), m.group(2).strip()))

        if not segments:
            return {"type": "text", "content": script}  # fallback: return raw script

        voice_map = {"Alex": "en-US-GuyNeural", "Sam": "en-US-AvaNeural"}
        seg_paths = []

        for idx, (speaker, text) in enumerate(segments):
            tmp_path = os.path.join(STATIC_DIR, f"_tmp_seg_{idx}.mp3")
            communicate = edge_tts.Communicate(text, voice_map.get(speaker, "en-US-GuyNeural"))
            await communicate.save(tmp_path)
            seg_paths.append(tmp_path)

        # Concatenate MP3 files at binary level (no ffmpeg required)
        out_filename = "podcast_audio.mp3"
        out_path = os.path.join(STATIC_DIR, out_filename)
        with open(out_path, "wb") as out_f:
            for seg_path in seg_paths:
                with open(seg_path, "rb") as seg_f:
                    out_f.write(seg_f.read())

        # Cleanup tmp segments
        for p in seg_paths:
            try:
                os.remove(p)
            except Exception:
                pass

        return {"type": "audio", "content": f"http://localhost:8000/static/{out_filename}"}

    # ── 5. Video Podcast ──────────────────────────────────────────────────────
    elif mode == "video":
        # Generate structured [Speaker]: text [Visual: scene] script
        script_prompt = ChatPromptTemplate.from_template(
            "Create a 3-minute cinematic video podcast script with 6-8 segments between Alex and Sam. "
            "STRICT format (one segment per line):\n"
            "[Alex]: <dialogue text> [Visual: <short scene description>]\n"
            "[Sam]: <dialogue text> [Visual: <short scene description>]\n\n"
            "Make it engaging and educational. Source content:\n{text}"
        )
        chain = script_prompt | llm | StrOutputParser()
        script = chain.invoke({"text": state.full_text[:6000]})

        engine = VideoPodcastEngine()
        out_filename = "podcast_video.mp4"
        out_path = os.path.join(STATIC_DIR, out_filename)

        try:
            path = await engine.build_video(script, out_path)
            if path:
                return {"type": "video", "content": f"http://localhost:8000/static/{out_filename}"}
            else:
                raise HTTPException(status_code=500, detail="Video engine returned no output.")
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Video generation failed: {str(e)}")

    return {"type": "error", "content": f"Unknown mode: {mode}"}
