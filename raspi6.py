"""
KAMATECH ASV - Raspberry Pi Control Program
============================================

ESC/THRUSTER CALIBRATION GUIDE:
-------------------------------
Thruster KIRI dan KANAN dikalibrasi secara TERPISAH karena bisa memiliki karakteristik berbeda.

CARA KALIBRASI (DISARANKAN):
1. Jalankan: python3 calibrate_esc.py
2. Ikuti instruksi untuk kalibrasi LEFT thruster
3. Ikuti instruksi untuk kalibrasi RIGHT thruster
4. Hasil akan disimpan otomatis ke esc_config.txt

File esc_config.txt berisi nilai-nilai berikut:
- PWM_FREQUENCY = 50 Hz (standar ESC, biasanya tidak perlu diubah)
- LEFT_PWM_MIN = pulse width untuk left thruster full reverse (μs)
- LEFT_PWM_NEUTRAL = pulse width untuk left thruster stop (μs)
- LEFT_PWM_MAX = pulse width untuk left thruster full forward (μs)
- RIGHT_PWM_MIN = pulse width untuk right thruster full reverse (μs)
- RIGHT_PWM_NEUTRAL = pulse width untuk right thruster stop (μs)
- RIGHT_PWM_MAX = pulse width untuk right thruster full forward (μs)

Contoh kalibrasi ESC standar:
- PWM_MIN = 1000 (1.0ms = full reverse)
- PWM_NEUTRAL = 1500 (1.5ms = stop)
- PWM_MAX = 2000 (2.0ms = full forward)

Contoh untuk thruster dengan karakteristik berbeda:
- LEFT_PWM_MAX = 1500 (thruster kiri hanya perlu 1500μs untuk full forward)
- RIGHT_PWM_MAX = 2000 (thruster kanan perlu 2000μs untuk full forward)

"""

import json
import asyncio
import websockets
import RPi.GPIO as GPIO
import serial
import re
from datetime import datetime
import os
import requests
import random

# Import calibration modules
import kalibrasi_ph
import kalibrasi_tds
import kalibrasi_turbidity

# ================= WEBSOCKET VPS =================
VPS_WS_URL = "ws://103.67.244.201:8000/ws/raspi"

# ================= SERIAL SETUP =================
SERIAL_PORT = "/dev/ttyACM0"
SERIAL_BAUD = 9600

try:
    ser = serial.Serial(SERIAL_PORT, SERIAL_BAUD, timeout=1)
    print(f"✅ Serial connected to {SERIAL_PORT}")
except Exception as e:
    print(f"⚠️ Serial not connected: {e}")
    ser = None

# ================= CALIBRATION FILES =================
CALIB_DIR = os.path.dirname(__file__)
CALIB_TDS = os.path.join(CALIB_DIR, "kalibrasi_tds.txt")
CALIB_PH = os.path.join(CALIB_DIR, "kalibrasi_ph.txt")
CALIB_TURBIDITY = os.path.join(CALIB_DIR, "kalibrasi_turbidity.txt")
ESC_CONFIG = os.path.join(CALIB_DIR, "esc_config.txt")

# ================= DUMMY DATA SETTING =================
DUMMY_TURBIDITY = False  # Set True untuk menggunakan data dummy, False untuk sensor asli

# ================= LOAD ESC CONFIG =================
def load_esc_config(config_file):
    """Load ESC configuration from file with separate left/right values"""
    config = {
        "PWM_FREQUENCY": 50,
        "LEFT_PWM_MIN": 1000,
        "LEFT_PWM_NEUTRAL": 1500,
        "LEFT_PWM_MAX": 1500,
        "RIGHT_PWM_MIN": 1000,
        "RIGHT_PWM_NEUTRAL": 1500,
        "RIGHT_PWM_MAX": 2000
    }
    
    try:
        with open(config_file, 'r') as f:
            for line in f:
                line = line.strip()
                # Skip comments and empty lines
                if line and not line.startswith('#'):
                    if '=' in line:
                        key, value = line.split('=', 1)
                        key = key.strip()
                        value = value.strip()
                        if key in config:
                            config[key] = int(value)
        print(f"✅ ESC config loaded from {config_file}")
    except FileNotFoundError:
        print(f"⚠️ ESC config file not found, using defaults")
    except Exception as e:
        print(f"⚠️ Error loading ESC config: {e}, using defaults")
    
    return config

