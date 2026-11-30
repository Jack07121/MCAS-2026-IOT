"""期末專題：邊緣 AI 人數監測與超量警示站 —— 筆電端
碩二丙 黃柏憲 N97141548

開啟筆電鏡頭，把畫面傳給樹莓派偵測，再把人數與警示狀態畫在畫面上。
每一張的結果會寫入 log.csv，作為報告的量測資料。

執行方式（在筆電）：
    py -m pip install opencv-python requests
    py client.py

按鍵：
    0~9  標記「畫面中實際人數」，寫入 log.csv 的 truth 欄位（計算正確率用）
    s    將目前畫面存成 PNG（報告截圖用）
    q    結束
"""
import csv
import os
import time

import cv2
import requests

PI_IP = "192.168.137.197"  # 改成你的樹莓派 IP（在樹莓派輸入 hostname -I 查詢）
URL = f"http://{PI_IP}:5000/detect"
LOG_PATH = "log.csv"

GREEN, RED, WHITE = (0, 255, 0), (0, 0, 255), (255, 255, 255)

# Windows 用 DirectShow 開鏡頭比較快
cap = cv2.VideoCapture(0, cv2.CAP_DSHOW) if os.name == "nt" else cv2.VideoCapture(0)
if not cap.isOpened():
    raise SystemExit("打不開鏡頭：請確認沒有其他程式正在使用鏡頭")

new_log = not os.path.exists(LOG_PATH)
log_file = open(LOG_PATH, "a", newline="")
log = csv.writer(log_file)
if new_log:
    log.writerow(["time", "truth", "count", "alarm", "inference_ms", "round_trip_ms"])

# 視窗放大為 1280x960（可再用滑鼠拖曳或最大化），錄影時才看得清楚
cv2.namedWindow("People Counter", cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO)
cv2.resizeWindow("People Counter", 1280, 960)

truth = ""  # 尚未標記實際人數時留空
print("按 0~9 標記實際人數、s 存截圖、q 結束")

while True:
    ok, frame = cap.read()
    if not ok:
        break

    # 1. 縮小成寬 640 再傳，傳輸比較快
    h, w = frame.shape[:2]
    frame = cv2.resize(frame, (640, int(h * 640 / w)))
    _, jpg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])

    # 2. 傳給樹莓派，等它回傳偵測結果
    start = time.time()
    try:
        resp = requests.post(URL, data=jpg.tobytes(), headers={"Content-Type": "image/jpeg"}, timeout=10)
        data = resp.json()
    except requests.RequestException as e:
        print("連不到樹莓派，請確認 IP 和 server.py 有沒有在跑：", e)
        time.sleep(1)
        continue
    round_trip_ms = (time.time() - start) * 1000

    # 3. 寫入紀錄
    log.writerow([time.strftime("%H:%M:%S"), truth, data["count"], int(data["alarm"]),
                  data["inference_ms"], round(round_trip_ms)])

    # 4. 畫出人框、人數與警示狀態
    color = RED if data["alarm"] else GREEN
    for d in data["detections"]:
        cv2.rectangle(frame, (d["x1"], d["y1"]), (d["x2"], d["y2"]), color, 2)
        cv2.putText(frame, f"person {d['confidence']:.2f}", (d["x1"], max(d["y1"] - 8, 20)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

    cv2.rectangle(frame, (0, 0), (frame.shape[1], 34), color, -1)
    status = "OVER LIMIT" if data["alarm"] else "OK"
    cv2.putText(frame, f"People {data['count']} / Limit {data['limit']}   {status}", (10, 24),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, WHITE, 2)
    fh, fw = frame.shape[:2]
    cv2.rectangle(frame, (0, fh - 28), (fw, fh), (0, 0, 0), -1)
    info = f"Pi inference {data['inference_ms']} ms | round trip {round_trip_ms:.0f} ms | truth {truth or '-'}"
    cv2.putText(frame, info, (10, fh - 9), cv2.FONT_HERSHEY_SIMPLEX, 0.5, WHITE, 1)

    cv2.imshow("People Counter", frame)

    # 5. 按鍵處理
    key = cv2.waitKey(1) & 0xFF
    if key == ord("q"):
        break
    if key == ord("s"):
        name = f"screenshot_{time.strftime('%H%M%S')}.png"
        cv2.imwrite(name, frame)
        print("已存檔：", name)
    if ord("0") <= key <= ord("9"):
        truth = chr(key)
        print("實際人數標記為", truth)

log_file.close()
cap.release()
cv2.destroyAllWindows()
