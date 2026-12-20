import sys

import logfire

from eduzenbot.models import User
from eduzenbot.scripts._csv_import import load_csv

logfire.configure()


def load_users_from_csv(csv_file: str) -> None:
    load_csv(csv_file, User)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python import_data.py <csv_file>")
        sys.exit(1)

    csv_path = sys.argv[1]
    load_users_from_csv(csv_path)