# Load ESC configuration
esc_config = load_esc_config(ESC_CONFIG)

# ================= GPIO SETUP =================
GPIO.setwarnings(False)
GPIO.cleanup()
GPIO.setmode(GPIO.BCM)

LED_MANUAL = 26
LED_AUTO   = 16

GPIO.setup(LED_MANUAL, GPIO.OUT)
GPIO.setup(LED_AUTO, GPIO.OUT)

# ================= ESC/THRUSTER PWM SETUP =================
LEFT_PIN = 12
RIGHT_PIN = 13

# Load PWM Configuration from file (separate for left and right)
PWM_FREQUENCY = esc_config["PWM_FREQUENCY"]           # Hz (periode 20ms untuk ESC standar)
LEFT_PWM_MIN = esc_config["LEFT_PWM_MIN"]             # Left thruster full reverse (dalam μs)
LEFT_PWM_NEUTRAL = esc_config["LEFT_PWM_NEUTRAL"]     # Left thruster stop/neutral (dalam μs)
LEFT_PWM_MAX = esc_config["LEFT_PWM_MAX"]             # Left thruster full forward (dalam μs)
RIGHT_PWM_MIN = esc_config["RIGHT_PWM_MIN"]           # Right thruster full reverse (dalam μs)
RIGHT_PWM_NEUTRAL = esc_config["RIGHT_PWM_NEUTRAL"]   # Right thruster stop/neutral (dalam μs)
RIGHT_PWM_MAX = esc_config["RIGHT_PWM_MAX"]           # Right thruster full forward (dalam μs)

# Setup GPIO pins untuk PWM
GPIO.setup(LEFT_PIN, GPIO.OUT)
GPIO.setup(RIGHT_PIN, GPIO.OUT)

# Buat PWM instance
left_pwm = GPIO.PWM(LEFT_PIN, PWM_FREQUENCY)
right_pwm = GPIO.PWM(RIGHT_PIN, PWM_FREQUENCY)

def pulse_width_to_duty_cycle(pulse_us, frequency=50):
    """
    Convert pulse width (microseconds) to duty cycle (0-100%)
    
    Args:
        pulse_us: Pulse width dalam mikrodetik (μs)
        frequency: PWM frequency dalam Hz
    
    Returns:
        Duty cycle dalam persen (0-100)
    """
    period_us = 1000000.0 / frequency  # Periode dalam μs (20000μs untuk 50Hz)
    duty_cycle = (pulse_us / period_us) * 100.0
    return duty_cycle

# Start PWM dengan posisi netral (gunakan neutral masing-masing thruster)
left_pwm.start(pulse_width_to_duty_cycle(LEFT_PWM_NEUTRAL, PWM_FREQUENCY))
right_pwm.start(pulse_width_to_duty_cycle(RIGHT_PWM_NEUTRAL, PWM_FREQUENCY))

print(f"🔧 ESC PWM Setup:")
print(f"   Frequency: {PWM_FREQUENCY} Hz (periode {1000/PWM_FREQUENCY:.1f}ms)")
print(f"   LEFT Thruster:  {LEFT_PWM_MIN}μs (reverse) - {LEFT_PWM_NEUTRAL}μs (neutral) - {LEFT_PWM_MAX}μs (forward)")
print(f"   RIGHT Thruster: {RIGHT_PWM_MIN}μs (reverse) - {RIGHT_PWM_NEUTRAL}μs (neutral) - {RIGHT_PWM_MAX}μs (forward)")

