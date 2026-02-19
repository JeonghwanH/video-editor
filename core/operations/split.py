"""Split operation for video."""

from typing import List, Union, Optional, Tuple
from pathlib import Path
import cv2

from .base import Operation
from ..video import Video
from ..settings import Settings
from utils.helpers import timestamp_to_seconds


class SplitOperation(Operation):
    """
    Split video into segments.
    
    Can split by:
    - Time ranges (start_time, end_time)
    - Frame ranges (start_frame, end_frame)
    - Number of equal parts
    
    Example:
        # Split by time
        split = SplitOperation(start_time="00:30", end_time="01:30")
        
        # Split into parts
        split = SplitOperation(num_parts=4)
    """
    
    def __init__(
        self,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        start_frame: Optional[int] = None,
        end_frame: Optional[int] = None,
        num_parts: Optional[int] = None,
        output_dir: Optional[str] = None
    ):
        """
        Initialize split operation.
        
        Args:
            start_time: Start timestamp (e.g., "00:30", "1:30:00")
            end_time: End timestamp
            start_frame: Start frame index
            end_frame: End frame index
            num_parts: Split into N equal parts
            output_dir: Directory for output files (for file-based splitting)
        """
        super().__init__(
            start_time=start_time,
            end_time=end_time,
            start_frame=start_frame,
            end_frame=end_frame,
            num_parts=num_parts,
            output_dir=output_dir
        )
        self.start_time = start_time
        self.end_time = end_time
        self.start_frame = start_frame
        self.end_frame = end_frame
        self.num_parts = num_parts
        self.output_dir = output_dir
    
    def _get_frame_range(self, video: Video) -> Tuple[int, int]:
        """Calculate frame range from parameters."""
        if self.start_frame is not None and self.end_frame is not None:
            return (self.start_frame, self.end_frame)
        
        if self.start_time is not None or self.end_time is not None:
            start_sec = timestamp_to_seconds(self.start_time) if self.start_time else 0
            end_sec = timestamp_to_seconds(self.end_time) if self.end_time else video.duration
            
            start_frame = int(start_sec * video.fps)
            end_frame = int(end_sec * video.fps)
            
            return (start_frame, min(end_frame, video.frame_count))
        
        return (0, video.frame_count)
    
    def execute(
        self,
        input_data: Union[Video, str],
        settings: Settings
    ) -> Union[Video, List[Video]]:
        """
        Execute split operation.
        
        Args:
            input_data: Video or path to video
            settings: Global settings
        
        Returns:
            Single Video segment or list of Video segments
        """
        if isinstance(input_data, str):
            video = Video.load(input_data)
        else:
            video = input_data
        
        # Split into multiple equal parts
        if self.num_parts:
            return self._split_into_parts(video, self.num_parts)
        
        # Extract single segment
        start_frame, end_frame = self._get_frame_range(video)
        return self._extract_segment(video, start_frame, end_frame)
    
    def _extract_segment(
        self,
        video: Video,
        start_frame: int,
        end_frame: int
    ) -> Video:
        """Extract a segment from video."""
        frames = []
        
        for i, frame in enumerate(video.frames()):
            if i < start_frame:
                continue
            if i >= end_frame:
                break
            frames.append(frame)
        
        return Video.from_frames(
            frames=frames,
            fps=video.fps,
            source_path=video.source_path
        )
    
    def _split_into_parts(self, video: Video, num_parts: int) -> List[Video]:
        """Split video into equal parts."""
        frames_per_part = video.frame_count // num_parts
        all_frames = video.to_frames_list()
        
        segments = []
        for i in range(num_parts):
            start = i * frames_per_part
            # Last part gets remaining frames
            end = start + frames_per_part if i < num_parts - 1 else video.frame_count
            
            segment_frames = all_frames[start:end]
            segments.append(Video.from_frames(
                frames=segment_frames,
                fps=video.fps,
                source_path=video.source_path
            ))
        
        return segments


class SplitByTimeOperation(SplitOperation):
    """Convenience class for time-based splitting."""
    
    def __init__(self, start_time: str, end_time: str, output_dir: Optional[str] = None):
        super().__init__(start_time=start_time, end_time=end_time, output_dir=output_dir)


class SplitIntoPartsOperation(SplitOperation):
    """Convenience class for splitting into equal parts."""
    
    def __init__(self, num_parts: int, output_dir: Optional[str] = None):
        super().__init__(num_parts=num_parts, output_dir=output_dir)

