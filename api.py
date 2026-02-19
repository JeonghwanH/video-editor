"""
High-level API for video editor.

This module provides a clean, simple interface for use by UIs or scripts.
All operations return consistent result objects and handle errors gracefully.

Example:
    from api import VideoEditor
    
    editor = VideoEditor()
    
    # Load and crop
    video = editor.load("input.mp4")
    cropped = editor.crop(video, x=100, y=50, width=640, height=480)
    editor.save(cropped, "output.mp4")
    
    # Pipeline style
    result = (editor
        .load("input.mp4")
        .pipe()
        .crop(x=0, y=0, width=640, height=480)
        .extract_frames(step=10)
        .run())
"""

from typing import Optional, List, Union, Any
from pathlib import Path

from core import Video, Pipeline, Settings, EncoderSettings
from core.operations import (
    CropOperation,
    SplitOperation,
    MergeOperation,
    ExtractFramesOperation,
    FramesToVideoOperation,
    EncodeOperation,
)


class EditorResult:
    """Result object for editor operations."""
    
    def __init__(
        self,
        data: Any,
        success: bool = True,
        message: str = "",
        error: Optional[str] = None
    ):
        self.data = data
        self.success = success
        self.message = message
        self.error = error
    
    @property
    def ok(self) -> bool:
        return self.success
    
    def __repr__(self) -> str:
        if self.success:
            return f"EditorResult(success, data={type(self.data).__name__})"
        return f"EditorResult(failed: {self.error})"


class PipelineBuilder:
    """Fluent pipeline builder for chaining operations."""
    
    def __init__(self, editor: "VideoEditor", video: Video):
        self._editor = editor
        self._video = video
        self._pipeline = Pipeline(editor.settings)
    
    def crop(self, x: int, y: int, width: int, height: int) -> "PipelineBuilder":
        """Add crop operation to pipeline."""
        self._pipeline.add(CropOperation(x=x, y=y, width=width, height=height))
        return self
    
    def split(
        self,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        start_frame: Optional[int] = None,
        end_frame: Optional[int] = None
    ) -> "PipelineBuilder":
        """Add split operation to pipeline."""
        self._pipeline.add(SplitOperation(
            start_time=start_time,
            end_time=end_time,
            start_frame=start_frame,
            end_frame=end_frame
        ))
        return self
    
    def extract_frames(
        self,
        step: int = 1,
        output_dir: Optional[str] = None,
        save_to_disk: bool = False
    ) -> "PipelineBuilder":
        """Add extract frames operation to pipeline."""
        self._pipeline.add(ExtractFramesOperation(
            step=step,
            output_dir=output_dir,
            save_to_disk=save_to_disk
        ))
        return self
    
    def encode(
        self,
        output_path: str,
        codec: str = "h264",
        bitrate: Optional[str] = None,
        crf: Optional[int] = None
    ) -> "PipelineBuilder":
        """Add encode operation to pipeline."""
        self._pipeline.add(EncodeOperation(
            output_path=output_path,
            codec=codec,
            bitrate=bitrate,
            crf=crf
        ))
        return self
    
    def run(self) -> EditorResult:
        """Execute the pipeline."""
        result = self._pipeline.execute(self._video)
        
        if result.success:
            return EditorResult(
                data=result.output,
                success=True,
                message="Pipeline executed successfully"
            )
        else:
            return EditorResult(
                data=None,
                success=False,
                error=result.error
            )