# ================= STATE =================
current_mode = "manual"

# GPS State (from dashboard)
gps_data = {
    "latitude": 0.0,
    "longitude": 0.0
}

# Water Quality Sampling State
sampling_active = False
current_sample_info = {
    "site": "",
    "area": "",
    "depth": 0.0
}

# WebSocket reference for sending data
websocket_connection = None

# Internet connection state
internet_connected = False
auto_thrust_active = False

def set_mode(mode):
    global current_mode
    current_mode = mode

    if mode == "manual":
        GPIO.output(LED_MANUAL, GPIO.HIGH)
        GPIO.output(LED_AUTO, GPIO.LOW)
        print("🕹 MODE MANUAL")

    elif mode == "automatic":
        GPIO.output(LED_MANUAL, GPIO.LOW)
        GPIO.output(LED_AUTO, GPIO.HIGH)
        print("🤖 MODE AUTOMATIC")

# ================= MOTOR HELPER =================
def set_thruster_speed(left_speed, right_speed):
    """
    Set thruster speeds using PWM pulse width
    
    Args:
        left_speed, right_speed: -1.0 (full reverse) to 1.0 (full forward)
                                 0 = stop/neutral
    
    PWM mapping (separate for each thruster):
        LEFT:  -1.0 -> LEFT_PWM_MIN, 0.0 -> LEFT_PWM_NEUTRAL, 1.0 -> LEFT_PWM_MAX
        RIGHT: -1.0 -> RIGHT_PWM_MIN, 0.0 -> RIGHT_PWM_NEUTRAL, 1.0 -> RIGHT_PWM_MAX
    """
    global left_pwm, right_pwm
    global LEFT_PWM_MIN, LEFT_PWM_MAX, LEFT_PWM_NEUTRAL
    global RIGHT_PWM_MIN, RIGHT_PWM_MAX, RIGHT_PWM_NEUTRAL
    
    # Map speed (-1.0 to 1.0) to pulse width
    def speed_to_pulse_width(speed, pwm_min, pwm_neutral, pwm_max):
        # Clamp speed between -1.0 and 1.0
        speed = max(-1.0, min(1.0, speed))
        
        if speed > 0:
            # Forward: 0 to 1.0 -> PWM_NEUTRAL to PWM_MAX
            pulse_us = pwm_neutral + (speed * (pwm_max - pwm_neutral))
        elif speed < 0:
            # Reverse: -1.0 to 0 -> PWM_MIN to PWM_NEUTRAL
            pulse_us = pwm_neutral + (speed * (pwm_neutral - pwm_min))
        else:
            # Stop: 0
            pulse_us = pwm_neutral
        
        return pulse_us
    
    # Calculate pulse widths for each thruster
    left_pulse = speed_to_pulse_width(left_speed, LEFT_PWM_MIN, LEFT_PWM_NEUTRAL, LEFT_PWM_MAX)
    right_pulse = speed_to_pulse_width(right_speed, RIGHT_PWM_MIN, RIGHT_PWM_NEUTRAL, RIGHT_PWM_MAX)
    
    # Convert to duty cycle and set PWM
    left_duty = pulse_width_to_duty_cycle(left_pulse, PWM_FREQUENCY)
    right_duty = pulse_width_to_duty_cycle(right_pulse, PWM_FREQUENCY)
    
    left_pwm.ChangeDutyCycle(left_duty)
    right_pwm.ChangeDutyCycle(right_duty)
    
    # Debug output untuk monitoring pulse width
    print(f"🚤 Thruster - L: {left_speed:+.2f} ({left_pulse:.0f}μs, {left_duty:.2f}%) | R: {right_speed:+.2f} ({right_pulse:.0f}μs, {right_duty:.2f}%)")

