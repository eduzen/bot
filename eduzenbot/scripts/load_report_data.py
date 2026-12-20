import sys

import logfire

from eduzenbot.models import Report
from eduzenbot.scripts._csv_import import load_csv

logfire.configure()


def load_reports_from_csv(csv_file: str) -> None:
    load_csv(csv_file, Report)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python import_data.py <csv_file>")
        sys.exit(1)

    csv_path = sys.argv[1]
    load_reports_from_csv(csv_path)
