from fastapi import APIRouter, HTTPException, Form, UploadFile, File
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional
import os

from ..services.video_service import VideoService

router = APIRouter(prefix="/video", tags=["video"])

# Pydantic models
class VideoGenerationRequest(BaseModel):
    prompt: str
    duration: Optional[int] = 10
    voice_text: Optional[str] = None

class VideoGenerationResponse(BaseModel):
    success: bool
    video_url: Optional[str] = None
    message: str
    error: Optional[str] = None

# Initialize video service
video_service = VideoService()

@router.post("/generate", response_model=VideoGenerationResponse)
async def generate_video(request: VideoGenerationRequest):
    """
    Generate AI video based on user prompt
    """
    try:
        # Validate input
        if not request.prompt or len(request.prompt.strip()) < 5:
            raise HTTPException(status_code=400, detail="Prompt must be at least 5 characters long")
        
        if request.duration and (request.duration < 5 or request.duration > 60):
            raise HTTPException(status_code=400, detail="Duration must be between 5 and 60 seconds")
        
        # Generate video
        result = await video_service.generate_video(
            prompt=request.prompt,
            duration=request.duration or 10,
            voice_text=request.voice_text
        )
        
        if result["success"]:
            # Return relative URL for frontend
            video_filename = os.path.basename(result["video_path"])
            video_url = f"/api/v1/video/download/{video_filename}"
            
            return VideoGenerationResponse(
                success=True,
                video_url=video_url,
                message=result["message"]
            )
        else:
            return VideoGenerationResponse(
                success=False,
                message=result["message"],
                error=result.get("error")
            )
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@router.get("/download/{filename}")
async def download_video(filename: str):
    """
    Download generated video file
    """
    file_path = f"outputs/{filename}"
    
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Video file not found")
    
    return FileResponse(
        file_path,
        media_type="video/mp4",
        filename=filename
    )

@router.get("/status")
async def get_status():
    """
    Get API status and available services
    """
    return {
        "status": "online",
        "services": {
            "pexels": bool(os.getenv("PEXELS_API_KEY")),
            "gemini": bool(os.getenv("GOOGLE_API_KEY")),
            "elevenlabs": bool(os.getenv("ELEVENLABS_API_KEY"))
        },
        "ai_provider": "Google Gemini"
    }
