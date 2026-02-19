# Video Editor

A pipeline-based video editor with modular operations. Designed for CLI usage now with future UI compatibility.

## Features

- **Load/Save**: Open and save video files with various codecs
- **Crop**: Extract region from video (x, y, width, height)
- **Split**: Split video by time, frames, or into equal parts
- **Merge**: Combine multiple videos into one
- **Extract Frames**: Video to image sequence
- **Frames to Video**: Image sequence to video
- **Encode**: Re-encode with h264, h265, vp9, etc.
- **Pipeline**: Chain multiple operations together

## Installation

```bash
# Install dependencies
pip install -r requirements.txt

# FFmpeg is required for encoding
# macOS
brew install ffmpeg

# Ubuntu/Debian
sudo apt install ffmpeg
```

## CLI Usage

### Basic Commands

```bash
# Show video info
python main.py info input.mp4

# Crop video (x=100, y=50, width=640, height=480)
python main.py crop input.mp4 -o output.mp4 --x 100 --y 50 --width 640 --height 480

# Split video by time
python main.py split input.mp4 -o segment.mp4 --start 00:30 --end 01:30

# Split into 4 equal parts
python main.py split input.mp4 -o output.mp4 --parts 4

# Merge videos
python main.py merge clip1.mp4 clip2.mp4 clip3.mp4 -o merged.mp4

# Extract all frames
python main.py extract-frames input.mp4 --output-dir ./frames

# Extract every 10th frame as JPEG
python main.py extract-frames input.mp4 -o ./frames --step 10 --format jpg

# Convert frames to video
python main.py frames-to-video ./frames -o output.mp4 --fps 30

# Re-encode with h264
python main.py encode input.mp4 -o output.mp4 --codec h264 --bitrate 5M

# Re-encode with quality setting (CRF)
python main.py encode input.mp4 -o output.mp4 --crf 18 --encoder-preset slow
```

### Pipeline Mode

Chain operations together:

```bash
# Crop then extract frames
python main.py pipeline input.mp4 -o ./output \
    --ops "crop:x=0,y=0,width=640,height=480" "extract-frames:step=5,save_to_disk=true"

# Split then encode
python main.py pipeline input.mp4 -o segment.mp4 \
    --ops "split:start_time=00:30,end_time=01:00" "encode:output_path=segment.mp4,codec=h264"
```

### Quality Presets

```bash
# Use high quality preset
python main.py --preset high_quality encode input.mp4 -o output.mp4

# Use fast preset
python main.py --preset fast encode input.mp4 -o output.mp4

# Web-optimized preset
python main.py --preset web encode input.mp4 -o output.mp4
```

### YAML Task Files

Define complex pipelines in YAML files instead of long CLI arguments:

```bash
# Run a task from YAML file
python main.py task tasks/example_crop_frames.yaml

# Preview what a task will do (dry run)
python main.py task tasks/example_crop_frames.yaml --dry-run

# Override input/output from command line
python main.py task tasks/example_crop_frames.yaml --override-input my_video.mp4

# Verbose output
python main.py -v task tasks/example_encode.yaml
```

#### YAML Task Format

```yaml
# tasks/my_task.yaml
name: crop_and_extract
description: Crop a region from video and extract frames

input: ./input.mp4          # Single input file
output: ./output/result.mp4 # Output file (for video output)
output_dir: ./output        # Output directory (for frame extraction)

# Optional settings
settings:
  preset: high_quality  # default, high_quality, fast, web
  frame_format: png     # png, jpg
  frame_quality: 95

# Pipeline of operations
pipeline:
  - operation: crop
    params:
      x: 0
      y: 0
      width: 640
      height: 480

  - operation: extract-frames
    params:
      step: 1
      save_to_disk: true
      output_dir: ./output/frames
```

#### Available Operations in YAML

| Operation | Key Parameters |
|-----------|---------------|
| `crop` | `x`, `y`, `width`, `height` |
| `split` | `start_time`, `end_time`, `start_frame`, `end_frame`, `num_parts` |
| `merge` | `resize_to_first` (use `inputs:` for multiple files) |
| `extract-frames` | `step`, `save_to_disk`, `output_dir` |
| `frames-to-video` | `fps`, `pattern` (use `input_dir:` for source) |
| `encode` | `codec`, `bitrate`, `crf`, `preset` |

