import os
import requests
import google.generativeai as genai
from elevenlabs import generate, save
from moviepy.editor import VideoFileClip, CompositeVideoClip, TextClip, AudioFileClip
import tempfile
import asyncio
from typing import List, Dict, Optional
import json
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class VideoService:
    def __init__(self):
        self.pexels_api_key = os.getenv("PEXELS_API_KEY")
        self.google_api_key = os.getenv("GOOGLE_API_KEY")
        self.elevenlabs_api_key = os.getenv("ELEVENLABS_API_KEY")
        
        # Initialize Google Gemini
        if self.google_api_key:
            genai.configure(api_key=self.google_api_key)
            self.model = genai.GenerativeModel('gemini-1.5-flash')
        else:
            logger.warning("Google API key not found")
            self.model = None
        
    async def generate_video(self, prompt: str, duration: int = 10, voice_text: str = None) -> Dict:
        """
        Main function to generate AI video
        """
        try:
            logger.info(f"Starting video generation for prompt: {prompt[:50]}...")
            
            # Step 1: Analyze prompt and get video keywords
            video_keywords = await self._analyze_prompt_for_videos(prompt)
            logger.info(f"Generated keywords: {video_keywords}")
            
            # Step 2: Search and download relevant videos
            video_files = await self._search_and_download_videos(video_keywords, duration)
            logger.info(f"Downloaded {len(video_files)} video files")
            
            # Step 3: Generate AI voice if text provided
            audio_file = None
            if voice_text and voice_text.strip():
                audio_file = await self._generate_voice(voice_text)
                logger.info(f"Generated voice file: {audio_file}")
            
            # Step 4: Create composite video
            final_video_path = await self._create_composite_video(
                video_files, audio_file, voice_text, duration
            )
            
            logger.info(f"Video generation completed: {final_video_path}")
            
            return {
                "success": True,
                "video_path": final_video_path,
                "message": "Video generated successfully"
            }
            
        except Exception as e:
            logger.error(f"Error in video generation: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to generate video"
            }
    
    async def _analyze_prompt_for_videos(self, prompt: str) -> List[str]:
        """
        Use Google Gemini to analyze prompt and extract video search keywords
        """
        try:
            if not self.model:
                logger.warning("Gemini model not available, using fallback keyword extraction")
                return self._fallback_keyword_extraction(prompt)
            
            # Create a detailed prompt for Gemini
            analysis_prompt = f"""
            Analyze this video prompt and extract 3-5 specific visual keywords that would be perfect for searching stock videos on Pexels.

            Video Prompt: "{prompt}"

            Requirements:
            - Focus on concrete, visual elements (not abstract concepts)
            - Use keywords that would find high-quality stock footage
            - Prioritize elements that can be easily found in stock video libraries
            - Return ONLY a JSON array of strings, nothing else

            Example response: ["sunset", "ocean waves", "mountain landscape", "birds flying"]

            Your response:
            """
            
            response = self.model.generate_content(analysis_prompt)
            keywords_text = response.text.strip()
            
            # Try to parse as JSON
            try:
                # Remove any markdown formatting if present
                if keywords_text.startswith('```
                    keywords_text = keywords_text.replace('```json', '').replace('```
                elif keywords_text.startswith('```'):
                    keywords_text = keywords_text.replace('```
                
                keywords = json.loads(keywords_text)
                
                # Validate that we have a list of strings
                if isinstance(keywords, list) and all(isinstance(k, str) for k in keywords):
                    return keywords[:5]  # Limit to 5 keywords
                else:
                    raise ValueError("Invalid format")
                    
            except (json.JSONDecodeError, ValueError):
                logger.warning(f"Failed to parse Gemini response as JSON: {keywords_text}")
                # Try to extract keywords manually from the response
                return self._extract_keywords_from_text(keywords_text, prompt)
                
        except Exception as e:
            logger.error(f"Error analyzing prompt with Gemini: {e}")
            return self._fallback_keyword_extraction(prompt)
    
    def _extract_keywords_from_text(self, text: str, original_prompt: str) -> List[str]:
        """
        Extract keywords manually from Gemini response text
        """
        # Look for quoted words or common patterns
        import re
        
        # Try to find quoted keywords
        quoted_words = re.findall(r'"([^"]*)"', text)
        if quoted_words:
            return quoted_words[:5]
        
        # Look for comma-separated words
        if ',' in text:
            words = [word.strip().strip('"\'') for word in text.split(',')]
            return [w for w in words if w and len(w) > 2][:5]
        
        # Fallback to original prompt analysis
        return self._fallback_keyword_extraction(original_prompt)
    
    def _fallback_keyword_extraction(self, prompt: str) -> List[str]:
        """
        Fallback keyword extraction if Gemini fails
        """
        # Simple keyword extraction based on common patterns
        common_video_keywords = {
            'sunset', 'sunrise', 'ocean', 'beach', 'mountain', 'forest', 'city', 'skyline',
            'nature', 'landscape', 'people', 'office', 'business', 'technology', 'food',
            'travel', 'car', 'road', 'building', 'clouds', 'water', 'trees', 'flowers',
            'animals', 'birds', 'waves', 'fire', 'snow', 'rain', 'storm', 'peaceful'
        }
        
        words = prompt.lower().split()
        found_keywords = []
        
        for word in words:
            clean_word = re.sub(r'[^a-z]', '', word)
            if clean_word in common_video_keywords:
                found_keywords.append(clean_word)
        
        # If we found keywords, return them
        if found_keywords:
            return found_keywords[:5]
        
        # Otherwise, return some general keywords based on prompt analysis
        if any(word in prompt.lower() for word in ['nature', 'outdoor', 'landscape']):
            return ['nature', 'landscape', 'peaceful']
        elif any(word in prompt.lower() for word in ['city', 'urban', 'building']):
            return ['city', 'urban', 'skyline']
        elif any(word in prompt.lower() for word in ['office', 'business', 'work']):
            return ['business', 'office', 'people']
        else:
            return ['nature', 'peaceful', 'beautiful']
    
    async def _search_and_download_videos(self, keywords: List[str], target_duration: int) -> List[str]:
        """
        Search Pexels for videos and download them
        """
        video_files = []
        
        for keyword in keywords:
            try:
                logger.info(f"Searching for videos with keyword: {keyword}")
                
                # Search Pexels for videos
                headers = {"Authorization": self.pexels_api_key}
                url = "https://api.pexels.com/videos/search"
                params = {
                    "query": keyword,
                    "per_page": 5,  # Get more options
                    "orientation": "landscape",
                    "size": "medium"  # Balance quality and download speed
                }
                
                response = requests.get(url, headers=headers, params=params)
                
                if response.status_code != 200:
                    logger.warning(f"Pexels API error for {keyword}: {response.status_code}")
                    continue
                    
                data = response.json()
                
                if "videos" in data and data["videos"]:
                    # Try to find a suitable video file
                    for video in data["videos"][:2]:  # Try first 2 videos
                        video_files_list = video.get("video_files", [])
                        
                        # Prefer HD quality but fall back to lower quality
                        video_url = None
                        for video_file in video_files_list:
                            if video_file.get("quality") == "hd":
                                video_url = video_file.get("link")
                                break
                        
                        # If no HD, take the first available
                        if not video_url and video_files_list:
                            video_url = video_files_list.get("link")
                        
                        if video_url:
                            video_file_path = await self._download_video(video_url, keyword)
                            if video_file_path:
                                video_files.append(video_file_path)
                                logger.info(f"Successfully downloaded video for {keyword}")
                                break
                            
            except Exception as e:
                logger.error(f"Error searching videos for {keyword}: {e}")
                continue
        
        if not video_files:
            logger.warning("No videos downloaded, this might cause issues in video generation")
            
        return video_files
    
    async def _download_video(self, url: str, filename_prefix: str) -> Optional[str]:
        """
        Download video from URL
        """
        try:
            logger.info(f"Downloading video from URL: {url[:50]}...")
            
            response = requests.get(url, stream=True, timeout=30)
            if response.status_code == 200:
                # Create a safe filename
                safe_prefix = re.sub(r'[^a-zA-Z0-9]', '_', filename_prefix)
                filename = f"uploads/{safe_prefix}_{hash(url) % 10000}.mp4"
                
                os.makedirs("uploads", exist_ok=True)
                
                with open(filename, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                
                # Verify the file was created and has content
                if os.path.exists(filename) and os.path.getsize(filename) > 0:
                    logger.info(f"Video downloaded successfully: {filename}")
                    return filename
                else:
                    logger.warning(f"Downloaded file is empty or doesn't exist: {filename}")
                    return None
                
        except Exception as e:
            logger.error(f"Error downloading video: {e}")
            return None
    
    async def _generate_voice(self, text: str) -> Optional[str]:
        """
        Generate AI voice using ElevenLabs
        """
        try:
            logger.info(f"Generating voice for text: {text[:30]}...")
            
            # Generate voice
            audio = generate(
                text=text,
                voice="Bella",  # Default voice
                model="eleven_monolingual_v1"
            )
            
            # Save audio file
            safe_text = re.sub(r'[^a-zA-Z0-9]', '_', text[:20])
            audio_filename = f"uploads/voice_{safe_text}_{hash(text) % 10000}.mp3"
            
            os.makedirs("uploads", exist_ok=True)
            save(audio, audio_filename)
            
            if os.path.exists(audio_filename):
                logger.info(f"Voice generated successfully: {audio_filename}")
                return audio_filename
            else:
                logger.warning("Voice file was not created")
                return None
            
        except Exception as e:
            logger.error(f"Error generating voice: {e}")
            return None
    
    async def _create_composite_video(self, video_files: List[str], audio_file: Optional[str], 
                                    voice_text: Optional[str], target_duration: int) -> str:
        """
        Create final composite video with clips, audio, and subtitles
        """
        try:
            logger.info("Starting composite video creation...")
            
            clips = []
            current_duration = 0
            
            # Process video clips
            for video_file in video_files:
                if current_duration >= target_duration:
                    break
                    
                if not os.path.exists(video_file):
                    logger.warning(f"Video file doesn't exist: {video_file}")
                    continue
                    
                try:
                    clip = VideoFileClip(video_file)
                    remaining_duration = target_duration - current_duration
                    
                    # Calculate clip duration (max 4 seconds per clip, but respect remaining time)
                    clip_duration = min(clip.duration, remaining_duration, 4.0)
                    
                    if clip_duration < 0.5:  # Skip very short clips
                        clip.close()
                        continue
                    
                    # Create subclip and resize
                    processed_clip = clip.subclip(0, clip_duration)
                    processed_clip = processed_clip.resize(height=720)  # Standard height
                    
                    clips.append(processed_clip)
                    current_duration += clip_duration
                    
                    # Close original clip to free memory
                    clip.close()
                    
                    logger.info(f"Processed clip: {clip_duration:.1f}s, total: {current_duration:.1f}s")
                    
                except Exception as e:
                    logger.error(f"Error processing video file {video_file}: {e}")
                    continue
            
            if not clips:
                raise Exception("No video clips available for composition")
            
            # Concatenate clips
            logger.info(f"Concatenating {len(clips)} clips...")
            from moviepy.editor import concatenate_videoclips
            
            if len(clips) == 1:
                final_clip = clips
            else:
                final_clip = concatenate_videoclips(clips, method="compose")
            
            # Ensure the final clip matches target duration
            if final_clip.duration > target_duration:
                final_clip = final_clip.subclip(0, target_duration)
            
            # Add audio if available
            if audio_file and os.path.exists(audio_file):
                try:
                    logger.info("Adding audio track...")
                    audio = AudioFileClip(audio_file)
                    
                    # Adjust audio duration to match video
                    if audio.duration > final_clip.duration:
                        audio = audio.subclip(0, final_clip.duration)
                    
                    final_clip = final_clip.set_audio(audio)
                    audio.close()
                except Exception as e:
                    logger.error(f"Error adding audio: {e}")
            
            # Add subtitles if voice text provided
            if voice_text and voice_text.strip():
                try:
                    logger.info("Adding subtitles...")
                    
                    # Create subtitle clip
                    subtitle_clip = TextClip(
                        voice_text,
                        fontsize=28,
                        color='white',
                        font='Arial-Bold',
                        size=(final_clip.w * 0.9, None),
                        method='caption'
                    ).set_position(('center', 0.8), relative=True).set_duration(final_clip.duration)
                    
                    # Add black outline to subtitle for better visibility
                    subtitle_outline = TextClip(
                        voice_text,
                        fontsize=28,
                        color='black',
                        font='Arial-Bold',
                        size=(final_clip.w * 0.9, None),
                        method='caption'
                    ).set_position(('center', 0.8), relative=True).set_duration(final_clip.duration)
                    
                    # Composite with outline effect
                    final_clip = CompositeVideoClip([final_clip, subtitle_outline.set_position(lambda t: (subtitle_clip.pos(t)+1, subtitle_clip.pos(t)+1)), subtitle_clip])[1]
                    
                except Exception as e:
                    logger.error(f"Error adding subtitles: {e}")
            
            # Export final video
            output_filename = f"outputs/generated_video_{hash(str(video_files) + str(voice_text)) % 100000}.mp4"
            os.makedirs("outputs", exist_ok=True)
            
            logger.info(f"Exporting final video to: {output_filename}")
            
            final_clip.write_videofile(
                output_filename,
                codec='libx264',
                audio_codec='aac',
                temp_audiofile='temp-audio.m4a',
                remove_temp=True,
                verbose=False,
                logger=None  # Disable moviepy's verbose logging
            )
            
            # Cleanup
            for clip in clips:
                if hasattr(clip, 'close'):
                    clip.close()
            
            if hasattr(final_clip, 'close'):
                final_clip.close()
            
            logger.info(f"Video creation completed successfully: {output_filename}")
            return output_filename
            
        except Exception as e:
            logger.error(f"Error creating composite video: {e}")
            raise e
