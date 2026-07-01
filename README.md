# 🎬 Bulk Video Compressor

Batch-compresses videos to a **target percentage of their original size** using H.264 2-pass encoding — maximum quality at the chosen size.

No pip packages required. Needs `ffmpeg` on PATH.

## ✨ Features

- 📉 **Percentage-based** — compress each video to X% of its own size (e.g. 50%, 35%, 75%)
- 🏆 **Maximum quality** — H.264 2-pass encoding targets bitrate precisely, no quality wasted
- ⚙️ **Preset control** — trade encode speed for even better quality (`--preset slow`)
- 💯 **Always outputs** — best-effort result saved even when target is very aggressive
- 🎬 **Multi-format input** — MP4, MOV, AVI, MKV, WebM, M4V, WMV, FLV
- 🚀 **Batch processing** — whole folder in one command
- 📊 **Detailed report** — per-file stats and totals

## 📋 Requirements

**1. Python 3.7+** (no pip packages needed)

**2. ffmpeg** — install once:

```bash
# Windows
winget install ffmpeg

# macOS
brew install ffmpeg

# Linux
sudo apt install ffmpeg
```

## 🚀 Usage

```
python compress_videos.py <folder> --percentage <PCT> [--preset <PRESET>]
```

### Examples

```bash
# Compress all videos to 50% of original size (default)
python compress_videos.py ./videos --percentage 50

# Compress to 35% — aggressive reduction
python compress_videos.py ./videos -p 35

# Compress to 75% — light reduction, great quality
python compress_videos.py ./videos -p 75

# Best possible quality at 50% — slower encode
python compress_videos.py ./videos -p 50 --preset slow

# Current folder, 50%
python compress_videos.py . -p 50
```

### `--preset` options

Controls the speed vs quality trade-off **at the same file size**. Slower preset = better visual quality for the same bitrate.

| Preset | Speed | Quality |
|--------|-------|---------|
| `ultrafast` | Fastest | Lowest |
| `fast` | Fast | Good |
| `medium` | Balanced ← **default** | Good |
| `slow` | Slow | Better |
| `veryslow` | Slowest | Best |

For archival or important videos: use `--preset slow` or `--preset veryslow`.  
For quick bulk jobs: `medium` is fine.

## 📂 Output Structure

```
your-folder/
├── video1.mp4
├── video2.mov
├── video3.avi
└── compressed/           ← Created automatically
    ├── video1.mp4        ← All outputs as MP4
    ├── video2.mp4
    └── video3.mp4
```

- Original files are **never modified**
- All output files are MP4 (H.264 + AAC) regardless of input format
- Web-optimized (`faststart` flag) — streams before fully downloaded

## 📊 Sample Output

```
================================================================================
🎬 BULK VIDEO COMPRESSOR
================================================================================

🎯 Target:  50% of each video's original size
⚙️  Preset:  medium  (slower = better quality at same size)
📁 Input:   D:\Videos
📂 Output:  D:\Videos\compressed
🎬 Videos:  3 file(s) to process
================================================================================

[1/3] holiday.mp4
    512.30 MB → target 256.15 MB
    ✅ → 251.44 MB
    Video bitrate: 3200 kbps | Reduction: 50.9%

[2/3] wedding.mov
    1.24 GB → target 634.88 MB
    ✅ → 628.11 MB
    Video bitrate: 8100 kbps | Reduction: 50.5%

[3/3] timelapse_raw.avi
    80.00 MB → target 40.00 MB
    ⚠️  → 44.12 MB  (best effort — target was 40.00 MB)
    Video bitrate: 100 kbps | Reduction: 44.9%

================================================================================
📊 COMPRESSION REPORT
================================================================================
✅ Hit target:   2/3
⚠️  Best effort:  1/3  (compressed as much as possible)

📈 Total original:    1.81 GB
📉 Total compressed:  922.75 MB
💾 Total saved:       923.67 MB (49.8%)

✨ Output: D:\Videos\compressed
================================================================================
```

### ⚠️ Best effort

When a video can't reach the target (very short clip, already highly compressed source), the script saves the **most compressed version achievable** instead of skipping it. It hits the `MIN_VIDEO_BITRATE_KBPS` floor to avoid unusable output.

## 🔧 How It Works

### 2-Pass Encoding

Standard single-pass encoding guesses bitrate allocation. 2-pass is smarter:

1. **Pass 1 (analysis)** — ffmpeg scans the whole video, logs complexity per frame. No output written.
2. **Pass 2 (encode)** — uses the log to allocate more bits to complex scenes, fewer to simple ones. Same average bitrate, but distributed optimally.

Result: visually better than single-pass at the same file size.

### Bitrate Calculation

```
target_bytes  = original_size × (percentage / 100)
video_bitrate = (target_bytes × 8 / duration) − audio_bitrate
```

Audio is encoded at 128 kbps AAC (CD quality). The remaining budget goes to video.

### Size Tolerance

2-pass encoding hits within ~5% of the target — bitrate isn't byte-exact. The script marks results within 5% overshoot as ✅ (hit target).

## 🐛 Troubleshooting

### `❌ ffmpeg not found`
Install ffmpeg and make sure it's on your system PATH. Run `ffmpeg -version` to verify.

### Video shows ⚠️ best effort
Target percentage is too low for that video's content/duration. Try a higher percentage, or accept the best-effort output — it's still the smallest achievable size.

### Output larger than expected
Very short videos have high per-frame overhead. Also, some sources (screen recordings, animations) compress differently than natural footage.

## 🛡️ Safety

- Never modifies original files
- Pass 1 log files auto-deleted after encoding
- One failure doesn't stop the batch
- Input path validated before processing

---

**Smaller videos. Same quality. Every time.**