#### Example Task Files

See the `tasks/` directory for examples:
- `example_crop_frames.yaml` - Crop and extract frames
- `example_encode.yaml` - Re-encode with h264
- `example_split_merge.yaml` - Extract video segment
- `example_merge.yaml` - Merge multiple videos
- `example_frames_to_video.yaml` - Convert frames to video

## Python API Usage

### Basic Usage

```python
from api import VideoEditor, create_editor

# Create editor
editor = create_editor()

# Load video
video = editor.load("input.mp4")

# Get video info
info = editor.info(video)
print(f"Resolution: {info['width']}x{info['height']}")
print(f"Duration: {info['duration']}s")

# Crop video
result = editor.crop(video, x=100, y=50, width=640, height=480)
if result.ok:
    cropped_video = result.data
    editor.save(cropped_video, "cropped.mp4")

# Extract frames
result = editor.extract_frames(video, step=10)
if result.ok:
    frames = result.data  # List of numpy arrays
```

### Pipeline API

```python
from api import VideoEditor

editor = VideoEditor()
video = editor.load("input.mp4")

# Chain operations with pipeline builder
result = (editor
    .pipe(video)
    .crop(x=0, y=0, width=640, height=480)
    .split(start_time="00:30", end_time="01:00")
    .encode(output_path="output.mp4", codec="h264", bitrate="5M")
    .run())

if result.ok:
    print("Pipeline completed!")
```

### Direct Core Module Usage

```python
from core import Video, Pipeline, Settings
from core.operations import CropOperation, ExtractFramesOperation

# Load video
video = Video.load("input.mp4")

# Create pipeline
settings = Settings.high_quality()
pipeline = Pipeline(settings)

# Add operations
pipeline.add(CropOperation(x=0, y=0, width=640, height=480))
pipeline.add(ExtractFramesOperation(step=5))

# Execute
result = pipeline.execute(video)

if result.success:
    frames = result.output
    print(f"Extracted {len(frames)} frames")
```

## Architecture

```
video-editor/
├── main.py              # CLI entry point
├── api.py               # High-level API for UI integration
├── core/
│   ├── video.py         # Video class (load, save, frames)
│   ├── pipeline.py      # Pipeline architecture
│   ├── settings.py      # Encoder & quality settings
│   └── operations/
│       ├── base.py      # Abstract Operation class
│       ├── crop.py      # Crop operation
│       ├── split.py     # Split operation
│       ├── merge.py     # Merge operation
│       ├── extract_frames.py
│       ├── frames_to_video.py
│       └── encode.py    # Encoding operation
├── tasks/               # YAML task definitions
│   ├── example_crop_frames.yaml
│   ├── example_encode.yaml
│   └── ...
└── utils/
    └── helpers.py       # Utility functions
```

### Pipeline Flow

Operations are chained and data flows through:

```
Input → [Op1] → [Op2] → [Op3] → Output
```

Example: Video → Crop → ExtractFrames → List[Frame]

### Adding Custom Operations

```python
from core.operations.base import Operation

class MyOperation(Operation):
    def __init__(self, my_param: int):
        super().__init__(my_param=my_param)
        self.my_param = my_param
    
    def execute(self, input_data, settings):
        # Process input_data
        # Return transformed data
        return processed_data
```

## Encoder Settings

| Codec | Name | Notes |
|-------|------|-------|
| h264 | libx264 | Most compatible |
| h265/hevc | libx265 | Better compression |
| vp9 | libvpx-vp9 | Web-friendly |
| av1 | libaom-av1 | Best compression, slow |

### Bitrate Examples

- `1M` - 1 Mbps (low quality)
- `5M` - 5 Mbps (good quality)
- `10M` - 10 Mbps (high quality)
- `20M` - 20 Mbps (very high quality)

### CRF (Constant Rate Factor)

Lower = better quality, larger file:
- `18` - Visually lossless
- `23` - Default, good balance
- `28` - Smaller file, some quality loss

## License

MIT

