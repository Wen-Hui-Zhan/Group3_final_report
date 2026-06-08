from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import planetary_computer
import rasterio
import rasterio.warp
from rasterio.enums import Resampling
from rasterio.warp import reproject
import rioxarray  # noqa: F401
import stackstac
import xarray as xr
from pystac_client import Client


ROOT = Path(__file__).resolve().parent
CROPLAND_MASK_PATH = ROOT / "train_model" / "finalproject" / "Chiayi_Cropland_Binary.tif"
OUT_DIR = ROOT / "outputs_danas_chiayi_cropland_mask"

BEFORE_DATE = "2025-06-28"
AFTER_DATE = "2025-07-18"
ANALYSIS_BANDS = ["B02", "B03", "B04", "B08", "SCL"]
CLEAR_SCL_VALUES = [2, 4, 5, 6, 7]
NDVI_THRESHOLD = -0.1
NDWI_THRESHOLD = 0.1


def read_cropland_mask():
    with rasterio.open(CROPLAND_MASK_PATH) as src:
        mask = src.read(1)
        profile = src.profile.copy()
        bounds = src.bounds
        crs = src.crs
        transform = src.transform
        cropland = (mask == 1)
        cropland = np.where(mask == src.nodata, False, cropland)

        nodata = src.nodata

    return cropland, mask, profile, bounds, crs, transform, nodata


def mask_bounds_to_wgs84(bounds, crs):
    min_lon, min_lat, max_lon, max_lat = rasterio.warp.transform_bounds(
        crs,
        "EPSG:4326",
        bounds.left,
        bounds.bottom,
        bounds.right,
        bounds.top,
        densify_pts=21,
    )
    return [min_lon, min_lat, max_lon, max_lat]


def tile_code(item):
    for part in item.id.split("_"):
        if part.startswith("T") and len(part) == 6:
            return part[1:]
    return item.properties.get("s2:mgrs_tile", "unknown")


