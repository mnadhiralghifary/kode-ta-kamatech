import serial
import time
import numpy as np
import os
import re

PORT = "/dev/ttyACM0"
BAUDRATE = 9600

def check_serial_port():
    """Cek apakah port serial tersedia"""
    import glob
    ports = glob.glob('/dev/ttyACM*') + glob.glob('/dev/ttyUSB*')
    if not ports:
        print("❌ Tidak ada port serial ditemukan!")
        print("   Pastikan Arduino sudah terhubung dengan kabel USB")
        return False
    else:
        print(f"✅ Port serial ditemukan: {', '.join(ports)}")
        return True

def ambil_data(ser, durasi=10, output_callback=None):
    """
    Ambil data volt selama 'durasi' detik, 
    lalu kembalikan nilai terakhir.
    """
    data = []
    start = time.time()
    lines_received = 0
    
    while time.time() - start < durasi:
        try:
            if ser.in_waiting > 0:  # Check if data is available
                line = ser.readline().decode("utf-8", errors="ignore").strip()
                
                if line:  # If line is not empty
                    lines_received += 1
                    if output_callback:
                        output_callback(f"📡 Data diterima: {line}")
                    
                    # Format: 'TDS: 0.000 V | pH: 0.000 V | Turbidity: 0.166 V'
                    if "Turbidity:" in line:
                        # Gunakan regex untuk parsing yang lebih robust
                        turb_match = re.search(r'Turbidity:\s*([\d.]+)\s*V', line)
                        if turb_match:
                            turb_volt = float(turb_match.group(1))
                            data.append(turb_volt)
                            if output_callback:
                                output_callback(f"✅ Turbidity volt terbaca: {turb_volt:.3f} V")
                        else:
                            if output_callback:
                                output_callback(f"⚠️ Format Turbidity tidak sesuai dalam: {line}")
        except Exception as e:
            if output_callback:
                output_callback(f"⚠️ Error membaca serial: {e}")
    
    if lines_received == 0:
        if output_callback:
            output_callback(f"❌ Tidak ada data diterima dalam {durasi} detik!")
            output_callback(f"   Pastikan Arduino terhubung di port {PORT}")
    
    return data[-1] if data else None

def run_calibration(ser=None, output_callback=None):
    """
    Jalankan kalibrasi Turbidity dengan callback untuk output
    output_callback: fungsi untuk mengirim output ke VPS
    """
    def send_output(msg):
        if output_callback:
            output_callback(msg)
        print(msg)
    
    try:
        should_close = False
        if ser is None:
            # Cek port serial dulu
            send_output("🔍 Memeriksa koneksi serial...")
            if not check_serial_port():
                return False
            
            send_output(f"🔌 Membuka port {PORT}...")
            ser = serial.Serial(PORT, BAUDRATE, timeout=1)
            time.sleep(2)
            should_close = True
            send_output("✅ Port serial terbuka")
        
        send_output("=== Kalibrasi Sensor Turbidity ===")
        send_output("Langkah 1: Masukkan probe ke larutan 0 NTU")
        send_output("Tekan Enter jika sudah siap...")
        input()  # Wait for user confirmation
        
        send_output("📊 Membaca data sensor 0 NTU...")
        volt_0ntu = ambil_data(ser, durasi=10, output_callback=send_output)
        if volt_0ntu is None:
            send_output("❌ Error: Tidak dapat membaca data sensor")
            send_output("   Periksa koneksi Arduino dan pastikan program Arduino berjalan")
            return False
        send_output(f"✅ Volt 0 NTU = {volt_0ntu:.3f} V")
        
        send_output("\nLangkah 2: Bilas probe, lalu masukkan ke larutan 4000 NTU")
        send_output("Tekan Enter jika sudah siap...")
        input()  # Wait for user confirmation
        
        send_output("📊 Membaca data sensor 4000 NTU...")
        volt_4000ntu = ambil_data(ser, durasi=10, output_callback=send_output)
        if volt_4000ntu is None:
            send_output("❌ Error: Tidak dapat membaca data sensor")
            send_output("   Periksa koneksi Arduino dan pastikan program Arduino berjalan")
            return False
        send_output(f"✅ Volt 4000 NTU = {volt_4000ntu:.3f} V")
        
        # Linear regression
        x = np.array([volt_0ntu, volt_4000ntu])
        y = np.array([0, 4000])
        a, b = np.polyfit(x, y, 1)

        
        send_output(f"Persamaan kalibrasi: Turbidity = {a:.4f} * V + {b:.4f}")
        
        # Save to file
        calib_file = os.path.join(os.path.dirname(__file__), "kalibrasi_turbidity.txt")
        with open(calib_file, "w") as f:
            f.write(f"{a},{b}")
        
        send_output(f"✅ Kalibrasi Turbidity selesai dan disimpan ke {calib_file}")
        
        if should_close:
            ser.close()
        
        return True
        
    except Exception as e:
        send_output(f"❌ Error kalibrasi Turbidity: {e}")
        return False

def main():
    run_calibration()

if __name__ == "__main__":
    main()
