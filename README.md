# Audio Daemon

Always-on audio recording + transcription service for Windows.

## Features

- 🎙️ Continuous audio capture (mic + system audio)
- 🔇 Automatic silence detection (only saves speech)
- 📤 Background upload to server
- 💾 SQLite queue (works offline)
- 🔄 Auto-retry on failure
- 📝 Clean logging

## Installation

### Windows 10/11

1. **Install Python** (3.8+)
   ```bash
   python --version
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Enable Stereo Mix (optional, for system audio)**
   - Right-click Volume icon → Sound settings
   - Advanced → Volume mixer
   - Check if "Stereo Mix" is available
   - If disabled: Right-click device → Enable

4. **Run setup script**
   ```bash
   setup_daemon.bat
   ```

## Usage

### Manual Start
```bash
python audio_daemon.py
```

### Auto-start on Login
```bash
setup_daemon.bat
```

This creates a Windows Task Scheduler entry to start the daemon automatically.

### Configuration

Edit `config.py` to customize:
- `SERVER_URL`: Where to send audio (change to your Mac's IP)
- `SPEECH_SENSITIVITY`: Adjust speech detection (0-1)
- `SILENCE_THRESHOLD`: How long to wait before saving chunk

## How It Works

```
1. Audio captured continuously
2. Silence detection ignores quiet moments
3. Speech detected → saved as 30-sec chunks
4. Chunks queued locally (SQLite)
5. Background thread uploads to server
6. Server transcribes + summarizes
7. Results saved to Obsidian
8. Telegram notification sent
```

## Logs

View daemon logs:
```bash
type %USERPROFILE%\.audio-daemon\daemon.log
```

## Server Setup

The daemon sends audio chunks to a server for processing.

Point `SERVER_URL` in `config.py` to:
- Your Mac's IP (e.g., `http://192.168.1.100:8000`)
- Ensure server is running and accessible

## Troubleshooting

### No audio captured?
- Check device volume
- Try disabling Stereo Mix (use mic only)
- View logs for errors

### Upload failing?
- Check SERVER_URL is correct
- Verify network connectivity
- Chunks will retry automatically

### High CPU usage?
- Reduce sensitivity in config
- Increase silence threshold

## Privacy & Security

- Audio files stored locally before upload
- Uses HTTPS recommended for production
- Can pause recording anytime
- Auto-delete raw audio after 7 days (configure as needed)

## Next Steps

1. Configure `SERVER_URL` to point to your Mac
2. Start daemon: `python audio_daemon.py`
3. Build server side to receive audio + process with Whisper/Claude
4. Set up Obsidian sync
5. Connect Telegram MCP
