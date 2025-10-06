import os
import requests
import google.generativeai as genai
import subprocess
from dotenv import load_dotenv

# Correct MoviePy imports
from moviepy import VideoFileClip, CompositeVideoClip, TextClip, AudioFileClip, concatenate_videoclips

import tempfile
import asyncio
from typing import List, Dict, Optional
import json
import logging
import re
import hashlib

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class VideoService:
    def __init__(self):
        # Load environment variables explicitly
        load_dotenv()
        
        self.pexels_api_key = os.getenv("PEXELS_API_KEY")
        self.google_api_key = os.getenv("GOOGLE_API_KEY")
        self.elevenlabs_api_key = os.getenv("ELEVENLABS_API_KEY")
        
        # Debug logging for API keys
        logger.info(f"Pexels API Key: {'Found ✅' if self.pexels_api_key else 'Missing ❌'}")
        logger.info(f"Google API Key: {'Found ✅' if self.google_api_key else 'Missing ❌'}")
        logger.info(f"ElevenLabs API Key: {'Found ✅' if self.elevenlabs_api_key else 'Missing ❌'}")
        
        if self.elevenlabs_api_key:
            logger.info(f"ElevenLabs key preview: {self.elevenlabs_api_key[:10]}...")
        
        # Initialize Google Gemini - skip for now as it's failing
        self.model = None
        logger.info("Gemini model disabled - using enhanced keyword extraction")
        
        logger.info("Video service initialized with FFmpeg processing and ElevenLabs voice")
        
    async def generate_video(self, prompt: str, duration: int = 10, voice_text: str = None) -> Dict:
        """
        Main function to generate AI video with voice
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
                logger.info("Generating AI voice...")
                audio_file = await self._generate_voice(voice_text)
                if audio_file:
                    logger.info(f"✅ Voice generated: {audio_file}")
                else:
                    logger.warning("⚠️ Voice generation failed, will add subtitles only")
            
            # Step 4: Create composite video
            if video_files:
                final_video_path = await self._create_composite_video(
                    video_files, audio_file, voice_text, duration
                )
            else:
                raise Exception("No videos available for processing")
            
            logger.info(f"Video generation completed: {final_video_path}")
            
            return {
                "success": True,
                "video_path": final_video_path,
                "message": f"Video generated successfully {'with AI voice' if audio_file else 'with subtitles only'}"
            }
            
        except Exception as e:
            logger.error(f"Error in video generation: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to generate video"
            }
    
    async def _generate_voice(self, text: str) -> Optional[str]:
        """
        Generate AI voice using ElevenLabs API
        """
        try:
            if not self.elevenlabs_api_key:
                logger.warning("ElevenLabs API key not found, skipping voice generation")
                return None
                
            logger.info(f"Generating voice for text: '{text[:50]}...'")
            
            # ElevenLabs API endpoint
            voice_id = "21m00Tcm4TlvDq8ikWAM"  # Rachel voice (default)
            url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
            
            headers = {
                "Accept": "audio/mpeg",
                "Content-Type": "application/json",
                "xi-api-key": self.elevenlabs_api_key
            }
            
            data = {
                "text": text,
                "model_id": "eleven_monolingual_v1",
                "voice_settings": {
                    "stability": 0.6,
                    "similarity_boost": 0.8,
                    "style": 0.0,
                    "use_speaker_boost": True
                }
            }
            
            # Make API request
            logger.info("Making request to ElevenLabs API...")
            response = requests.post(url, json=data, headers=headers, timeout=30)
            
            if response.status_code == 200:
                # Save audio file
                safe_text = re.sub(r'[^a-zA-Z0-9]', '_', text[:20])
                text_hash = hashlib.md5(text.encode()).hexdigest()[:8]
                audio_filename = f"uploads/voice_{safe_text}_{text_hash}.mp3"
                
                os.makedirs("uploads", exist_ok=True)
                
                with open(audio_filename, 'wb') as f:
                    f.write(response.content)
                
                if os.path.exists(audio_filename) and os.path.getsize(audio_filename) > 0:
                    logger.info(f"✅ Voice generated successfully: {audio_filename} ({os.path.getsize(audio_filename)} bytes)")
                    return audio_filename
                else:
                    logger.error("Generated voice file is empty")
                    return None
                    
            else:
                logger.error(f"ElevenLabs API error: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"Error generating voice: {e}")
            return None

    def _get_audio_duration(self, audio_file: str) -> float:
        """
        Get duration of audio file using FFprobe
        """
        try:
            abs_audio = os.path.abspath(audio_file)
            result = subprocess.run([
                'ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                '-of', 'default=noprint_wrappers=1:nokey=1', abs_audio
            ], capture_output=True, text=True, timeout=10)
            
            if result.returncode == 0 and result.stdout.strip():
                duration = float(result.stdout.strip())
                logger.info(f"Audio duration: {duration:.1f}s")
                return duration
            else:
                logger.error(f"Could not get audio duration: {result.stderr}")
            return 0.0
        except Exception as e:
            logger.error(f"Error getting audio duration: {e}")
            return 0.0
    
    async def _analyze_prompt_for_videos(self, prompt: str) -> List[str]:
        """
        Enhanced keyword extraction with better coverage
        """
        return self._enhanced_keyword_extraction(prompt)
    
    def _enhanced_keyword_extraction(self, prompt: str) -> List[str]:
        """
        Enhanced keyword extraction with much better coverage
        """
        # Much more comprehensive keyword mapping
        keyword_mapping = {
            # Actions & Activities
            'dancing': ['dancing', 'dance', 'party', 'celebration'],
            'dance': ['dancing', 'dance', 'party', 'celebration'],
            'dancing group': ['dancing', 'dance', 'party', 'group'],
            'people dancing': ['dancing', 'dance', 'party', 'celebration'],
            'walking': ['walking', 'people'],
            'running': ['running', 'jogging', 'exercise'],
            'working': ['office', 'business', 'work'],
            'cooking': ['cooking', 'food', 'kitchen'],
            'swimming': ['swimming', 'pool', 'water'],
            'exercising': ['fitness', 'gym', 'exercise'],
            'playing': ['playing', 'fun', 'games'],
            'singing': ['singing', 'music', 'performance'],
            'studying': ['studying', 'books', 'education'],
            'meeting': ['meeting', 'office', 'business'],
            'presentation': ['presentation', 'office', 'business'],
            'watching': ['watching', 'audience', 'screen'],
            'movie': ['cinema', 'theatre', 'audience', 'watching'],
            'theatre': ['theatre', 'cinema', 'audience', 'watching'],
            'cinema': ['cinema', 'theatre', 'audience', 'movie'],
            
            # People & Groups
            'group': ['group', 'people', 'team'],
            'people': ['people', 'group'],
            'team': ['team', 'people', 'group'],
            'friends': ['friends', 'people', 'group'],
            'family': ['family', 'people', 'home'],
            'children': ['children', 'kids', 'playing'],
            'kids': ['children', 'kids', 'playing'],
            'students': ['students', 'education', 'school'],
            'colleagues': ['colleagues', 'office', 'business'],
            'crowd': ['crowd', 'people', 'group'],
            'audience': ['audience', 'people', 'watching'],
            
            # Places & Environments
            'office': ['office', 'business', 'work'],
            'home': ['home', 'house', 'indoor'],
            'outdoors': ['nature', 'outdoor', 'landscape'],
            'park': ['park', 'nature', 'outdoor'],
            'beach': ['beach', 'ocean', 'water'],
            'city': ['city', 'urban', 'street'],
            'restaurant': ['restaurant', 'food', 'dining'],
            'gym': ['gym', 'fitness', 'exercise'],
            'school': ['school', 'education', 'students'],
            'hospital': ['hospital', 'medical', 'healthcare'],
            'shop': ['shop', 'shopping', 'retail'],
            'mall': ['mall', 'shopping', 'retail'],
            'airport': ['airport', 'travel', 'transportation'],
            'train': ['train', 'transportation', 'travel'],
            'car': ['car', 'driving', 'transportation'],
            
            # Nature & Landscapes
            'sunset': ['sunset', 'sky', 'nature'],
            'sunrise': ['sunrise', 'sky', 'nature'],
            'ocean': ['ocean', 'water', 'waves'],
            'mountain': ['mountain', 'nature', 'landscape'],
            'forest': ['forest', 'trees', 'nature'],
            'trees': ['trees', 'nature', 'forest'],
            'flowers': ['flowers', 'nature', 'garden'],
            'garden': ['garden', 'flowers', 'nature'],
            'lake': ['lake', 'water', 'nature'],
            'river': ['river', 'water', 'nature'],
            'desert': ['desert', 'landscape', 'nature'],
            'snow': ['snow', 'winter', 'nature'],
            'rain': ['rain', 'weather', 'nature'],
            'clouds': ['clouds', 'sky', 'nature'],
            'storm': ['storm', 'weather', 'nature'],
            
            # Technology & Modern Life
            'computer': ['computer', 'technology', 'office'],
            'technology': ['technology', 'computer', 'innovation'],
            'phone': ['phone', 'technology', 'communication'],
            'internet': ['internet', 'technology', 'computer'],
            'social media': ['social media', 'technology', 'phone'],
            'video call': ['video call', 'technology', 'communication'],
            'online': ['online', 'internet', 'technology'],
            
            # Food & Dining
            'food': ['food', 'cooking', 'kitchen'],
            'cooking': ['cooking', 'food', 'kitchen'],
            'eating': ['eating', 'food', 'restaurant'],
            'dining': ['dining', 'food', 'restaurant'],
            'breakfast': ['breakfast', 'food', 'morning'],
            'lunch': ['lunch', 'food', 'dining'],
            'dinner': ['dinner', 'food', 'evening'],
            'coffee': ['coffee', 'cafe', 'drink'],
            'drink': ['drink', 'beverage', 'bar'],
            
            # Emotions & Moods
            'happy': ['happy', 'celebration', 'joy'],
            'celebration': ['celebration', 'party', 'happy'],
            'party': ['party', 'celebration', 'dancing'],
            'wedding': ['wedding', 'celebration', 'couple'],
            'birthday': ['birthday', 'celebration', 'party'],
            'graduation': ['graduation', 'celebration', 'education'],
            'success': ['success', 'celebration', 'business'],
            'achievement': ['achievement', 'success', 'celebration'],
            
            # Transportation & Travel
            'travel': ['travel', 'transportation', 'journey'],
            'vacation': ['vacation', 'travel', 'relaxation'],
            'holiday': ['holiday', 'vacation', 'travel'],
            'journey': ['journey', 'travel', 'adventure'],
            'adventure': ['adventure', 'travel', 'outdoor'],
            'flight': ['flight', 'airplane', 'travel'],
            'road trip': ['road trip', 'car', 'travel'],
            
            # Health & Fitness
            'fitness': ['fitness', 'gym', 'exercise'],
            'health': ['health', 'fitness', 'medical'],
            'yoga': ['yoga', 'fitness', 'relaxation'],
            'meditation': ['meditation', 'relaxation', 'peaceful'],
            'sport': ['sport', 'fitness', 'competition'],
            'competition': ['competition', 'sport', 'achievement'],
        }
        
        # Extract words from prompt
        prompt_lower = prompt.lower()
        words = re.findall(r'\b\w+\b', prompt_lower)
        
        found_keywords = []
        used_base_keywords = set()
        
        # First pass: exact matches and phrases
        for key_phrase, mapped_keywords in keyword_mapping.items():
            if key_phrase in prompt_lower:
                for keyword in mapped_keywords:
                    if keyword not in used_base_keywords:
                        found_keywords.append(keyword)
                        used_base_keywords.add(keyword)
                        if len(found_keywords) >= 5:
                            break
                if len(found_keywords) >= 5:
                    break
        
        # Second pass: individual word matches
        if len(found_keywords) < 3:
            for word in words:
                if word in keyword_mapping:
                    for keyword in keyword_mapping[word]:
                        if keyword not in used_base_keywords:
                            found_keywords.append(keyword)
                            used_base_keywords.add(keyword)
                            if len(found_keywords) >= 5:
                                break
                if len(found_keywords) >= 5:
                    break
        
        # Fallback categories based on prompt analysis
        if len(found_keywords) < 2:
            if any(word in prompt_lower for word in ['dance', 'dancing', 'party', 'celebration']):
                found_keywords.extend(['dancing', 'party', 'celebration', 'people', 'music'])
            elif any(word in prompt_lower for word in ['movie', 'theatre', 'cinema', 'watching']):
                found_keywords.extend(['cinema', 'theatre', 'audience', 'people', 'watching'])
            elif any(word in prompt_lower for word in ['office', 'work', 'business', 'meeting']):
                found_keywords.extend(['office', 'business', 'people', 'work', 'meeting'])
            elif any(word in prompt_lower for word in ['nature', 'outdoor', 'landscape', 'forest']):
                found_keywords.extend(['nature', 'landscape', 'forest', 'peaceful', 'trees'])
            elif any(word in prompt_lower for word in ['city', 'urban', 'street']):
                found_keywords.extend(['city', 'urban', 'street', 'building', 'people'])
            elif any(word in prompt_lower for word in ['beach', 'ocean', 'water']):
                found_keywords.extend(['beach', 'ocean', 'water', 'waves', 'nature'])
            else:
                found_keywords.extend(['people', 'lifestyle', 'modern', 'activity', 'daily'])
        
        # Clean and deduplicate
        final_keywords = []
        for keyword in found_keywords:
            if keyword not in final_keywords:
                final_keywords.append(keyword)
        
        logger.info(f"Prompt: '{prompt}' -> Keywords: {final_keywords[:5]}")
        return final_keywords[:5]
    
    async def _search_and_download_videos(self, keywords: List[str], target_duration: int) -> List[str]:
        """
        Search Pexels for videos and download them
        """
        video_files = []
        
        for keyword in keywords:
            try:
                logger.info(f"Searching for videos with keyword: {keyword}")
                
                headers = {"Authorization": self.pexels_api_key}
                url = "https://api.pexels.com/videos/search"
                params = {
                    "query": keyword,
                    "per_page": 5,
                    "orientation": "landscape",
                    "size": "medium"
                }
                
                response = requests.get(url, headers=headers, params=params, timeout=10)
                
                if response.status_code != 200:
                    logger.warning(f"Pexels API error for {keyword}: {response.status_code}")
                    continue
                    
                data = response.json()
                
                if "videos" in data and data["videos"]:
                    for video in data["videos"][:2]:
                        video_files_list = video.get("video_files", [])
                        
                        video_url = None
                        for video_file in video_files_list:
                            if video_file.get("quality") == "hd":
                                video_url = video_file.get("link")
                                break
                        
                        if not video_url and video_files_list:
                            video_url = video_files_list[0].get("link")
                        
                        if video_url:
                            video_file_path = await self._download_video(video_url, keyword)
                            if video_file_path:
                                video_files.append(video_file_path)
                                logger.info(f"Successfully downloaded video for {keyword}")
                                break
                    
                    if len(video_files) >= 3:
                        break
                            
            except Exception as e:
                logger.error(f"Error searching videos for {keyword}: {e}")
                continue
        
        return video_files
    
    async def _download_video(self, url: str, filename_prefix: str) -> Optional[str]:
        """
        Download video from URL
        """
        try:
            logger.info(f"Downloading video from URL: {url[:50]}...")
            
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
                    logger.info(f"Video downloaded successfully: {filename}")
                    return filename
                else:
                    logger.warning(f"Downloaded file is empty or doesn't exist: {filename}")
                    return None
                
        except Exception as e:
            logger.error(f"Error downloading video: {e}")
            return None
    
    async def _create_composite_video(self, video_files: List[str], audio_file: Optional[str], 
                                    voice_text: Optional[str], target_duration: int) -> str:
        """
        Create final composite video with voice audio and subtitles - FIXED FOR WINDOWS
        """
        try:
            logger.info(f"Starting composite video creation for {target_duration}s duration...")
            
            # Create temporary directory for processing
            temp_dir = "temp_processing"
            os.makedirs(temp_dir, exist_ok=True)
            
            # Step 1: Process individual videos with absolute paths
            trimmed_files = []
            total_clips_duration = 0
            
            clips_per_video = len(video_files)
            time_per_clip = min(target_duration / clips_per_video, 4.0) if clips_per_video > 0 else 4.0
            
            for i, video_file in enumerate(video_files):
                if total_clips_duration >= target_duration:
                    break
                
                # Convert to absolute path
                abs_video_file = os.path.abspath(video_file)
                
                if not os.path.exists(abs_video_file):
                    logger.warning(f"Video file doesn't exist: {abs_video_file}")
                    continue
                    
                try:
                    logger.info(f"Processing video: {abs_video_file}")
                    
                    # Get video duration using absolute path
                    result = subprocess.run([
                        'ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                        '-of', 'default=noprint_wrappers=1:nokey=1', abs_video_file
                    ], capture_output=True, text=True, timeout=10)
                    
                    if result.returncode == 0 and result.stdout.strip():
                        original_duration = float(result.stdout.strip())
                        logger.info(f"Video {i+1}: {original_duration:.2f}s original duration")
                        
                        remaining_time = target_duration - total_clips_duration
                        clip_duration = min(original_duration, remaining_time, time_per_clip)
                        
                        if clip_duration < 0.5:
                            logger.warning(f"Clip {i+1} too short, skipping")
                            continue
                        
                        # Create absolute path for trimmed file
                        trimmed_file = os.path.abspath(f"{temp_dir}/clip_{i+1:02d}.mp4")
                        
                        trim_cmd = [
                            'ffmpeg', '-i', abs_video_file,
                            '-t', str(clip_duration),
                            '-c:v', 'libx264', '-c:a', 'aac',
                            '-vf', 'scale=-2:720',
                            '-r', '30',
                            trimmed_file, '-y'
                        ]
                        
                        logger.info(f"Trimming clip {i+1}...")
                        result = subprocess.run(trim_cmd, capture_output=True, text=True, timeout=30)
                        
                        if result.returncode != 0:
                            logger.error(f"FFmpeg trim error: {result.stderr}")
                            continue
                        
                        if os.path.exists(trimmed_file) and os.path.getsize(trimmed_file) > 0:
                            trimmed_files.append(trimmed_file)
                            total_clips_duration += clip_duration
                            logger.info(f"✅ Clip {i+1}: {clip_duration:.1f}s, total: {total_clips_duration:.1f}s")
                        else:
                            logger.error(f"Failed to create trimmed file: {trimmed_file}")
                    else:
                        logger.error(f"Could not get duration: {result.stderr}")
                        continue
                        
                except subprocess.TimeoutExpired:
                    logger.error(f"Timeout processing {abs_video_file}")
                    continue
                except Exception as e:
                    logger.error(f"Error processing {abs_video_file}: {e}")
                    import traceback
                    logger.error(traceback.format_exc())
                    continue
            
            if not trimmed_files:
                raise Exception("No video clips were successfully processed")
            
            # Step 2: Concatenate videos
            video_hash = hashlib.md5(str(video_files + [voice_text or ""]).encode()).hexdigest()[:8]
            
            if len(trimmed_files) == 1:
                concatenated_file = trimmed_files[0]
                logger.info("Using single clip")
            else:
                # Create concat file with absolute paths
                concat_file = os.path.abspath(f"{temp_dir}/concat_list.txt")
                with open(concat_file, 'w', encoding='utf-8') as f:
                    for trimmed_file in trimmed_files:
                        # Use forward slashes for FFmpeg even on Windows
                        abs_path = os.path.abspath(trimmed_file).replace('\\', '/')
                        f.write(f"file '{abs_path}'\n")
                
                logger.info(f"Created concat file: {concat_file}")
                
                concatenated_file = os.path.abspath(f"{temp_dir}/concatenated.mp4")
                
                concat_cmd = [
                    'ffmpeg', '-f', 'concat', '-safe', '0',
                    '-i', concat_file,
                    '-c', 'copy',
                    concatenated_file, '-y'
                ]
                
                logger.info("Concatenating clips...")
                result = subprocess.run(concat_cmd, capture_output=True, text=True, timeout=60)
                
                if result.returncode != 0:
                    logger.error(f"Concatenation error: {result.stderr}")
                    concatenated_file = trimmed_files[0]
                    logger.info("Using first clip as fallback")
                else:
                    logger.info("✅ Concatenation successful")
            
            # Step 3: Process audio and add to video
            output_filename = os.path.abspath(f"outputs/generated_video_{video_hash}.mp4")
            os.makedirs("outputs", exist_ok=True)
            
            # Convert all paths to absolute
            abs_concatenated = os.path.abspath(concatenated_file)
            
            if audio_file and os.path.exists(audio_file):
                logger.info("🎵 Adding AI voice audio to video...")
                
                abs_audio_file = os.path.abspath(audio_file)
                
                # Get audio duration
                audio_duration = self._get_audio_duration(abs_audio_file)
                logger.info(f"Voice audio duration: {audio_duration:.1f}s")
                
                try:
                    if voice_text and voice_text.strip():
                        # Add both voice audio AND subtitles (requires re-encoding)
                        safe_text = voice_text.replace("'", "\\'").replace(":", "\\:").replace(",", "\\,")
                        
                        voice_cmd = [
                            'ffmpeg', '-i', abs_concatenated, '-i', abs_audio_file,
                            '-c:v', 'libx264',  # Re-encode video to add filters
                            '-preset', 'fast',   # Faster encoding
                            '-crf', '23',        # Quality setting
                            '-map', '0:v', '-map', '1:a',
                            '-vf', f"drawtext=text='{safe_text}':fontcolor=white:fontsize=28:x=(w-text_w)/2:y=h-50",
                            '-c:a', 'aac',
                            '-shortest',
                            output_filename, '-y'
                        ]
                    else:
                        # Just add voice audio without subtitles (can use copy)
                        voice_cmd = [
                            'ffmpeg', '-i', abs_concatenated, '-i', abs_audio_file,
                            '-c:v', 'copy',
                            '-map', '0:v', '-map', '1:a',
                            '-c:a', 'aac',
                            '-shortest',
                            output_filename, '-y'
                        ]
                    
                    result = subprocess.run(voice_cmd, capture_output=True, text=True, timeout=60)
                    
                    if result.returncode == 0:
                        logger.info("✅ AI voice added successfully!")
                    else:
                        logger.error(f"Voice addition error: {result.stderr}")
                        import shutil
                        shutil.copy2(abs_concatenated, output_filename)
                    
                except Exception as voice_error:
                    logger.error(f"Failed to add AI voice: {voice_error}")
                    import shutil
                    shutil.copy2(abs_concatenated, output_filename)
            
            else:
                # No voice audio - just add subtitles if provided
                if voice_text and voice_text.strip():
                    logger.info("Adding subtitles only (no voice audio)...")
                    safe_text = voice_text.replace("'", "\\'").replace(":", "\\:").replace(",", "\\,")
                    
                    subtitle_cmd = [
                        'ffmpeg', '-i', abs_concatenated,
                        '-c:v', 'libx264',  # Need to re-encode for filters
                        '-preset', 'fast',
                        '-crf', '23',
                        '-vf', f"drawtext=text='{safe_text}':fontcolor=white:fontsize=28:x=(w-text_w)/2:y=h-50",
                        '-c:a', 'copy',
                        output_filename, '-y'
                    ]
                    
                    result = subprocess.run(subtitle_cmd, capture_output=True, text=True, timeout=60)
                    
                    if result.returncode == 0:
                        logger.info("✅ Subtitles added")
                    else:
                        logger.error(f"Subtitle error: {result.stderr}")
                        import shutil
                        shutil.copy2(abs_concatenated, output_filename)
                else:
                    # No voice text at all
                    import shutil
                    shutil.copy2(abs_concatenated, output_filename)
                    logger.info("Video saved without voice or subtitles")
            
            # Verify final video duration
            try:
                result = subprocess.run([
                    'ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                    '-of', 'default=noprint_wrappers=1:nokey=1', output_filename
                ], capture_output=True, text=True, timeout=10)
                
                if result.returncode == 0 and result.stdout.strip():
                    final_duration = float(result.stdout.strip())
                    logger.info(f"✅ Final video duration: {final_duration:.1f}s (target: {target_duration}s)")
            except Exception as e:
                logger.warning(f"Could not verify duration: {e}")
            
            # Cleanup
            try:
                import shutil
                shutil.rmtree(temp_dir, ignore_errors=True)
                logger.info("Cleaned up temporary files")
            except Exception as cleanup_error:
                logger.warning(f"Cleanup warning: {cleanup_error}")
            
            logger.info(f"✅ Video creation completed: {output_filename}")
            return output_filename
            
        except Exception as e:
            logger.error(f"❌ Error in video creation: {e}")
            import traceback
            logger.error(traceback.format_exc())
            raise e
