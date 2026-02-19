#!/usr/bin/env python3
"""
Video Editor CLI - Pipeline-based video processing tool.

Usage examples:
    # Crop a video
    python main.py crop input.mp4 -o output.mp4 --x 100 --y 50 --width 640 --height 480
    
    # Extract frames
    python main.py extract-frames input.mp4 --output-dir ./frames --step 10
    
    # Pipeline: video -> crop -> frames
    python main.py pipeline input.mp4 -o ./output \
        --ops "crop:x=0,y=0,width=640,height=480" "extract-frames:step=5"
    
    # Run YAML task
    python main.py task tasks/example_crop_frames.yaml
"""

import argparse
import sys
from pathlib import Path
from typing import Optional, List, Dict, Any

import yaml

from core import Video, Pipeline, Settings, EncoderSettings
from core.operations import (
    CropOperation,
    CropFastOperation,
    CropExtractFramesOperation,
    SplitOperation,
    MergeOperation,
    ExtractFramesOperation,
    FramesToVideoOperation,
    EncodeOperation,
    ConcatOperation,
    ConcatWithReencodeOperation,
    TrimOperation,
    SplitPartsOperation,
)


def create_parser() -> argparse.ArgumentParser:
    """Create the argument parser with all subcommands."""
    parser = argparse.ArgumentParser(
        prog='video-editor',
        description='Pipeline-based video editor with modular operations.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic crop
  python main.py crop input.mp4 -o output.mp4 --x 100 --y 50 --width 640 --height 480
  
  # Extract all frames
  python main.py extract-frames input.mp4 --output-dir ./frames
  
  # Extract every 10th frame  
  python main.py extract-frames input.mp4 --output-dir ./frames --step 10
  
  # Frames back to video
  python main.py frames-to-video ./frames -o output.mp4 --fps 30
  
  # Split video by time
  python main.py split input.mp4 -o segment.mp4 --start 00:30 --end 01:30
  
  # Merge videos
  python main.py merge video1.mp4 video2.mp4 video3.mp4 -o merged.mp4
  
  # Re-encode with h264
  python main.py encode input.mp4 -o output.mp4 --codec h264 --bitrate 5M
  
  # Pipeline: crop then extract frames
  python main.py pipeline input.mp4 -o ./output \\
      --ops "crop:x=0,y=0,width=640,height=480" "extract-frames:step=5,save_to_disk=true"
        """
    )
    
    # Global options
    parser.add_argument('--verbose', '-v', action='store_true', help='Verbose output')
    parser.add_argument('--preset', choices=['default', 'high_quality', 'fast', 'web'],
                       default='default', help='Quality preset')
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # === Info command ===
    info_parser = subparsers.add_parser('info', help='Show video information')
    info_parser.add_argument('input', help='Input video file')
    
    # === Crop command ===
    crop_parser = subparsers.add_parser('crop', help='Crop video region')
    crop_parser.add_argument('input', help='Input video file')
    crop_parser.add_argument('-o', '--output', required=True, help='Output file')
    crop_parser.add_argument('--x', type=int, required=True, help='Left coordinate')
    crop_parser.add_argument('--y', type=int, required=True, help='Top coordinate')
    crop_parser.add_argument('--width', '-w', type=int, required=True, help='Crop width')
    crop_parser.add_argument('--height', '-H', type=int, required=True, help='Crop height')
    crop_parser.add_argument('--codec', default='h264', help='Output codec')
    crop_parser.add_argument('--bitrate', help='Output bitrate (e.g., 5M)')
    
    # === Split command (re-encodes) ===
    split_parser = subparsers.add_parser('split', help='Split video segment (re-encodes)')
    split_parser.add_argument('input', help='Input video file')
    split_parser.add_argument('-o', '--output', required=True, help='Output file')
    split_parser.add_argument('--start', help='Start time (e.g., 00:30 or 30)')
    split_parser.add_argument('--end', help='End time (e.g., 01:30 or 90)')
    split_parser.add_argument('--start-frame', type=int, help='Start frame index')
    split_parser.add_argument('--end-frame', type=int, help='End frame index')
    split_parser.add_argument('--parts', type=int, help='Split into N equal parts')
    split_parser.add_argument('--codec', default='h264', help='Output codec')
    split_parser.add_argument('--bitrate', help='Output bitrate')
    
    # === Trim command (lossless) ===
    trim_parser = subparsers.add_parser('trim', 
        help='Trim video without re-encoding (lossless, fast)')
    trim_parser.add_argument('input', help='Input video file')
    trim_parser.add_argument('-o', '--output', required=True, help='Output file')
    trim_parser.add_argument('--start', help='Start time (e.g., 00:30, 1:30:00, or 90)')
    trim_parser.add_argument('--end', help='End time')
    trim_parser.add_argument('--duration', help='Duration to extract (e.g., 60 for 60s)')
    trim_parser.add_argument('--parts', type=int, 
        help='Split into N equal parts (outputs to directory)')
    trim_parser.add_argument('--output-dir', help='Output directory (for --parts)')
    trim_parser.add_argument('--output-pattern', default='part_{:02d}.mp4',
        help='Filename pattern for parts (default: part_{:02d}.mp4)')
    
    # === Merge command ===
    merge_parser = subparsers.add_parser('merge', help='Merge multiple videos (re-encodes)')
    merge_parser.add_argument('inputs', nargs='+', help='Input video files')
    merge_parser.add_argument('-o', '--output', required=True, help='Output file')
    merge_parser.add_argument('--codec', default='h264', help='Output codec')
    merge_parser.add_argument('--bitrate', help='Output bitrate')
    
    # === Concat command (lossless) ===
    concat_parser = subparsers.add_parser('concat', 
        help='Concatenate videos without re-encoding (lossless, same codec/resolution required)')
    concat_parser.add_argument('inputs', nargs='+', help='Input video files')
    concat_parser.add_argument('-o', '--output', required=True, help='Output file')
    concat_parser.add_argument('--reencode', action='store_true',
                              help='Re-encode if needed (for different codecs/resolutions)')
    concat_parser.add_argument('--crf', type=int, default=18,
                              help='CRF quality if re-encoding (default: 18)')
    
    # === Extract frames command ===
    extract_parser = subparsers.add_parser('extract-frames', help='Extract video frames')
    extract_parser.add_argument('input', help='Input video file')
    extract_parser.add_argument('--output-dir', '-o', required=True, help='Output directory')
    extract_parser.add_argument('--step', type=int, default=1, help='Extract every Nth frame')
    extract_parser.add_argument('--start', type=int, default=0, help='Start frame index')
    extract_parser.add_argument('--end', type=int, help='End frame index')
    extract_parser.add_argument('--format', choices=['png', 'jpg'], default='png',
                               help='Output image format')
    extract_parser.add_argument('--quality', type=int, default=95,
                               help='JPEG quality (1-100)')
    
    # === Frames to video command ===
    f2v_parser = subparsers.add_parser('frames-to-video', help='Convert frames to video')
    f2v_parser.add_argument('input_dir', help='Directory containing frames')
    f2v_parser.add_argument('-o', '--output', required=True, help='Output video file')
    f2v_parser.add_argument('--fps', type=float, default=30.0, help='Output frame rate')
    f2v_parser.add_argument('--pattern', default='*.png', help='Glob pattern for frames')
    f2v_parser.add_argument('--codec', default='h264', help='Output codec')
    f2v_parser.add_argument('--bitrate', help='Output bitrate')
    
    # === Encode command ===
    encode_parser = subparsers.add_parser('encode', help='Re-encode video')
    encode_parser.add_argument('input', help='Input video file')
    encode_parser.add_argument('-o', '--output', required=True, help='Output file')
    encode_parser.add_argument('--codec', default='h264',
                              help='Codec (h264, h265, vp9, av1)')
    encode_parser.add_argument('--bitrate', help='Video bitrate (e.g., 5M, 10000k)')
    encode_parser.add_argument('--crf', type=int, help='Quality (0-51, lower=better)')
    encode_parser.add_argument('--encoder-preset', 
                              choices=['ultrafast', 'superfast', 'veryfast', 'faster',
                                      'fast', 'medium', 'slow', 'slower', 'veryslow'],
                              default='medium', help='Encoding speed preset')
    encode_parser.add_argument('--fps', type=float, help='Output frame rate')
    encode_parser.add_argument('--resolution', help='Output resolution (WxH)')
    
    # === Pipeline command ===
    pipeline_parser = subparsers.add_parser('pipeline', help='Run operation pipeline')
    pipeline_parser.add_argument('input', help='Input video file')
    pipeline_parser.add_argument('-o', '--output', required=True,
                                help='Output path (file or directory)')
    pipeline_parser.add_argument('--ops', nargs='+', required=True,
                                help='Operations in format "name:param=val,param2=val2"')
    pipeline_parser.add_argument('--codec', default='h264', help='Output codec for video')
    pipeline_parser.add_argument('--bitrate', help='Output bitrate')
    
    # === Task command (YAML-based) ===
    task_parser = subparsers.add_parser('task', help='Run task from YAML file')
    task_parser.add_argument('task_file', help='Path to YAML task file')
    task_parser.add_argument('--override-input', help='Override input file from task')
    task_parser.add_argument('--override-output', help='Override output path from task')
    task_parser.add_argument('--dry-run', action='store_true', 
                            help='Show what would be done without executing')
    
    return parser


def get_settings(args) -> Settings:
    """Create settings from args."""
    from core.settings import PRESETS
    
    preset_func = PRESETS.get(args.preset, Settings.default)
    return preset_func()


def cmd_info(args, settings: Settings) -> int:
    """Show video information."""
    video = Video.load(args.input)
    meta = video.metadata
    
    print(f"File: {args.input}")
    print(f"Resolution: {meta.width}x{meta.height}")
    print(f"FPS: {meta.fps:.2f}")
    print(f"Duration: {meta.duration:.2f}s")
    print(f"Frames: {meta.frame_count}")
    
    return 0


def cmd_crop(args, settings: Settings) -> int:
    """Execute crop command."""
    video = Video.load(args.input)
    
    pipeline = Pipeline(settings)
    pipeline.add(CropOperation(
        x=args.x,
        y=args.y,
        width=args.width,
        height=args.height
    ))
    pipeline.add(EncodeOperation(
        output_path=args.output,
        codec=args.codec,
        bitrate=args.bitrate
    ))
    
    result = pipeline.execute(video)
    
    if result.success:
        print(f"Cropped video saved to: {args.output}")
        return 0
    else:
        print(f"Error: {result.error}", file=sys.stderr)
        return 1


def cmd_split(args, settings: Settings) -> int:
    """Execute split command."""
    video = Video.load(args.input)
    
    if args.parts:
        # Split into multiple parts
        split_op = SplitOperation(num_parts=args.parts)
        pipeline = Pipeline(settings)
        pipeline.add(split_op)
        result = pipeline.execute(video)
        
        if not result.success:
            print(f"Error: {result.error}", file=sys.stderr)
            return 1
        
        segments = result.output
        output_base = Path(args.output)
        
        for i, segment in enumerate(segments):
            out_path = output_base.parent / f"{output_base.stem}_part{i+1}{output_base.suffix}"
            segment.save(str(out_path), settings.encoder)
            print(f"Saved: {out_path}")
        
        return 0
    else:
        # Single segment extraction
        pipeline = Pipeline(settings)
        pipeline.add(SplitOperation(
            start_time=args.start,
            end_time=args.end,
            start_frame=args.start_frame,
            end_frame=args.end_frame
        ))
        pipeline.add(EncodeOperation(
            output_path=args.output,
            codec=args.codec,
            bitrate=args.bitrate
        ))
        
        result = pipeline.execute(video)
        
        if result.success:
            print(f"Segment saved to: {args.output}")
            return 0
        else:
            print(f"Error: {result.error}", file=sys.stderr)
            return 1


def cmd_merge(args, settings: Settings) -> int:
    """Execute merge command."""
    pipeline = Pipeline(settings)
    pipeline.add(MergeOperation(video_paths=args.inputs))
    pipeline.add(EncodeOperation(
        output_path=args.output,
        codec=args.codec,
        bitrate=args.bitrate
    ))
    
    result = pipeline.execute(None)
    
    if result.success:
        print(f"Merged video saved to: {args.output}")
        return 0
    else:
        print(f"Error: {result.error}", file=sys.stderr)
        return 1


def cmd_concat(args, settings: Settings) -> int:
    """Execute concat command (lossless concatenation)."""
    if args.reencode:
        # Use re-encoding concat for different codecs/resolutions
        op = ConcatWithReencodeOperation(
            video_paths=args.inputs,
            output_path=args.output,
            crf=args.crf
        )
    else:
        # Use lossless stream copy
        op = ConcatOperation(
            video_paths=args.inputs,
            output_path=args.output
        )
    
    try:
        result_path = op.execute(None, settings)
        print(f"Concatenated video saved to: {result_path}")
        print(f"  Mode: {'re-encoded' if args.reencode else 'lossless (stream copy)'}")
        return 0
    except RuntimeError as e:
        if 'different' in str(e).lower() or 'mismatch' in str(e).lower():
            print(f"Error: {e}", file=sys.stderr)
            print("\nTip: Use --reencode flag if videos have different codecs/resolutions",
                  file=sys.stderr)
        else:
            print(f"Error: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def cmd_trim(args, settings: Settings) -> int:
    """Execute trim command (lossless trimming)."""
    # Split into parts mode
    if args.parts:
        output_dir = args.output_dir or Path(args.output).parent
        output_pattern = args.output_pattern
        
        op = SplitPartsOperation(
            num_parts=args.parts,
            input_path=args.input,
            output_dir=str(output_dir),
            output_pattern=output_pattern
        )
        
        try:
            paths = op.execute(None, settings)
            print(f"Split video into {len(paths)} parts:")
            for p in paths:
                print(f"  - {p}")
            return 0
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
    
    # Single trim mode
    op = TrimOperation(
        start_time=args.start,
        end_time=args.end,
        duration=args.duration,
        input_path=args.input,
        output_path=args.output
    )
    
    try:
        result_path = op.execute(None, settings)
        print(f"Trimmed video saved to: {result_path}")
        print(f"  Mode: lossless (stream copy)")
        if args.start:
            print(f"  Start: {args.start}")
        if args.end:
            print(f"  End: {args.end}")
        elif args.duration:
            print(f"  Duration: {args.duration}")
        return 0
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def cmd_extract_frames(args, settings: Settings) -> int:
    """Execute extract-frames command."""
    # Update settings
    settings.frame_format = args.format
    settings.frame_quality = args.quality
    
    video = Video.load(args.input)
    
    pipeline = Pipeline(settings)
    pipeline.add(ExtractFramesOperation(
        step=args.step,
        start_frame=args.start,
        end_frame=args.end,
        output_dir=args.output_dir,
        save_to_disk=True
    ))
    
    result = pipeline.execute(video)
    
    if result.success:
        paths = result.output
        print(f"Extracted {len(paths)} frames to: {args.output_dir}")
        return 0
    else:
        print(f"Error: {result.error}", file=sys.stderr)
        return 1


def cmd_frames_to_video(args, settings: Settings) -> int:
    """Execute frames-to-video command."""
    pipeline = Pipeline(settings)
    pipeline.add(FramesToVideoOperation(
        input_dir=args.input_dir,
        fps=args.fps,
        pattern=args.pattern
    ))
    pipeline.add(EncodeOperation(
        output_path=args.output,
        codec=args.codec,
        bitrate=args.bitrate
    ))
    
    result = pipeline.execute(None)
    
    if result.success:
        print(f"Video saved to: {args.output}")
        return 0
    else:
        print(f"Error: {result.error}", file=sys.stderr)
        return 1


def cmd_encode(args, settings: Settings) -> int:
    """Execute encode command."""
    resolution = None
    if args.resolution:
        w, h = args.resolution.split('x')
        resolution = (int(w), int(h))
    
    video = Video.load(args.input)
    
    pipeline = Pipeline(settings)
    pipeline.add(EncodeOperation(
        output_path=args.output,
        codec=args.codec,
        bitrate=args.bitrate,
        crf=args.crf,
        preset=args.encoder_preset,
        fps=args.fps,
        resolution=resolution
    ))
    
    result = pipeline.execute(video)
    
    if result.success:
        print(f"Encoded video saved to: {args.output}")
        return 0
    else:
        print(f"Error: {result.error}", file=sys.stderr)
        return 1


def parse_operation(op_str: str):
    """
    Parse operation string into operation object.
    
    Format: "name:param=val,param2=val2"
    """
    if ':' in op_str:
        name, params_str = op_str.split(':', 1)
        params = {}
        for param in params_str.split(','):
            if '=' in param:
                key, val = param.split('=', 1)
                # Try to convert to appropriate type
                if val.lower() == 'true':
                    val = True
                elif val.lower() == 'false':
                    val = False
                elif val.isdigit():
                    val = int(val)
                elif val.replace('.', '').isdigit():
                    val = float(val)
                params[key] = val
    else:
        name = op_str
        params = {}
    
    # Map operation names to classes
    op_map = {
        'crop': CropOperation,
        'crop-fast': CropFastOperation,
        'crop-frames': CropExtractFramesOperation,
        'split': SplitOperation,
        'merge': MergeOperation,
        'concat': ConcatOperation,
        'concat-reencode': ConcatWithReencodeOperation,
        'trim': TrimOperation,
        'split-parts': SplitPartsOperation,
        'extract-frames': ExtractFramesOperation,
        'frames-to-video': FramesToVideoOperation,
        'encode': EncodeOperation,
    }
    
    op_class = op_map.get(name.lower())
    if not op_class:
        raise ValueError(f"Unknown operation: {name}")
    
    return op_class(**params)


def cmd_pipeline(args, settings: Settings) -> int:
    """Execute pipeline command."""
    video = Video.load(args.input)
    
    pipeline = Pipeline(settings)
    
    for op_str in args.ops:
        try:
            op = parse_operation(op_str)
            pipeline.add(op)
        except Exception as e:
            print(f"Error parsing operation '{op_str}': {e}", file=sys.stderr)
            return 1
    
    if args.verbose:
        print(f"Pipeline: {pipeline}")
    
    result = pipeline.execute(video)
    
    if not result.success:
        print(f"Error: {result.error}", file=sys.stderr)
        return 1
    
    # Handle output based on result type
    output = result.output
    
    if isinstance(output, Video):
        # Save video to output path
        output.save(args.output, settings.encoder)
        print(f"Video saved to: {args.output}")
    elif isinstance(output, list):
        if output and isinstance(output[0], str):
            # List of file paths (e.g., extracted frames)
            print(f"Saved {len(output)} files to: {Path(output[0]).parent}")
        else:
            # List of frames - save as video
            video_out = Video.from_frames(output, fps=video.fps)
            video_out.save(args.output, settings.encoder)
            print(f"Video saved to: {args.output}")
    else:
        print(f"Pipeline completed. Output type: {type(output).__name__}")
    
    if args.verbose:
        print("\nExecution log:")
        for log in result.metadata.get('execution_log', []):
            status = "✓" if log['success'] else "✗"
            print(f"  {status} {log['operation']}")
    
    return 0


def load_task(task_file: str) -> Dict[str, Any]:
    """Load and parse YAML task file."""
    with open(task_file, 'r') as f:
        task = yaml.safe_load(f)
    return task


def create_operation_from_dict(op_dict: Dict[str, Any]):
    """Create operation from dictionary specification."""
    op_name = op_dict.get('operation')
    params = op_dict.get('params', {})
    
    # Map operation names to classes
    op_map = {
        'crop': CropOperation,
        'crop-fast': CropFastOperation,
        'crop-frames': CropExtractFramesOperation,
        'split': SplitOperation,
        'merge': MergeOperation,
        'concat': ConcatOperation,
        'concat-reencode': ConcatWithReencodeOperation,
        'trim': TrimOperation,
        'split-parts': SplitPartsOperation,
        'extract-frames': ExtractFramesOperation,
        'frames-to-video': FramesToVideoOperation,
        'encode': EncodeOperation,
    }
    
    op_class = op_map.get(op_name.lower())
    if not op_class:
        raise ValueError(f"Unknown operation: {op_name}")
    
    return op_class(**params)


def cmd_task(args, settings: Settings) -> int:
    """Execute task from YAML file."""
    task_path = Path(args.task_file)
    
    if not task_path.exists():
        print(f"Error: Task file not found: {task_path}", file=sys.stderr)
        return 1
    
    # Load task
    try:
        task = load_task(str(task_path))
    except Exception as e:
        print(f"Error loading task file: {e}", file=sys.stderr)
        return 1
    
    # Extract task info
    task_name = task.get('name', task_path.stem)
    description = task.get('description', '')
    
    # Get input source
    input_path = args.override_input or task.get('input')
    input_dir = task.get('input_dir')
    inputs = task.get('inputs', [])
    
    # Get output
    output_path = args.override_output or task.get('output')
    output_dir = task.get('output_dir')
    
    # Get settings from task
    task_settings = task.get('settings', {})
    if 'preset' in task_settings:
        from core.settings import PRESETS
        preset_func = PRESETS.get(task_settings['preset'], Settings.default)
        settings = preset_func()
    
    if 'frame_format' in task_settings:
        settings.frame_format = task_settings['frame_format']
    if 'frame_quality' in task_settings:
        settings.frame_quality = task_settings['frame_quality']
    
    # Get pipeline operations
    pipeline_ops = task.get('pipeline', [])
    
    if not pipeline_ops:
        print(f"Error: No pipeline operations defined in task", file=sys.stderr)
        return 1
    
    # Print task info
    print(f"Task: {task_name}")
    if description:
        print(f"Description: {description}")
    print()
    
    # Dry run mode
    if args.dry_run:
        print("=== DRY RUN ===")
        print(f"Input: {input_path or input_dir or inputs}")
        print(f"Output: {output_path or output_dir}")
        print(f"Pipeline:")
        for i, op in enumerate(pipeline_ops, 1):
            op_name = op.get('operation')
            params = op.get('params', {})
            params_str = ', '.join(f"{k}={v}" for k, v in params.items())
            print(f"  {i}. {op_name}({params_str})")
        return 0
    
    # Build pipeline
    pipeline = Pipeline(settings)
    
    for op_dict in pipeline_ops:
        try:
            op = create_operation_from_dict(op_dict)
            
            # Handle output_path for encode operation - use task's output if not specified
            if isinstance(op, EncodeOperation):
                if not op.output_path or op.output_path == 'None':
                    if output_path:
                        op.output_path = output_path
            
            # Handle video_paths for concat operations - use task's inputs
            if isinstance(op, (ConcatOperation, ConcatWithReencodeOperation)):
                if not op.video_paths and inputs:
                    op.video_paths = inputs
                if not op.output_path and output_path:
                    op.output_path = output_path
            
            # Handle video_paths for merge operation - use task's inputs
            if isinstance(op, MergeOperation):
                if not op.video_paths and inputs:
                    op.video_paths = inputs
            
            # Handle input_path and output_path for trim operation
            if isinstance(op, TrimOperation):
                if not op.input_path and input_path:
                    op.input_path = input_path
                if not op.output_path and output_path:
                    op.output_path = output_path
            
            # Handle input_path and output_path for crop-fast operation
            if isinstance(op, CropFastOperation):
                if not op.input_path and input_path:
                    op.input_path = input_path
                if not op.output_path and output_path:
                    op.output_path = output_path
            
            # Handle input_path and output_dir for crop-frames operation
            if isinstance(op, CropExtractFramesOperation):
                if not op.input_path and input_path:
                    op.input_path = input_path
                if not op.output_dir and output_dir:
                    op.output_dir = output_dir
            
            pipeline.add(op)
        except Exception as e:
            print(f"Error creating operation: {e}", file=sys.stderr)
            return 1
    
    if args.verbose:
        print(f"Pipeline: {pipeline}")
        print()
    
    # Determine input data
    input_data = None
    
    if inputs:
        # Multiple inputs (for merge)
        input_data = inputs
    elif input_dir:
        # Directory input (for frames-to-video)
        input_data = input_dir
    elif input_path:
        # Single video input
        input_data = Video.load(input_path)
    else:
        # Let pipeline operations handle None input
        input_data = None
    
    # Execute pipeline
    print("Executing pipeline...")
    result = pipeline.execute(input_data)
    
    if not result.success:
        print(f"Error: {result.error}", file=sys.stderr)
        return 1
    
    # Handle output
    output = result.output
    
    if isinstance(output, Video):
        if output_path:
            output.save(output_path, settings.encoder)
            print(f"Video saved to: {output_path}")
        elif output_dir:
            out_file = Path(output_dir) / f"{task_name}_output.mp4"
            output.save(str(out_file), settings.encoder)
            print(f"Video saved to: {out_file}")
    elif isinstance(output, list):
        if output and isinstance(output[0], str):
            # List of file paths
            print(f"Saved {len(output)} files")
            if output:
                print(f"  Output directory: {Path(output[0]).parent}")
        elif output:
            # List of frames
            if output_path:
                video_out = Video.from_frames(output, fps=30.0)
                video_out.save(output_path, settings.encoder)
                print(f"Video saved to: {output_path}")
            else:
                print(f"Processed {len(output)} frames (in memory)")
    elif isinstance(output, str):
        print(f"Output: {output}")
    else:
        print(f"Task completed. Output type: {type(output).__name__}")
    
    # Print execution log
    if args.verbose:
        print("\nExecution log:")
        for log in result.metadata.get('execution_log', []):
            status = "✓" if log['success'] else "✗"
            print(f"  {status} {log['operation']}")
    
    print(f"\nTask '{task_name}' completed successfully!")
    return 0


def main() -> int:
    """Main entry point."""
    parser = create_parser()
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 0
    
    settings = get_settings(args)
    
    # Command dispatch
    commands = {
        'info': cmd_info,
        'crop': cmd_crop,
        'split': cmd_split,
        'trim': cmd_trim,
        'merge': cmd_merge,
        'concat': cmd_concat,
        'extract-frames': cmd_extract_frames,
        'frames-to-video': cmd_frames_to_video,
        'encode': cmd_encode,
        'pipeline': cmd_pipeline,
        'task': cmd_task,
    }
    
    cmd_func = commands.get(args.command)
    if cmd_func:
        try:
            return cmd_func(args, settings)
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            if args.verbose:
                import traceback
                traceback.print_exc()
            return 1
    else:
        print(f"Unknown command: {args.command}", file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())

