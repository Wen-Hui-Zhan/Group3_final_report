# 嘉義縣市土地覆蓋分類與農地信心評估

**Chiayi_LandCover_Classification_Final.ipynb**

---

## 專案概述

本專案以 Sentinel-2 多光譜衛星影像為基礎，對嘉義縣市進行土地覆蓋分類，識別森林、農地與都市三大類別，並建立農地信心評估系統。主要目的是建立颱風前後農地變化分析的基準圖層。

**研究區域：** 嘉義縣市（BBOX `[120.15, 23.22, 120.80, 23.65]`，約 72 × 48 km）  
**影像來源：** Sentinel-2 L2A（Microsoft Planetary Computer STAC API）  
**影像日期：** 2024 年 11–12 月（Mosaic 合併 6 景，雲量 1.2–6.6%）  
**座標系統：** EPSG:32651（UTM Zone 51N）  
**解析度：** 20m × 20m

---

## 執行環境

```
Python >= 3.10
套件：pystac-client, planetary-computer, stackstac, rioxarray,
       rasterio, geopandas, scikit-learn, scipy, fiona
```

安裝（Colab）：
```bash
pip install pystac-client planetary-computer stackstac rioxarray rasterio geopandas scikit-learn
```

---

## 所需輸入檔案

| 檔案 | 說明 | 放置位置 |
|---|---|---|
| `Chiayi_Training.kml` | Google Earth 手動標記的 ROI 訓練樣本 | notebook 同資料夾 |
| `Q嘉義縣_農田坵塊圖.shp`（及配套檔） | 農業部農田坵塊圖（嘉義縣）| 參見 S16 路徑設定 |
| `I嘉義市_農田坵塊圖.shp`（及配套檔） | 農業部農田坵塊圖（嘉義市）| 參見 S16 路徑設定 |
| `COUNTY_MOI_1140318.shp`（及配套檔） | 內政部縣市界線圖 | 參見 S15 路徑設定 |

---

## 執行流程

按順序執行以下 cell：

```
S1  → 環境設定與套件載入
S2  → 研究區域定義 + STAC API 連線
S3  → 搜尋 Sentinel-2 候選影像
S4  → Mosaic 合併（多 tile，解決嘉義跨景問題）
S4a → 計算 NDVI / NDWI / NDBI 指數特徵（9 維）
S5  → 略過（Mosaic 模式不需手動選影像）
S6  → 真色彩 + 假色彩視覺化
S7  → 從 KML 讀取 ROI 訓練樣本
S10 → 訓練 Random Forest + 空間交叉驗證（Leave-One-Polygon-Out）
S11 → 混淆矩陣（空間 CV 版）
S12 → 全影像分類預測
S13 → 中值濾波後處理
S14 → 特徵重要性分析
S15 → 面積統計（行政邊界裁切）       ← 需設定 COUNTY_SHP 路徑
S16 → 外部驗證（農田坵塊圖）          ← 需設定 SHP_COUNTY / SHP_CITY 路徑
S17 → 農田漏偵診斷（FN 光譜分析）
S18 → 輸出二值 GeoTIFF
S19 → 多季節特徵（春夏秋冬 12 維）    ← 需額外下載影像，約 15–30 分鐘
S20 → 二元 RF 農地信心模型
S21 → 坵塊信心評分 + 進階決策圖輸出
```

> **注意：** S15、S16 需要手動修改 Shapefile 路徑；S19–S21 需網路連線下載多季影像。

---

## 分類方法

### 特徵

| 特徵 | 波段/公式 | 維度 |
|---|---|---|
| 原始波段 | B02 Blue, B03 Green, B04 Red, B08 NIR, B11 SWIR1, B12 SWIR2 | 6 |
| 植被指數 | NDVI = (NIR−Red)/(NIR+Red) | 1 |
| 水體指數 | NDWI = (Green−NIR)/(Green+NIR) | 1 |
| 建物指數 | NDBI = (SWIR1−NIR)/(SWIR1+NIR) | 1 |
| **合計** | | **9 維** |

### 訓練資料

- 22 個手動標記 KML 多邊形（Google Earth）
- 總訓練像素：1,256 px
- Forest：233 px（7 個多邊形）
- Cropland：894 px（7 個多邊形）
- Built-up：129 px（8 個多邊形）

### 模型

- **Random Forest**：n_estimators=200，class_weight='balanced'
- **精度評估**：Leave-One-Polygon-Out 空間交叉驗證（避免同一多邊形的像素同時出現在訓練和測試集）

---

## 結果說明

### 三類分類精度（S10 空間交叉驗證）

| 指標 | 數值 |
|---|---|
| Overall Accuracy (OA) | **97.29%** |
| Cohen's Kappa | **0.9391** |

| 類別 | Precision | Recall | F1 |
|---|---|---|---|
| Forest 森林 | 0.957 | 0.966 | 0.962 |
| Cropland 農地 | 0.977 | 0.986 | 0.981 |
| Built-up 都市 | 0.975 | 0.899 | 0.936 |

### 面積統計（S15，嘉義縣市行政邊界內）

