import os
import requests
from moviepy import VideoFileClip, concatenate_videoclips
import hashlib
import logging
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)

class VideoService:
    def __init__(self):
        self.pexels_api_key = os.getenv("PEXELS_API_KEY")
        
    async def generate_video(self, prompt: str, duration: int = 10, voice_text: str = None) -> Dict:
        try:
            logger.info(f"Starting simple video generation...")
            
            # Use fallback keywords
            keywords = ['nature', 'peaceful', 'forest']
            
            # Search and download videos
            video_files = await self._search_and_download_videos(keywords, duration)
            
            if video_files:
                final_video_path = await self._create_simple_video(video_files, duration, voice_text)
                
                return {
                    "success": True,
                    "video_path": final_video_path,
                    "message": "Video generated with simple processing"
                }
            else:
                raise Exception("No videos available")
            
        except Exception as e:
            logger.error(f"Error: {e}")
            return {"success": False, "error": str(e), "message": "Failed"}
    
    async def _search_and_download_videos(self, keywords: List[str], target_duration: int) -> List[str]:
        video_files = []
        
        for keyword in keywords:
            try:
                headers = {"Authorization": self.pexels_api_key}
                url = "https://api.pexels.com/videos/search"
                params = {"query": keyword, "per_page": 3}
                
                response = requests.get(url, headers=headers, params=params, timeout=10)
                
                if response.status_code == 200:
                    data = response.json()
                    if "videos" in data and data["videos"]:
                        for video in data["videos"][:1]:
                            video_files_list = video.get("video_files", [])
                            if video_files_list:
                                video_url = video_files_list[0].get("link")
                                if video_url:
                                    video_file_path = await self._download_video(video_url, keyword)
                                    if video_file_path:
                                        video_files.append(video_file_path)
                                        break
                
                if len(video_files) >= 2:
                    break
                    
            except Exception as e:
                logger.error(f"Error with {keyword}: {e}")
                continue
        
        return video_files
    
    async def _download_video(self, url: str, filename_prefix: str) -> Optional[str]:
        try:
            response = requests.get(url, stream=True, timeout=30)
            if response.status_code == 200:
                safe_prefix = re.sub(r'[^a-zA-Z0-9]', '_', filename_prefix)
                file_hash = hashlib.md5(url.encode()).hexdigest()[:8]
                filename = f"uploads/{safe_prefix}_{file_hash}.mp4"
                
                os.makedirs("uploads", exist_ok=True)
                
                with open(filename, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                
                if os.path.exists(filename) and os.path.getsize(filename) > 0:
                    return filename
                    
        except Exception as e:
            logger.error(f"Download error: {e}")
            return None
    
    async def _create_simple_video(self, video_files: List[str], target_duration: int, voice_text: str) -> str:
        try:
            clips = []
            current_duration = 0
            
            for video_file in video_files:
                if current_duration >= target_duration:
                    break
                
                clip = VideoFileClip(video_file)
                remaining_time = target_duration - current_duration
                clip_duration = min(clip.duration, remaining_time, 3.0)
                
                # Try with_duration method
                processed_clip = clip.with_duration(clip_duration)
                clips.append(processed_clip)
                current_duration += clip_duration
                
                logger.info(f"Added clip: {clip_duration}s, total: {current_duration}s")
            
            # Concatenate clips
            if len(clips) == 1:
                final_clip = clips[0]
            else:
                final_clip = concatenate_videoclips(clips)
            
            # Export
            output_filename = f"outputs/simple_video_{hashlib.md5(str(video_files).encode()).hexdigest()[:8]}.mp4"
            os.makedirs("outputs", exist_ok=True)
            
            final_clip.write_videofile(output_filename, codec='libx264')
            
            # Cleanup
            for clip in clips:
                clip.close()
            final_clip.close()
            
            return output_filename
            
        except Exception as e:
            logger.error(f"Simple video creation error: {e}")
            raise e
