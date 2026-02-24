#!/usr/bin/env python3
"""
Audio Daemon - Always-on recording + transcription
Captures audio, detects speech, sends to server for processing
"""

import pyaudio
import numpy as np
import threading
import time
import sqlite3
import json
import requests
from datetime import datetime
from pathlib import Path
from collections import deque
import logging
from silence_detection import SilenceDetector
from config import Config

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(Path.home() / '.audio-daemon' / 'daemon.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class AudioDaemon:
    def __init__(self, config_file=None):
        self.config = Config(config_file)
        self.running = False
        self.paused = False
        
        # Audio settings
        self.CHUNK = self.config.CHUNK_SIZE
        self.FORMAT = pyaudio.paFloat32
        self.CHANNELS = 2  # Stereo for both mic + system audio
        self.RATE = self.config.SAMPLE_RATE
        
        # Speech detection
        self.silence_detector = SilenceDetector(self.RATE, self.CHUNK)
        self.audio_buffer = deque(maxlen=int(self.RATE * self.config.BUFFER_DURATION / self.CHUNK))
        
        # Initialize database
        self.db_path = Path.home() / '.audio-daemon' / 'queue.db'
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
        
        # PyAudio instance
        self.p = pyaudio.PyAudio()
        self.stream = None
        
    def _init_db(self):
        """Initialize SQLite database for audio queue"""
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute('''
            CREATE TABLE IF NOT EXISTS audio_chunks (
                id INTEGER PRIMARY KEY,
                timestamp TEXT,
                file_path TEXT,
                duration REAL,
                status TEXT DEFAULT 'pending',
                retry_count INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()
        conn.close()
    
    def start(self):
        """Start the audio daemon"""
        logger.info("Starting Audio Daemon")
        self.running = True
        
        try:
            self.stream = self.p.open(
                format=self.FORMAT,
                channels=self.CHANNELS,
                rate=self.RATE,
                input=True,
                frames_per_buffer=self.CHUNK,
                input_device_index=self._get_audio_device()
            )
            
            # Start recording thread
            record_thread = threading.Thread(target=self._record_loop, daemon=True)
            record_thread.start()
            
            # Start upload thread
            upload_thread = threading.Thread(target=self._upload_loop, daemon=True)
            upload_thread.start()
            
            logger.info("Audio Daemon started successfully")
            
            # Keep main thread alive
            while self.running:
                time.sleep(1)
                
        except Exception as e:
            logger.error(f"Error starting daemon: {e}")
            self.stop()
    
    def _get_audio_device(self):
        """Find best audio device (mic + system audio if available)"""
        # For Windows, use Stereo Mix if available, otherwise just mic
        try:
            info = self.p.get_device_info_by_index(0)
            if 'Stereo Mix' in info['name'] or 'What U Hear' in info['name']:
                logger.info(f"Using Stereo Mix: {info['name']}")
                return 0
        except:
            pass
        
        logger.info("Using default microphone")
        return None  # Use default device
    
    def _record_loop(self):
        """Main recording loop"""
        current_session_id = self._new_session_id()
        current_audio_frames = []
        speech_detected = False
        speech_start_time = None
        silence_start_time = None
        
        logger.info("Recording loop started")
        
        try:
            while self.running:
                if self.paused:
                    time.sleep(0.1)
                    continue
                
                # Read audio chunk
                try:
                    data = self.stream.read(self.CHUNK, exception_on_overflow=False)
                    audio_data = np.frombuffer(data, dtype=np.float32)
                except Exception as e:
                    logger.error(f"Error reading audio: {e}")
                    continue
                
                # Check if speech detected
                is_speech = self.silence_detector.is_speech(audio_data)
                
                if is_speech:
                    speech_detected = True
                    speech_start_time = time.time()
                    silence_start_time = None
                    current_audio_frames.append(audio_data)
                else:
                    if speech_detected:
                        if silence_start_time is None:
                            silence_start_time = time.time()
                        
                        # Save if silence > threshold
                        if time.time() - silence_start_time > self.config.SILENCE_THRESHOLD:
                            if current_audio_frames:
                                self._save_audio_chunk(current_session_id, current_audio_frames)
                                current_audio_frames = []
                            speech_detected = False
                    
                    # Keep recording even in silence (for continuity)
                    if speech_detected:
                        current_audio_frames.append(audio_data)
                
                # Check for max chunk size
                if len(current_audio_frames) > self.config.MAX_CHUNK_FRAMES:
                    if current_audio_frames:
                        self._save_audio_chunk(current_session_id, current_audio_frames)
                        current_audio_frames = []
                    
        except Exception as e:
            logger.error(f"Error in record loop: {e}")
    
    def _save_audio_chunk(self, session_id, audio_frames):
        """Save audio chunk and queue for upload"""
        try:
            # Convert frames to wav
            audio_data = np.concatenate(audio_frames)
            
            # Create chunk filename
            timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
            chunk_dir = Path.home() / '.audio-daemon' / 'chunks' / session_id
            chunk_dir.mkdir(parents=True, exist_ok=True)
            
            chunk_file = chunk_dir / f"{timestamp}.wav"
            
            # Save WAV (simplified - would use scipy/librosa in production)
            import wave
            with wave.open(str(chunk_file), 'wb') as wav_file:
                wav_file.setnchannels(self.CHANNELS)
                wav_file.setsampwidth(4)  # Float32
                wav_file.setframerate(self.RATE)
                wav_file.writeframes(audio_data.tobytes())
            
            # Queue in database
            conn = sqlite3.connect(self.db_path)
            c = conn.cursor()
            duration = len(audio_data) / self.RATE
            c.execute(
                'INSERT INTO audio_chunks (timestamp, file_path, duration, status) VALUES (?, ?, ?, ?)',
                (timestamp, str(chunk_file), duration, 'pending')
            )
            conn.commit()
            conn.close()
            
            logger.info(f"Saved chunk: {chunk_file} ({duration:.1f}s)")
            
        except Exception as e:
            logger.error(f"Error saving chunk: {e}")
    
    def _upload_loop(self):
        """Background thread to upload chunks to server"""
        logger.info("Upload loop started")
        
        while self.running:
            try:
                conn = sqlite3.connect(self.db_path)
                c = conn.cursor()
                
                # Get pending chunks
                c.execute(
                    'SELECT id, file_path FROM audio_chunks WHERE status = ? AND retry_count < ?',
                    ('pending', self.config.MAX_RETRIES)
                )
                chunks = c.fetchall()
                
                for chunk_id, file_path in chunks:
                    if self._upload_chunk(file_path):
                        c.execute('UPDATE audio_chunks SET status = ? WHERE id = ?', ('uploaded', chunk_id))
                        logger.info(f"Uploaded chunk {chunk_id}")
                    else:
                        c.execute(
                            'UPDATE audio_chunks SET retry_count = retry_count + 1 WHERE id = ?',
                            (chunk_id,)
                        )
                
                conn.commit()
                conn.close()
                
            except Exception as e:
                logger.error(f"Error in upload loop: {e}")
            
            time.sleep(self.config.UPLOAD_INTERVAL)
    
    def _upload_chunk(self, file_path):
        """Upload audio chunk to server"""
        try:
            with open(file_path, 'rb') as f:
                files = {'audio': f}
                response = requests.post(
                    f"{self.config.SERVER_URL}/upload",
                    files=files,
                    timeout=10
                )
                return response.status_code == 200
        except Exception as e:
            logger.error(f"Upload failed: {e}")
            return False
    
    def _new_session_id(self):
        """Generate new session ID"""
        return datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
    
    def pause(self):
        """Pause recording"""
        self.paused = True
        logger.info("Recording paused")
    
    def resume(self):
        """Resume recording"""
        self.paused = False
        logger.info("Recording resumed")
    
    def stop(self):
        """Stop the daemon"""
        logger.info("Stopping Audio Daemon")
        self.running = False
        
        if self.stream:
            self.stream.stop_stream()
            self.stream.close()
        
        self.p.terminate()
        logger.info("Audio Daemon stopped")

if __name__ == '__main__':
    daemon = AudioDaemon()
    daemon.start()
