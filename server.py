#!/usr/bin/env python3
"""
Audio Processing Server - Receives audio from daemon, transcribes, summarizes
"""

from fastapi import FastAPI, UploadFile, File, BackgroundTasks
from pathlib import Path
import os
import json
from datetime import datetime
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Audio Processing Server")

# Configuration
AUDIO_STORAGE = Path.home() / '.audio-daemon' / 'received'
OBSIDIAN_VAULT = Path.home() / 'Documents' / 'Main vault'
CHUNK_DIR = OBSIDIAN_VAULT / 'meetings'

AUDIO_STORAGE.mkdir(parents=True, exist_ok=True)
CHUNK_DIR.mkdir(parents=True, exist_ok=True)

@app.post("/upload")
async def upload_audio(file: UploadFile = File(...), background_tasks: BackgroundTasks = None):
    """
    Receive audio chunk from Windows daemon
    """
    try:
        # Save audio file
        filename = f"{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.wav"
        file_path = AUDIO_STORAGE / filename
        
        with open(file_path, 'wb') as f:
            content = await file.read()
            f.write(content)
        
        logger.info(f"Received audio chunk: {filename}")
        
        # Process in background
        if background_tasks:
            background_tasks.add_task(process_audio, file_path)
        else:
            process_audio(file_path)
        
        return {"status": "received", "filename": filename}
    
    except Exception as e:
        logger.error(f"Error uploading audio: {e}")
        return {"status": "error", "message": str(e)}, 400

def process_audio(file_path):
    """
    Process audio: transcribe + summarize + save to Obsidian
    """
    try:
        # 1. Transcribe with Whisper
        transcript = transcribe_audio(file_path)
        if not transcript:
            logger.error(f"Failed to transcribe {file_path}")
            return
        
        # 2. Summarize with Claude
        summary = summarize_transcript(transcript)
        
        # 3. Extract action items
        action_items = extract_action_items(transcript)
        
        # 4. Save to Obsidian
        save_to_obsidian(file_path, transcript, summary, action_items)
        
        # 5. Send to Telegram (optional)
        send_to_telegram(summary, action_items)
        
        logger.info(f"Processed audio: {file_path}")
    
    except Exception as e:
        logger.error(f"Error processing audio: {e}")

def transcribe_audio(file_path):
    """
    Transcribe audio using OpenAI Whisper
    """
    try:
        import openai
        from config import Config
        
        config = Config()
        openai.api_key = os.getenv('OPENAI_API_KEY')
        
        with open(file_path, 'rb') as f:
            transcript = openai.Audio.transcribe("whisper-1", f)
        
        return transcript.get('text', '')
    
    except Exception as e:
        logger.error(f"Transcription error: {e}")
        return None

def summarize_transcript(transcript):
    """
    Summarize transcript using Claude
    """
    try:
        from anthropic import Anthropic
        
        client = Anthropic()
        
        response = client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=1024,
            messages=[{
                "role": "user",
                "content": f"""
Please summarize the following meeting transcript. Extract:
1. Key insights (bullet points)
2. Main topics discussed
3. Decisions made

Transcript:
{transcript}

Format as markdown with clear sections.
"""
            }]
        )
        
        return response.content[0].text
    
    except Exception as e:
        logger.error(f"Summarization error: {e}")
        return "Failed to summarize"

def extract_action_items(transcript):
    """
    Extract action items from transcript using Claude
    """
    try:
        from anthropic import Anthropic
        
        client = Anthropic()
        
        response = client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=512,
            messages=[{
                "role": "user",
                "content": f"""
From this meeting transcript, extract all action items. Format as:
- [Action] (Owner if mentioned)
- [Action] (Owner if mentioned)

Transcript:
{transcript}
"""
            }]
        )
        
        return response.content[0].text
    
    except Exception as e:
        logger.error(f"Action item extraction error: {e}")
        return "No action items extracted"

def save_to_obsidian(file_path, transcript, summary, action_items):
    """
    Save meeting notes to Obsidian vault
    """
    try:
        # Create date-based folder
        today = datetime.now().strftime('%Y-%m-%d')
        meeting_time = datetime.now().strftime('%H-%M')
        
        meeting_dir = CHUNK_DIR / today
        meeting_dir.mkdir(parents=True, exist_ok=True)
        
        # Save summary
        summary_file = meeting_dir / f"{meeting_time}_meeting.md"
        with open(summary_file, 'w') as f:
            f.write(f"# Meeting - {today} {meeting_time}\n\n")
            f.write(f"## Summary\n\n{summary}\n\n")
            f.write(f"## Action Items\n\n{action_items}\n\n")
            f.write(f"_Recorded at {datetime.now().isoformat()}_\n")
        
        # Save action items separately
        actions_file = meeting_dir / f"{meeting_time}_actions.md"
        with open(actions_file, 'w') as f:
            f.write(f"# Action Items - {today}\n\n{action_items}\n")
        
        # Save raw transcript
        transcript_file = meeting_dir / f"{meeting_time}_raw.txt"
        with open(transcript_file, 'w') as f:
            f.write(transcript)
        
        logger.info(f"Saved to Obsidian: {meeting_dir}")
    
    except Exception as e:
        logger.error(f"Error saving to Obsidian: {e}")

def send_to_telegram(summary, action_items):
    """
    Send summary to Telegram (requires MCP setup)
    """
    try:
        import requests
        
        # This would use OpenClaw's message MCP
        # For now, just log
        logger.info("Would send to Telegram MCP")
        logger.info(f"Summary: {summary[:100]}...")
        logger.info(f"Actions: {action_items[:100]}...")
    
    except Exception as e:
        logger.error(f"Telegram send error: {e}")

@app.get("/health")
async def health():
    """Health check endpoint"""
    return {"status": "running"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
