import json
from argparse import ArgumentParser
from numbers import Integral
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
EXPORT_DIR = DATA_DIR / "exports"
DATASET = "FD001"
SPLIT_FILES = {split: f"{split}_{DATASET}.txt" for split in ("train", "test")}
engine_cycle = ["engine_id", "cycle"]

_catalog = json.loads(Path(__file__).with_name("fd001_sensors.json").read_text(encoding="utf-8"))
sensors = {row["column"]: row for row in _catalog["sensors"]}
measurements = _catalog["operating_settings"] + _catalog["sensors"]
measurement_columns = [row["column"] for row in measurements]
columns = engine_cycle + measurement_columns


def _read_numeric_file(filename, kind):
    if not Path(filename).is_file():
        name = "Data" if kind == "data" else kind
        raise ValueError(f"{name} file not found.")
    try:
        return pd.read_csv(filename, sep=r"\s+", header=None, dtype=float)
    except pd.errors.EmptyDataError:
        raise ValueError(f"The {kind} file is empty.") from None


def load_fd001(filename, split=None):
    if split is None:
        splits = {name: key for key, name in SPLIT_FILES.items()}
        split = splits.get(Path(filename).name)
    if split not in SPLIT_FILES:
        raise ValueError("Pass split='train' or split='test' for a renamed file.")

    data = _read_numeric_file(filename, "data")
    if data.shape[1] != len(columns):
        raise ValueError("Each row needs 26 columns.")
    data.columns = columns

    missing = data.isna().sum()
    if missing.any():
        raise ValueError(f"Missing values:\n{missing[missing > 0].to_string()}")
    if data.abs().eq(float("inf")).any(axis=None):
        raise ValueError("The data has infinite values.")
    keys = data[engine_cycle]
    if ((keys < 1) | (keys % 1 != 0)).any(axis=None):
        raise ValueError("Engine IDs and cycles must be positive whole numbers.")
    data[engine_cycle] = keys.astype(int)
    duplicates = data[data.duplicated(engine_cycle, keep=False)]
    if not duplicates.empty:
        counts = duplicates.groupby(engine_cycle).size().reset_index(name="records")
        raise ValueError(f"Duplicate engine/cycle records:\n{counts.to_string(index=False)}")

    data = data.sort_values(engine_cycle, ignore_index=True)
    expected = data.groupby("engine_id").cumcount() + 1
    gaps = data.loc[data["cycle"] != expected, "engine_id"]
    if not gaps.empty:
        raise ValueError(f"Engine {gaps.iloc[0]} has missing cycles.")

    prefix = f"{DATASET}/{split}/engine/"
    cycle_id = prefix + data["engine_id"].astype(str) + "/cycle/" + data["cycle"].astype(str)
    return data.assign(dataset=DATASET, split=split, cycle_id=cycle_id)


def load_fd001_split(split, folder=RAW_DATA_DIR):
    if split not in SPLIT_FILES:
        raise ValueError("Choose the train or test split.")
    return load_fd001(Path(folder) / SPLIT_FILES[split], split)


def load_fd001_splits(folder=RAW_DATA_DIR):
    return {split: load_fd001_split(split, folder) for split in SPLIT_FILES}


def get_engine(data, engine_id):
    if isinstance(engine_id, bool) or not isinstance(engine_id, Integral) or engine_id < 1:
        raise ValueError("Choose a positive whole engine number.")
    if data["split"].nunique() != 1:
        raise ValueError("Select one train or test split before selecting an engine.")
    engine = data[data["engine_id"] == engine_id]
    if engine.empty:
        raise ValueError("Engine not found.")
    return engine.sort_values("cycle", ignore_index=True)


def get_sensor_readings(engine, reading):
    if reading not in sensors:
        raise ValueError("Choose a measurement from fd001_sensors.json.")
    return engine[["cycle", reading]]


def get_observations(data):
    identity = ["dataset", "split", *engine_cycle]
    metadata = ["name", "symbol", "component", "unit"]
    observations = data.melt(
        [*identity, "cycle_id"], list(sensors), var_name="measurement", value_name="value",
    )
    observations["observation_id"] = observations.pop("cycle_id") + "/" + observations["measurement"]
    definitions = pd.DataFrame(_catalog["sensors"]).set_index("column")
    observations = observations.join(definitions, on="measurement", validate="many_to_one")
    output_columns = ["observation_id", *identity, "measurement", *metadata, "value"]
    order = ["split", *engine_cycle, "measurement"]
    return observations[output_columns].sort_values(order, ignore_index=True)


def load_rul(filename, test_data):
    if test_data.empty or not (test_data["split"] == "test").all():
        raise ValueError("Load the test split before loading its RUL answers.")
    engine_ids = sorted(test_data["engine_id"].unique())
    if engine_ids != list(range(1, len(engine_ids) + 1)):
        raise ValueError(f"{DATASET} test engine IDs must run from 1 without gaps.")
    rul = _read_numeric_file(filename, "RUL")
    if rul.shape != (len(engine_ids), 1):
        raise ValueError("Expected one RUL answer for every test engine.")
    remaining = rul.iloc[:, 0]
    if ((remaining < 0) | (remaining % 1 != 0)).any():
        raise ValueError("RUL answers must be non-negative whole numbers.")

    return pd.DataFrame({
        "dataset": DATASET,
        "split": "test",
        "engine_id": engine_ids,
        "last_cycle": test_data.groupby("engine_id")["cycle"].max().to_numpy(),
        "remaining_cycles": remaining.astype(int),
    })


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--save", action="store_true", help="Save the selected engine and observation CSVs.")
    args = parser.parse_args()
    engine_id = 100
    data = load_fd001_split("train")
    engine = get_engine(data, engine_id)

    print(f"Loaded {len(data)} records from {data['engine_id'].nunique()} engines.")
    print("Data checks passed.")
    print(f"Engine {engine_id}: {len(engine)} cycles.")
    print(engine[["engine_id", "cycle", "lpc_exit_temperature"]].head())
    observations = get_observations(engine)
    lpc_readings = observations[observations["symbol"] == "T24"]
    print(f"LPC-exit temperature ID: {lpc_readings['observation_id'].iloc[0]}")

    if args.save:
        EXPORT_DIR.mkdir(exist_ok=True)
        filename = f"train_{DATASET}_engine_{engine_id}"
        engine.to_csv(EXPORT_DIR / f"{filename}.csv", index=False)
        observations.to_csv(EXPORT_DIR / f"{filename}_observations.csv", index=False)
        print(f"Saved engine and observation CSVs in {EXPORT_DIR}")