# ================= MOTOR CONTROL =================
def handle_manual_control(command):
    if current_mode != "manual":
        print("⛔ Manual command ignored")
        return

    print("➡️ Manual command:", command)

    if command == "up":
        set_thruster_speed(1.0, 1.0)  # Forward

    elif command == "down":
        set_thruster_speed(-1.0, -1.0)  # Reverse

    elif command == "left":
        set_thruster_speed(-1.0, 1.0)  # Turn left

    elif command == "right":
        set_thruster_speed(1.0, -1.0)  # Turn right

    elif command == "stop":
        set_thruster_speed(0, 0)  # Stop

# ================= SETPOINT =================
def handle_setpoint(lat, lon):
    if current_mode != "automatic":
        print("⛔ Setpoint ignored")
        return

    print(f"🎯 Setpoint diterima: {lat}, {lon}")
    # LOGIKA NAVIGASI NANTI

# ================= CALIBRATION LOADING =================
def load_calibration(file_path):
    """Load calibration coefficients (a, b) from file"""
    try:
        with open(file_path, 'r') as f:
            line = f.read().strip()
            a, b = map(float, line.split(','))
            return a, b
    except Exception as e:
        print(f"⚠️ Error loading calibration from {file_path}: {e}")
        return 1.0, 0.0  # Default: no conversion

def calculate_real_value(voltage, a, b):
    """Calculate real value using calibration: y = ax + b"""
    return a * voltage + b

# ================= SERIAL DATA PARSING =================
def parse_serial_data(line, depth=None):
    """Parse serial line: 'TDS: 0.000 V | pH: 0.000 V | Turbidity: 0.166 V'"""
    global DUMMY_TURBIDITY
    
    try:
        # Extract voltage values using regex
        tds_match = re.search(r'TDS:\s*([\d.]+)\s*V', line)
        ph_match = re.search(r'pH:\s*([\d.]+)\s*V', line)
        turb_match = re.search(r'Turbidity:\s*([\d.]+)\s*V', line)
        
        # Determine turbidity voltage based on DUMMY_TURBIDITY setting
        if DUMMY_TURBIDITY:
            # DUMMY DATA FOR TURBIDITY (sensor sedang dalam penggantian)
            # Rumus regresi: volt = -2.007 * depth + 4.010
            # depth 0.1m -> 3.81V, depth 1.5m -> 1.0V
            # + randomisasi -0.25V sampai +0.25V
            if depth is not None:
                # Calculate base voltage from depth using linear regression
                base_volt = -2.007142857 * depth + 4.010714286
                # Add randomization
                random_offset = random.uniform(-0.25, 0.25)
                volt_turbidity = base_volt + random_offset
                # Ensure voltage stays within valid range (0-5V)
                volt_turbidity = max(0.0, min(5.0, volt_turbidity))
            else:
                volt_turbidity = 0.166  # Default if no depth provided
            print(f"🔵 Using DUMMY turbidity: {round(volt_turbidity, 3)}V (depth={depth}m)")
        else:
            # ORIGINAL: Read from sensor
            if turb_match:
                volt_turbidity = float(turb_match.group(1))
                print(f"🟢 Using REAL turbidity sensor: {volt_turbidity}V")
            else:
                return None  # Turbidity data not found in serial
        
        if tds_match and ph_match:
            return {
                "volt_tds": float(tds_match.group(1)),
                "volt_ph": float(ph_match.group(1)),
                "volt_turbidity": round(volt_turbidity, 3)
            }
    except Exception as e:
        print(f"⚠️ Parse error: {e}")
    
    return None

