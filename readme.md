# NDVI Difference 與淹水深度迴歸分析報告

## 1. 研究目的

本研究以 2025 年颱風丹娜絲（Danas）影響嘉義地區之事件為案例，分析颱風前後農地植被狀態變化與淹水深度之關係。研究重點為計算 Sentinel-2 影像之 NDVI difference，並與淹水資料進行線性迴歸分析，以探討 NDVI difference 是否能反映淹水程度。由於 NDVI difference 定義為颱風後影像減去颱風前影像，數值越低代表植被指標下降越明顯，因此若淹水對農地植被造成影響，理論上可能呈現 NDVI difference 越低、淹水深度越高的負相關趨勢。

## 2. 使用資料

本研究使用 Sentinel-2 L2A 衛星影像、嘉義地區耕地二元遮罩，以及 2025 年 7 月 5 日至 7 月 8 日之淹水深度資料。

### 2.1 Sentinel-2 影像

颱風前影像日期為 2025 年 6 月 28 日，颱風後影像日期為 2025 年 7 月 18 日。兩期影像皆使用 Sentinel-2 L2A 資料，並以涵蓋嘉義地區的 4 個 MGRS tiles 進行 mosaic：

| 時期 | 日期 | 使用 tiles |
|---|---|---|
| Before | 2025-06-28 | 50QRL、50QRM、51QTF、51QTG |
| After | 2025-07-18 | 50QRL、50QRM、51QTF、51QTG |

使用波段包含 B02、B03、B04、B08 與 SCL。其中 B04 與 B08 用於計算 NDVI，B03 與 B08 用於計算 NDWI，SCL 用於雲遮罩。

### 2.2 Cropland Mask

本次分析改用以下二元耕地遮罩作為研究範圍：

```text
D:\ntu\114-2遙測與空間\final_project\train_model\finalproject\Chiayi_Cropland_Binary.tif
```

該遮罩為 20 公尺解析度，座標系統為 EPSG:32651，像元值為 1 的區域代表 cropland，像元值為 0 的區域則不納入分析。遮罩基本資訊如下：

| 項目 | 內容 |
|---|---:|
| CRS | EPSG:32651 |
| 解析度 | 20 m |
| 原始 mask 大小 | 2441 × 3365 |
| Cropland pixels | 1,376,585 |
| Nodata | 255 |

Sentinel-2 影像在正式分析時同樣處理為 EPSG:32651、20 公尺解析度，並將 cropland mask 對齊到 Sentinel-2 輸出的格網後套用。

### 2.3 淹水資料

淹水資料位於 `flood` 資料夾，使用 2025 年 7 月 5 日至 7 月 8 日每日的 `inundation_surface.tif`。淹水 raster 之座標系統為 EPSG:3826，解析度為 500 公尺。每日資料之外，本研究亦計算 2025 年 7 月 5 日至 7 月 8 日期間的最大淹水深度，作為事件期間最大淹水狀況。

| 日期 | 資料 |
|---|---|
| 2025-07-05 | `flood/2025-07-05/inundation_surface.tif` |
| 2025-07-06 | `flood/2025-07-06/inundation_surface.tif` |
| 2025-07-07 | `flood/2025-07-07/inundation_surface.tif` |
| 2025-07-08 | `flood/2025-07-08/inundation_surface.tif` |
| Max flood | 2025-07-05 至 2025-07-08 每格最大值 |

## 3. 影像處理與指標計算方法

首先，將颱風前後 Sentinel-2 影像讀取為 20 公尺解析度，並以 4 個 tiles 組成嘉義地區 mosaic。接著使用 Sentinel-2 的 SCL 波段進行雲遮罩，保留 SCL 值為 2、4、5、6、7 的像元，排除無資料、雲影、中高機率雲、卷雲與雪冰等像元。完成雲遮罩後，再套用 `Chiayi_Cropland_Binary.tif`，僅保留 cropland 區域。

NDVI 與 NDWI 計算公式如下：

```text
NDVI = (NIR - Red) / (NIR + Red)
NDWI = (Green - NIR) / (Green + NIR)
```

其中 Sentinel-2 的 NIR 使用 B08，Red 使用 B04，Green 使用 B03。Difference 的定義為：

```text
NDVI Difference = NDVI After - NDVI Before
NDWI Difference = NDWI After - NDWI Before
```

因此，NDVI difference 為負值時，代表颱風後 NDVI 較颱風前下降；數值越低，代表植被指標下降越明顯。

## 4. Cropland Mask 後之 NDVI/NDWI 成果

套用 cropland mask 與 SCL 雲遮罩後，before 與 after 影像之有效像元比例分別如下：

| 時期 | 有效像元數 | Cropland mask 像元數 | 有效比例 |
|---|---:|---:|---:|
| Before | 966,166 | 1,376,585 | 70.19% |
| After | 1,047,044 | 1,376,585 | 76.06% |

NDVI 與 NDWI 統計結果如下：

| 指標 | Min | Max | Mean | Std |
|---|---:|---:|---:|---:|
| NDVI Before | -0.3043 | 0.7708 | 0.2942 | 0.2111 |
| NDVI After | -0.4306 | 0.7331 | 0.2098 | 0.1752 |
| NDVI Difference | -0.8480 | 0.5347 | -0.0540 | 0.1120 |
| NDWI Before | -0.7047 | 0.4488 | -0.2853 | 0.1904 |
| NDWI After | -0.6694 | 0.5177 | -0.1918 | 0.1733 |
| NDWI Difference | -0.4712 | 0.8520 | 0.0670 | 0.0939 |

