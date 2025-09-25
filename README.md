# 🎬 AI Video Generator

An intelligent video generation platform that creates custom videos using AI-powered voice synthesis and automated video compilation from stock footage.

## ✨ Features

- 🎯 **Smart Video Generation**: Creates videos from natural language prompts
- 🎙️ **AI Voice Integration**: Adds professional voiceover using ElevenLabs
- 📝 **Auto Subtitles**: Generates and styles subtitles automatically  
- 🎨 **Multi-Platform Support**: Optimized for various social media platforms
- ⚡ **Real-time Progress**: Live updates during video generation process

## 🚀 Quick Start

### Prerequisites

- Node.js 18+
- Python 3.9+
- FFmpeg installed

### 1. Clone Repository

git clone https://github.com/yourusername/ai-video-generator.git
cd ai-video-generator


### 2. Backend Setup

cd backend
python -m venv venv
source venv/bin/activate # or venv\Scripts\activate on Windows
pip install -r requirements.txt


### 3. Frontend Setup

cd ../frontend
npm install


### 4. Environment Configuration

Create `.env` files in both backend and frontend directories:

**Backend `.env`:**

PEXELS_API_KEY=your_pexels_key
OPENAI_API_KEY=your_openai_key
ELEVENLABS_API_KEY=your_elevenlabs_key