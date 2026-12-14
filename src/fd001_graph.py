from argparse import ArgumentParser

import matplotlib.pyplot as plt

import fd001_loader as loader
import fd001_sensors


def plot_sensor(data, engine_id, reading):
    engine = loader.get_engine(data, engine_id)
    trajectory = loader.get_sensor_readings(engine, reading)
    info = fd001_sensors.sensors[reading]
    split = engine["split"].iat[0]

    # https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.plot.html
    name, unit = info["name"], info["unit"]
    axes = trajectory.plot(
        x="cycle", y=reading, figsize=(9, 4.5), legend=False,
        title=f"{loader.DATASET} {split} engine {engine_id}: {name}",
        xlabel="Operating cycle", ylabel=f"{name} ({unit})",
    )
    axes.figure.tight_layout()
    return axes.figure


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--save", action="store_true", help="Save the engine trajectory image.")
    args = parser.parse_args()
    engine_id = 1
    reading = "lpc_exit_temperature"
    data = loader.load_fd001_split("train")
    figure = plot_sensor(data, engine_id, reading)

    # Save files for sharing only when --save is requested.
    if args.save:
        loader.EXPORT_DIR.mkdir(exist_ok=True)
        filename = loader.EXPORT_DIR / f"train_{loader.DATASET}_engine_{engine_id}_{reading}.png"
        figure.savefig(filename, dpi=150)
        print(f"Saved {filename}")
    plt.show()
