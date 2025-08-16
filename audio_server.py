import os
import uuid
import time
import base64
import logging
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import requests

# --- Whisper (offline fallback) ---
import whisper

# --- Optional Gemini (LLM) ---
try:
    import google.generativeai as genai
except Exception:
    genai = None

# --- gTTS fallback ---
from gtts import gTTS

# --------- ENV + Setup ---------
load_dotenv()

ASSEMBLYAI_API_KEY = os.getenv("ASSEMBLYAI_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
MURF_API_KEY = os.getenv("MURF_API_KEY", "")
MURF_VOICE_ID = os.getenv("MURF_VOICE_ID", "ariana")

STATIC_DIR = os.path.join("static", "audio")
os.makedirs(STATIC_DIR, exist_ok=True)

# Whisper model (small = faster, medium/large = better accuracy)
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "small")
whisper_model = whisper.load_model(WHISPER_MODEL)

# Logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("voice-agent")

app = FastAPI(title="Voice Conversational Agent")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --------- Schemas ---------
class VoiceChatResponse(BaseModel):
    transcript: str
    reply: str
    audio_url: str

# --------- Helpers ---------
def transcribe(audio_bytes: bytes, mime_type: str) -> str:
    """ Try AssemblyAI, fallback to Whisper """
    if ASSEMBLYAI_API_KEY:
        try:
            logger.info("Using AssemblyAI for STT")
            # Upload to AssemblyAI
            up = requests.post(
                "https://api.assemblyai.com/v2/upload",
                headers={"authorization": ASSEMBLYAI_API_KEY, "content-type": "application/octet-stream"},
                data=audio_bytes,
                timeout=60,
            )
            up.raise_for_status()
            upload_url = up.json()["upload_url"]

            # Start transcription
            job = requests.post(
                "https://api.assemblyai.com/v2/transcript",
                headers={"authorization": ASSEMBLYAI_API_KEY, "content-type": "application/json"},
                json={"audio_url": upload_url},
                timeout=30,
            )
            job.raise_for_status()
            tid = job.json()["id"]

            # Poll
            while True:
                res = requests.get(
                    f"https://api.assemblyai.com/v2/transcript/{tid}",
                    headers={"authorization": ASSEMBLYAI_API_KEY},
                    timeout=30,
                )
                res.raise_for_status()
                data = res.json()
                if data["status"] == "completed":
                    return data["text"]
                if data["status"] == "error":
                    raise RuntimeError(f"AssemblyAI error: {data.get('error')}")
                time.sleep(1.2)
        except Exception as e:
            logger.warning(f"AssemblyAI failed, falling back to Whisper: {e}")

    # Whisper fallback
    logger.info("Using Whisper fallback for STT")
    import tempfile
    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
        tmp.write(audio_bytes)
        tmp.flush()
        result = whisper_model.transcribe(tmp.name, fp16=False)
        return result.get("text", "").strip()

def chat(prompt: str) -> str:
    """ Try Gemini, fallback to safe echo """
    if GEMINI_API_KEY and genai:
        try:
            logger.info("Using Gemini for LLM")
            genai.configure(api_key=GEMINI_API_KEY)
            model = genai.GenerativeModel("gemini-1.5-flash")
            result = model.generate_content(prompt)
            return (result.text or "").strip()
        except Exception as e:
            logger.warning(f"Gemini failed: {e}")

    return f"(LLM not available) You said: {prompt}"

def tts(text: str) -> str:
    """ Try Murf, fallback to gTTS """
    if MURF_API_KEY:
        try:
            logger.info("Using Murf for TTS")
            url = "https://api.murf.ai/v1/speech/synthesize"
            payload = {
                "voiceId": MURF_VOICE_ID,
                "text": text,
                "format": "MP3",
                "sampleRate": 24000,
            }
            headers = {"Authorization": f"Bearer {MURF_API_KEY}", "Content-Type": "application/json"}
            r = requests.post(url, headers=headers, json=payload, timeout=60)
            r.raise_for_status()
            data = r.json()

            audio_url = data.get("audioUrl") or data.get("audioURL")
            if audio_url:
                a = requests.get(audio_url, timeout=60)
                a.raise_for_status()
                fname = f"{uuid.uuid4().hex}.mp3"
                fpath = os.path.join(STATIC_DIR, fname)
                with open(fpath, "wb") as f:
                    f.write(a.content)
                return f"/static/audio/{fname}"

            b64 = data.get("audio", {}).get("data") or data.get("audioBase64")
            if b64:
                audio_bytes = base64.b64decode(b64)
                fname = f"{uuid.uuid4().hex}.mp3"
                fpath = os.path.join(STATIC_DIR, fname)
                with open(fpath, "wb") as f:
                    f.write(audio_bytes)
                return f"/static/audio/{fname}"
        except Exception as e:
            logger.warning(f"Murf failed: {e}")

    logger.info("Using gTTS fallback for TTS")
    tts = gTTS(text)
    fname = f"{uuid.uuid4().hex}.mp3"
    fpath = os.path.join(STATIC_DIR, fname)
    tts.save(fpath)
    return f"/static/audio/{fname}"

# --------- Routes ---------
@app.get("/api/health")
def health():
    return {"ok": True}

@app.post("/api/voice-chat", response_model=VoiceChatResponse)
async def voice_chat(file: UploadFile = File(...)):
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio upload")

    # 1. STT
    transcript = transcribe(audio_bytes, file.content_type or "audio/webm")

    # 2. LLM
    prompt = (
        "You are a helpful, concise assistant. Keep replies short (2-4 sentences).\n\n"
        f"User said: {transcript}\n\nAssistant:"
    )
    reply_text = chat(prompt) or "Sorry, I couldn’t think of a response."

    # 3. TTS
    audio_url = tts(reply_text)

    return VoiceChatResponse(transcript=transcript, reply=reply_text, audio_url=audio_url)
