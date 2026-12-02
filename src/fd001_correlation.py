import matplotlib.pyplot as plt
import seaborn as sns

import fd001_loader as loader
import fd001_sensors

labels = {
    "altitude": "Altitude",
    "mach_number": "Mach number",
    "throttle_resolver_angle": "Throttle resolver angle",
}
for column, sensor in fd001_sensors.sensors.items():
    labels[column] = sensor["name"]


def correlate_engine(data, engine_id):
    return correlate_cycles(loader.get_engine(data, engine_id))


def correlate_cycles(data):
    # Use one split at a time and leave IDs out of the matrix.
    if data["split"].nunique() != 1:
        raise ValueError("Choose one train or test split for each heatmap.")
    if len(data) < 3:
        raise ValueError("Choose at least three recorded cycles.")
    readings = data[loader.measurement_columns]
    if readings.isna().any().any() or readings.abs().eq(float("inf")).any().any():
        raise ValueError("Correlation needs finite measurements and settings.")
    return readings.corr(method="pearson")


def plot_correlation(matrix, title="Pearson correlation matrix"):
    labeled = matrix.rename(index=labels, columns=labels)
    figure, axes = plt.subplots(figsize=(13, 11), layout="tight")

    # Missing correlations leave the gray background visible.
    axes.set_facecolor("gray")
    sns.heatmap(
        labeled,
        ax=axes,
        cmap="coolwarm",
        vmin=-1,
        vmax=1,
        annot=True,
        fmt=".2f",
        annot_kws={"fontsize": 7},
        square=True,
        cbar_kws={"label": "Pearson correlation", "shrink": 0.8},
    )
    axes.tick_params(labelsize=8, length=0)
    axes.tick_params(axis="x", labelrotation=90)
    axes.set_title(title)
    return figure


if __name__ == "__main__":
    # Make one heatmap per split using every recorded cycle.
    for split, data in loader.load_fd001_splits().items():
        engines = data["engine_id"].nunique()
        title = f"FD001 {split}: Pearson correlation ({engines} engines, {len(data):,} cycles)"
        plot_correlation(correlate_cycles(data), title)
    plt.show()
