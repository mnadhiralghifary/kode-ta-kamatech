# ESC/THRUSTER CALIBRATION GUIDE

## Overview
Program ESC thruster sekarang menggunakan PWM langsung dengan periode (pulse width) dalam mikrodetik (μs) yang bisa dikalibrasi manual.

## File-file Terkait
1. **raspi6.py** - Program utama ASV
2. **esc_config.txt** - File konfigurasi ESC (nilai PWM)
3. **calibrate_esc.py** - Tool untuk kalibrasi ESC

## Cara Kalibrasi ESC

### Metode 1: Edit Manual (Cepat)
Edit file `esc_config.txt` dan ubah nilai sesuai kebutuhan:

```ini
PWM_FREQUENCY=50
PWM_MIN=900
PWM_NEUTRAL=1050
PWM_MAX=1200
```

**Parameter:**
- `PWM_FREQUENCY`: Frekuensi PWM dalam Hz (biasanya 50Hz, tidak perlu diubah)
- `PWM_MIN`: Pulse width untuk full reverse (dalam mikrodetik/μs)
- `PWM_NEUTRAL`: Pulse width untuk stop/neutral (dalam mikrodetik/μs)
- `PWM_MAX`: Pulse width untuk full forward (dalam mikrodetik/μs)

**Nilai Standar ESC:**
- Standard ESC: MIN=1000, NEUTRAL=1500, MAX=2000
- BlueRobotics T200: MIN=900, NEUTRAL=1050, MAX=1200 (default)

### Metode 2: Menggunakan Tool Kalibrasi (Interaktif)
```bash
python3 calibrate_esc.py
```

Tool ini akan memandu Anda melalui proses kalibrasi:
1. Test nilai neutral (stop)
2. Test nilai minimum (full reverse)
3. Test nilai maximum (full forward)
4. Simpan konfigurasi ke `esc_config.txt`

**⚠️ PENTING SAAT KALIBRASI:**
- Pastikan thruster di dalam air atau di tempat aman
- Siap mematikan power jika ada masalah
- Mulai dari nilai yang aman (dekat neutral)
- Ubah nilai secara bertahap

## Cara Kerja PWM

### Rumus Konversi
```
Duty Cycle (%) = (Pulse Width μs / Period μs) × 100
Period μs = 1,000,000 / Frequency Hz
```

Contoh untuk 50Hz:
- Period = 1,000,000 / 50 = 20,000μs (20ms)
- PWM 1500μs = (1500/20000) × 100 = 7.5% duty cycle

### Mapping Speed ke Pulse Width
Program memetakan speed (-1.0 to +1.0) ke pulse width:

```
Speed Range:
  -1.0 = Full Reverse  → PWM_MIN (contoh: 900μs)
   0.0 = Stop/Neutral  → PWM_NEUTRAL (contoh: 1050μs)
  +1.0 = Full Forward  → PWM_MAX (contoh: 1200μs)
```

## Testing

### Test Manual Control
Setelah kalibrasi, jalankan program utama:
```bash
python3 raspi6.py
```

Dari dashboard, test dengan manual control:
- **UP** = Forward (speed +1.0)
- **DOWN** = Reverse (speed -1.0)
- **LEFT** = Turn left (L: -1.0, R: +1.0)
- **RIGHT** = Turn right (L: +1.0, R: -1.0)
- **STOP** = Stop (speed 0.0)

### Troubleshooting

**Problem: Thruster tidak bergerak**
- Cek koneksi ESC ke GPIO pin 12 dan 13
- Cek power supply ESC
- Pastikan nilai PWM dalam range ESC (lihat datasheet)

**Problem: Thruster bergerak terbalik**
- Swap kabel motor (tukar kutub + dan -)
- Atau swap nilai PWM_MIN dan PWM_MAX di config

**Problem: Thruster tidak berhenti di neutral**
- Adjust nilai PWM_NEUTRAL di config
- Coba nilai 1500μs (standar) atau 1050μs (BlueRobotics)

**Problem: Thruster overspeed atau tidak responsive**
- Adjust range PWM_MIN dan PWM_MAX
- Kurangi jarak antara min-max untuk gerakan lebih halus
- Perbesar jarak untuk power maksimal

## Technical Details

### Pin Configuration
- LEFT_PIN = GPIO 12 (PWM0)
- RIGHT_PIN = GPIO 13 (PWM1)

### PWM Hardware
Raspberry Pi GPIO PWM:
- Hardware PWM lebih akurat dari software PWM
- Frequency: 50Hz (periode 20ms)
- Range: 0-100% duty cycle

### ESC Signal
ESC menggunakan servo-style PWM signal:
- Pulse width menentukan speed
- Signal dikirim setiap 20ms (50Hz)
- Range pulse width tergantung ESC (lihat datasheet)

## References
- [RPi.GPIO PWM Documentation](https://sourceforge.net/p/raspberry-gpio-python/wiki/PWM/)
- [BlueRobotics T200 Thruster Manual](https://bluerobotics.com/store/thrusters/t100-t200-thrusters/t200-thruster-r2-rp/)
- [ESC PWM Signal Explanation](https://www.rcgroups.com/forums/showthread.php?1871158-Explanation-of-PWM-Frequency-for-ESCs)

---
Last updated: 2026-02-17