def search_items_for_date(catalog, date, bbox_wgs84):
    next_day = (pd.Timestamp(date) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    search = catalog.search(
        collections=["sentinel-2-l2a"],
        bbox=bbox_wgs84,
        datetime=f"{date}/{next_day}",
        query={"eo:cloud_cover": {"lt": 85}},
        limit=20,
        max_items=40,
    )
    items = list(search.items())
    unique = {item.id: item for item in items}
    items = sorted(unique.values(), key=lambda item: item.id)
    if not items:
        raise ValueError(f"{date} 找不到 Sentinel-2 L2A 影像")
    print(f"{date}: {len(items)} items")
    for item in items:
        print(f"  {tile_code(item)} | cloud={item.properties.get('eo:cloud_cover'):.2f}% | {item.id}")
    return items


def load_sentinel_mosaic(items, bounds, crs, resolution=20):
    data = stackstac.stack(
        items,
        assets=ANALYSIS_BANDS,
        bounds=(bounds.left, bounds.bottom, bounds.right, bounds.top),
        epsg=int(crs.to_epsg()),
        resolution=resolution,
        chunksize=2048,
    )
    if data.sizes.get("time", 1) > 1:
        data = data.median(dim="time", skipna=True)
    else:
        data = data.squeeze("time", drop=True)
    return data


def data_grid_transform(data):
    x = data.x.values
    y = data.y.values
    x_res = abs(float(x[1] - x[0]))
    y_res = abs(float(y[1] - y[0]))
    left = float(np.min(x) - x_res / 2)
    top = float(np.max(y) + y_res / 2)
    return rasterio.transform.from_origin(left, top, x_res, y_res)


def cropland_mask_like_data(data, source_mask, source_transform, source_crs, source_nodata):
    dst = np.zeros((data.sizes["y"], data.sizes["x"]), dtype="uint8")
    reproject(
        source=source_mask,
        destination=dst,
        src_transform=source_transform,
        src_crs=source_crs,
        src_nodata=source_nodata,
        dst_transform=data_grid_transform(data),
        dst_crs=source_crs,
        dst_nodata=0,
        resampling=Resampling.nearest,
    )
    return dst == 1


def apply_scl_and_cropland_mask(data, cropland_mask):
    scl = data.sel(band="SCL")
    clear = scl.isin(CLEAR_SCL_VALUES)
    cropland_da = xr.DataArray(
        cropland_mask,
        coords={"y": data.y, "x": data.x},
        dims=("y", "x"),
        name="cropland_mask",
    )
    return data.where(clear & cropland_da), cropland_da


def scale_reflectance(data):
    scaled = data.copy()
    for band in ["B02", "B03", "B04", "B08"]:
        scaled.loc[dict(band=band)] = scaled.sel(band=band) / 10000.0
    return scaled


def calculate_indices(data):
    green = data.sel(band="B03")
    red = data.sel(band="B04")
    nir = data.sel(band="B08")
    ndvi = ((nir - red) / (nir + red)).rename("NDVI")
    ndwi = ((green - nir) / (green + nir)).rename("NDWI")
    return ndvi, ndwi


def valid_ratio(data, cropland_da, band="B08"):
    arr = data.sel(band=band).values
    total = int(np.sum(cropland_da.values))
    valid = int(np.isfinite(arr).sum())
    return valid, total, valid / total * 100


def print_stats(da, name):
    values = da.values
    values = values[np.isfinite(values)]
    print(f"\n{name}")
    print("-" * 40)
    if values.size == 0:
        print("no valid pixels")
        return
    print("min :", float(np.nanmin(values)))
    print("max :", float(np.nanmax(values)))
    print("mean:", float(np.nanmean(values)))
    print("std :", float(np.nanstd(values)))


def write_geotiff(da, filename, crs):
    out = OUT_DIR / filename
    da.rio.write_crs(crs, inplace=False).rio.to_raster(out)
    print("Saved:", out)


def make_rgb(data, stretch_max=0.3):
    red = data.sel(band="B04")
    green = data.sel(band="B03")
    blue = data.sel(band="B02")
    rgb = xr.concat([red, green, blue], dim="rgb").transpose("y", "x", "rgb")
    values = np.clip(rgb.values, 0, stretch_max) / stretch_max
    return np.nan_to_num(values, nan=0.0)


def save_quicklooks(before_scaled, after_scaled, ndvi_diff, ndwi_diff, possible_affected):
    rgb_before = make_rgb(before_scaled)
    rgb_after = make_rgb(after_scaled)

    fig, axes = plt.subplots(1, 4, figsize=(20, 5))
    axes[0].imshow(rgb_before)
    axes[0].set_title(f"Before RGB {BEFORE_DATE}")
    axes[0].axis("off")
    axes[1].imshow(rgb_after)
    axes[1].set_title(f"After RGB {AFTER_DATE}")
    axes[1].axis("off")
    ndvi_diff.plot(ax=axes[2], cmap="RdBu", vmin=-0.5, vmax=0.5, add_colorbar=True)
    axes[2].set_title("NDVI Difference")
    ndwi_diff.plot(ax=axes[3], cmap="RdBu", vmin=-0.5, vmax=0.5, add_colorbar=True)
    axes[3].set_title("NDWI Difference")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "quicklook_rgb_ndvi_ndwi_difference.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 7))
    possible_affected.plot(ax=ax, cmap="Blues", add_colorbar=False)
    ax.set_title("Possible Affected Cropland Mask")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "quicklook_possible_affected.png", dpi=180)
    plt.close(fig)


