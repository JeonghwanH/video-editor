"""Video class for loading and managing video data."""

import cv2
import numpy as np
from pathlib import Path
from typing import Optional, Iterator, List, Union, TYPE_CHECKING
from dataclasses import dataclass, field

if TYPE_CHECKING:
    from .settings import Settings, EncoderSettings


@dataclass
class VideoMetadata:
    """Video metadata container."""
    width: int
    height: int
    fps: float
    frame_count: int
    duration: float
    source_path: Optional[str] = None
    
    @property
    def resolution(self) -> tuple:
        return (self.width, self.height)


class Video:
    """
    Core Video class representing a video or frame sequence.
    
    Supports lazy loading for memory efficiency and can represent:
    - A video file (lazy frame access)
    - A list of frames in memory
    - A frame generator (for pipeline operations)
    """
    
    def __init__(
        self,
        source: Optional[str] = None,
        frames: Optional[List[np.ndarray]] = None,
        metadata: Optional[VideoMetadata] = None
    ):
        self._source_path = source
        self._frames: Optional[List[np.ndarray]] = frames
        self._metadata = metadata
        self._cap: Optional[cv2.VideoCapture] = None
        
        if source and not frames:
            self._load_metadata()
    
    def _load_metadata(self) -> None:
        """Load metadata from source video file."""
        if not self._source_path:
            return
            
        cap = cv2.VideoCapture(self._source_path)
        if not cap.isOpened():
            raise ValueError(f"Cannot open video: {self._source_path}")
        
        self._metadata = VideoMetadata(
            width=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            height=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            fps=cap.get(cv2.CAP_PROP_FPS),
            frame_count=int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
            duration=cap.get(cv2.CAP_PROP_FRAME_COUNT) / cap.get(cv2.CAP_PROP_FPS),
            source_path=self._source_path
        )
        cap.release()
    
    @classmethod
    def load(cls, path: str) -> "Video":
        """Load a video from file."""
        path = str(Path(path).resolve())
        if not Path(path).exists():
            raise FileNotFoundError(f"Video file not found: {path}")
        return cls(source=path)
    
    @classmethod
    def from_frames(
        cls,
        frames: List[np.ndarray],
        fps: float = 30.0,
        source_path: Optional[str] = None
    ) -> "Video":
        """Create a Video from a list of frames."""
        if not frames:
            raise ValueError("Frame list cannot be empty")
        
        height, width = frames[0].shape[:2]
        metadata = VideoMetadata(
            width=width,
            height=height,
            fps=fps,
            frame_count=len(frames),
            duration=len(frames) / fps,
            source_path=source_path
        )
        return cls(frames=frames, metadata=metadata)
    
    @property
    def metadata(self) -> VideoMetadata:
        """Get video metadata."""
        if self._metadata is None:
            raise ValueError("Video metadata not available")
        return self._metadata
    
    @property
    def width(self) -> int:
        return self.metadata.width
    
    @property
    def height(self) -> int:
        return self.metadata.height
    
    @property
    def fps(self) -> float:
        return self.metadata.fps
    
    @property
    def frame_count(self) -> int:
        return self.metadata.frame_count
    
    @property
    def duration(self) -> float:
        return self.metadata.duration
    
    @property
    def source_path(self) -> Optional[str]:
        return self._source_path
    
    def frames(self) -> Iterator[np.ndarray]:
        """
        Iterate over video frames.
        
        Yields frames one at a time for memory efficiency.
        """
        if self._frames is not None:
            # Frames already in memory
            yield from self._frames
        elif self._source_path:
            # Lazy loading from file
            cap = cv2.VideoCapture(self._source_path)
            if not cap.isOpened():
                raise ValueError(f"Cannot open video: {self._source_path}")
            
            try:
                while True:
                    ret, frame = cap.read()
                    if not ret:
                        break
                    yield frame
            finally:
                cap.release()
        else:
            raise ValueError("No video source available")
    
    def get_frame(self, index: int) -> np.ndarray:
        """Get a specific frame by index."""
        if self._frames is not None:
            return self._frames[index]
        
        if self._source_path:
            cap = cv2.VideoCapture(self._source_path)
            cap.set(cv2.CAP_PROP_POS_FRAMES, index)
            ret, frame = cap.read()
            cap.release()
            
            if not ret:
                raise IndexError(f"Cannot read frame at index {index}")
            return frame
        
        raise ValueError("No video source available")
    
    def to_frames_list(self) -> List[np.ndarray]:
        """Load all frames into memory and return as list."""
        if self._frames is not None:
            return self._frames
        return list(self.frames())
    
    def save(
        self,
        output_path: str,
        encoder_settings: Optional["EncoderSettings"] = None,
        use_ffmpeg: bool = True
    ) -> str:
        """
        Save video to file.
        
        Args:
            output_path: Output file path
            encoder_settings: Encoding settings (optional)
            use_ffmpeg: Use ffmpeg for encoding (recommended)
        
        Returns:
            Path to saved file
        """
        from .settings import EncoderSettings
        
        output_path = str(Path(output_path).resolve())
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        
        if encoder_settings is None:
            encoder_settings = EncoderSettings()
        
        if use_ffmpeg and self._source_path:
            return self._save_with_ffmpeg(output_path, encoder_settings)
        else:
            return self._save_with_opencv(output_path)
    
    def _save_with_opencv(self, output_path: str) -> str:
        """Save using OpenCV VideoWriter."""
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(
            output_path,
            fourcc,
            self.fps,
            (self.width, self.height)
        )
        
        try:
            for frame in self.frames():
                out.write(frame)
        finally:
            out.release()
        
        return output_path
    
    def _save_with_ffmpeg(
        self,
        output_path: str,
        encoder_settings: "EncoderSettings"
    ) -> str:
        """Save using ffmpeg for better encoding options."""
        import ffmpeg
        
        params = encoder_settings.to_ffmpeg_params()
        
        # If we have frames in memory, pipe them to ffmpeg
        if self._frames is not None:
            process = (
                ffmpeg
                .input('pipe:', format='rawvideo', pix_fmt='bgr24',
                       s=f'{self.width}x{self.height}', r=self.fps)
                .output(output_path, **params)
                .overwrite_output()
                .run_async(pipe_stdin=True, quiet=True)
            )
            
            for frame in self._frames:
                process.stdin.write(frame.tobytes())
            
            process.stdin.close()
            process.wait()
        else:
            # Re-encode from source file
            stream = ffmpeg.input(self._source_path)
            stream = ffmpeg.output(stream, output_path, **params)
            ffmpeg.run(stream, overwrite_output=True, quiet=True)
        
        return output_path
    
    def __repr__(self) -> str:
        source = self._source_path or "memory"
        return f"Video(source={source}, {self.width}x{self.height}, {self.fps}fps, {self.frame_count} frames)"

