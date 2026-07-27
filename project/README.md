# DRDO Real-Time Surveillance System
### YOLOv11 + SAHI | Telegram Alerts | GPS | Web Dashboard

> Detects defence-related threat objects in video, captures evidence, and delivers instant alerts to mobile via Telegram.

---

## Quick Start

```bash
pip install -r requirements.txt
python main.py
```

That's it. On first run the system will:
- Create all required folders
- Download a sample surveillance video
- Download YOLO model weights automatically
- Generate `config.json` with safe defaults
- Start the dashboard at **http://localhost:5000**

---

## Telegram Setup (3 steps)

1. Open Telegram → search **@BotFather** → send `/newbot`  
   Follow the prompts and copy the **Bot Token**.

2. Start a conversation with your new bot. Then visit:  
   `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates`  
   Copy the `"id"` value inside `"chat"` — that is your **Chat ID**.

3. Edit `config.json`:
   ```json
   "telegram": {
     "bot_token": "123456789:ABCdef...",
     "chat_id": "987654321",
     "enabled": true
   }
   ```

Re-run `python main.py` — alerts will now arrive on your phone.

---

## CLI Options

| Option | Description |
|---|---|
| `python main.py` | Default: uses `data/sample_video.mp4` |
| `--source webcam` | Use default webcam |
| `--source /path/file.mp4` | Use a specific video file |
| `--source rtsp://ip:port/stream` | IP camera RTSP stream |
| `--display` | Show live OpenCV window |
| `--no-dashboard` | Disable the web dashboard |
| `--no-audio` | Disable audio alerts |
| `--config path.json` | Use a custom config file |

---

## Project Structure

```
project/
├── main.py                   ← Entry point
├── config.py                 ← Config loader (auto-generates config.json)
├── config.json               ← Auto-created on first run
├── requirements.txt
├── detector/
│   ├── yolo_model.py         ← YOLO model loader (v11 → v8 fallback)
│   └── sahi_inference.py     ← SAHI sliced inference wrapper
├── video/
│   └── stream_handler.py     ← OpenCV frame reader + processing loop
├── alert/
│   ├── alert_manager.py      ← Threat logic, cooldown, persistence
│   ├── telegram_service.py   ← Telegram Bot API (text + image + audio)
│   └── audio_generator.py    ← gTTS → pyttsx3 → silent fallback
├── utils/
│   ├── gps.py                ← Mock GPS provider
│   ├── logger.py             ← Rotating file + console logger
│   └── setup.py              ← Auto-download video + create directories
├── dashboard/
│   └── server.py             ← Flask web dashboard
├── data/
│   └── sample_video.mp4      ← Auto-downloaded
└── outputs/
    ├── images/               ← Saved detection frames
    ├── audio/                ← Generated audio alerts
    └── logs/                 ← surveillance.log
```

---

## Detected Threat Classes

The system uses a COCO-pretrained model and maps classes to defence threats:

| COCO Class | Mapped Threat | Level |
|---|---|---|
| person | Intruder | HIGH |
| knife | Armed Threat – Knife | CRITICAL |
| airplane | Aerial Threat / Drone | CRITICAL |
| truck | Military Vehicle | HIGH |
| bus | Large Military Transport | HIGH |
| car | Suspicious Vehicle | MEDIUM |
| motorcycle | Suspicious Motorcycle | MEDIUM |
| backpack | Suspicious Package | MEDIUM |
| suitcase | Suspicious Luggage | HIGH |
| bird | Possible UAV / Drone | LOW |
| bicycle | Suspicious Bicycle | LOW |

> **Production note:** For domain-specific objects (rifles, custom drones, etc.)  
> train a custom YOLO model on a labelled defence dataset and point `config.json`  
> `detection.model` to the custom `.pt` file.

---

## config.json Reference

```jsonc
{
  "telegram": {
    "bot_token": "YOUR_BOT_TOKEN_HERE",   // From @BotFather
    "chat_id": "YOUR_CHAT_ID_HERE"        // From /getUpdates
  },
  "video": {
    "source": "data/sample_video.mp4",   // Default input file
    "frame_skip": 3,                     // Process every Nth frame
    "display": false,                    // Show OpenCV window
    "max_width": 1280                    // Resize large frames
  },
  "detection": {
    "model": "yolo11n.pt",              // YOLO model (auto-downloaded)
    "confidence": 0.25,                 // Detection threshold
    "use_sahi": true,                   // Enable sliced inference
    "slice_height": 640,               // SAHI slice dimensions
    "slice_width": 640,
    "persistence_frames": 3            // Frames before alert fires
  },
  "alert": {
    "cooldown_seconds": 30,            // Min time between same-class alerts
    "audio_enabled": true
  },
  "gps": {
    "latitude": 28.6139,              // Mock GPS coordinates
    "longitude": 77.2090,
    "location_name": "Defence HQ, New Delhi"
  },
  "dashboard": {
    "enabled": true,
    "port": 5000
  }
}
```

---

## Troubleshooting

### Missing video file
```
data/sample_video.mp4 not found
```
Run `python main.py` once — it auto-downloads. If internet is unavailable, place any MP4 at `data/sample_video.mp4` manually.

---

### Telegram alerts not arriving
1. Verify `bot_token` and `chat_id` in `config.json`
2. Make sure you sent **at least one message** to the bot first
3. Check `outputs/logs/surveillance.log` for Telegram error messages
4. Test your token: `curl https://api.telegram.org/bot<TOKEN>/getMe`

---

### YOLO model not loading
```
Failed to load any YOLO model
```
```bash
pip install ultralytics --upgrade
```
The model weights download automatically on first inference.

---

### SAHI not working
```
SAHI not available — using standard YOLO inference
```
```bash
pip install sahi --upgrade
```
The system falls back to standard YOLO and continues running.

---

### High CPU / slow processing
- Increase `frame_skip` in `config.json` (e.g. `5` or `10`)
- Set `use_sahi: false` for faster (less sensitive) inference
- Use a GPU if available — PyTorch will auto-detect CUDA

---

### Port 5000 already in use
Change `dashboard.port` in `config.json` to any free port (e.g. `8080`).

---

## Alert Format (Telegram)

```
⚠️ DEFENCE ALERT — Threat Detected

🎯 Object      : Intruder
🚨 Threat Level : HIGH
📊 Confidence  : 87.3%
📍 Location    : Defence HQ, New Delhi
🗺 Maps Link   : https://www.google.com/maps?q=28.6139,77.2090
🕐 Time        : 2026-04-27 14:23:45
📡 Coordinates : 28.613900, 77.209000
```
Plus attached detection image and spoken audio alert.

---

## License
For research and authorised security testing only.
