"""Frames to video operation."""

from typing import List, Union, Optional
from pathlib import Path
import cv2
import numpy as np
from glob import glob

from .base import Operation
from ..video import Video
from ..settings import Settings


class FramesToVideoOperation(Operation):
    """
    Convert frames (images) to video.
    
    Can accept:
    - List of numpy arrays
    - Directory path with images
    - List of image file paths
    
    Example:
        # From memory
        f2v = FramesToVideoOperation(fps=30)
        video = f2v.execute(frames_list, settings)
        
        # From directory
        f2v = FramesToVideoOperation(
            input_dir="./frames",
            fps=24,
            pattern="*.png"
        )
        video = f2v.execute(None, settings)
    """
    
    def __init__(
        self,
        fps: float = 30.0,
        input_dir: Optional[str] = None,
        pattern: str = "*.png",
        sort_key: str = "name"  # "name" or "mtime"
    ):
        """
        Initialize frames to video operation.
        
        Args:
            fps: Output video frame rate
            input_dir: Directory containing frame images
            pattern: Glob pattern for image files
            sort_key: How to sort files ("name" or "mtime")
        """
        super().__init__(
            fps=fps,
            input_dir=input_dir,
            pattern=pattern,
            sort_key=sort_key
        )
        self.fps = fps
        self.input_dir = input_dir
        self.pattern = pattern
        self.sort_key = sort_key
    
    def execute(
        self,
        input_data: Union[List[np.ndarray], List[str], str, None],
        settings: Settings
    ) -> Video:
        """
        Execute frames to video conversion.
        
        Args:
            input_data: Frames as arrays, image paths, directory path, or None
            settings: Global settings
        
        Returns:
            Video object
        """
        frames = self._resolve_frames(input_data)
        
        if not frames:
            raise ValueError("No frames provided")
        
        return Video.from_frames(frames=frames, fps=self.fps)
    
    def _resolve_frames(
        self,
        input_data: Union[List[np.ndarray], List[str], str, None]
    ) -> List[np.ndarray]:
        """Resolve input to list of frame arrays."""
        # Use constructor input_dir if no input
        if input_data is None:
            if not self.input_dir:
                return []
            input_data = self.input_dir
        
        # Directory path
        if isinstance(input_data, str) and Path(input_data).is_dir():
            return self._load_from_directory(input_data)
        
        # List input
        if isinstance(input_data, list):
            if not input_data:
                return []
            
            # List of numpy arrays
            if isinstance(input_data[0], np.ndarray):
                return input_data
            
            # List of paths
            if isinstance(input_data[0], str):
                return self._load_from_paths(input_data)
        
        raise ValueError(f"Unsupported input type: {type(input_data)}")
    
    def _load_from_directory(self, directory: str) -> List[np.ndarray]:
        """Load frames from a directory."""
        pattern_path = str(Path(directory) / self.pattern)
        paths = glob(pattern_path)
        
        if not paths:
            raise ValueError(f"No files matching pattern '{self.pattern}' in {directory}")
        
        return self._load_from_paths(paths)
    
    def _load_from_paths(self, paths: List[str]) -> List[np.ndarray]:
        """Load frames from file paths."""
        # Sort paths
        if self.sort_key == "name":
            paths = sorted(paths)
        elif self.sort_key == "mtime":
            paths = sorted(paths, key=lambda p: Path(p).stat().st_mtime)
        
        frames = []
        for path in paths:
            frame = cv2.imread(path)
            if frame is None:
                raise ValueError(f"Cannot read image: {path}")
            frames.append(frame)
        
        return frames

