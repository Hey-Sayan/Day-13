# schemas.py - pydantic models for request/response validation

from pydantic import BaseModel, Field
from typing import Optional

# If you later switch Python STT to FastAPI, you can use these directly in endpoints.

class STTRequest(BaseModel):
    # Reserved for future JSON-based STT; for now, we accept multipart/form-data
    language: Optional[str] = Field(default=None, description="Hint language code, e.g., 'en'")

class STTResponse(BaseModel):
    text: str
    duration: Optional[float] = Field(default=None, description="Audio duration in seconds, if available.")

class TTSRequest(BaseModel):
    text: str
    voiceId: Optional[str] = "ariana"

class TTSResponse(BaseModel):
    # match Murf typical response shape; adjust if their API changes
    audioUrl: str | None = None
    # You can add fields as needed
