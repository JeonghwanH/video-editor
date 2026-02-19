"""Pipeline architecture for composable video operations."""

from typing import List, Optional, Union, Any, Dict
from .video import Video
from .settings import Settings


class PipelineResult:
    """Container for pipeline execution results."""
    
    def __init__(
        self,
        output: Any,
        success: bool = True,
        error: Optional[str] = None,
        metadata: Optional[Dict] = None
    ):
        self.output = output
        self.success = success
        self.error = error
        self.metadata = metadata or {}
    
    def __repr__(self) -> str:
        status = "success" if self.success else f"failed: {self.error}"
        return f"PipelineResult({status}, output_type={type(self.output).__name__})"


class Pipeline:
    """
    Pipeline for chaining video operations.
    
    Supports composable operations that can be chained together.
    Each operation takes input and produces output that feeds the next.
    
    Example:
        pipeline = Pipeline()
        pipeline.add(CropOperation(x=0, y=0, width=640, height=480))
        pipeline.add(ExtractFramesOperation())
        result = pipeline.execute(video)
    """
    
    def __init__(self, settings: Optional[Settings] = None):
        self.operations: List["Operation"] = []
        self.settings = settings or Settings.default()
        self._execution_log: List[Dict] = []
    
    def add(self, operation: "Operation") -> "Pipeline":
        """
        Add an operation to the pipeline.
        
        Args:
            operation: Operation to add
        
        Returns:
            Self for method chaining
        """
        self.operations.append(operation)
        return self
    
    def clear(self) -> "Pipeline":
        """Clear all operations from pipeline."""
        self.operations.clear()
        self._execution_log.clear()
        return self
    
    def execute(
        self,
        input_data: Union[Video, str, List[Any]],
        settings: Optional[Settings] = None
    ) -> PipelineResult:
        """
        Execute the pipeline on input data.
        
        Args:
            input_data: Input video, path, or other data
            settings: Override settings for this execution
        
        Returns:
            PipelineResult containing the output
        """
        settings = settings or self.settings
        self._execution_log.clear()
        
        # Convert string path to Video
        if isinstance(input_data, str):
            input_data = Video.load(input_data)
        
        current = input_data
        
        for i, operation in enumerate(self.operations):
            op_name = operation.__class__.__name__
            
            try:
                current = operation.execute(current, settings)
                self._execution_log.append({
                    'operation': op_name,
                    'success': True,
                    'output_type': type(current).__name__
                })
            except Exception as e:
                self._execution_log.append({
                    'operation': op_name,
                    'success': False,
                    'error': str(e)
                })
                return PipelineResult(
                    output=None,
                    success=False,
                    error=f"Operation '{op_name}' failed: {str(e)}",
                    metadata={'execution_log': self._execution_log}
                )
        
        return PipelineResult(
            output=current,
            success=True,
            metadata={'execution_log': self._execution_log}
        )
    
    def get_execution_log(self) -> List[Dict]:
        """Get the execution log from last run."""
        return self._execution_log.copy()
    
    def __len__(self) -> int:
        return len(self.operations)
    
    def __repr__(self) -> str:
        ops = " -> ".join(op.__class__.__name__ for op in self.operations)
        return f"Pipeline({ops or 'empty'})"


# Import Operation here to avoid circular import
from .operations.base import Operation

