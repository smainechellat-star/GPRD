"""
GPRD - Application-specific exceptions.
"""


class GPRDException(Exception):
    """Base exception for all GPRD application errors."""


class ConfigurationError(GPRDException):
    """Raised when application configuration is invalid."""


class DatabaseError(GPRDException):
    """Raised when a database operation fails."""


class DatabaseInitializationError(DatabaseError):
    """Raised when database initialization fails."""


class ProjectNotFoundError(GPRDException):
    """Raised when a requested geological project does not exist."""


class SampleNotFoundError(GPRDException):
    """Raised when a requested geological sample does not exist."""


class ValidationError(GPRDException):
    """Raised when application data fails validation."""


class ImageProcessingError(GPRDException):
    """Raised when an image-processing operation fails."""


class ReferenceImportError(GPRDException):
    """Raised when importing a geological reference fails."""