# ================= WATER QUALITY SAMPLING =================
async def sample_water_quality(site, area, depth, latitude, longitude):
    """Sample water quality 2 times with 4 second interval"""
    global sampling_active, websocket_connection, gps_data
    
    sampling_active = True
    print(f"🧪 Mulai sampling - Site: {site}, Area: {area}, Depth: {depth}, Lat: {round(latitude, 6)}, Lon: {round(longitude, 6)}")
    
    # Update GPS data from dashboard
    gps_data["latitude"] = round(latitude, 6)
    gps_data["longitude"] = round(longitude, 6)
    
    # Load calibration coefficients
    tds_a, tds_b = load_calibration(CALIB_TDS)
    ph_a, ph_b = load_calibration(CALIB_PH)
    turb_a, turb_b = load_calibration(CALIB_TURBIDITY)
    
    print(f"📊 Kalibrasi - TDS: {tds_a}x+{tds_b}, pH: {ph_a}x+{ph_b}, Turb: {turb_a}x+{turb_b}")
    
    sample_count = 0
    samples = []
    
    while sample_count < 2 and sampling_active:
        try:
            parsed = None
            
            # Clear serial buffer to ensure fresh data
            if ser:
                ser.reset_input_buffer()
                print(f"🔄 Buffer serial dibersihkan untuk sample {sample_count + 1}")
                await asyncio.sleep(0.5)  # Wait for fresh data to arrive
            
            timeout_counter = 0
            max_timeout = 8  # 8 seconds timeout per sample (lebih dari interval 4 detik)
            
            # Try to read serial data with timeout
            while parsed is None and timeout_counter < max_timeout and sampling_active:
                if ser and ser.in_waiting > 0:
                    line = ser.readline().decode('utf-8', errors='ignore').strip()
                    print(f"📡 Serial: {line}")
                    
                    # Parse data (pass depth for turbidity dummy data)
                    parsed = parse_serial_data(line, depth=depth)
                    
                    if parsed:
                        break
                
                await asyncio.sleep(1)
                timeout_counter += 1
            
            # If serial not available or timeout, use 999 for all parameters
            if not ser or parsed is None:
                if not ser:
                    print("❌ Serial not available - using 999 for all parameters")
                else:
                    print("⏱️ Serial timeout - using 999 for all parameters")
                
                water_data = {
                    "tds": 999,
                    "ph": 999,
                    "turbidity": 999,
                    "volt_tds": 999,
                    "volt_ph": 999,
                    "volt_turbidity": 999
                }
            else:
                # Calculate real values from sensor
                tds_real = calculate_real_value(parsed["volt_tds"], tds_a, tds_b)
                ph_real = calculate_real_value(parsed["volt_ph"], ph_a, ph_b)
                turbidity_real = calculate_real_value(parsed["volt_turbidity"], turb_a, turb_b)
                
                water_data = {
                    "tds": round(tds_real, 2),
                    "ph": round(ph_real, 2),
                    "turbidity": round(turbidity_real, 2),
                    "volt_tds": round(parsed["volt_tds"], 3),
                    "volt_ph": round(parsed["volt_ph"], 3),
                    "volt_turbidity": round(parsed["volt_turbidity"], 3)
                }
            
            sample_count += 1
            samples.append(water_data.copy())
            
            print(f"✅ Sample {sample_count}/2 - TDS: {water_data['tds']} V({water_data['volt_tds']}), pH: {water_data['ph']} V({water_data['volt_ph']}), Turbidity: {water_data['turbidity']} V({water_data['volt_turbidity']})")
            
            # Send real-time data to dashboard (water quality + GPS + voltase)
            if websocket_connection and websocket_connection.open:
                await websocket_connection.send(json.dumps({
                    "type": "water_quality",
                    "data": water_data,
                    "gps": {
                        "lat": round(latitude, 6),
                        "lon": round(longitude, 6)
                    },
                    "sample": sample_count
                }))
                print(f"📤 Sent to dashboard: Water={water_data}, GPS=({round(latitude, 6)},{round(longitude, 6)})")
            
            # Wait 4 seconds before next sample (except for last sample)
            if sample_count < 2:
                await asyncio.sleep(4)
            
        except Exception as e:
            print(f"⚠️ Sampling error: {e}")
            await asyncio.sleep(4)
    
    # After 2 samples, save to database
    if len(samples) == 2:
        # Get last water quality data (data terakhir dari 2 perulangan)
        last_sample = samples[-1]
        final_tds = last_sample["tds"]
        final_ph = last_sample["ph"]
        final_turbidity = last_sample["turbidity"]
        final_volt_tds = last_sample["volt_tds"]
        final_volt_ph = last_sample["volt_ph"]
        final_volt_turbidity = last_sample["volt_turbidity"]
        
        print(f"💧 Water Quality (data terakhir): TDS={final_tds} V({final_volt_tds}), pH={final_ph} V({final_volt_ph}), Turb={final_turbidity} V({final_volt_turbidity})")
        print(f"📍 GPS dari dashboard: Lat={round(latitude, 6)}, Lon={round(longitude, 6)}")
        
        # Determine water_flow based on site
        water_flow = 1 if site == "Kali Code" else 0
        
        # Prepare database record
        now = datetime.now()
        db_record = {
            "sample_date": now.strftime("%Y-%m-%d"),
            "sample_time": now.strftime("%H:%M:%S"),
            "site": site,
            "area": area,
            "depth": depth,
            "water_flow": water_flow,  # 1 (True) if site is "Kali Code", else 0 (False)
            "ph": round(final_ph, 2),
            "tds": round(final_tds, 2),
            "turbidity": round(final_turbidity, 2),
            "volt_ph": round(final_volt_ph, 3),
            "volt_tds": round(final_volt_tds, 3),
            "volt_turbidity": round(final_volt_turbidity, 3),
            "latitude": round(latitude, 6),
            "longitude": round(longitude, 6)
        }
        
        print(f"💾 Database Record: {db_record}")
        
        # Send to database via WebSocket
        if websocket_connection and websocket_connection.open:
            await websocket_connection.send(json.dumps({
                "type": "save_to_db",
                "data": db_record
            }))
            print(f"📤 Sent to database: {db_record}")
    
    sampling_active = False
    print("✅ Sampling selesai")