class VideoEditor:
    """
    High-level video editor API.
    
    Designed for easy integration with UIs and scripts.
    """
    
    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or Settings.default()
        self._current_video: Optional[Video] = None
    
    # === Settings ===
    
    def set_preset(self, preset: str) -> "VideoEditor":
        """Set quality preset (default, high_quality, fast, web)."""
        from core.settings import PRESETS
        preset_func = PRESETS.get(preset, Settings.default)
        self.settings = preset_func()
        return self
    
    def set_encoder(
        self,
        codec: str = "libx264",
        bitrate: Optional[str] = None,
        crf: int = 23,
        preset: str = "medium"
    ) -> "VideoEditor":
        """Configure encoder settings."""
        self.settings.encoder = EncoderSettings(
            codec=codec,
            bitrate=bitrate,
            crf=crf,
            preset=preset
        )
        return self
    
    # === File Operations ===
    
    def load(self, path: str) -> Video:
        """Load a video file."""
        video = Video.load(path)
        self._current_video = video
        return video
    
    def save(
        self,
        video: Video,
        output_path: str,
        codec: Optional[str] = None,
        bitrate: Optional[str] = None
    ) -> EditorResult:
        """Save video to file."""
        try:
            encoder = self.settings.encoder
            if codec:
                encoder = EncoderSettings(
                    codec=codec,
                    bitrate=bitrate,
                    crf=encoder.crf,
                    preset=encoder.preset
                )
            
            path = video.save(output_path, encoder)
            return EditorResult(data=path, message=f"Saved to {path}")
        except Exception as e:
            return EditorResult(data=None, success=False, error=str(e))
    
    def info(self, video: Video) -> dict:
        """Get video information."""
        meta = video.metadata
        return {
            'path': meta.source_path,
            'width': meta.width,
            'height': meta.height,
            'fps': meta.fps,
            'duration': meta.duration,
            'frame_count': meta.frame_count,
        }
    
    # === Pipeline Builder ===
    
    def pipe(self, video: Optional[Video] = None) -> PipelineBuilder:
        """Start a pipeline builder."""
        video = video or self._current_video
        if video is None:
            raise ValueError("No video loaded. Call load() first or pass a video.")
        return PipelineBuilder(self, video)
    
    # === Direct Operations ===
    
    def crop(
        self,
        video: Video,
        x: int,
        y: int,
        width: int,
        height: int
    ) -> EditorResult:
        """Crop video to region."""
        try:
            op = CropOperation(x=x, y=y, width=width, height=height)
            result = op.execute(video, self.settings)
            return EditorResult(data=result, message="Crop completed")
        except Exception as e:
            return EditorResult(data=None, success=False, error=str(e))
    
    def split(
        self,
        video: Video,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        start_frame: Optional[int] = None,
        end_frame: Optional[int] = None,
        num_parts: Optional[int] = None
    ) -> EditorResult:
        """Split video by time, frames, or into parts."""
        try:
            op = SplitOperation(
                start_time=start_time,
                end_time=end_time,
                start_frame=start_frame,
                end_frame=end_frame,
                num_parts=num_parts
            )
            result = op.execute(video, self.settings)
            return EditorResult(data=result, message="Split completed")
        except Exception as e:
            return EditorResult(data=None, success=False, error=str(e))
    
    def merge(self, videos: List[Union[Video, str]]) -> EditorResult:
        """Merge multiple videos."""
        try:
            op = MergeOperation()
            result = op.execute(videos, self.settings)
            return EditorResult(data=result, message="Merge completed")
        except Exception as e:
            return EditorResult(data=None, success=False, error=str(e))
    
    def extract_frames(
        self,
        video: Video,
        step: int = 1,
        output_dir: Optional[str] = None,
        save_to_disk: bool = False
    ) -> EditorResult:
        """Extract frames from video."""
        try:
            op = ExtractFramesOperation(
                step=step,
                output_dir=output_dir,
                save_to_disk=save_to_disk
            )
            result = op.execute(video, self.settings)
            return EditorResult(data=result, message=f"Extracted {len(result)} frames")
        except Exception as e:
            return EditorResult(data=None, success=False, error=str(e))
    
    def frames_to_video(
        self,
        frames: Union[List, str],
        fps: float = 30.0,
        pattern: str = "*.png"
    ) -> EditorResult:
        """Convert frames to video."""
        try:
            op = FramesToVideoOperation(fps=fps, pattern=pattern)
            result = op.execute(frames, self.settings)
            return EditorResult(data=result, message="Frames converted to video")
        except Exception as e:
            return EditorResult(data=None, success=False, error=str(e))
    
    def encode(
        self,
        video: Video,
        output_path: str,
        codec: str = "h264",
        bitrate: Optional[str] = None,
        crf: Optional[int] = None
    ) -> EditorResult:
        """Encode/transcode video."""
        try:
            op = EncodeOperation(
                output_path=output_path,
                codec=codec,
                bitrate=bitrate,
                crf=crf
            )
            path = op.execute(video, self.settings)
            return EditorResult(data=path, message=f"Encoded to {path}")
        except Exception as e:
            return EditorResult(data=None, success=False, error=str(e))


# Convenience function
def create_editor(preset: str = "default") -> VideoEditor:
    """Create a video editor with preset settings."""
    editor = VideoEditor()
    editor.set_preset(preset)
    return editor