def main():
    OUT_DIR.mkdir(exist_ok=True)

    cropland, source_mask, profile, bounds, crs, source_transform, source_nodata = read_cropland_mask()
    bbox_wgs84 = mask_bounds_to_wgs84(bounds, crs)

    print("Cropland mask:", CROPLAND_MASK_PATH)
    print("Mask CRS:", crs)
    print("Mask shape:", profile["height"], profile["width"])
    print("Mask bounds:", bounds)
    print("WGS84 bbox:", bbox_wgs84)
    print("Cropland pixels:", int(cropland.sum()))

    catalog = Client.open(
        "https://planetarycomputer.microsoft.com/api/stac/v1",
        modifier=planetary_computer.sign_inplace,
    )

    before_items = search_items_for_date(catalog, BEFORE_DATE, bbox_wgs84)
    after_items = search_items_for_date(catalog, AFTER_DATE, bbox_wgs84)

    print("\nLoading Sentinel-2 mosaics...")
    before_data = load_sentinel_mosaic(before_items, bounds, crs, resolution=20)
    after_data = load_sentinel_mosaic(after_items, bounds, crs, resolution=20)

    print("Applying SCL cloud mask + cropland binary mask...")
    cropland_on_sentinel_grid = cropland_mask_like_data(
        before_data, source_mask, source_transform, crs, source_nodata
    )
    before_masked, cropland_da = apply_scl_and_cropland_mask(before_data, cropland_on_sentinel_grid)
    after_masked, _ = apply_scl_and_cropland_mask(after_data, cropland_on_sentinel_grid)

    before_scaled = scale_reflectance(before_masked)
    after_scaled = scale_reflectance(after_masked)

    for label, data in [("Before", before_scaled), ("After", after_scaled)]:
        valid, total, ratio = valid_ratio(data, cropland_da)
        print(f"{label} B08 valid pixels: {valid:,} / {total:,} ({ratio:.2f}%)")

    ndvi_before, ndwi_before = calculate_indices(before_scaled)
    ndvi_after, ndwi_after = calculate_indices(after_scaled)
    ndvi_diff = (ndvi_after - ndvi_before).rename("NDVI_Difference")
    ndwi_diff = (ndwi_after - ndwi_before).rename("NDWI_Difference")

    possible_affected = ((ndvi_diff < NDVI_THRESHOLD) & (ndwi_diff > NDWI_THRESHOLD)).rename(
        "Possible_Affected_Area"
    )

    for da, name in [
        (ndvi_before, "NDVI Before"),
        (ndvi_after, "NDVI After"),
        (ndvi_diff, "NDVI Difference"),
        (ndwi_before, "NDWI Before"),
        (ndwi_after, "NDWI After"),
        (ndwi_diff, "NDWI Difference"),
    ]:
        print_stats(da, name)

    valid = np.isfinite(ndvi_diff.values) & np.isfinite(ndwi_diff.values)
    affected = possible_affected.values & valid
    affected_pixels = int(affected.sum())
    valid_pixels = int(valid.sum())
    affected_ratio = affected_pixels / valid_pixels * 100 if valid_pixels else np.nan
    print("\nPossible affected cropland")
    print("-" * 40)
    print(f"condition: NDVI diff < {NDVI_THRESHOLD}, NDWI diff > {NDWI_THRESHOLD}")
    print("affected pixels:", f"{affected_pixels:,}")
    print("valid pixels:", f"{valid_pixels:,}")
    print("affected ratio:", f"{affected_ratio:.2f}%")

    write_geotiff(ndvi_before, "ndvi_before.tif", crs)
    write_geotiff(ndvi_after, "ndvi_after.tif", crs)
    write_geotiff(ndvi_diff, "ndvi_difference.tif", crs)
    write_geotiff(ndwi_before, "ndwi_before.tif", crs)
    write_geotiff(ndwi_after, "ndwi_after.tif", crs)
    write_geotiff(ndwi_diff, "ndwi_difference.tif", crs)
    write_geotiff(possible_affected.astype("uint8"), "possible_affected_mask.tif", crs)

    summary = pd.DataFrame(
        [
            {
                "before_date": BEFORE_DATE,
                "after_date": AFTER_DATE,
                "mask": str(CROPLAND_MASK_PATH),
                "mask_crs": str(crs),
                "cropland_pixels": int(cropland.sum()),
                "valid_pixels": valid_pixels,
                "affected_pixels": affected_pixels,
                "affected_ratio_percent": affected_ratio,
            }
        ]
    )
    summary.to_csv(OUT_DIR / "run_summary.csv", index=False, encoding="utf-8-sig")
    save_quicklooks(before_scaled, after_scaled, ndvi_diff, ndwi_diff, possible_affected)
    print("\nSaved outputs to:", OUT_DIR)


if __name__ == "__main__":
    main()
