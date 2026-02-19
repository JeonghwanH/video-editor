"""Crop operation for video frames."""

from typing import List, Union, Iterator
import numpy as np

from .base import Operation
from ..video import Video, VideoMetadata
from ..settings import Settings


class CropOperation(Operation):
    """
    Crop video frames to specified region.
    
    Crops from top-left corner (x, y) with given width and height.
    
    Example:
        crop = CropOperation(x=100, y=50, width=640, height=480)
        cropped_video = crop.execute(video, settings)
    """
    
    def __init__(self, x: int, y: int, width: int, height: int):
        """
        Initialize crop operation.
        
        Args:
            x: Left coordinate (pixels from left edge)
            y: Top coordinate (pixels from top edge)
            width: Width of crop region
            height: Height of crop region
        """
        super().__init__(x=x, y=y, width=width, height=height)
        self.x = x
        self.y = y
        self.width = width
        self.height = height
    
    def validate(self, input_data: Union[Video, np.ndarray]) -> bool:
        """Validate crop parameters against input dimensions."""
        if isinstance(input_data, Video):
            vid_width, vid_height = input_data.width, input_data.height
        elif isinstance(input_data, np.ndarray):
            vid_height, vid_width = input_data.shape[:2]
        else:
            raise ValueError(f"Unsupported input type: {type(input_data)}")
        
        if self.x < 0 or self.y < 0:
            raise ValueError("Crop coordinates cannot be negative")
        
        if self.x + self.width > vid_width:
            raise ValueError(
                f"Crop region exceeds video width: {self.x + self.width} > {vid_width}"
            )
        
        if self.y + self.height > vid_height:
            raise ValueError(
                f"Crop region exceeds video height: {self.y + self.height} > {vid_height}"
            )
        
        return True
    
    def crop_frame(self, frame: np.ndarray) -> np.ndarray:
        """Crop a single frame."""
        return frame[self.y:self.y + self.height, self.x:self.x + self.width].copy()
    
    def execute(
        self,
        input_data: Union[Video, np.ndarray, List[np.ndarray]],
        settings: Settings
    ) -> Union[Video, np.ndarray, List[np.ndarray]]:
        """
        Execute crop operation.
        
        Args:
            input_data: Video, single frame, or list of frames
            settings: Global settings
        
        Returns:
            Cropped video/frame(s) in same format as input
        """
        # Handle single frame
        if isinstance(input_data, np.ndarray):
            self.validate(input_data)
            return self.crop_frame(input_data)
        
        # Handle list of frames
        if isinstance(input_data, list):
            if not input_data:
                return []
            self.validate(input_data[0])
            return [self.crop_frame(frame) for frame in input_data]
        
        # Handle Video object
        if isinstance(input_data, Video):
            self.validate(input_data)
            
            # Process frames lazily and create new Video
            cropped_frames = [self.crop_frame(frame) for frame in input_data.frames()]
            
            return Video.from_frames(
                frames=cropped_frames,
                fps=input_data.fps,
                source_path=input_data.source_path
            )
        
        raise ValueError(f"Unsupported input type: {type(input_data)}")

