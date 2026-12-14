import json
from pathlib import Path


def _by_column(rows):
    # Use the JSON list order to match the raw FD001 columns.
    records = {}
    for row in rows:
        info = row.copy()
        column = info.pop("column")
        records[column] = info
    return records


_catalog = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8"))
operating_settings = _by_column(_catalog["operating_settings"])
sensors = _by_column(_catalog["sensors"])
measurements = operating_settings | sensors