由結果可見，cropland 區域之平均 NDVI 由颱風前的 0.2942 降至颱風後的 0.2098，NDVI difference 平均為 -0.0540，顯示整體 cropland 區域在颱風後有植被指標下降的現象。另一方面，NDWI difference 平均為 0.0670，表示颱風後水分相關指標整體上升。

本研究另以 `NDVI Difference < -0.1` 且 `NDWI Difference > 0.1` 作為可能受影響區域之初步篩選條件。結果如下：

| 項目 | 數值 |
|---|---:|
| 有效像元數 | 749,939 |
| 可能受影響像元數 | 160,348 |
| 可能受影響比例 | 21.38% |

## 5. NDVI Difference 與淹水深度迴歸方法

由於 NDVI difference 解析度為 20 公尺，而淹水深度 raster 解析度為 500 公尺，若直接將淹水值重複套到 20 公尺像元，會造成樣本數膨脹與空間自相關問題。因此本研究將 NDVI difference 以 average resampling 方式重投影並聚合至淹水資料的 500 公尺格網，再以每個 500 公尺格網作為一筆樣本進行線性迴歸。

迴歸模型如下：

```text
Flood Depth = β0 + β1 × NDVI Difference + ε
```

其中 dependent variable 為淹水深度，independent variable 為 NDVI difference。淹水深度小於 0 的值視為 0，以避免負值淹水深度影響模型解讀。分析分別針對每日淹水深度與 2025 年 7 月 5 日至 7 月 8 日的最大淹水深度進行。

## 6. 迴歸分析結果

NDVI difference 與淹水深度之線性迴歸結果如下：

| Flood type | Date | n | Slope | R² | p-value | Pearson r | Spearman r |
|---|---|---:|---:|---:|---:|---:|---:|
| Daily | 2025-07-05 | 5,627 | -0.0045 | 0.0073 | 1.54e-10 | -0.0852 | -0.1823 |
| Daily | 2025-07-06 | 5,627 | -0.0008 | 0.0036 | 6.24e-06 | -0.0602 | -0.1301 |
| Daily | 2025-07-07 | 5,627 | -0.0393 | 0.0075 | 6.86e-11 | -0.0868 | -0.0266 |
| Daily | 2025-07-08 | 5,627 | -0.0031 | 0.0008 | 3.14e-02 | -0.0287 | -0.1120 |
| Max | 2025-07-05 to 2025-07-08 | 5,627 | -0.0386 | 0.0074 | 9.14e-11 | -0.0863 | -0.0258 |

整體而言，各日期之迴歸斜率皆為負值，表示 NDVI difference 較低的區域，其淹水深度有較高的趨勢。此結果方向上符合預期，因為 NDVI difference 越低代表颱風後植被狀態下降越明顯，而淹水較深的地區可能對植被造成較大影響。

然而，所有模型的 R² 皆偏低，最大淹水深度模型之 R² 僅為 0.0074，代表 NDVI difference 對淹水深度的解釋力非常有限。雖然 p-value 顯示統計上顯著，但這主要可能受到樣本數較多影響，並不代表模型具有良好的預測能力。

## 7. 成果解讀

本研究結果顯示，cropland 區域在颱風丹娜絲後平均 NDVI 呈現下降，平均 NDWI 則呈現上升，表示農地植被與水分狀態確實在事件前後發生變化。以 `NDVI Difference < -0.1` 且 `NDWI Difference > 0.1` 作為初步門檻時，約有 21.38% 的有效 cropland 像元被判定為可能受影響區域。

在 NDVI difference 與淹水深度之迴歸分析中，結果呈現微弱負相關，表示 NDVI difference 較低的地方，淹水深度有略高的趨勢。然而此關係的解釋力非常低，代表單一 NDVI difference 並不足以有效說明淹水深度變化。造成此結果的原因可能包括 Sentinel-2 颱風後影像日期為 2025 年 7 月 18 日，與實際淹水期間 2025 年 7 月 5 日至 7 月 8 日已有時間差；農地可能在影像拍攝前已排水、恢復、翻耕或受到其他農事活動影響。此外，NDVI difference 也會受到作物種類、生長階段、裸露土壤、土壤含水量、雲遮罩與影像有效像元分布等因素影響，而淹水資料解析度為 500 公尺，較 Sentinel-2 影像粗，容易將同一格網內不同土地覆蓋與作物狀態平均化，進而稀釋局部淹水對植被的影響。

## 8. 結論

本研究以 cropland binary mask 重新建立嘉義地區農地分析範圍，並計算颱風丹娜絲前後 Sentinel-2 影像之 NDVI difference 與 NDWI difference。結果顯示，颱風後 cropland 區域平均 NDVI 下降、NDWI 上升，並有 21.38% 的有效 cropland 像元符合可能受影響條件。在與淹水深度進行迴歸分析後，NDVI difference 與淹水深度呈現微弱負相關，但模型 R² 極低，顯示 NDVI difference 雖可作為農地受影響之初步指標，但難以單獨解釋或預測淹水深度。後續若要提升分析效果，建議加入作物類型、生長期、地形、排水條件、災後更接近事件日期的影像，以及其他遙測指標共同分析。

## 9. 輸出檔案

NDVI/NDWI difference 與可能受影響區域輸出於：

```text
D:\ntu\114-2遙測與空間\final_project\outputs_danas_chiayi_cropland_mask
```

迴歸分析結果與散點圖輸出於：

```text
D:\ntu\114-2遙測與空間\final_project\outputs_ndvi_flood_regression_cropland_mask
```

主要迴歸圖檔為：

```text
scatter_max_flood_ndvi_difference.png
scatter_2025-07-05_ndvi_difference.png
scatter_2025-07-06_ndvi_difference.png
scatter_2025-07-07_ndvi_difference.png
scatter_2025-07-08_ndvi_difference.png
```

