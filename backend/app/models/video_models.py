from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

class VideoRequest(BaseModel):
    prompt: str = Field(..., min_length=5, max_length=500)
    duration: int = Field(default=10, ge=5, le=60)
    voice_text: Optional[str] = Field(None, max_length=1000)
    voice_type: Optional[str] = Field(default="Bella")
    
class VideoResponse(BaseModel):
    id: str
    prompt: str
    status: str  # "processing", "completed", "failed"
    video_url: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None

class VideoMetadata(BaseModel):
    duration: float
    resolution: str
    file_size: int
    format: str
