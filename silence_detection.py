#!/usr/bin/env python3
"""
Silence Detection - Detects speech vs silence using RMS energy
"""

import numpy as np

class SilenceDetector:
    """Detects speech using energy-based threshold"""
    
    def __init__(self, sample_rate, chunk_size, sensitivity=0.5):
        self.sample_rate = sample_rate
        self.chunk_size = chunk_size
        self.sensitivity = sensitivity  # 0-1, higher = more sensitive
        
        # Calibration values
        self.silence_threshold = 0.01 * (1 - sensitivity)
        self.noise_floor = None
        self.calibration_frames = 0
        
    def is_speech(self, audio_chunk):
        """
        Determine if audio chunk contains speech
        
        Args:
            audio_chunk: numpy array of audio samples
            
        Returns:
            bool: True if speech detected, False if silence
        """
        # Calculate RMS (root mean square) energy
        rms = np.sqrt(np.mean(audio_chunk ** 2))
        
        # Calibrate noise floor during first few seconds
        if self.calibration_frames < 100:
            if self.noise_floor is None:
                self.noise_floor = rms
            else:
                # Smooth calibration
                self.noise_floor = 0.95 * self.noise_floor + 0.05 * rms
            self.calibration_frames += 1
            return False  # Don't detect speech during calibration
        
        # Detect speech if energy is above threshold
        threshold = self.noise_floor + self.silence_threshold
        return rms > threshold
    
    def set_sensitivity(self, sensitivity):
        """Adjust sensitivity (0-1)"""
        self.sensitivity = max(0, min(1, sensitivity))
        self.silence_threshold = 0.01 * (1 - self.sensitivity)