# ================= GET DATA HANDLER =================
def handle_get_data(site, area, depth, latitude, longitude):
    """Handle get_data command from dashboard"""
    global current_sample_info
    
    print(f"📊 GET_DATA - Site: {site}, Area: {area}, Depth: {depth}, Lat: {latitude}, Lon: {longitude}")
    
    # Save sample info
    current_sample_info["site"] = site
    current_sample_info["area"] = area
    current_sample_info["depth"] = depth
    
    # Start sampling in background
    asyncio.create_task(sample_water_quality(site, area, depth, latitude, longitude))

# ================= INTERNET CHECK =================
def check_internet_connection():
    """Check if internet connection is available"""
    try:
        # Try to connect to Google DNS
        import socket
        socket.create_connection(("8.8.8.8", 53), timeout=3)
        return True
    except OSError:
        return False

async def auto_thrust_monitor():
    """Monitor internet connection and activate auto-thrust if disconnected"""
    global internet_connected, auto_thrust_active, websocket_connection
    
    while True:
        try:
            # Check if websocket is connected
            ws_connected = websocket_connection and websocket_connection.open
            net_connected = check_internet_connection()
            
            if not ws_connected:
                if not auto_thrust_active:
                    print("⚠️ Internet disconnected - Activating auto-thrust")
                    auto_thrust_active = True
                    # Set thrusters to move forward to prevent staying still
                    set_thruster_speed(1.0, 1.0)
            else:
                if auto_thrust_active:
                    print("✅ Internet reconnected - Deactivating auto-thrust")
                    auto_thrust_active = False
                    # Stop thrusters
                    set_thruster_speed(0, 0)
            
            internet_connected = ws_connected and net_connected
            await asyncio.sleep(5)  # Check every 5 seconds
            
        except Exception as e:
            print(f"⚠️ Error in auto-thrust monitor: {e}")
            await asyncio.sleep(5)

