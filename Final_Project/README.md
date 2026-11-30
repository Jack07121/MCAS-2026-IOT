# 邊緣 AI 人數監測與超量警示站

智慧物聯網系統設計與實作 期末專題
碩二丙 黃柏憲 N97141548

## 專題說明

實驗室、機房、無塵室等場所常有容留人數限制。本專題以樹莓派執行 YOLO 物件偵測，即時計算畫面中的人數，由七段顯示器顯示；人數超過上限時，顯示器閃爍並以蜂鳴器示警。

影像推論在樹莓派本地完成，不需上傳雲端，對外只輸出人數與警示狀態。

本專題整合課程 Lab3（蜂鳴器、TM1637 七段顯示器）與 Lab9（YOLO 物件偵測、HTTP 推論伺服器）。

## 展示成果

| 正常（1 人） | 超量警示（2 人） |
|---|---|
| ![正常](images/N97141548_Final_3_detect_normal.png) | ![超量](images/N97141548_Final_4_detect_alarm.png) |

![硬體配置](images/N97141548_Final_1_hardware_normal.jpg)

實測 1,417 張影像：樹莓派推論時間中位數 278 ms，來回總延遲中位數 324 ms，處理速度約每秒 3 張。完整說明與量測結果請見 [技術報告](N97141548_黃柏憲_期末技術報告.pdf)，原始紀錄為 `results/N97141548_Final_log.csv`。

## 系統架構

```mermaid
flowchart LR
    A[筆電鏡頭<br>client.py] -- HTTP POST<br>JPEG 影像 --> B[樹莓派 Flask<br>server.py]
    B --> C[YOLO 推論<br>person 類別]
    C --> D[人數與警示判定]
    D -- GPIO --> E[TM1637<br>顯示人數]
    D -- PWM --> F[蜂鳴器<br>超量警示]
    D -- JSON 結果 --> A
```

| 節點 | 職責 |
|---|---|
| 筆電（影像擷取節點） | 擷取鏡頭畫面、傳送至樹莓派、顯示偵測結果、記錄量測資料 |
| 樹莓派（邊緣推論節點） | YOLO 推論、人數計算、警示判定、驅動顯示器與蜂鳴器 |

## 警示邏輯

- 人數大於上限（預設 1 人）即為超量。
- 需連續 3 張影像判定結果一致才切換警示狀態，避免單張誤判造成警示忽開忽關。
- 超過 2 秒未收到影像時，顯示器顯示 `----`，蜂鳴器靜音。

## 硬體接線

| 元件 | 元件腳位 | 樹莓派實體腳位 | BCM 編號 |
|---|---|---|---|
| TM1637 七段顯示器 | CLK | 29 | GPIO5 |
| | DIO | 7 | GPIO4 |
| | VCC | 1 | 3.3V |
| | GND | 6 | GND |
| 無源蜂鳴器 | 訊號 | 13 | GPIO27 |
| | 接地 | 14 | GND |

## 檔案說明

| 檔案 | 執行位置 | 說明 |
|---|---|---|
| `server.py` | 樹莓派 | 推論伺服器、人數判定、硬體控制 |
| `client.py` | 筆電 | 影像擷取、結果顯示、量測紀錄 |
| `tm1637.py` | 樹莓派 | TM1637 驅動函式庫（沿用 Lab3） |
| `hw_test.py` | 樹莓派 | 硬體接線測試 |
| `requirements.txt` | 樹莓派 | 相依套件 |
| `images/` | — | 報告與說明文件使用的照片、截圖與圖表 |
| `results/` | — | 量測原始紀錄 |

## 安裝與執行

筆電與樹莓派須連接同一個網路。

### 樹莓派

```bash
cd Final_Project
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python server.py
```

首次執行會自動下載 `yolo26n.pt`。以瀏覽器開啟 `http://樹莓派IP:5000/` 可確認伺服器狀態。

### 筆電

```bash
py -m pip install opencv-python requests
py client.py
```

執行前請將 `client.py` 中的 `PI_IP` 改為樹莓派的 IP。

| 按鍵 | 功能 |
|---|---|
| `0`～`9` | 標記畫面中實際人數，寫入 `log.csv` 供正確率計算 |
| `s` | 儲存目前畫面為 PNG |
| `q` | 結束 |

## 可調參數（`server.py`）

| 參數 | 預設值 | 說明 |
|---|---|---|
| `LIMIT` | 1 | 人數上限 |
| `CONF` | 0.5 | YOLO 信心門檻 |
| `IMGSZ` | 320 | 推論影像尺寸 |
| `CONFIRM_FRAMES` | 3 | 切換警示狀態所需的連續張數 |
