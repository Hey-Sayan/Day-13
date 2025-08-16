# Day 13 – Voice Agent (STT + TTS Refactor)

Refactored conversational bot with clean separation of concerns:
- **/services/ttsService.js**: Murf TTS wrapper
- **server.cjs**: Node proxy + logging + CORS
- **audio_server.py**: Flask STT using open-source Whisper
- **schemas.py**: Pydantic models
- **index.html**: Simple UI for recording/transcribing and TTS

## Prerequisites
- Node 18+
- Python 3.10+
- FFmpeg installed and on PATH
- (Optional) GPU for faster Whisper

## Setup

### 1 Backend – Node (Murf TTS)
```bash
cp .env.example .env   # fill MURF_API_KEY
npm install
npm run start
# → http://localhost:5050/health