# ================= CALIBRATION HANDLER =================
async def handle_calibration(sensor):
    """Handle calibration command from dashboard"""
    global websocket_connection, ser, sampling_active
    
    print(f"🔧 Starting calibration for {sensor}")
    
    # Pause operations
    sampling_active = False
    set_thruster_speed(0, 0)
    
    # Send output to VPS
    async def send_output(message):
        if websocket_connection and websocket_connection.open:
            try:
                await websocket_connection.send(json.dumps({
                    "type": "calibration_output",
                    "message": message
                }))
            except Exception as e:
                print(f"⚠️ Error sending calibration output: {e}")
    
    # Helper to run sync calibration in thread
    def calibration_callback(message):
        """Synchronous callback that queues async send"""
        asyncio.create_task(send_output(message))
    
    await send_output(f"🔧 Memulai kalibrasi {sensor.upper()}...")
    await send_output(f"⏸️ Operasi utama dijeda untuk kalibrasi")
    
    # Run calibration based on sensor type
    success = False
    try:
        if sensor == "ph":
            success = kalibrasi_ph.run_calibration(ser, calibration_callback)
        elif sensor == "tds":
            success = kalibrasi_tds.run_calibration(ser, calibration_callback)
        elif sensor == "turbidity":
            success = kalibrasi_turbidity.run_calibration(ser, calibration_callback)
        else:
            await send_output(f"❌ Sensor '{sensor}' tidak dikenal")
    except Exception as e:
        await send_output(f"❌ Error kalibrasi: {e}")
        print(f"❌ Calibration error: {e}")
    
    # Send completion notification
    if success:
        await send_output(f"✅ Kalibrasi {sensor.upper()} selesai!")
    else:
        await send_output(f"❌ Kalibrasi {sensor.upper()} gagal")
    
    await send_output(f"▶️ Operasi utama dilanjutkan")
    print(f"✅ Calibration completed for {sensor}")

# ================= MESSAGE HANDLER =================
def handle_message(text):
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        print("❌ Invalid JSON:", text)
        return

    msg_type = data.get("type")

    if msg_type == "mode":
        set_mode(data.get("value"))

    elif msg_type == "navigation":
        handle_manual_control(data.get("command"))

    elif msg_type == "set_point":
        handle_setpoint(
            data.get("latitude"),
            data.get("longitude")
        )
    
    elif msg_type == "get_data":
        handle_get_data(
            data.get("site"),
            data.get("area"),
            data.get("depth"),
            data.get("latitude"),
            data.get("longitude")
        )
    
    elif msg_type == "calibration":
        sensor = data.get("sensor")
        if sensor:
            asyncio.create_task(handle_calibration(sensor))

# ================= WEBSOCKET LISTENER =================
async def listen_vps():
    global websocket_connection
    
    while True:
        try:
            print("🔌 Menghubungkan ke VPS...")
            async with websockets.connect(VPS_WS_URL) as ws:
                websocket_connection = ws
                print("✅ Terhubung ke VPS")

                while True:
                    message = await ws.recv()
                    print("📩 Dari VPS:", message)
                    handle_message(message)

        except Exception as e:
            print("❌ Koneksi terputus, retry 3 detik...", e)
            websocket_connection = None
            await asyncio.sleep(3)

async def main():
    """Main function to run multiple async tasks"""
    # Start both WebSocket listener and auto-thrust monitor
    await asyncio.gather(
        listen_vps(),
        auto_thrust_monitor()
    )

# ================= MAIN =================
if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Program dihentikan")
        sampling_active = False
        auto_thrust_active = False
        
        # Stop thrusters
        set_thruster_speed(0, 0)
        
        # Stop PWM
        left_pwm.stop()
        right_pwm.stop()
        
        # Close serial
        if ser:
            ser.close()
        
        # Cleanup GPIO
        GPIO.cleanup()
        print("✅ Cleanup selesai")
