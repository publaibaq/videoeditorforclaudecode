#!/usr/bin/env python3
"""
Claude Code Video Editor - Removes thinking time from recordings
Simple usage: python3 claude_video_editor.py video.mp4
"""

import cv2
import numpy as np
import subprocess
import os
import shutil
import argparse
from datetime import timedelta
import tempfile
import json
try:
    import pytesseract
except ImportError:
    pytesseract = None

class ClaudeVideoEditor:
    def __init__(self, video_path, sample_rate=4.0, padding=0.5, merge_threshold=1.0):
        """
        Initialize the optimized auto-editor
        
        Args:
            video_path: Path to input video
            sample_rate: Frames per second to sample for detection
            padding: Seconds to keep before/after cuts
            merge_threshold: Merge cuts closer than this many seconds
        """
        self.video_path = video_path
        self.sample_rate = sample_rate
        self.padding = padding
        self.merge_threshold = merge_threshold
        
        # Check dependencies
        self._check_dependencies()
        
        # Initialize video capture
        self.cap = cv2.VideoCapture(video_path)
        self.fps = self.cap.get(cv2.CAP_PROP_FPS)
        self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        self.duration = self.total_frames / self.fps
        self.frame_skip = max(1, int(self.fps / self.sample_rate))
        
        # Color range for #d77757 (salmon/orange Claude status)
        # HSV range calculated from RGB(215, 119, 87)
        self.lower_orange = np.array([3, 110, 170])
        self.upper_orange = np.array([12, 200, 255])
    
    def _check_dependencies(self):
        """Check if required tools are installed"""
        if not shutil.which('ffmpeg'):
            raise RuntimeError("FFmpeg not found. Install with: brew install ffmpeg")
    
    def detect_segments_fast(self):
        """Fast detection using only color, no OCR"""
        print(f"\n📹 Analyzing video: {os.path.basename(self.video_path)}")
        print(f"   Resolution: {self.width}x{self.height}")
        print(f"   Duration: {timedelta(seconds=int(self.duration))}")
        print(f"   FPS: {self.fps:.1f}")
        print(f"   Sample rate: {self.sample_rate} Hz")
        if pytesseract:
            print(f"\n🎨 Using color + OCR detection (looking for 'esc to interrupt')")
        else:
            print(f"\n🎨 Using color-only detection (Fast mode)")
            print("   💡 Install pytesseract for better accuracy: pip install pytesseract")
        print("🔍 Scanning for Claude status indicators...")
        
        segments = []
        current_segment = None
        frame_count = 0
        frames_processed = 0
        last_progress = -1
        
        while True:
            ret, frame = self.cap.read()
            if not ret:
                break
            
            frame_count += 1
            if frame_count % self.frame_skip != 0:
                continue
            
            frames_processed += 1
            timestamp = frame_count / self.fps
            
            # Detect status using color + OCR
            status_detected = self._detect_status_color_only(frame)
            
            if status_detected:
                if current_segment is None:
                    current_segment = {
                        'start': timestamp,
                        'start_frame': frame_count
                    }
                    print(f"   ✶ Status detected at {timedelta(seconds=int(timestamp))}")
            else:
                if current_segment is not None:
                    current_segment['end'] = timestamp
                    current_segment['end_frame'] = frame_count
                    current_segment['duration'] = timestamp - current_segment['start']
                    segments.append(current_segment)
                    print(f"     Ended at {timedelta(seconds=int(timestamp))} (duration: {current_segment['duration']:.1f}s)")
                    current_segment = None
            
            # Progress indicator (less verbose)
            progress = int((frame_count / self.total_frames) * 100)
            if progress != last_progress and progress % 5 == 0:
                print(f"   Progress: {progress}%", end='\r')
                last_progress = progress
        
        # Handle segment extending to end
        if current_segment is not None:
            current_segment['end'] = self.duration
            current_segment['end_frame'] = self.total_frames
            current_segment['duration'] = self.duration - current_segment['start']
            segments.append(current_segment)
            print(f"     Ended at video end (duration: {current_segment['duration']:.1f}s)")
        
        self.cap.release()
        print("")  # Clear progress line
        return segments
    
    def _detect_status_color_only(self, frame):
        """Color detection with OCR verification"""
        # Get bottom 20% of frame
        bottom_height = int(self.height * 0.2)
        roi = frame[-bottom_height:, :]
        
        # Convert to HSV
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        
        # Create mask for specific orange color
        orange_mask = cv2.inRange(hsv, self.lower_orange, self.upper_orange)
        
        # Check if significant orange content exists
        orange_pixels = cv2.countNonZero(orange_mask)
        total_pixels = roi.shape[0] * roi.shape[1]
        orange_ratio = orange_pixels / total_pixels
        
        # Use OCR to verify it's actually thinking status
        if orange_ratio > 0.0002:  # Sensitive threshold for color
            if pytesseract:
                try:
                    text = pytesseract.image_to_string(roi, config='--psm 11').lower()
                    # Look for the specific phrase "esc to interrupt"
                    if 'esc to interrupt' in text:
                        return True
                except Exception:
                    pass
            else:
                # No OCR available, fall back to higher color threshold
                return orange_ratio > 0.005
        
        return False
    
    def merge_nearby_segments(self, segments):
        """Merge segments that are very close together"""
        if not segments or self.merge_threshold <= 0:
            return segments
        
        print(f"\n🔄 Merging segments closer than {self.merge_threshold}s...")
        
        merged = []
        current = None
        
        for seg in sorted(segments, key=lambda x: x['start']):
            if current is None:
                current = seg.copy()
            else:
                # Check if gap between segments is small
                gap = seg['start'] - current['end']
                if gap <= self.merge_threshold:
                    # Merge segments
                    current['end'] = seg['end']
                    current['end_frame'] = seg['end_frame']
                    current['duration'] = current['end'] - current['start']
                else:
                    # Gap too large, save current and start new
                    merged.append(current)
                    current = seg.copy()
        
        if current:
            merged.append(current)
        
        print(f"   Merged {len(segments)} segments into {len(merged)}")
        return merged
    
    def cut_video(self, segments, output_path, reencode=False):
        """Remove detected segments from video with optional re-encoding"""
        if not segments:
            print("\n✅ No Claude status segments detected - video unchanged")
            shutil.copy2(self.video_path, output_path)
            return
        
        # Merge nearby segments first
        segments = self.merge_nearby_segments(segments)
        
        print(f"\n✂️  Cutting {len(segments)} segment(s)...")
        if reencode:
            print("   Using re-encoding for better compatibility")
        else:
            print("   Using codec copy (faster)")
        
        # Generate keep segments (inverse of cut segments)
        keep_segments = self._generate_keep_segments(segments)
        
        if not keep_segments:
            print("⚠️  No content would remain after cuts!")
            return
        
        # Create temp directory
        with tempfile.TemporaryDirectory() as temp_dir:
            # Extract segments to keep
            segment_files = []
            for i, seg in enumerate(keep_segments):
                print(f"   Processing segment {i+1}/{len(keep_segments)}: {timedelta(seconds=int(seg['start']))} - {timedelta(seconds=int(seg['end']))}")
                
                segment_file = os.path.join(temp_dir, f'segment_{i:03d}.mp4')
                duration = seg['end'] - seg['start']
                
                if reencode:
                    # Re-encode for better compatibility
                    cmd = [
                        'ffmpeg', '-i', self.video_path,
                        '-ss', str(seg['start']), '-t', str(duration),
                        '-c:v', 'libx264', '-preset', 'faster', '-crf', '23',
                        '-c:a', 'aac', '-b:a', '128k',
                        '-avoid_negative_ts', 'make_zero',
                        '-loglevel', 'error', '-y', segment_file
                    ]
                else:
                    # Copy codecs (faster but may have compatibility issues)
                    cmd = [
                        'ffmpeg', '-i', self.video_path,
                        '-ss', str(seg['start']), '-t', str(duration),
                        '-c', 'copy', '-avoid_negative_ts', 'make_zero',
                        '-loglevel', 'error', '-y', segment_file
                    ]
                
                result = subprocess.run(cmd, capture_output=True, text=True)
                if result.returncode == 0:
                    segment_files.append(segment_file)
                else:
                    print(f"    Warning: Error processing segment {i}: {result.stderr}")
                    # Try with re-encoding as fallback
                    if not reencode:
                        cmd[6:8] = ['-c:v', 'libx264', '-preset', 'faster', '-crf', '23', '-c:a', 'aac']
                        result = subprocess.run(cmd, capture_output=True, text=True)
                        if result.returncode == 0:
                            segment_files.append(segment_file)
            
            # Create concat list
            list_file = os.path.join(temp_dir, 'segments.txt')
            with open(list_file, 'w') as f:
                for seg_file in segment_files:
                    f.write(f"file '{os.path.basename(seg_file)}'\n")
            
            # Concatenate segments
            print("   Combining segments...")
            if reencode:
                # Re-encode during concatenation for cleanest output
                cmd = [
                    'ffmpeg', '-f', 'concat', '-safe', '0',
                    '-i', list_file,
                    '-c:v', 'libx264', '-preset', 'faster', '-crf', '23',
                    '-c:a', 'aac', '-b:a', '128k',
                    '-loglevel', 'error', '-y', output_path
                ]
            else:
                # Just concatenate without re-encoding
                cmd = [
                    'ffmpeg', '-f', 'concat', '-safe', '0',
                    '-i', list_file, '-c', 'copy',
                    '-loglevel', 'error', '-y', output_path
                ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                print(f"    Warning: Concatenation issue, trying with re-encode")
                # Force re-encode as fallback
                cmd = [
                    'ffmpeg', '-f', 'concat', '-safe', '0',
                    '-i', list_file,
                    '-c:v', 'libx264', '-preset', 'faster', '-crf', '23',
                    '-c:a', 'aac', '-b:a', '128k',
                    '-loglevel', 'error', '-y', output_path
                ]
                subprocess.run(cmd, check=True, capture_output=True)
        
        print(f"\n✅ Video saved to: {output_path}")
    
    def _generate_keep_segments(self, cut_segments):
        """Convert cut segments to keep segments"""
        keep_segments = []
        
        # Adjust segments with padding
        adjusted = []
        for seg in cut_segments:
            adjusted.append({
                'start': max(0, seg['start'] - self.padding),
                'end': min(self.duration, seg['end'] + self.padding)
            })
        
        # Sort by start time
        adjusted.sort(key=lambda x: x['start'])
        
        # Generate keep segments
        if adjusted[0]['start'] > 0:
            keep_segments.append({'start': 0, 'end': adjusted[0]['start']})
        
        for i in range(len(adjusted) - 1):
            if adjusted[i]['end'] < adjusted[i + 1]['start']:
                keep_segments.append({
                    'start': adjusted[i]['end'],
                    'end': adjusted[i + 1]['start']
                })
        
        if adjusted[-1]['end'] < self.duration:
            keep_segments.append({'start': adjusted[-1]['end'], 'end': self.duration})
        
        return keep_segments
    
    def generate_report(self, segments):
        """Generate summary report"""
        if not segments:
            return
        
        # Use merged segments for stats
        merged_segments = self.merge_nearby_segments(segments)
        
        total_cut = sum(seg['duration'] for seg in merged_segments)
        remaining = self.duration - total_cut
        
        print("\n" + "="*50)
        print("📊 SUMMARY REPORT")
        print("="*50)
        print(f"Original duration: {timedelta(seconds=int(self.duration))}")
        print(f"Cut duration:      {timedelta(seconds=int(total_cut))} ({(total_cut/self.duration)*100:.1f}%)")
        print(f"Final duration:    {timedelta(seconds=int(remaining))} ({(remaining/self.duration)*100:.1f}%)")
        print(f"Segments detected: {len(segments)}")
        print(f"Segments after merging: {len(merged_segments)}")
        
        if remaining < self.duration * 0.5:
            print("\n💡 Video reduced by more than 50%!")


def main():
    parser = argparse.ArgumentParser(
        description='Claude Code video editor - removes thinking time',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Example:
  %(prog)s video.mp4    # Automatically removes Claude thinking time
        """
    )
    
    parser.add_argument('video', help='Path to video file')
    parser.add_argument('-o', '--output', help='Output video path (default: input_edited.mp4)')
    parser.add_argument('--save-detection', help='Save detection results to JSON file')
    
    # Hidden advanced options (still available but not shown in basic help)
    parser.add_argument('-s', '--sample-rate', type=float, default=1.0, help=argparse.SUPPRESS)
    parser.add_argument('--fast', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('-p', '--padding', type=float, default=0.5, help=argparse.SUPPRESS)
    parser.add_argument('-m', '--merge-threshold', type=float, default=1.0, help=argparse.SUPPRESS)
    
    args = parser.parse_args()
    
    # Check input file
    if not os.path.exists(args.video):
        print(f"❌ Error: Video file '{args.video}' not found")
        return 1
    
    # Determine output path
    if args.output:
        output_path = args.output
    else:
        base, ext = os.path.splitext(args.video)
        output_path = f"{base}_edited{ext}"
    
    try:
        # Initialize editor with optimal settings
        editor = ClaudeVideoEditor(
            args.video, 
            args.sample_rate,  # 4.0 FPS sampling by default
            args.padding,      # 0.5s padding by default
            args.merge_threshold  # 1.0s merge threshold by default
        )
        
        # Detect segments (fast color-only)
        segments = editor.detect_segments_fast()
        
        # Save detection if requested
        if args.save_detection:
            detection_data = {
                'video_file': args.video,
                'video_duration': editor.duration,
                'segments': segments,
                'segments_after_merge': len(editor.merge_nearby_segments(segments)),
                'total_cut_time': sum(seg['duration'] for seg in segments) if segments else 0
            }
            with open(args.save_detection, 'w') as f:
                json.dump(detection_data, f, indent=2)
            print(f"💾 Detection saved to: {args.save_detection}")
        
        # Cut video (always use re-encoding for best compatibility)
        editor.cut_video(segments, output_path, reencode=True)
        
        # Generate report
        editor.generate_report(segments)
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())