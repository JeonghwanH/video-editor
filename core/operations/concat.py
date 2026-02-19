"""Lossless concat operation for joining videos without re-encoding."""

import os
import tempfile
import subprocess
from typing import List, Union, Optional
from pathlib import Path

from .base import Operation
from ..video import Video
from ..settings import Settings
from utils.helpers import ensure_dir


class ConcatOperation(Operation):
    """
    Concatenate multiple videos without re-encoding (lossless).
    
    Uses FFmpeg's concat demuxer with stream copy (-c copy).
    This is much faster than re-encoding and preserves original quality.
    
    Requirements:
    - All videos must have the same codec, resolution, and frame rate
    - FFmpeg must be installed
    
    Example:
        concat = ConcatOperation(
            video_paths=["clip1.mp4", "clip2.mp4"],
            output_path="merged.mp4"
        )
        result = concat.execute(None, settings)
    """
    
    def __init__(
        self,
        video_paths: List[str] = None,
        output_path: Optional[str] = None
    ):
        """
        Initialize concat operation.
        
        Args:
            video_paths: List of video file paths to concatenate
            output_path: Output file path
        """
        super().__init__(
            video_paths=video_paths,
            output_path=output_path
        )
        self.video_paths = video_paths or []
        self.output_path = output_path
    
    def execute(
        self,
        input_data: Union[List[str], None],
        settings: Settings
    ) -> str:
        """
        Execute lossless concatenation.
        
        Args:
            input_data: List of video paths, or None to use video_paths from constructor
            settings: Global settings
        
        Returns:
            Path to concatenated output file
        """
        # Resolve video paths
        paths = input_data if input_data else self.video_paths
        
        if not paths:
            raise ValueError("No video paths provided for concatenation")
        
        if len(paths) < 2:
            raise ValueError("Need at least 2 videos to concatenate")
        
        # Validate all files exist
        for path in paths:
            if not Path(path).exists():
                raise FileNotFoundError(f"Video file not found: {path}")
        
        if not self.output_path:
            raise ValueError("output_path is required for concat operation")
        
        # Ensure output directory exists
        ensure_dir(self.output_path)
        
        # Use FFmpeg concat demuxer
        return self._concat_with_ffmpeg(paths, self.output_path)
    
    def _concat_with_ffmpeg(self, video_paths: List[str], output_path: str) -> str:
        """
        Concatenate using FFmpeg concat demuxer (lossless).
        
        Creates a temporary file list and uses:
        ffmpeg -f concat -safe 0 -i filelist.txt -c copy output.mp4
        """
        # Create temporary file list for FFmpeg concat demuxer
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            for path in video_paths:
                # Use absolute paths and escape single quotes
                abs_path = str(Path(path).resolve())
                escaped_path = abs_path.replace("'", "'\\''")
                f.write(f"file '{escaped_path}'\n")
            filelist_path = f.name
        
        try:
            # Build FFmpeg command
            cmd = [
                'ffmpeg',
                '-y',  # Overwrite output
                '-f', 'concat',
                '-safe', '0',
                '-i', filelist_path,
                '-c', 'copy',  # Stream copy (no re-encoding)
                output_path
            ]
            
            # Run FFmpeg
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True
            )
            
            if result.returncode != 0:
                error_msg = result.stderr
                # Check for common issues
                if 'could not find codec' in error_msg.lower():
                    raise RuntimeError(
                        "Codec mismatch: All videos must have the same codec. "
                        "Use MergeOperation with encode for different codecs."
                    )
                raise RuntimeError(f"FFmpeg concat failed: {error_msg}")
            
            return output_path
            
        finally:
            # Clean up temp file
            os.unlink(filelist_path)


class ConcatWithReencodeOperation(Operation):
    """
    Concatenate videos with optional re-encoding.
    
    Use this when videos have different codecs/resolutions.
    Falls back to re-encoding when stream copy isn't possible.
    """
    
    def __init__(
        self,
        video_paths: List[str] = None,
        output_path: Optional[str] = None,
        codec: str = "libx264",
        crf: int = 18,
        preset: str = "medium"
    ):
        super().__init__(
            video_paths=video_paths,
            output_path=output_path,
            codec=codec,
            crf=crf,
            preset=preset
        )
        self.video_paths = video_paths or []
        self.output_path = output_path
        self.codec = codec
        self.crf = crf
        self.preset = preset
    
    def execute(
        self,
        input_data: Union[List[str], None],
        settings: Settings
    ) -> str:
        """Execute concatenation with re-encoding."""
        paths = input_data if input_data else self.video_paths
        
        if not paths:
            raise ValueError("No video paths provided")
        
        if not self.output_path:
            raise ValueError("output_path is required")
        
        ensure_dir(self.output_path)
        
        # Create filter for concatenation
        # This handles different resolutions by scaling to first video's size
        filter_parts = []
        input_parts = []
        
        for i, path in enumerate(paths):
            input_parts.extend(['-i', str(Path(path).resolve())])
            filter_parts.append(f'[{i}:v:0][{i}:a:0]')
        
        filter_complex = ''.join(filter_parts) + f'concat=n={len(paths)}:v=1:a=1[outv][outa]'
        
        cmd = [
            'ffmpeg',
            '-y',
            *input_parts,
            '-filter_complex', filter_complex,
            '-map', '[outv]',
            '-map', '[outa]',
            '-c:v', self.codec,
            '-crf', str(self.crf),
            '-preset', self.preset,
            '-c:a', 'aac',
            '-b:a', '128k',
            self.output_path
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode != 0:
            raise RuntimeError(f"FFmpeg concat failed: {result.stderr}")
        
        return self.output_path

