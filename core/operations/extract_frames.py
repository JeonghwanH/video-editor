"""Extract frames operation for video to image conversion."""

from typing import List, Union, Optional
from pathlib import Path
import cv2
import numpy as np

from .base import Operation
from ..video import Video
from ..settings import Settings
from utils.helpers import ensure_dir


class ExtractFramesOperation(Operation):
    """
    Extract frames from video.
    
    Can extract:
    - All frames
    - Every Nth frame
    - Frames at specific indices
    - Frames within time range
    
    Output can be:
    - List of numpy arrays (in-memory)
    - Saved to disk as image files
    
    Example:
        # Extract all frames to memory
        extract = ExtractFramesOperation()
        frames = extract.execute(video, settings)
        
        # Extract every 10th frame and save
        extract = ExtractFramesOperation(
            step=10,
            output_dir="./frames",
            save_to_disk=True
        )
        paths = extract.execute(video, settings)
    """
    
    def __init__(
        self,
        step: int = 1,
        start_frame: int = 0,
        end_frame: Optional[int] = None,
        frame_indices: Optional[List[int]] = None,
        output_dir: Optional[str] = None,
        save_to_disk: bool = False,
        filename_pattern: str = "frame_{:06d}"
    ):
        """
        Initialize extract frames operation.
        
        Args:
            step: Extract every Nth frame
            start_frame: Starting frame index
            end_frame: Ending frame index (None for end of video)
            frame_indices: Specific frame indices to extract
            output_dir: Directory to save frames
            save_to_disk: Whether to save frames to disk
            filename_pattern: Pattern for output filenames
        """
        super().__init__(
            step=step,
            start_frame=start_frame,
            end_frame=end_frame,
            frame_indices=frame_indices,
            output_dir=output_dir,
            save_to_disk=save_to_disk,
            filename_pattern=filename_pattern
        )
        self.step = step
        self.start_frame = start_frame
        self.end_frame = end_frame
        self.frame_indices = set(frame_indices) if frame_indices else None
        self.output_dir = output_dir
        self.save_to_disk = save_to_disk
        self.filename_pattern = filename_pattern
    
    def execute(
        self,
        input_data: Union[Video, str],
        settings: Settings
    ) -> Union[List[np.ndarray], List[str]]:
        """
        Execute frame extraction.
        
        Args:
            input_data: Video or path to video
            settings: Global settings
        
        Returns:
            List of frames (numpy arrays) or list of saved file paths
        """
        if isinstance(input_data, str):
            video = Video.load(input_data)
        else:
            video = input_data
        
        end_frame = self.end_frame or video.frame_count
        
        if self.save_to_disk:
            return self._extract_and_save(video, end_frame, settings)
        else:
            return self._extract_to_memory(video, end_frame)
    
    def _should_extract(self, frame_idx: int, end_frame: int) -> bool:
        """Check if frame at index should be extracted."""
        if frame_idx < self.start_frame or frame_idx >= end_frame:
            return False
        
        if self.frame_indices is not None:
            return frame_idx in self.frame_indices
        
        return (frame_idx - self.start_frame) % self.step == 0
    
    def _extract_to_memory(
        self,
        video: Video,
        end_frame: int
    ) -> List[np.ndarray]:
        """Extract frames to memory."""
        frames = []
        
        for idx, frame in enumerate(video.frames()):
            if idx >= end_frame:
                break
            
            if self._should_extract(idx, end_frame):
                frames.append(frame)
        
        return frames
    
    def _extract_and_save(
        self,
        video: Video,
        end_frame: int,
        settings: Settings
    ) -> List[str]:
        """Extract frames and save to disk."""
        output_dir = self.output_dir or "./frames"
        ensure_dir(output_dir)
        
        format_ext = settings.frame_format
        quality = settings.frame_quality
        
        saved_paths = []
        
        for idx, frame in enumerate(video.frames()):
            if idx >= end_frame:
                break
            
            if self._should_extract(idx, end_frame):
                filename = f"{self.filename_pattern.format(idx)}.{format_ext}"
                filepath = Path(output_dir) / filename
                
                if format_ext.lower() in ('jpg', 'jpeg'):
                    cv2.imwrite(str(filepath), frame, 
                               [cv2.IMWRITE_JPEG_QUALITY, quality])
                else:
                    cv2.imwrite(str(filepath), frame)
                
                saved_paths.append(str(filepath))
        
        return saved_paths

