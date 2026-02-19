"""Settings and configuration for video editor."""

from dataclasses import dataclass, field
from typing import Optional, Literal


@dataclass
class EncoderSettings:
    """Encoder configuration settings."""
    
    codec: str = "libx264"  # h264 encoder
    bitrate: Optional[str] = None  # e.g., "5M", "10M", None for auto
    preset: str = "medium"  # ultrafast, superfast, veryfast, faster, fast, medium, slow, slower, veryslow
    crf: int = 23  # Constant Rate Factor (0-51, lower = better quality)
    pixel_format: str = "yuv420p"
    
    # Audio settings
    audio_codec: str = "aac"
    audio_bitrate: str = "128k"
    
    def to_ffmpeg_params(self) -> dict:
        """Convert to ffmpeg-python compatible parameters."""
        params = {
            'vcodec': self.codec,
            'preset': self.preset,
            'pix_fmt': self.pixel_format,
            'acodec': self.audio_codec,
            'audio_bitrate': self.audio_bitrate,
        }
        
        if self.bitrate:
            params['video_bitrate'] = self.bitrate
        else:
            params['crf'] = self.crf
            
        return params


@dataclass
class Settings:
    """Global settings for video editor."""
    
    # Default encoder settings
    encoder: EncoderSettings = field(default_factory=EncoderSettings)
    
    # Frame extraction settings
    frame_format: str = "png"  # png, jpg
    frame_quality: int = 95  # JPEG quality (1-100)
    
    # Processing settings
    temp_dir: Optional[str] = None
    overwrite: bool = False
    
    @classmethod
    def default(cls) -> "Settings":
        """Create default settings."""
        return cls()
    
    @classmethod
    def high_quality(cls) -> "Settings":
        """Create high quality preset."""
        return cls(
            encoder=EncoderSettings(
                preset="slow",
                crf=18,
                audio_bitrate="256k"
            ),
            frame_format="png",
            frame_quality=100
        )
    
    @classmethod
    def fast(cls) -> "Settings":
        """Create fast encoding preset."""
        return cls(
            encoder=EncoderSettings(
                preset="ultrafast",
                crf=28
            ),
            frame_format="jpg",
            frame_quality=85
        )
    
    @classmethod
    def web(cls) -> "Settings":
        """Create web-optimized preset."""
        return cls(
            encoder=EncoderSettings(
                codec="libx264",
                preset="fast",
                crf=23,
                bitrate="2M"
            )
        )


# Preset configurations for quick access
PRESETS = {
    "default": Settings.default,
    "high_quality": Settings.high_quality,
    "fast": Settings.fast,
    "web": Settings.web,
}

