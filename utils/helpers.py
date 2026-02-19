"""Utility helper functions."""

import os
from pathlib import Path
from typing import Optional, Dict, Any
import cv2


def ensure_dir(path: str) -> str:
    """Ensure directory exists, create if not."""
    dir_path = Path(path)
    if dir_path.suffix:  # It's a file path
        dir_path = dir_path.parent
    dir_path.mkdir(parents=True, exist_ok=True)
    return str(dir_path)


def get_video_info(video_path: str) -> Dict[str, Any]:
    """
    Get video metadata using OpenCV.
    
    Returns:
        Dictionary containing video properties:
        - width, height: frame dimensions
        - fps: frames per second
        - frame_count: total frames
        - duration: duration in seconds
        - fourcc: codec fourcc code
    """
    cap = cv2.VideoCapture(video_path)
    
    if not cap.isOpened():
        raise ValueError(f"Cannot open video: {video_path}")
    
    info = {
        'width': int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
        'height': int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        'fps': cap.get(cv2.CAP_PROP_FPS),
        'frame_count': int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
        'fourcc': int(cap.get(cv2.CAP_PROP_FOURCC)),
    }
    info['duration'] = info['frame_count'] / info['fps'] if info['fps'] > 0 else 0
    
    cap.release()
    return info


def generate_output_path(
    input_path: str,
    suffix: str = "_output",
    extension: Optional[str] = None,
    output_dir: Optional[str] = None
) -> str:
    """
    Generate output path based on input path.
    
    Args:
        input_path: Original file path
        suffix: Suffix to add before extension
        extension: New extension (without dot), None to keep original
        output_dir: Output directory, None to use same as input
    
    Returns:
        Generated output path
    """
    input_path = Path(input_path)
    
    if extension is None:
        extension = input_path.suffix
    else:
        extension = f".{extension}" if not extension.startswith('.') else extension
    
    new_name = f"{input_path.stem}{suffix}{extension}"
    
    if output_dir:
        ensure_dir(output_dir)
        return str(Path(output_dir) / new_name)
    
    return str(input_path.parent / new_name)


def timestamp_to_seconds(timestamp: str) -> float:
    """
    Convert timestamp string to seconds.
    
    Supports formats:
    - "10" -> 10 seconds
    - "1:30" -> 90 seconds
    - "1:30:00" -> 5400 seconds
    """
    parts = timestamp.split(':')
    
    if len(parts) == 1:
        return float(parts[0])
    elif len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    elif len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    else:
        raise ValueError(f"Invalid timestamp format: {timestamp}")


def seconds_to_timestamp(seconds: float) -> str:
    """Convert seconds to HH:MM:SS.mmm format."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = seconds % 60
    
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:06.3f}"
    elif minutes > 0:
        return f"{minutes:02d}:{secs:06.3f}"
    else:
        return f"{secs:.3f}"

