"""Lossless trim/split operation without re-encoding."""

import subprocess
from typing import Optional, Union
from pathlib import Path

from .base import Operation
from ..video import Video
from ..settings import Settings
from utils.helpers import ensure_dir, timestamp_to_seconds, seconds_to_timestamp


class TrimOperation(Operation):
    """
    Trim/split video without re-encoding (lossless).
    
    Uses FFmpeg with stream copy (-c copy) for fast, lossless trimming.
    Much faster than re-encoding and preserves original quality exactly.
    
    Example:
        # Trim from 30s to 1m30s
        trim = TrimOperation(
            start_time="00:30",
            end_time="01:30",
            output_path="trimmed.mp4"
        )
        result = trim.execute(video, settings)
    """
    
    def __init__(
        self,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        duration: Optional[str] = None,
        input_path: Optional[str] = None,
        output_path: Optional[str] = None
    ):
        """
        Initialize trim operation.
        
        Args:
            start_time: Start timestamp (e.g., "00:30", "1:30:00", "90")
            end_time: End timestamp (mutually exclusive with duration)
            duration: Duration to extract (e.g., "60" for 60 seconds)
            input_path: Input video path (can also be passed via execute)
            output_path: Output file path
        """
        super().__init__(
            start_time=start_time,
            end_time=end_time,
            duration=duration,
            input_path=input_path,
            output_path=output_path
        )
        self.start_time = start_time
        self.end_time = end_time
        self.duration = duration
        self.input_path = input_path
        self.output_path = output_path
    
    def execute(
        self,
        input_data: Union[Video, str, None],
        settings: Settings
    ) -> str:
        """
        Execute lossless trim.
        
        Args:
            input_data: Video object, path string, or None (uses input_path)
            settings: Global settings
        
        Returns:
            Path to trimmed output file
        """
        # Resolve input path
        if isinstance(input_data, Video):
            input_path = input_data.source_path
        elif isinstance(input_data, str):
            input_path = input_data
        else:
            input_path = self.input_path
        
        if not input_path:
            raise ValueError("No input video provided")
        
        if not Path(input_path).exists():
            raise FileNotFoundError(f"Video file not found: {input_path}")
        
        if not self.output_path:
            raise ValueError("output_path is required for trim operation")
        
        ensure_dir(self.output_path)
        
        return self._trim_with_ffmpeg(input_path, self.output_path)
    
    def _trim_with_ffmpeg(self, input_path: str, output_path: str) -> str:
        """
        Trim using FFmpeg with stream copy (lossless).
        
        Uses: ffmpeg -ss START -i input -t DURATION -c copy output
        Or:   ffmpeg -ss START -i input -to END -c copy output
        """
        cmd = ['ffmpeg', '-y']
        
        # Add start time (seeking before input is faster)
        if self.start_time:
            start_sec = timestamp_to_seconds(self.start_time)
            cmd.extend(['-ss', str(start_sec)])
        
        # Input file
        cmd.extend(['-i', str(Path(input_path).resolve())])
        
        # Add end time or duration
        if self.end_time:
            end_sec = timestamp_to_seconds(self.end_time)
            if self.start_time:
                start_sec = timestamp_to_seconds(self.start_time)
                duration = end_sec - start_sec
                cmd.extend(['-t', str(duration)])
            else:
                cmd.extend(['-to', str(end_sec)])
        elif self.duration:
            duration_sec = timestamp_to_seconds(self.duration)
            cmd.extend(['-t', str(duration_sec)])
        
        # Stream copy (no re-encoding)
        cmd.extend(['-c', 'copy'])
        
        # Avoid negative timestamps issues
        cmd.extend(['-avoid_negative_ts', 'make_zero'])
        
        # Output file
        cmd.append(output_path)
        
        # Run FFmpeg
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True
        )
        
        if result.returncode != 0:
            raise RuntimeError(f"FFmpeg trim failed: {result.stderr}")
        
        return output_path


class SplitPartsOperation(Operation):
    """
    Split video into N equal parts without re-encoding (lossless).
    
    Creates multiple output files, each containing an equal portion of the video.
    
    Example:
        split = SplitPartsOperation(
            num_parts=4,
            output_dir="./parts",
            output_pattern="part_{:02d}.mp4"
        )
        paths = split.execute(video, settings)
    """
    
    def __init__(
        self,
        num_parts: int,
        input_path: Optional[str] = None,
        output_dir: Optional[str] = None,
        output_pattern: str = "part_{:02d}.mp4"
    ):
        """
        Initialize split parts operation.
        
        Args:
            num_parts: Number of equal parts to split into
            input_path: Input video path
            output_dir: Output directory for parts
            output_pattern: Filename pattern with format placeholder
        """
        super().__init__(
            num_parts=num_parts,
            input_path=input_path,
            output_dir=output_dir,
            output_pattern=output_pattern
        )
        self.num_parts = num_parts
        self.input_path = input_path
        self.output_dir = output_dir
        self.output_pattern = output_pattern
    
    def execute(
        self,
        input_data: Union[Video, str, None],
        settings: Settings
    ) -> list:
        """
        Execute lossless split into parts.
        
        Returns:
            List of output file paths
        """
        # Resolve input
        if isinstance(input_data, Video):
            input_path = input_data.source_path
            duration = input_data.duration
        elif isinstance(input_data, str):
            input_path = input_data
            video = Video.load(input_path)
            duration = video.duration
        else:
            input_path = self.input_path
            if input_path:
                video = Video.load(input_path)
                duration = video.duration
            else:
                raise ValueError("No input video provided")
        
        if not input_path or not Path(input_path).exists():
            raise FileNotFoundError(f"Video file not found: {input_path}")
        
        output_dir = self.output_dir or "./parts"
        ensure_dir(output_dir)
        
        # Calculate part duration
        part_duration = duration / self.num_parts
        
        output_paths = []
        
        for i in range(self.num_parts):
            start_time = i * part_duration
            
            # Last part goes to end to avoid floating point issues
            if i == self.num_parts - 1:
                end_time = None
                part_dur = None
            else:
                end_time = None
                part_dur = part_duration
            
            output_filename = self.output_pattern.format(i + 1)
            output_path = str(Path(output_dir) / output_filename)
            
            # Use TrimOperation for each part
            trim = TrimOperation(
                start_time=str(start_time),
                duration=str(part_dur) if part_dur else None,
                output_path=output_path
            )
            
            # For last part, don't specify duration (go to end)
            if i == self.num_parts - 1:
                trim.duration = None
            
            trim._trim_with_ffmpeg(input_path, output_path)
            output_paths.append(output_path)
        
        return output_paths

