from argparse import ArgumentParser
from numbers import Integral
from pathlib import Path

import pandas as pd

import fd001_sensors

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
engine_cycle = ["engine_id", "cycle"]

# Keep columns in raw file order and leave operating settings on their stored scales.
measurement_columns = [
    "altitude", "mach_number", "throttle_resolver_angle", *fd001_sensors.sensors,
]
columns = engine_cycle + measurement_columns


def _read_numeric_file(filename, kind):
    # FD001 files have space-separated numbers and no header.
    if not Path(filename).is_file():
        name = "Data" if kind == "data" else kind
        raise ValueError(f"{name} file not found.")
    try:
        return pd.read_csv(filename, sep=r"\s+", header=None, dtype=float)
    except pd.errors.EmptyDataError:
        raise ValueError(f"The {kind} file is empty.") from None


def load_fd001(filename, split=None):
    # Standard filenames tell us which split this engine belongs to.
    if split is None:
        splits = {"train_FD001.txt": "train", "test_FD001.txt": "test"}
        split = splits.get(Path(filename).name)
    if split not in ["train", "test"]:
        raise ValueError("Pass split='train' or split='test' for a renamed file.")

    data = _read_numeric_file(filename, "data")
    if data.shape[1] != len(columns):
        raise ValueError("Each row needs 26 columns.")
    data.columns = columns

    # Pandas identifies the columns with missing values.
    missing = data.isna().sum()
    if missing.any():
        raise ValueError(f"Missing values:\n{missing[missing > 0].to_string()}")
    if data.abs().eq(float("inf")).any().any():
        raise ValueError("The data has infinite values.")
    # Engine IDs and cycles must be positive whole numbers.
    for column in engine_cycle:
        if (data[column] < 1).any() or (data[column] % 1 != 0).any():
            raise ValueError("Engine IDs and cycles must be positive whole numbers.")
        data[column] = data[column].astype(int)
    # Each engine should have only one record for each cycle.
    duplicates = data[data.duplicated(engine_cycle, keep=False)]
    if not duplicates.empty:
        counts = (
            duplicates.groupby(engine_cycle)
            .size()
            .reset_index(name="records")
        )
        raise ValueError(
            f"Duplicate engine/cycle records:\n{counts.to_string(index=False)}"
        )

    # Put cycles in order and check for missing cycle numbers.
    data = data.sort_values(engine_cycle, ignore_index=True)
    expected = data.groupby("engine_id").cumcount() + 1
    gaps = data.loc[data["cycle"] != expected, "engine_id"]
    if not gaps.empty:
        raise ValueError(f"Engine {gaps.iloc[0]} has missing cycles.")

    # Keep the 26 numeric columns first. IDs and cycles are whole numbers.
    # Add dataset, split, and cycle_id as text after those columns.
    data["dataset"] = "FD001"
    data["split"] = split
    data["cycle_id"] = (
        f"FD001/{split}/engine/"
        + data["engine_id"].astype(str)
        + "/cycle/"
        + data["cycle"].astype(str)
    )
    return data


def load_fd001_splits(folder=RAW_DATA_DIR):
    # Read each file once and keep the two sets of engines separate.
    folder = Path(folder)
    return {
        "train": load_fd001(folder / "train_FD001.txt"),
        "test": load_fd001(folder / "test_FD001.txt"),
    }


def get_engine(data, engine_id):
    # Select one engine from the data that was already loaded.
    if (
        isinstance(engine_id, bool)
        or not isinstance(engine_id, Integral)
        or engine_id < 1
    ):
        raise ValueError("Choose a positive whole engine number.")
    if data["split"].nunique() != 1:
        raise ValueError("Select one train or test split before selecting an engine.")
    engine = data[data["engine_id"] == engine_id]
    if engine.empty:
        raise ValueError("Engine not found.")
    return engine.sort_values("cycle", ignore_index=True)


def get_observations(data):
    # Melt changes the wide table into one row per measurement.
    observations = data.melt(
        id_vars=["dataset", "split", "engine_id", "cycle", "cycle_id"],
        value_vars=list(fd001_sensors.sensors),
        var_name="measurement",
        value_name="value",
    )
    # Join the shared names, components, and units onto each reading.
    definitions = pd.DataFrame.from_dict(fd001_sensors.sensors, orient="index")
    observations = observations.join(
        definitions, on="measurement", validate="many_to_one"
    )
    observations["observation_id"] = (
        observations["cycle_id"] + "/" + observations["measurement"]
    )
    observations = observations.sort_values(
        ["split", "engine_id", "cycle", "measurement"], ignore_index=True
    )
    return observations[
        [
            "observation_id",
            "dataset",
            "split",
            "engine_id",
            "cycle",
            "measurement",
            "name",
            "symbol",
            "component",
            "unit",
            "value",
        ]
    ]


def load_rul(filename, test_data):
    # RUL line 1 belongs to test engine 1 at its last recorded cycle.
    if test_data.empty or not (test_data["split"] == "test").all():
        raise ValueError("Load the test split before loading its RUL answers.")
    engine_ids = sorted(test_data["engine_id"].unique())
    for number, engine_id in enumerate(engine_ids, start=1):
        if engine_id != number:
            raise ValueError("FD001 test engine IDs must run from 1 without gaps.")
    rul = _read_numeric_file(filename, "RUL")
    if len(rul.columns) != 1 or len(rul) != len(engine_ids):
        raise ValueError("Expected one RUL answer for every test engine.")
    remaining = rul.iloc[:, 0]
    if (
        remaining.isna().any()
        or remaining.isin([float("inf"), float("-inf")]).any()
        or (remaining < 0).any()
        or (remaining % 1 != 0).any()
    ):
        raise ValueError("RUL answers must be non-negative whole numbers.")

    # Match each answer to its engine and final recorded cycle.
    last_cycle = test_data.groupby("engine_id")["cycle"].max()
    return pd.DataFrame({
        "dataset": "FD001",
        "split": "test",
        "engine_id": engine_ids,
        "last_cycle": last_cycle.to_numpy(),
        "remaining_cycles": remaining.astype(int),
    })


# Load a sample engine when this file is run directly.
if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--save", action="store_true", help="Save the selected engine and observation CSVs.")
    args = parser.parse_args()
    engine_id = 100
    data = load_fd001(RAW_DATA_DIR / "train_FD001.txt")
    engine = get_engine(data, engine_id)

    # Show a short summary and the first five readings.
    print(f"Loaded {len(data)} records from {data['engine_id'].nunique()} engines.")
    print("Data checks passed.")
    print(f"Engine {engine_id}: {len(engine)} cycles.")
    print(engine[["engine_id", "cycle", "lpc_exit_temperature"]].head())
    observations = get_observations(engine)
    example = observations[observations["measurement"] == "lpc_exit_temperature"].iloc[
        0
    ]
    print(f"LPC-exit temperature ID: {example['observation_id']}")

    # Save files for sharing only when --save is requested.
    if args.save:
        output = DATA_DIR / "exports"
        output.mkdir(exist_ok=True)
        filename = f"train_FD001_engine_{engine_id}"
        engine.to_csv(output / f"{filename}.csv", index=False)
        observations.to_csv(output / f"{filename}_observations.csv", index=False)
        print(f"Saved engine and observation CSVs in {output}")
