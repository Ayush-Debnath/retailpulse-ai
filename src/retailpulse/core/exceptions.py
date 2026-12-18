"""Application-specific exceptions for RetailPulse AI."""

from typing import ClassVar


class RetailPulseError(Exception):
    """Base exception for all RetailPulse application errors."""

    error_code: ClassVar[str] = "RP-GEN-000"
    retryable: ClassVar[bool] = False

    default_message: ClassVar[str] = "An unexpected application error occurred."

    def __init__(
        self,
        message: str | None = None,
    ) -> None:
        """Initialize an application exception."""

        if message is not None and not isinstance(message, str):
            raise TypeError("Error message must be a string.")

        self.message = message or self.default_message

        super().__init__(self.message)

    def __str__(self) -> str:
        """Return a readable error representation."""

        return f"[{self.error_code}] {self.message}"

    def to_dict(self) -> dict[str, str | bool]:
        """Return internal structured error information."""

        return {
            "error_code": self.error_code,
            "error_type": type(self).__name__,
            "message": self.message,
            "retryable": self.retryable,
        }

    def to_public_dict(self) -> dict[str, str]:
        """Return approved error information for external consumers."""

        return {
            "error_code": self.error_code,
            "message": self.default_message,
        }


# ============================================================
# Configuration exceptions
# ============================================================


class ConfigurationError(RetailPulseError):
    """Raised when application configuration is invalid."""

    error_code = "RP-CFG-001"

    default_message = "Application configuration is invalid."


# ============================================================
# Data exceptions
# ============================================================


class DataError(RetailPulseError):
    """Base exception for data-related failures."""

    error_code = "RP-DAT-000"

    default_message = "A data processing error occurred."


class DataIngestionError(DataError):
    """Base exception for data ingestion failures."""

    error_code = "RP-ING-000"

    default_message = "Data ingestion failed."


class DataSourceNotFoundError(DataIngestionError):
    """Raised when a required data source is unavailable."""

    error_code = "RP-ING-001"

    default_message = "A required data source was not found."


class DataSourceConnectionError(DataIngestionError):
    """Raised for transient external source connectivity failures."""

    error_code = "RP-ING-002"
    retryable = True

    default_message = "The data source is temporarily unavailable."


class DataValidationError(DataError):
    """Base exception for data validation failures."""

    error_code = "RP-VAL-000"

    default_message = "Data validation failed."


class SchemaValidationError(DataValidationError):
    """Raised when incoming data violates the required schema."""

    error_code = "RP-VAL-001"

    default_message = "The incoming data schema is invalid."


class DataQualityError(DataValidationError):
    """Raised when data quality requirements are violated."""

    error_code = "RP-VAL-002"

    default_message = "Data quality requirements were not met."


class DataTransformationError(DataError):
    """Raised when a data transformation fails."""

    error_code = "RP-TRF-001"

    default_message = "Data transformation failed."


# ============================================================
# Database exceptions
# ============================================================


class DatabaseError(RetailPulseError):
    """Base exception for database-related failures."""

    error_code = "RP-DB-000"

    default_message = "A database error occurred."


class DatabaseConnectionError(DatabaseError):
    """Raised for transient database connectivity failures."""

    error_code = "RP-DB-001"
    retryable = True

    default_message = "The database is temporarily unavailable."


class DatabaseQueryError(DatabaseError):
    """Raised when a database query fails."""

    error_code = "RP-DB-002"

    default_message = "A database operation failed."


# ============================================================
# Machine learning exceptions
# ============================================================


class MachineLearningError(RetailPulseError):
    """Base exception for machine learning failures."""

    error_code = "RP-ML-000"

    default_message = "A machine learning operation failed."


class FeatureEngineeringError(MachineLearningError):
    """Raised when feature generation fails."""

    error_code = "RP-ML-001"

    default_message = "Feature engineering failed."


class ModelTrainingError(MachineLearningError):
    """Raised when model training fails."""

    error_code = "RP-ML-002"

    default_message = "Model training failed."


class ModelNotFoundError(MachineLearningError):
    """Raised when a required model artifact cannot be located."""

    error_code = "RP-ML-003"

    default_message = "The requested model is unavailable."


class PredictionError(MachineLearningError):
    """Raised when model inference fails."""

    error_code = "RP-ML-004"

    default_message = "Prediction generation failed."


# ============================================================
# Inventory exceptions
# ============================================================


class InventoryError(RetailPulseError):
    """Base exception for inventory-related failures."""

    error_code = "RP-INV-000"

    default_message = "An inventory operation failed."


class InvalidLeadTimeError(InventoryError):
    """Raised when the configured lead time is invalid."""

    error_code = "RP-INV-001"

    default_message = "The configured lead time is invalid."


class InsufficientInventoryDataError(InventoryError):
    """Raised when required inventory data is insufficient."""

    error_code = "RP-INV-002"

    default_message = "Insufficient inventory data is available."


class InventoryOptimizationError(InventoryError):
    """Raised when inventory optimization fails."""

    error_code = "RP-INV-003"

    default_message = "The inventory optimization failed."
