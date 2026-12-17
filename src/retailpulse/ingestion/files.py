"""File inspection utilities for retail data ingestion."""

import csv
from pathlib import Path

from retailpulse.core.exceptions import (
    DataIngestionError,
    DataSourceNotFoundError,
    SchemaValidationError,
)


def read_csv_header(file_path: Path) -> list[str]:
    """Read and validate the header of a UTF-8 CSV file."""

    file_path = Path(file_path)

    try:
        with file_path.open(
            mode="r",
            encoding="utf-8-sig",
            newline="",
        ) as file:
            reader = csv.reader(
                file,
                strict=True,
            )

            header = next(reader)

    except FileNotFoundError as error:
        raise DataSourceNotFoundError(
            "The requested CSV source file was not found."
        ) from error

    except PermissionError as error:
        raise DataIngestionError(
            "Permission denied while accessing the CSV file."
        ) from error

    except IsADirectoryError as error:
        raise DataIngestionError("The supplied source path is a directory.") from error

    except StopIteration as error:
        raise SchemaValidationError("The CSV file is empty.") from error

    except UnicodeDecodeError as error:
        raise DataIngestionError(
            "The CSV file does not use a supported encoding."
        ) from error

    except csv.Error as error:
        raise DataIngestionError("The CSV header could not be parsed.") from error

    except OSError as error:
        raise DataIngestionError(
            "An operating system error occurred during ingestion."
        ) from error

    cleaned_header = [column.strip() for column in header]

    if not cleaned_header or any(not column for column in cleaned_header):
        raise SchemaValidationError("The CSV contains empty column names.")

    if len(cleaned_header) != len(set(cleaned_header)):
        raise SchemaValidationError("The CSV contains duplicate column names.")

    return cleaned_header
