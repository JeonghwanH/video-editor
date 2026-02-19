"""Encoding operation for video output."""

from typing import Union, Optional
from pathlib import Path
import subprocess
import tempfile

from .base import Operation
from ..video import Video
from ..settings import Settings, EncoderSettings
from utils.helpers import ensure_dir


class EncodeOperation(Operation):
    """
    Encode/transcode video with specified settings.
    
    Supports various codecs and bitrate options.
    Uses ffmpeg for encoding.
    
    Example:
        # Basic h264 encoding
        encode = EncodeOperation(
            output_path="output.mp4",
            codec="libx264",
            bitrate="5M"
        )
        
        # High quality preset
        encode = EncodeOperation(
            output_path="output.mp4",
            preset="high_quality"
        )
    """
    
    # Common codec mappings
    CODEC_MAP = {
        'h264': 'libx264',
        'h265': 'libx265',
        'hevc': 'libx265',
        'vp9': 'libvpx-vp9',
        'av1': 'libaom-av1',
        'prores': 'prores_ks',
    }
    
    def __init__(
        self,
        output_path: str,
        codec: Optional[str] = None,
        bitrate: Optional[str] = None,
        crf: Optional[int] = None,
        preset: Optional[str] = None,
        fps: Optional[float] = None,
        resolution: Optional[tuple] = None,
        audio_codec: Optional[str] = None,
        audio_bitrate: Optional[str] = None,
        extra_params: Optional[dict] = None
    ):
        """
        Initialize encode operation.
        
        Args:
            output_path: Output file path
            codec: Video codec (h264, h265, vp9, etc.)
            bitrate: Video bitrate (e.g., "5M", "10000k")
            crf: Constant Rate Factor (0-51)
            preset: Encoding preset (ultrafast, fast, medium, slow, etc.)
            fps: Output frame rate
            resolution: Output resolution as (width, height)
            audio_codec: Audio codec
            audio_bitrate: Audio bitrate
            extra_params: Additional ffmpeg parameters
        """
        super().__init__(
            output_path=output_path,
            codec=codec,
            bitrate=bitrate,
            crf=crf,
            preset=preset,
            fps=fps,
            resolution=resolution,
            audio_codec=audio_codec,
            audio_bitrate=audio_bitrate,
            extra_params=extra_params
        )
        self.output_path = output_path
        self.codec = self._resolve_codec(codec)
        self.bitrate = bitrate
        self.crf = crf
        self.preset = preset
        self.fps = fps
        self.resolution = resolution
        self.audio_codec = audio_codec
        self.audio_bitrate = audio_bitrate
        self.extra_params = extra_params or {}
    
    def _resolve_codec(self, codec: Optional[str]) -> Optional[str]:
        """Resolve codec shortname to ffmpeg codec."""
        if codec is None:
            return None
        return self.CODEC_MAP.get(codec.lower(), codec)
    
    def execute(
        self,
        input_data: Union[Video, str],
        settings: Settings
    ) -> str:
        """
        Execute encoding operation.
        
        Args:
            input_data: Video or path to video
            settings: Global settings
        
        Returns:
            Path to encoded output file
        """
        import ffmpeg
        
        ensure_dir(self.output_path)
        
        # Build encoder settings from parameters and defaults
        encoder = self._build_encoder_settings(settings)
        
        if isinstance(input_data, str):
            # Direct file input
            return self._encode_from_file(input_data, encoder)
        elif isinstance(input_data, Video):
            if input_data.source_path:
                # Video from file
                return self._encode_from_file(input_data.source_path, encoder)
            else:
                # Video from frames in memory
                return self._encode_from_frames(input_data, encoder)
        
        raise ValueError(f"Unsupported input type: {type(input_data)}")
    
    def _build_encoder_settings(self, settings: Settings) -> EncoderSettings:
        """Build encoder settings from parameters and defaults."""
        encoder = EncoderSettings(
            codec=self.codec or settings.encoder.codec,
            bitrate=self.bitrate or settings.encoder.bitrate,
            preset=self.preset or settings.encoder.preset,
            crf=self.crf if self.crf is not None else settings.encoder.crf,
            audio_codec=self.audio_codec or settings.encoder.audio_codec,
            audio_bitrate=self.audio_bitrate or settings.encoder.audio_bitrate,
        )
        return encoder
    
    def _encode_from_file(
        self,
        input_path: str,
        encoder: EncoderSettings
    ) -> str:
        """Encode from input file using ffmpeg."""
        import ffmpeg
        
        stream = ffmpeg.input(input_path)
        
        # Apply video filters
        if self.resolution:
            stream = ffmpeg.filter(stream, 'scale', 
                                   self.resolution[0], self.resolution[1])
        
        # Build output params
        output_params = encoder.to_ffmpeg_params()
        
        if self.fps:
            output_params['r'] = self.fps
        
        output_params.update(self.extra_params)
        
        stream = ffmpeg.output(stream, self.output_path, **output_params)
        ffmpeg.run(stream, overwrite_output=True, quiet=True)
        
        return self.output_path
    
    def _encode_from_frames(
        self,
        video: Video,
        encoder: EncoderSettings
    ) -> str:
        """Encode from in-memory frames using ffmpeg."""
        import ffmpeg
        
        fps = self.fps or video.fps
        width = self.resolution[0] if self.resolution else video.width
        height = self.resolution[1] if self.resolution else video.height
        
        output_params = encoder.to_ffmpeg_params()
        output_params.update(self.extra_params)
        
        process = (
            ffmpeg
            .input('pipe:', format='rawvideo', pix_fmt='bgr24',
                   s=f'{video.width}x{video.height}', r=fps)
            .output(self.output_path, **output_params)
            .overwrite_output()
            .run_async(pipe_stdin=True, quiet=True)
        )
        
        for frame in video.frames():
            process.stdin.write(frame.tobytes())
        
        process.stdin.close()
        process.wait()
        
        return self.output_path


class QuickEncodeOperation(EncodeOperation):
    """Quick encoding with h264 preset."""
    
    def __init__(self, output_path: str, quality: str = "medium"):
        """
        Args:
            output_path: Output file path
            quality: Quality preset ("low", "medium", "high")
        """
        crf_map = {"low": 28, "medium": 23, "high": 18}
        preset_map = {"low": "ultrafast", "medium": "medium", "high": "slow"}
        
        super().__init__(
            output_path=output_path,
            codec="h264",
            crf=crf_map.get(quality, 23),
            preset=preset_map.get(quality, "medium")
        )

