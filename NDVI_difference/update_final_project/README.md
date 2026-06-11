## 1. 期末報告 version1 摘要

使用 Sentinel-2 L2A 作為主要影像資料，颱風前影像日期為 `2025-06-28`，颱風後影像日期為 `2025-07-18`。研究範圍以先前土地覆蓋分類得到的 cropland binary mask 作為農地遮罩，解析度為 20 m。

流程為：

```text
雲遮罩 → 套用耕地遮罩 → 計算 NDVI / NDWI → 重投影至 500 m 網格 → 與淹水深度迴歸
```

可能受影響農地判定條件為：

```text
NDVI Difference < -0.1
且
NDWI Difference > 0.1
```

主要結果如下：

| 項目 | 結果 |
|---|---:|
| NDVI Before mean | 0.2942 |
| NDVI After mean | 0.2098 |
| NDVI Difference mean | -0.0540 |
| NDVI Difference std | 0.1120 |
| 可能受影響比例 | 21.38% |
| 迴歸模型 | Flood Depth ~ NDVI Difference |
| 最大淹水深度模型 R² | 約 0.0075 |

結論指出，颱風後農地平均 NDVI 下降，指標具備初步災害偵測能力；但單一 NDVI Difference 對精確淹水深度的解釋力不足。

## 2. 本次更新項目

### 2.1 新增 NDMI Difference 與 NDRE Difference

原版只使用 NDVI 與 NDWI。新版額外加入：

| 新增指標 | 使用意義 |
|---|---|
| NDMI Difference | 反映植被或土壤水分狀態變化，可補充農地水分壓力訊號 |
| NDRE Difference | 使用紅邊波段，對作物健康、葉綠素與高植被覆蓋區變化較敏感 |

目前四個 difference 指標為：

```text
NDVI Difference = NDVI After - NDVI Before
NDWI Difference = NDWI After - NDWI Before
NDMI Difference = NDMI After - NDMI Before
NDRE Difference = NDRE After - NDRE Before
```

### 2.2 改用多指標災害分數

原版可能受影響區域只使用 NDVI 與 NDWI 判定。新版改為四指標共同參與的多指標災害分數：

| 指標 | 條件 | 意義 |
|---|---|---|
| NDVI Difference | `< -0.1` | 植被活性明顯下降 |
| NDWI Difference | `> 0.1` | 水分或積水訊號上升 |
| NDMI Difference | `< -0.05` | 植被或土壤水分壓力增加 |
| NDRE Difference | `< -0.05` | 紅邊植被指標下降，可能代表葉綠素或作物健康下降 |

每符合一項條件給 1 分，分數範圍為 0 到 4。新版將：

```text
affected_score >= 3
```

定義為可能受影響 cropland。

這樣的好處是 NDVI、NDWI、NDMI、NDRE 四個指標都有參與判定，不再只依賴 NDVI 與 NDWI。也避免要求四個條件全部同時成立，造成篩選過度嚴格。

### 2.3 改用更新後的 `new_flood` 淹水資料

原版使用 500 m 淹水格網。新版改用更新後的：

```text
new_flood
```

該資料為 100 m 淹水深度 raster，時間包含：

| 日期 | 資料夾 |
|---|---|
| 2025-07-05 | `2025-07-05_DEM_100m` |
| 2025-07-06 | `2025-07-06_DEM_100m` |
| 2025-07-07 | `2025-07-07_DEM_100m` |
| 2025-07-08 | `2025-07-08_DEM_100m` |

新版迴歸時，將 20 m 的光譜 difference 指標以 average resampling 聚合至 100 m 淹水格網。

### 2.4 新增多變量迴歸模型

原版只使用單一 NDVI Difference 進行迴歸：

```text
Flood Depth = β0 + β1 × NDVI Difference + ε
```

新版除了單一指標模型，也新增多變量模型：

```text
Flood Depth = β0
            + β1 × NDVI Difference
            + β2 × NDMI Difference
            + β3 × NDRE Difference
            + ε
```

因此可以比較「只用 NDVI」與「加入 NDMI、NDRE」後模型解釋力是否提升。

## 3. 最新分析結果

### 3.1 四指標 Difference 統計

| 指標 | 有效像元數 | Min | Max | Mean | Std |
|---|---:|---:|---:|---:|---:|
| NDVI Difference | 749,939 | -0.8480 | 0.5347 | -0.0540 | 0.1120 |
| NDWI Difference | 749,939 | -0.4712 | 0.8520 | 0.0670 | 0.0939 |
| NDMI Difference | 749,972 | -0.9834 | 0.6794 | -0.0007 | 0.0926 |
| NDRE Difference | 749,972 | -0.9170 | 0.4765 | -0.0377 | 0.0813 |

### 3.2 多指標災害分數結果

四個 difference 指標共同有效像元數為 `749,726`，約佔 cropland pixels 的 `54.46%`。

多指標災害分數分布如下：

