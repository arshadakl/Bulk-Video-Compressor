#!/usr/bin/env python3
"""
Bulk Video Compressor - Percentage-Based, Maximum Quality
==========================================================

Compresses all videos in a folder to a target percentage of their original size.
Uses H.264 2-pass encoding for accurate size targeting and best quality.

Usage:
    python compress_videos.py <folder> --percentage 50
    python compress_videos.py <folder> -p 35 --preset slow
"""

import sys
import json
import argparse
import subprocess
from pathlib import Path


# ============================================================================
# CONFIGURATION
# ============================================================================

SUPPORTED_FORMATS = {'.mp4', '.mov', '.avi', '.mkv', '.webm', '.m4v', '.wmv', '.flv'}
DEFAULT_PERCENTAGE = 50
AUDIO_BITRATE_KBPS = 128
MIN_VIDEO_BITRATE_KBPS = 100   # floor — below this quality is unusable
SIZE_TOLERANCE_PCT = 5         # 2-pass bitrate encoding isn't byte-exact; allow 5%


# ============================================================================
# HELPERS
# ============================================================================

def check_ffmpeg() -> bool:
    try:
        subprocess.run(['ffmpeg', '-version'], capture_output=True, check=True)
        subprocess.run(['ffprobe', '-version'], capture_output=True, check=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


def get_video_info(path: Path) -> dict:
    cmd = [
        'ffprobe', '-v', 'quiet',
        '-print_format', 'json',
        '-show_format',
        '-show_streams',
        str(path)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


def format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.2f} KB"
    elif size_bytes < 1024 ** 3:
        return f"{size_bytes / (1024 * 1024):.2f} MB"
    else:
        return f"{size_bytes / (1024 ** 3):.2f} GB"


# ============================================================================
# COMPRESSION
# ============================================================================

def compress_video(
    input_path: Path,
    output_path: Path,
    target_bytes: int,
    preset: str
) -> tuple:
    """
    2-pass H.264 encode to hit target file size with maximum quality.

    Returns:
        (success, hit_target, original_size, actual_size, message)
    """
    try:
        original_size = input_path.stat().st_size

        # Already small enough — remux without re-encoding
        if original_size <= target_bytes:
            cmd = ['ffmpeg', '-y', '-i', str(input_path), '-c', 'copy',
                   '-movflags', '+faststart', str(output_path)]
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                return False, False, original_size, 0, f"Remux failed: {result.stderr[-300:]}"
            actual_size = output_path.stat().st_size
            return True, True, original_size, actual_size, "Already under target, remuxed"

        # Get duration
        info = get_video_info(input_path)
        duration = float(info['format']['duration'])

        if duration <= 0:
            return False, False, original_size, 0, "Could not determine video duration"

        # Calculate video bitrate for 2-pass
        # target_bytes = (video_bps + audio_bps) * duration / 8
        # => video_bps = (target_bytes * 8 / duration) - audio_bps
        target_bps = (target_bytes * 8) / duration
        audio_bps = AUDIO_BITRATE_KBPS * 1000
        video_bps = max(MIN_VIDEO_BITRATE_KBPS * 1000, int(target_bps - audio_bps))
        video_kbps = video_bps // 1000

        null_out = 'NUL' if sys.platform == 'win32' else '/dev/null'
        passlog = str(output_path.parent / f".passlog_{output_path.stem}")

        # Pass 1 — analysis only, no output
        pass1 = [
            'ffmpeg', '-y',
            '-i', str(input_path),
            '-c:v', 'libx264',
            '-b:v', f'{video_kbps}k',
            '-preset', preset,
            '-pass', '1',
            '-passlogfile', passlog,
            '-an',
            '-f', 'null',
            null_out
        ]
        r1 = subprocess.run(pass1, capture_output=True, text=True)
        if r1.returncode != 0:
            return False, False, original_size, 0, f"Pass 1 failed: {r1.stderr[-300:]}"

        # Pass 2 — actual encode
        pass2 = [
            'ffmpeg', '-y',
            '-i', str(input_path),
            '-c:v', 'libx264',
            '-b:v', f'{video_kbps}k',
            '-preset', preset,
            '-pass', '2',
            '-passlogfile', passlog,
            '-c:a', 'aac',
            '-b:a', f'{AUDIO_BITRATE_KBPS}k',
            '-movflags', '+faststart',
            str(output_path)
        ]
        r2 = subprocess.run(pass2, capture_output=True, text=True)

        # Clean up passlog files
        for suffix in ['.log', '.log.mbtree']:
            log_file = Path(passlog + suffix)
            if log_file.exists():
                try:
                    log_file.unlink()
                except Exception:
                    pass

        if r2.returncode != 0:
            return False, False, original_size, 0, f"Pass 2 failed: {r2.stderr[-300:]}"

        actual_size = output_path.stat().st_size
        # 2-pass bitrate isn't byte-exact — allow SIZE_TOLERANCE_PCT overshoot
        hit_target = actual_size <= target_bytes * (1 + SIZE_TOLERANCE_PCT / 100)
        reduction_pct = ((original_size - actual_size) / original_size) * 100

        message = f"Video bitrate: {video_kbps} kbps | Reduction: {reduction_pct:.1f}%"
        return True, hit_target, original_size, actual_size, message

    except Exception as e:
        return False, False, 0, 0, f"Error: {str(e)}"


# ============================================================================
# BATCH PROCESSING
# ============================================================================

def process_folder(input_dir: str, percentage: float, preset: str):
    input_path = Path(input_dir).resolve()

    if not input_path.exists():
        print(f"❌ Error: Directory '{input_dir}' does not exist")
        return

    if not input_path.is_dir():
        print(f"❌ Error: '{input_dir}' is not a directory")
        return

    output_path = input_path / "compressed"
    output_path.mkdir(exist_ok=True)

    video_files = []
    for ext in SUPPORTED_FORMATS:
        video_files.extend(input_path.glob(f"*{ext}"))
        video_files.extend(input_path.glob(f"*{ext.upper()}"))

    video_files = sorted(set(video_files))

    if not video_files:
        print(f"⚠️  No video files found in '{input_dir}'")
        print(f"   Supported: {', '.join(sorted(SUPPORTED_FORMATS))}")
        return

    print(f"🎯 Target:  {percentage:.0f}% of each video's original size")
    print(f"⚙️  Preset:  {preset}  (slower = better quality at same size)")
    print(f"📁 Input:   {input_path}")
    print(f"📂 Output:  {output_path}")
    print(f"🎬 Videos:  {len(video_files)} file(s) to process")
    print("=" * 80)

    total_original = 0
    total_compressed = 0
    success_count = 0
    best_effort_count = 0
    failed_count = 0

    for idx, vid_file in enumerate(video_files, 1):
        print(f"\n[{idx}/{len(video_files)}] {vid_file.name}")

        output_file = output_path / (vid_file.stem + '.mp4')

        orig_size = vid_file.stat().st_size
        target_bytes = max(100 * 1024, int(orig_size * percentage / 100))

        print(f"    {format_size(orig_size)} → target {format_size(target_bytes)}")

        success, hit_target, orig_size, comp_size, message = compress_video(
            vid_file, output_file, target_bytes, preset
        )

        if success:
            total_original += orig_size
            total_compressed += comp_size

            if hit_target:
                success_count += 1
                print(f"    ✅ → {format_size(comp_size)}")
            else:
                best_effort_count += 1
                print(f"    ⚠️  → {format_size(comp_size)}  (best effort — target was {format_size(target_bytes)})")

            print(f"    {message}")
        else:
            failed_count += 1
            print(f"    ❌ {message}")

    # Report
    total = len(video_files)
    print("\n" + "=" * 80)
    print("📊 COMPRESSION REPORT")
    print("=" * 80)
    print(f"✅ Hit target:   {success_count}/{total}")
    if best_effort_count:
        print(f"⚠️  Best effort:  {best_effort_count}/{total}  (compressed as much as possible)")
    if failed_count:
        print(f"❌ Failed:       {failed_count}/{total}")

    if total_original > 0:
        saved = total_original - total_compressed
        saved_pct = (saved / total_original) * 100
        print(f"\n📈 Total original:    {format_size(total_original)}")
        print(f"📉 Total compressed:  {format_size(total_compressed)}")
        print(f"💾 Total saved:       {format_size(saved)} ({saved_pct:.1f}%)")

    print(f"\n✨ Output: {output_path}")
    print("=" * 80)


# ============================================================================
# MAIN
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Bulk video compressor — percentage-based, maximum quality H.264.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Presets (speed vs quality trade-off at same file size):
  ultrafast / superfast / veryfast / faster / fast
  medium   ← default, good balance
  slow / slower / veryslow  ← best quality, takes longer

Examples:
  python compress_videos.py ./videos --percentage 50
  python compress_videos.py ./videos -p 35
  python compress_videos.py ./videos -p 50 --preset slow
  python compress_videos.py .         -p 75
        """
    )
    parser.add_argument("input_dir", nargs="?", default=".",
                        help="Folder with videos (default: current directory)")
    parser.add_argument("--percentage", "-p", type=float, default=DEFAULT_PERCENTAGE,
                        help=f"Compress TO this %% of original size (default: {DEFAULT_PERCENTAGE})")
    parser.add_argument("--preset", default="medium", choices=[
        'ultrafast', 'superfast', 'veryfast', 'faster', 'fast',
        'medium', 'slow', 'slower', 'veryslow'
    ], help="H.264 encoding preset (default: medium)")

    args = parser.parse_args()

    if not (1 <= args.percentage <= 99):
        parser.error("--percentage must be between 1 and 99.")

    if not check_ffmpeg():
        print("❌ ffmpeg not found on PATH. Install it:")
        print("   Windows:  winget install ffmpeg")
        print("   macOS:    brew install ffmpeg")
        print("   Linux:    sudo apt install ffmpeg")
        sys.exit(1)

    print("=" * 80)
    print("🎬 BULK VIDEO COMPRESSOR")
    print("=" * 80)
    print()

    process_folder(args.input_dir, args.percentage, args.preset)


if __name__ == "__main__":
    main()