| 類別 | 面積 (ha) | 面積 (km²) | 佔比 |
|---|---|---|---|
| Forest 森林 | 109,030 | 1,090 | 58.3% |
| **Cropland 農地** | **55,063** | **551** | **29.4%** |
| Built-up 都市 | 22,931 | 229 | 12.3% |
| **總面積** | **187,029** | **1,870** | — |

### 特徵重要性（S14）

前三名：**NDVI（0.207）> Blue/B02（0.185）> NDWI（0.144）**

NDVI 是最重要的分類特徵，代表植被密度是區分三類土地的關鍵指標。

### 外部驗證（S16，對比農業部農田坵塊圖）

| 指標 | 數值 | 說明 |
|---|---|---|
| Precision | 63.3% | 分類農地中，63% 符合官方登記 |
| Recall | 44.5% | 官方農地中，45% 被模型正確識別 |
| F1 | 0.523 | |
| IoU | 35.4% | 空間重疊程度 |

**差異主要原因：**
1. 官方農田坵塊圖為 2019 年資料，衛星影像為 2024 年，5 年間土地利用可能變更
2. 42.1% 的官方農田被誤判成 Forest（NDVI 高達 0.505），這些是果園、竹林、檳榔園等高植被農地，光譜特徵與森林相似

# 第二階段：多季節農地信心模型

### 多季節特徵
春、夏、秋、冬四季各計算：
- NDVI
- NDWI
- NDBI

共 12 個特徵。

### 為何使用四季？
森林全年維持高植被覆蓋；農地則受到播種、收成、休耕與灌溉影響而產生季節變化。
因此利用多季節特徵可有效區分農地與森林。

### 多季節特徵重要性分析
Random Forest 使用 12 個季節特徵進行訓練。

重要性前三名：
1. NDBI_summer
2. NDWI_winter
3. NDVI_summer

顯示農地辨識除了植被資訊外，也高度依賴季節性水分變化與建成區差異。

### 季節貢獻分析
Summer > Spring > Winter > Autumn

代表夏季作物生長旺盛，農地與非農地差異最明顯，因此對模型貢獻最大。

### 指數貢獻分析
NDWI ≈ NDBI > NDVI

表示水分資訊與土地利用資訊的重要性高於單一植被強度。

---

## 信心分級原理

Binary Random Forest 會輸出 Farm Probability（0~1）。

分級概念：

- 高信心農地：RF 機率高且坵塊一致性高
- 中度待確認：RF 與官方資料部分一致
- 光譜異常：RF 機率低，光譜特徵與典型農地差異較大
- RF 候選農地：官方未登記但 RF 判定為農地

---

## 輸出檔案說明

| 檔案 | 說明 | 用途 |
|---|---|---|
| `Chiayi_Cropland_Binary.tif` | 農地二值圖（1=農地，0=非農地，255=NoData） | **颱風前後農地變化比較（主要成果）** |
| `Chiayi_FarmDecision_Advanced.tif` | 農地信心分級圖（1–4級） | 現場巡查優先排序 |
| `Chiayi_FarmParcel_Confidence.csv` | 各官方農田坵塊的信心分數 | 資料分析、統計 |
| `Chiayi_FarmParcel_Confidence.gpkg` | 信心分級 GeoPackage | QGIS 空間分析 |
| `Farm_Multiseason_Feature_Importance.png` | 12項多季節特徵重要性圖 | 分析各季 NDVI、NDWI、NDBI 對模型貢獻 |
| `Farm_Season_Contribution.png` | 季節總貢獻比較圖 | 比較 Spring、Summer、Autumn、Winter 對分類的重要性 |
| `Farm_Index_Contribution.png` | 指數總貢獻比較圖 | 比較 NDVI、NDWI、NDBI 的整體貢獻 |
| `Farm_Probability_Map.png` | 農地機率圖（0~1） | 顯示每個像素屬於農地的機率 |


---

## 後續工作：颱風前後農地變化分析

本 notebook 建立了颱風**後**（2024 年 12 月）的農地基準圖。下一步：

1. 修改 S2 的時間範圍，取颱風發生前的 Sentinel-2 影像
2. 用相同模型重新分類，輸出颱風**前**的 `Binary.tif`
3. 兩張相減：

```python
before = rasterio.open('Before_Cropland_Binary.tif').read(1).astype(float)
after  = rasterio.open('Chiayi_Cropland_Binary.tif').read(1).astype(float)
change = after - before
# -1 = 農地消失（颱風損害）
#  0 = 無變化
# +1 = 新增農地
```

### 改善建議

- 在嘉義東側丘陵區（竹崎、梅山、番路）補標果園、竹林類型的 Cropland ROI，可將農地面積 Recall 從 44.5% 提升至接近 70%
- 使用更新版農田坵塊圖（2022 年以後）進行外部驗證，可提高 IoU

---

## 引用資料

- Sentinel-2 影像：Microsoft Planetary Computer（Sentinel-2 L2A Collection）
- 農田坵塊圖：農業部農業統計（嘉義縣、嘉義市，2019 年）
- 縣市界線：內政部國土測繪中心（COUNTY_MOI_1140318，2025 年）
- 空間交叉驗證方法：Leave-One-Polygon-Out（Roberts et al., 2017）
