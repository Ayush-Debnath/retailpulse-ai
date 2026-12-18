"""Validate the RetailPulse AI exception hierarchy."""

import json

from retailpulse.core.exceptions import (
    ConfigurationError,
    DatabaseConnectionError,
    DatabaseError,
    DatabaseQueryError,
    DataError,
    DataQualityError,
    DataSourceConnectionError,
    DataSourceNotFoundError,
    DataValidationError,
    InsufficientInventoryDataError,
    InvalidLeadTimeError,
    InventoryError,
    InventoryOptimizationError,
    MachineLearningError,
    ModelTrainingError,
    RetailPulseError,
    SchemaValidationError,
)


def get_exception_classes(
    parent: type[RetailPulseError],
) -> list[type[RetailPulseError]]:
    """Recursively collect application exception classes."""

    classes = [parent]

    for child in parent.__subclasses__():
        classes.extend(get_exception_classes(child))

    return classes


def check_error_registry() -> None:
    """Verify that registered error codes are unique."""

    exception_classes = get_exception_classes(RetailPulseError)

    error_codes = [exception.error_code for exception in exception_classes]

    if len(error_codes) != len(set(error_codes)):
        raise AssertionError("Duplicate error codes detected.")

    print(f"Registered exceptions: {len(exception_classes)}")
    print(f"Unique error codes: {len(set(error_codes))}")

    for exception in exception_classes:
        print(
            f"{exception.error_code:<15}"
            f"{exception.__name__:<32}"
            f"Retryable: {exception.retryable}"
        )


def check_exception_hierarchy() -> None:
    """Verify application exception inheritance relationships."""

    inheritance_checks = (
        (SchemaValidationError, DataValidationError),
        (SchemaValidationError, DataError),
        (SchemaValidationError, RetailPulseError),
        (SchemaValidationError, Exception),
        (DatabaseConnectionError, DatabaseError),
        (ModelTrainingError, MachineLearningError),
        (InsufficientInventoryDataError, InventoryError),
        (InventoryOptimizationError, InventoryError),
        (InvalidLeadTimeError, InventoryError),
        (InventoryError, RetailPulseError),
    )

    for child_class, parent_class in inheritance_checks:
        if not issubclass(child_class, parent_class):
            raise TypeError(
                f"{child_class.__name__} must inherit from {parent_class.__name__}."
            )

    print("All inheritance checks passed.")


def check_retry_policy() -> None:
    """Verify default retry classifications."""

    retryable_errors = (
        DatabaseConnectionError(),
        DataSourceConnectionError(),
    )

    permanent_errors = (
        ConfigurationError(),
        DataQualityError(),
        DataSourceNotFoundError(),
        DatabaseQueryError(),
        SchemaValidationError(),
    )

    for error in retryable_errors:
        if not error.retryable:
            raise AssertionError(f"{type(error).__name__} should be retryable.")

    for error in permanent_errors:
        if error.retryable:
            raise AssertionError(f"{type(error).__name__} should not be retryable.")

    print("Retry classifications verified.")


def check_error_serialization() -> None:
    """Verify internal and external error representations."""

    error = SchemaValidationError("Required sales columns are missing.")

    internal_error = error.to_dict()
    public_error = error.to_public_dict()

    print("\nInternal representation:")

    print(
        json.dumps(
            internal_error,
            indent=4,
        )
    )

    print("\nPublic representation:")

    print(
        json.dumps(
            public_error,
            indent=4,
        )
    )

    if internal_error["error_code"] != "RP-VAL-001":
        raise AssertionError("Unexpected error code.")

    if public_error["message"] != error.default_message:
        raise AssertionError("Unsafe public error message.")

    if "retryable" in public_error:
        raise AssertionError("Internal retry policy exposed.")

    if "error_type" in public_error:
        raise AssertionError("Internal exception type exposed.")


def check_exception_handling() -> None:
    """Verify that parent exceptions catch child exceptions."""

    try:
        raise SchemaValidationError("Required product identifier is missing.")

    except DataValidationError as error:
        print(f"Parent exception captured: {error}")

    try:
        raise ModelTrainingError("Training dataset contains no valid samples.")

    except RetailPulseError as error:
        print(f"Base exception captured: {error}")


def main() -> None:
    """Execute exception framework validation."""

    print("=" * 65)
    print("RETAILPULSE AI - EXCEPTION FRAMEWORK CHECK")
    print("=" * 65)

    print("\n[TEST 1: ERROR CODE REGISTRY]\n")
    check_error_registry()

    print("\n[TEST 2: EXCEPTION HIERARCHY]\n")
    check_exception_hierarchy()

    print("\n[TEST 3: RETRY POLICY]\n")
    check_retry_policy()

    print("\n[TEST 4: ERROR SERIALIZATION]")
    check_error_serialization()

    print("\n[TEST 5: EXCEPTION HANDLING]\n")
    check_exception_handling()

    print("\n" + "=" * 65)
    print("EXCEPTION FRAMEWORK VALIDATION SUCCESSFUL")
    print("=" * 65)


if __name__ == "__main__":
    main()
