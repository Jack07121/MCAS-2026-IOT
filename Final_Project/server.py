"""期末專題：邊緣 AI 人數監測與超量警示站 —— 樹莓派端
碩二丙 黃柏憲 N97141548

接收筆電傳來的畫面 → YOLO 偵測人數 → 七段顯示器顯示人數
人數超過上限時：顯示器閃爍、蜂鳴器間歇鳴叫

執行方式（在樹莓派的 Final_Project 資料夾）：
    source ../Lab9/venv/bin/activate
    python server.py
"""
import threading
import time

import cv2
import numpy as np
import RPi.GPIO as GPIO
from flask import Flask, jsonify, request
from ultralytics import YOLO

import tm1637

# ===== 參數設定 =====
MODEL_PATH = "yolo26n.pt"  # COCO 預訓練模型，內建 person 類別
IMGSZ = 320                # 推論影像尺寸，越小越快
CONF = 0.5                 # 信心門檻
LIMIT = 1                  # 人數上限，超過即警示
CONFIRM_FRAMES = 3         # 連續幾張結果一致才切換警示狀態，避免單張誤判

CLK_PIN = 5                # TM1637 CLK（實體腳位 29）
DIO_PIN = 4                # TM1637 DIO（實體腳位 7）
BUZZER_PIN = 27            # 蜂鳴器（實體腳位 13）
BUZZER_FREQ = 523          # 蜂鳴器頻率 (Hz)

PERSON_CLASS = 0           # COCO 資料集中 person 的類別編號
STALE_SECONDS = 2          # 超過這段時間沒收到畫面，視為離線

# ===== 硬體初始化 =====
GPIO.setmode(GPIO.BCM)
GPIO.setwarnings(False)
display = tm1637.TM1637(clk=CLK_PIN, dio=DIO_PIN)
GPIO.setup(BUZZER_PIN, GPIO.OUT)
buzzer = GPIO.PWM(BUZZER_PIN, BUZZER_FREQ)
buzzer.start(0)  # 佔空比 0 = 不出聲

app = Flask(__name__)
model = YOLO(MODEL_PATH)

# 推論結果，由 /detect 更新、由 output_loop 讀取
state = {"count": 0, "alarm": False, "streak": 0, "updated": 0.0}


def update_alarm(count):
    """人數判定需連續 CONFIRM_FRAMES 張與目前狀態相反，才切換警示狀態。"""
    over = count > LIMIT
    if over == state["alarm"]:
        state["streak"] = 0
    else:
        state["streak"] += 1
        if state["streak"] >= CONFIRM_FRAMES:
            state["alarm"] = over
            state["streak"] = 0
    state["count"] = count
    state["updated"] = time.time()


def output_loop():
    """每 0.25 秒更新一次顯示器與蜂鳴器。"""
    blink = False
    while True:
        time.sleep(0.25)
        blink = not blink
        offline = time.time() - state["updated"] > STALE_SECONDS
        alarm = state["alarm"] and not offline

        if offline:
            display.show("----")           # 沒有畫面輸入
        elif alarm and not blink:
            display.write([0, 0, 0, 0])    # 警示時閃爍：熄滅的半拍
        else:
            display.number(state["count"])
        buzzer.ChangeDutyCycle(50 if alarm and blink else 0)


@app.route("/")
def index():
    return (f"People counter is running. model = {MODEL_PATH}, limit = {LIMIT}, "
            f"count = {state['count']}, alarm = {state['alarm']}")


@app.route("/detect", methods=["POST"])
def detect():
    # 1. 把收到的 JPEG 解碼成圖片
    img = cv2.imdecode(np.frombuffer(request.data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return jsonify(error="無法解析圖片"), 400

    # 2. YOLO 推論，只保留 person 類別
    start = time.time()
    result = model.predict(img, imgsz=IMGSZ, conf=CONF, classes=[PERSON_CLASS], verbose=False)[0]
    inference_ms = (time.time() - start) * 1000

    # 3. 整理偵測結果並更新警示狀態
    detections = []
    for box in result.boxes:
        x1, y1, x2, y2 = box.xyxy[0].tolist()
        detections.append({
            "confidence": round(float(box.conf), 3),
            "x1": round(x1), "y1": round(y1), "x2": round(x2), "y2": round(y2),
        })
    count = len(detections)
    update_alarm(count)

    print(f"{inference_ms:4.0f} ms | 人數 {count} | {'超量警示' if state['alarm'] else '正常'}")
    return jsonify(detections=detections, count=count, limit=LIMIT,
                   alarm=state["alarm"], inference_ms=round(inference_ms))


if __name__ == "__main__":
    threading.Thread(target=output_loop, daemon=True).start()
    try:
        app.run(host="0.0.0.0", port=5000)
    finally:
        buzzer.stop()
        display.write([0, 0, 0, 0])
        GPIO.cleanup()