| Affected score | Pixels | Ratio in common valid |
|---:|---:|---:|
| 0 | 411,350 | 54.87% |
| 1 | 92,049 | 12.28% |
| 2 | 68,913 | 9.19% |
| 3 | 76,126 | 10.15% |
| 4 | 101,288 | 13.51% |

新版以 `affected_score >= 3` 判定可能受影響 cropland，結果如下：

| 項目 | 新版結果 |
|---|---:|
| Cropland pixels | 1,376,585 |
| 四指標共同有效像元 | 749,726 |
| 共同有效比例 | 54.46% |
| 多指標可能受影響像元 | 177,414 |
| 佔共同有效像元比例 | 23.66% |
| 佔全部 cropland pixels 比例 | 12.89% |

## 4. 與原版結果比較

### 4.1 可能受影響比例比較

| 項目 | 原版 | 新版 |
|---|---:|---:|
| 判定方法 | NDVI < -0.1 且 NDWI > 0.1 | 四指標災害分數 `affected_score >= 3` |
| 使用指標 | NDVI、NDWI | NDVI、NDWI、NDMI、NDRE |
| 可能受影響比例 | 21.38% | 23.66%（佔四指標共同有效像元） |
| 佔全部 cropland pixels 比例 | 未另列 | 12.89% |

新版受影響比例若以「共同有效像元」為分母，為 `23.66%`，略高於原版的 `21.38%`。但新版同時也列出其佔全部 cropland pixels 的比例為 `12.89%`，這是更保守的整體 cropland 比例。

需要注意的是，兩個比例的分母不同：

- 原版主要是 NDVI/NDWI 有效像元下的比例。
- 新版是四個 difference 指標皆有效的共同有效像元比例。

因此新版結果不應直接解讀為災害面積必然增加，而應理解為「在四指標共同有效的像元中，約 23.66% 符合多指標受影響條件」。

### 4.2 迴歸分析比較

原版以單一 NDVI Difference 解釋最大淹水深度，R² 約為 `0.0075`。新版改用 `new_flood` 100 m 資料，並比較單一指標與多指標模型。

最大淹水深度模型結果如下：

| 模型 | Predictors | n | R² | Adj. R² |
|---|---|---:|---:|---:|
| Single | NDVI Difference | 75,191 | 0.0049 | 0.0049 |
| Single | NDMI Difference | 75,191 | 0.0046 | 0.0046 |
| Single | NDRE Difference | 75,191 | 0.0075 | 0.0074 |
| Multiple | NDVI + NDMI + NDRE Difference | 75,191 | 0.0098 | 0.0097 |

和原版相比，新版有幾個重點：

1. 改用 100 m `new_flood` 後，樣本數從原先較粗解析度下的樣本數增加到 `75,191`。
2. 單一 NDVI Difference 的 R² 為 `0.0049`，仍然偏低。
3. 單一 NDRE Difference 的 R² 為 `0.0075`，略高於 NDVI 與 NDMI。
4. 多指標模型 R² 提升至 `0.0098`，代表加入 NDMI 與 NDRE 後，解釋力有小幅改善。
5. 即使加入多指標，R² 仍低於 0.01，顯示單靠光譜 difference 指標仍不足以有效預測淹水深度。

## 5. 方法層面的主要差異

| 分析項目 | 原版 | 新版 |
|---|---|---|
| 影像資料 | Sentinel-2 L2A | Sentinel-2 L2A |
| Before 日期 | 2025-06-28 | 2025-06-28 |
| After 日期 | 2025-07-18 | 2025-07-18 |
| Cropland mask | 前期農地分類二值圖 | 同一 cropland binary mask |
| 光譜指標 | NDVI、NDWI | NDVI、NDWI、NDMI、NDRE |
| 可能受影響判定 | NDVI/NDWI 雙條件 | 四指標災害分數 |
| 淹水資料 | 500 m 淹水格網 | `new_flood` 100 m 淹水格網 |
| 迴歸模型 | 單一 NDVI Difference | 單指標與多指標模型 |
| 重投影/聚合 | 500 m | 100 m |

## 6. 結論

相較於原版，新版分析主要強化了兩個部分：第一，新增 NDMI 與 NDRE，使農地受影響判定不再只依賴 NDVI 與 NDWI；第二，使用更新後的 100 m `new_flood` 資料，並建立多變量迴歸模型來比較不同光譜指標的解釋力。

結果顯示，多指標災害分數判定下，可能受影響 cropland 佔四指標共同有效像元的 `23.66%`，略高於原版的 `21.38%`。在迴歸分析方面，多指標模型的 R² 從單一 NDVI 的 `0.0049` 提升至 `0.0098`，顯示加入 NDMI 與 NDRE 後有小幅改善；其中 NDRE Difference 在單一指標模型中表現相對最好。

然而，即使使用更多指標與較細的 100 m 淹水資料，整體 R² 仍低，表示光譜 difference 指標只能提供農地受影響的初步線索，仍難以單獨解釋精確淹水深度。未來若要提升模型效果，建議進一步加入地形、排水條件、作物類型、淹水持續時間、降雨量與更接近災害日期的影像資料。

