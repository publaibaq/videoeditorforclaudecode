# Claude Code Video Editor

Automatically removes "thinking time" from Claude Code screen recordings by detecting the orange status indicator. Perfect for creating concise tutorials and demonstrations!

## 🎬 Demo

Watch the tool in action: [YouTube Demo](https://youtu.be/6tWEAYJDIsY)

This tool automatically detects and removes segments where Claude is "thinking" or "processing", making your videos more engaging and concise.

**Before**: Video with long pauses while Claude thinks  
**After**: Smooth, continuous video with only the action

## ✨ Features

- 🚀 Simple one-command usage
- 🎯 Accurate OCR-based detection of "esc to interrupt" thinking messages
- 🎨 Color pre-filtering for fast processing
- ✂️ Automatic segment detection and removal
- 🔄 Smart segment merging for smooth playback
- 📊 Detailed processing reports

## 📦 Installation

1. Clone this repository:
```bash
git clone https://github.com/seedprod/video-editor-for-claude-code.git
cd video-editor-for-claude-code
```

2. Install system dependencies:
```bash
# macOS
brew install ffmpeg tesseract

# Ubuntu/Debian
sudo apt-get install ffmpeg tesseract-ocr

# Windows (using Chocolatey)
choco install ffmpeg tesseract
```

3. Set up Python environment:
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## 🚀 Usage

### Simple Usage

```bash
python3 claude_video_editor.py your_video.mp4
```

This creates `your_video_edited.mp4` with all thinking time removed.

### Advanced Options

```bash
# Specify output filename
python3 claude_video_editor.py input.mp4 -o output.mp4

# Save detection data for debugging
python3 claude_video_editor.py video.mp4 --save-detection detection.json
```

## 🎯 How It Works

1. **Efficient Sampling**: Processes video at 1 frame per second for speed
2. **Color Detection**: Scans the bottom 20% of frames for Claude's distinctive orange status color (#d77757)
3. **OCR Verification**: Uses Tesseract OCR to verify "esc to interrupt" text, avoiding false positives
4. **Segment Identification**: Detects continuous segments showing thinking messages
5. **Smart Cutting**: Removes detected segments while preserving 0.5s padding for smooth transitions
6. **Re-encoding**: Outputs a properly encoded video for compatibility

## 💡 Tips for Best Results

- **Record only the Claude Code window** (not full screen) for most accurate detection
- Works best with **VS Code** terminal recordings
- Ensure the orange "esc to interrupt" text is clearly visible in your recording
- Processing time is roughly 1:1 with video length (2 min video = 2 min processing)
- OCR detection prevents false positives from welcome messages or terminal prompts

## 📊 Example Output

```
📹 Analyzing video: tutorial.mp4
   Resolution: 1920x1080
   Duration: 0:10:00
   FPS: 60.0

🔍 Scanning for Claude status indicators...
   ✶ Status detected at 0:02:15
     Ended at 0:02:45 (duration: 30.0s)
   ✶ Status detected at 0:05:30
     Ended at 0:06:00 (duration: 30.0s)

✂️  Cutting 2 segment(s)...
✅ Video saved to: tutorial_edited.mp4

📊 SUMMARY REPORT
==================================================
Original duration: 0:10:00
Cut duration:      0:01:00 (10.0%)
Final duration:    0:09:00 (90.0%)
```

## 🤝 Contributing

Contributions are welcome! Feel free to:
- Report bugs
- Suggest new features
- Submit pull requests

## 📄 License

MIT License - see [LICENSE](LICENSE) file for details

## 🙏 Acknowledgments

Built with ❤️ to save time for Claude Code content creators everywhere!