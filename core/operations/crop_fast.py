"""Fast crop operation using FFmpeg (near-lossless quality)."""

import subprocess
from typing import Optional, Union
from pathlib import Path

from .base import Operation
from ..video import Video
from ..settings import Settings
from utils.helpers import ensure_dir


class CropFastOperation(Operation):
    """
    Fast crop using FFmpeg's crop filter.
    
    Much faster than frame-by-frame Python processing.
    Uses high-quality encoding (CRF 18 by default) for near-lossless output.
    
    Example:
        crop = CropFastOperation(
            x=100, y=50, width=640, height=480,
            output_path="cropped.mp4"
        )
        result = crop.execute(video, settings)
    """
    
    def __init__(
        self,
        x: int,
        y: int,
        width: int,
        height: int,
        input_path: Optional[str] = None,
        output_path: Optional[str] = None,
        crf: int = 18,
        preset: str = "medium",
        codec: str = "libx264"
    ):
        """
        Initialize fast crop operation.
        
        Args:
            x: Left coordinate (pixels from left edge)
            y: Top coordinate (pixels from top edge)
            width: Width of crop region
            height: Height of crop region
            input_path: Input video path (can also be passed via execute)
            output_path: Output file path
            crf: Quality (0=lossless, 18=visually lossless, 23=default)
            preset: Encoding preset (ultrafast to veryslow)
            codec: Video codec (libx264, libx265, etc.)
        """
        super().__init__(
            x=x, y=y, width=width, height=height,
            input_path=input_path, output_path=output_path,
            crf=crf, preset=preset, codec=codec
        )
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.input_path = input_path
        self.output_path = output_path
        self.crf = crf
        self.preset = preset
        self.codec = codec
    
    def execute(
        self,
        input_data: Union[Video, str, None],
        settings: Settings
    ) -> str:
        """
        Execute fast crop using FFmpeg.
        
        Args:
            input_data: Video object, path string, or None (uses input_path)
            settings: Global settings
        
        Returns:
            Path to cropped output file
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
            raise ValueError("output_path is required for crop operation")
        
        ensure_dir(self.output_path)
        
        return self._crop_with_ffmpeg(input_path, self.output_path)
    
    def _crop_with_ffmpeg(self, input_path: str, output_path: str) -> str:
        """
        Crop using FFmpeg's crop filter.
        
        Uses: ffmpeg -i input -vf "crop=w:h:x:y" -c:v libx264 -crf 18 output
        """
        # Build crop filter string
        crop_filter = f"crop={self.width}:{self.height}:{self.x}:{self.y}"
        
        cmd = [
            'ffmpeg',
            '-y',  # Overwrite output
            '-i', str(Path(input_path).resolve()),
            '-vf', crop_filter,
            '-c:v', self.codec,
            '-crf', str(self.crf),
            '-preset', self.preset,
            '-c:a', 'copy',  # Copy audio without re-encoding
            output_path
        ]
        
        # Run FFmpeg
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True
        )
        
        if result.returncode != 0:
            raise RuntimeError(f"FFmpeg crop failed: {result.stderr}")
        
        return output_path


class CropExtractFramesOperation(Operation):
    """
    Crop video and extract frames in one FFmpeg pass.
    
    More efficient than crop → extract as separate operations.
    Outputs directly to image files.
    
    Example:
        op = CropExtractFramesOperation(
            x=100, y=50, width=640, height=480,
            output_dir="./frames",
            step=1
        )
        paths = op.execute(video, settings)
    """
    
    def __init__(
        self,
        x: int,
        y: int,
        width: int,
        height: int,
        input_path: Optional[str] = None,
        output_dir: Optional[str] = None,
        output_pattern: str = "frame_%06d.png",
        step: int = 1,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None
    ):
        """
        Initialize crop + extract frames operation.
        
        Args:
            x, y, width, height: Crop region
            input_path: Input video path
            output_dir: Output directory for frames
            output_pattern: Filename pattern (e.g., "frame_%06d.png")
            step: Extract every Nth frame (1 = all frames)
            start_time: Start timestamp (optional)
            end_time: End timestamp (optional)
        """
        super().__init__(
            x=x, y=y, width=width, height=height,
            input_path=input_path, output_dir=output_dir,
            output_pattern=output_pattern, step=step,
            start_time=start_time, end_time=end_time
        )
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.input_path = input_path
        self.output_dir = output_dir
        self.output_pattern = output_pattern
        self.step = step
        self.start_time = start_time
        self.end_time = end_time
    
    def execute(
        self,
        input_data: Union[Video, str, None],
        settings: Settings
    ) -> list:
        """
        Execute crop and extract frames using FFmpeg.
        
        Returns:
            List of output frame file paths
        """
        from utils.helpers import timestamp_to_seconds
        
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
        
        output_dir = self.output_dir or "./frames"
        ensure_dir(output_dir)
        
        # Build filter string
        filters = []
        
        # Add crop filter
        filters.append(f"crop={self.width}:{self.height}:{self.x}:{self.y}")
        
        # Add frame selection filter if step > 1
        if self.step > 1:
            filters.append(f"select='not(mod(n,{self.step}))'")
        
        filter_str = ','.join(filters)
        
        # Build output path pattern
        output_path = str(Path(output_dir) / self.output_pattern)
        
        # Build FFmpeg command
        cmd = ['ffmpeg', '-y']
        
        # Add time range if specified
        if self.start_time:
            start_sec = timestamp_to_seconds(self.start_time)
            cmd.extend(['-ss', str(start_sec)])
        
        cmd.extend(['-i', str(Path(input_path).resolve())])
        
        if self.end_time:
            from utils.helpers import timestamp_to_seconds
            end_sec = timestamp_to_seconds(self.end_time)
            if self.start_time:
                start_sec = timestamp_to_seconds(self.start_time)
                duration = end_sec - start_sec
                cmd.extend(['-t', str(duration)])
            else:
                cmd.extend(['-to', str(end_sec)])
        
        cmd.extend([
            '-vf', filter_str,
            '-vsync', 'vfr',  # Variable frame rate for frame selection
            output_path
        ])
        
        # Run FFmpeg
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True
        )
        
        if result.returncode != 0:
            raise RuntimeError(f"FFmpeg crop+extract failed: {result.stderr}")
        
        # Get list of created files
        import glob
        pattern = self.output_pattern.replace('%06d', '*').replace('%d', '*')
        output_files = sorted(glob.glob(str(Path(output_dir) / pattern)))
        
        return output_files

