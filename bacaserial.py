import serial

PORT = "/dev/ttyACM0"   # ganti ke ttyACM0 kalau perlu
BAUDRATE = 9600

ser = serial.Serial(PORT, BAUDRATE, timeout=1)

print("📡 Membaca data serial... (Ctrl+C untuk stop)")

while True:
    if ser.in_waiting > 0:
        data = ser.readline().decode("utf-8", errors="ignore").strip()
        print(data)
