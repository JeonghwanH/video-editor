from .base import Operation
from .crop import CropOperation
from .crop_fast import CropFastOperation, CropExtractFramesOperation
from .split import SplitOperation
from .merge import MergeOperation
from .extract_frames import ExtractFramesOperation
from .frames_to_video import FramesToVideoOperation
from .encode import EncodeOperation
from .concat import ConcatOperation, ConcatWithReencodeOperation
from .trim import TrimOperation, SplitPartsOperation

__all__ = [
    'Operation',
    'CropOperation',
    'CropFastOperation',
    'CropExtractFramesOperation',
    'SplitOperation',
    'MergeOperation',
    'ExtractFramesOperation',
    'FramesToVideoOperation',
    'EncodeOperation',
    'ConcatOperation',
    'ConcatWithReencodeOperation',
    'TrimOperation',
    'SplitPartsOperation',
]

