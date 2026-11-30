import time
import RPi.GPIO as GPIO
import tm1637

tm = tm1637.TM1637(clk=5, dio=4)
tm.number(1234)

GPIO.setup(27, GPIO.OUT)
buzzer = GPIO.PWM(27, 523)
buzzer.start(50)
time.sleep(1)
buzzer.stop()

time.sleep(2)
tm.write([0, 0, 0, 0])
GPIO.cleanup()