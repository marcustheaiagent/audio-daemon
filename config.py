#!/usr/bin/env python3
"""
Configuration for Audio Daemon
"""

from pathlib import Path

class Config:
    """Configuration settings"""
    
    # Audio capture
    SAMPLE_RATE = 16000  # 16kHz (good for speech recognition)
    CHUNK_SIZE = 1024  # Samples per chunk
    CHANNELS = 2  # Stereo (mic + system audio)
    
    # Recording
    BUFFER_DURATION = 5  # Seconds to buffer before detecting silence
    SILENCE_THRESHOLD = 2.0  # Seconds of silence before ending recording
    MAX_CHUNK_FRAMES = int(SAMPLE_RATE * 30)  # Max 30 seconds per chunk
    
    # Upload
    SERVER_URL = "http://localhost:8000"  # Change to your Mac's IP
    UPLOAD_INTERVAL = 10  # Check for uploads every 10 seconds
    MAX_RETRIES = 5
    
    # Sensitivity (0-1, higher = more sensitive)
    SPEECH_SENSITIVITY = 0.7
    
    def __init__(self, config_file=None):
        if config_file:
            self.load_from_file(config_file)
    
    def load_from_file(self, config_file):
        """Load configuration from JSON file"""
        import json
        with open(config_file, 'r') as f:
            config = json.load(f)
            for key, value in config.items():
                if hasattr(self, key):
                    setattr(self, key, value)
    
    def save_to_file(self, config_file):
        """Save configuration to JSON file"""
        import json
        config = {k: v for k, v in self.__dict__.items() if k.isupper()}
        with open(config_file, 'w') as f:
            json.dump(config, f, indent=2)
