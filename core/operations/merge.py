"""Merge operation for combining videos."""

from typing import List, Union
import numpy as np

from .base import Operation
from ..video import Video
from ..settings import Settings


class MergeOperation(Operation):
    """
    Merge multiple videos into one.
    
    Videos are concatenated sequentially. All videos should have
    the same resolution and fps for best results.
    
    Example:
        merge = MergeOperation()
        merged = merge.execute([video1, video2, video3], settings)
        
        # Or with paths
        merge = MergeOperation(video_paths=["clip1.mp4", "clip2.mp4"])
        merged = merge.execute(None, settings)
    """
    
    def __init__(
        self,
        video_paths: List[str] = None,
        resize_to_first: bool = True
    ):
        """
        Initialize merge operation.
        
        Args:
            video_paths: Optional list of video paths to merge
            resize_to_first: Resize subsequent videos to match first video's resolution
        """
        super().__init__(
            video_paths=video_paths,
            resize_to_first=resize_to_first
        )
        self.video_paths = video_paths or []
        self.resize_to_first = resize_to_first
    
    def execute(
        self,
        input_data: Union[List[Video], List[str], Video, None],
        settings: Settings
    ) -> Video:
        """
        Execute merge operation.
        
        Args:
            input_data: List of Videos, list of paths, or single Video
                       If None, uses video_paths from constructor
            settings: Global settings
        
        Returns:
            Merged Video object
        """
        videos = self._resolve_videos(input_data)
        
        if not videos:
            raise ValueError("No videos provided for merging")
        
        if len(videos) == 1:
            return videos[0]
        
        return self._merge_videos(videos)
    
    def _resolve_videos(
        self,
        input_data: Union[List[Video], List[str], Video, None]
    ) -> List[Video]:
        """Resolve input to list of Video objects."""
        # Use constructor paths if no input
        if input_data is None:
            if not self.video_paths:
                return []
            return [Video.load(p) for p in self.video_paths]
        
        # Single video
        if isinstance(input_data, Video):
            return [input_data]
        
        # List input
        if isinstance(input_data, list):
            if not input_data:
                return []
            
            # List of paths
            if isinstance(input_data[0], str):
                return [Video.load(p) for p in input_data]
            
            # List of Videos
            return input_data
        
        raise ValueError(f"Unsupported input type: {type(input_data)}")
    
    def _merge_videos(self, videos: List[Video]) -> Video:
        """Merge multiple videos into one."""
        import cv2
        
        first_video = videos[0]
        target_width = first_video.width
        target_height = first_video.height
        target_fps = first_video.fps
        
        all_frames = []
        
        for video in videos:
            for frame in video.frames():
                # Resize if needed
                if self.resize_to_first and (
                    frame.shape[1] != target_width or
                    frame.shape[0] != target_height
                ):
                    frame = cv2.resize(frame, (target_width, target_height))
                
                all_frames.append(frame)
        
        return Video.from_frames(
            frames=all_frames,
            fps=target_fps,
            source_path=first_video.source_path
        )

