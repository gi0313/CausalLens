from argparse import ArgumentParser

import matplotlib.pyplot as plt

import fd001_loader as loader
import fd001_sensors


def plot_sensor(data, engine_id, reading):
    info = fd001_sensors.sensors.get(reading)
    if info is None:
        raise ValueError("Choose a measurement from fd001_sensors.py.")
    engine = loader.get_engine(data, engine_id)
    split = engine.iloc[0]["split"]

    # Use the shared names and units to label the graph.
    axes = engine.plot(
        x="cycle", y=reading, figsize=(9, 4.5), legend=False,
        title=f"FD001 {split} engine {engine_id}: {info['name']}",
        xlabel="Operating cycle", ylabel=f"{info['name']} ({info['unit']})",
    )
    figure = axes.get_figure()
    figure.tight_layout()
    return figure


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--save", action="store_true", help="Save the engine trajectory image.")
    args = parser.parse_args()
    engine_id = 1
    reading = "lpc_exit_temperature"
    data = loader.load_fd001(loader.RAW_DATA_DIR / "train_FD001.txt")
    figure = plot_sensor(data, engine_id, reading)

    # Save files for sharing only when --save is requested.
    if args.save:
        output = loader.DATA_DIR / "exports"
        output.mkdir(exist_ok=True)
        filename = output / f"train_FD001_engine_{engine_id}_{reading}.png"
        figure.savefig(filename, dpi=150)
        print(f"Saved {filename}")
    plt.show()
