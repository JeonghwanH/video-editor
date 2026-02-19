"""Base Operation class for pipeline operations."""

from abc import ABC, abstractmethod
from typing import Any, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from ..settings import Settings


class Operation(ABC):
    """
    Abstract base class for all video operations.
    
    All operations must implement the execute method which takes
    input data and settings, and returns transformed output.
    """
    
    def __init__(self, **kwargs):
        """Initialize operation with parameters."""
        self.params = kwargs
    
    @abstractmethod
    def execute(self, input_data: Any, settings: "Settings") -> Any:
        """
        Execute the operation on input data.
        
        Args:
            input_data: Input data (Video, frames, etc.)
            settings: Global settings
        
        Returns:
            Transformed output data
        """
        pass
    
    def validate(self, input_data: Any) -> bool:
        """
        Validate input data before execution.
        
        Override in subclasses for specific validation.
        
        Args:
            input_data: Input to validate
        
        Returns:
            True if valid
        
        Raises:
            ValueError if invalid
        """
        return True
    
    def __repr__(self) -> str:
        params_str = ", ".join(f"{k}={v}" for k, v in self.params.items())
        return f"{self.__class__.__name__}({params_str})"

