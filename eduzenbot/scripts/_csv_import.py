import csv

import logfire
from peewee import IntegrityError

from eduzenbot.models import BaseModel, db


def load_csv(csv_file: str, model: type[BaseModel]) -> None:
    with open(csv_file, encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
        logfire.info(f"Loaded {len(rows)} rows from {csv_file}")

    with db.atomic():
        for row in rows:
            record = {**row, "id": int(row["id"])}
            try:
                model.insert(**record).on_conflict_ignore().execute()
            except IntegrityError as e:
                logfire.error(f"Error inserting user {record}: {e}")

    logfire.info("Data import complete.")
