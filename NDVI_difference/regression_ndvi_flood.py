from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject
from scipy import stats
import statsmodels.api as sm


ROOT = Path(__file__).resolve().parent
NDVI_DIFF_PATH = ROOT / "outputs_danas_chiayi_cropland_mask" / "ndvi_difference.tif"
FLOOD_DIR = ROOT / "flood_100m"
OUT_DIR = ROOT / "outputs_ndvi_flood_regression_cropland_mask_100m"


def read_flood(path):
    with rasterio.open(path) as src:
        arr = src.read(1).astype("float64")
        if src.nodata is not None:
            arr[arr == src.nodata] = np.nan
        profile = src.profile.copy()
        transform = src.transform
        crs = src.crs
    return arr, profile, transform, crs


def reproject_ndvi_to_flood_grid(flood_profile, flood_transform, flood_crs):
    with rasterio.open(NDVI_DIFF_PATH) as src:
        ndvi = src.read(1).astype("float64")
        destination = np.full(
            (flood_profile["height"], flood_profile["width"]),
            np.nan,
            dtype="float64",
        )
        reproject(
            source=ndvi,
            destination=destination,
            src_transform=src.transform,
            src_crs=src.crs,
            src_nodata=np.nan,
            dst_transform=flood_transform,
            dst_crs=flood_crs,
            dst_nodata=np.nan,
            resampling=Resampling.average,
        )
    return destination


def fit_ols(df, x_col, y_col="flood_depth_m"):
    x = sm.add_constant(df[x_col].to_numpy())
    y = df[y_col].to_numpy()
    model = sm.OLS(y, x).fit()
    pearson_r, pearson_p = stats.pearsonr(df[x_col], df[y_col])
    spearman_r, spearman_p = stats.spearmanr(df[x_col], df[y_col])
    return {
        "x": x_col,
        "n": len(df),
        "intercept": model.params[0],
        "slope": model.params[1],
        "r2": model.rsquared,
        "p_value": model.pvalues[1],
        "pearson_r": pearson_r,
        "pearson_p": pearson_p,
        "spearman_r": spearman_r,
        "spearman_p": spearman_p,
    }, model


def plot_scatter(df, model, x_col, y_col, title, out_path):
    fig, ax = plt.subplots(figsize=(7, 5))
    if len(df) > 8000:
        plot_df = df.sample(8000, random_state=42)
    else:
        plot_df = df

    ax.scatter(plot_df[x_col], plot_df[y_col], s=8, alpha=0.25, edgecolors="none")

    x_line = np.linspace(df[x_col].min(), df[x_col].max(), 200)
    y_line = model.params[0] + model.params[1] * x_line
    ax.plot(x_line, y_line, color="crimson", linewidth=2)

    text = (
        f"R² = {model.rsquared:.4f}\n"
        f"Slope = {model.params[1]:.4f}"
    )
    ax.text(
        0.03,
        0.97,
        text,
        transform=ax.transAxes,
        va="top",
        ha="left",
        bbox={"boxstyle": "round,pad=0.35", "facecolor": "white", "edgecolor": "0.7", "alpha": 0.9},
    )

    ax.set_title(title)
    ax.set_xlabel(x_col)
    ax.set_ylabel(y_col)
    ax.grid(True, alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_path, dpi=180)
    plt.close(fig)


def main():
    OUT_DIR.mkdir(exist_ok=True)

    flood_paths = sorted(FLOOD_DIR.glob("*/inundation_surface.tif"))
    if not flood_paths:
        raise FileNotFoundError(f"找不到淹水 raster：{FLOOD_DIR}")

    first_flood, profile, transform, crs = read_flood(flood_paths[0])
    ndvi_diff_500m = reproject_ndvi_to_flood_grid(profile, transform, crs)

    rows = []
    flood_stack = []

    for flood_path in flood_paths:
        date = flood_path.parent.name
        flood, _, _, _ = read_flood(flood_path)
        flood_depth = np.where(flood > 0, flood, 0.0)
        flood_stack.append(flood_depth)

        valid = np.isfinite(ndvi_diff_500m) & np.isfinite(flood_depth)
        df = pd.DataFrame(
            {
                "date": date,
                "ndvi_difference": ndvi_diff_500m[valid],
                "flood_depth_m": flood_depth[valid],
            }
        )
        df.to_csv(OUT_DIR / f"regression_samples_{date}.csv", index=False, encoding="utf-8-sig")

        x_col = "ndvi_difference"
        result, model = fit_ols(df, x_col)
        result["date"] = date
        result["flood_type"] = "daily"
        rows.append(result)
        plot_scatter(
            df,
            model,
            x_col,
            "flood_depth_m",
            f"{date}: flood depth vs {x_col}",
            OUT_DIR / f"scatter_{date}_{x_col}.png",
        )

    max_flood = np.nanmax(np.stack(flood_stack), axis=0)
    valid = np.isfinite(ndvi_diff_500m) & np.isfinite(max_flood)
    max_df = pd.DataFrame(
        {
            "date": "max_2025-07-05_to_2025-07-08",
            "ndvi_difference": ndvi_diff_500m[valid],
            "flood_depth_m": max_flood[valid],
        }
    )
    max_df.to_csv(OUT_DIR / "regression_samples_max_flood.csv", index=False, encoding="utf-8-sig")

    x_col = "ndvi_difference"
    result, model = fit_ols(max_df, x_col)
    result["date"] = "max_2025-07-05_to_2025-07-08"
    result["flood_type"] = "max"
    rows.append(result)
    plot_scatter(
        max_df,
        model,
        x_col,
        "flood_depth_m",
        f"Max flood depth vs {x_col}",
        OUT_DIR / f"scatter_max_flood_{x_col}.png",
    )

    summary = pd.DataFrame(rows)
    summary = summary[
        [
            "flood_type",
            "date",
            "x",
            "n",
            "intercept",
            "slope",
            "r2",
            "p_value",
            "pearson_r",
            "pearson_p",
            "spearman_r",
            "spearman_p",
        ]
    ]
    summary.to_csv(OUT_DIR / "regression_summary.csv", index=False, encoding="utf-8-sig")

    print(summary.to_string(index=False))
    print(f"\nSaved outputs to: {OUT_DIR}")


if __name__ == "__main__":
    main()
