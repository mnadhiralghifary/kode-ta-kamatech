#!/usr/bin/env python3
"""
ESC CALIBRATION TOOL
====================
Tool untuk mengkalibrasi ESC thruster secara manual

CARA PENGGUNAAN:
1. Jalankan program ini: python3 calibrate_esc.py
2. Ikuti instruksi di layar
3. Test berbagai pulse width untuk menemukan nilai optimal
4. Nilai akan disimpan ke esc_config.txt

PENTING: 
- Pastikan thruster di air atau di tempat aman saat kalibrasi
- ESC harus sudah terhubung ke Raspberry Pi di pin 12 dan 13
"""

import RPi.GPIO as GPIO
import time
import os

# Pin setup
LEFT_PIN = 12
RIGHT_PIN = 13
PWM_FREQUENCY = 50  # Hz

# Setup GPIO
GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)
GPIO.setup(LEFT_PIN, GPIO.OUT)
GPIO.setup(RIGHT_PIN, GPIO.OUT)

# Create PWM instances
left_pwm = GPIO.PWM(LEFT_PIN, PWM_FREQUENCY)
right_pwm = GPIO.PWM(RIGHT_PIN, PWM_FREQUENCY)

def pulse_width_to_duty_cycle(pulse_us, frequency=50):
    """Convert pulse width (μs) to duty cycle (%)"""
    period_us = 1000000.0 / frequency
    duty_cycle = (pulse_us / period_us) * 100.0
    return duty_cycle

def set_pulse_width(pwm_obj, pulse_us):
    """Set PWM pulse width in microseconds"""
    duty = pulse_width_to_duty_cycle(pulse_us, PWM_FREQUENCY)
    pwm_obj.ChangeDutyCycle(duty)
    return duty

def test_thruster(pwm_obj, name, pulse_us):
    """Test single thruster at specific pulse width"""
    print(f"\n🚤 Testing {name} thruster at {pulse_us}μs...")
    duty = set_pulse_width(pwm_obj, pulse_us)
    print(f"   Duty cycle: {duty:.2f}%")
    print(f"   Observe thruster behavior...")
    time.sleep(3)
    # Return to neutral
    set_pulse_width(pwm_obj, 1500)

def save_config(left_config, right_config, frequency=50):
    """Save ESC configuration to file with separate left/right values"""
    config_file = os.path.join(os.path.dirname(__file__), "esc_config.txt")
    
    content = f"""# ESC/THRUSTER PWM CONFIGURATION
# ================================
# File ini untuk kalibrasi ESC thruster
# Ubah nilai sesuai dengan ESC yang digunakan
#
# Format: parameter=nilai
# Nilai dalam mikrodetik (μs)
#
# Konfigurasi saat ini (hasil kalibrasi):
# CATATAN: Thruster kiri dan kanan bisa memiliki kalibrasi berbeda

PWM_FREQUENCY={frequency}

# LEFT THRUSTER (Pin 12)
LEFT_PWM_MIN={left_config['min']}
LEFT_PWM_NEUTRAL={left_config['neutral']}
LEFT_PWM_MAX={left_config['max']}

# RIGHT THRUSTER (Pin 13)
RIGHT_PWM_MIN={right_config['min']}
RIGHT_PWM_NEUTRAL={right_config['neutral']}
RIGHT_PWM_MAX={right_config['max']}
"""
    
    with open(config_file, 'w') as f:
        f.write(content)
    
    print(f"\n✅ Configuration saved to {config_file}")

def calibrate_thruster(pwm_obj, name):
    """Calibrate a single thruster and return its configuration"""
    print("\n" + "=" * 60)
    print(f"CALIBRATING {name} THRUSTER")
    print("=" * 60)
    
    # Step 1: Find neutral/stop position
    print("\n" + "-" * 60)
    print("STEP 1: Find NEUTRAL (STOP) position")
    print("-" * 60)
    print("Typical values: 1500μs (standard ESC) or 1050μs (BlueRobotics)")
    
    while True:
        try:
            neutral = int(input(f"\nEnter NEUTRAL pulse width for {name} (μs) [default 1500]: ") or "1500")
            test_thruster(pwm_obj, name, neutral)
            
            confirm = input(f"Is {name} thruster stopped? (y/n): ").lower()
            if confirm == 'y':
                break
        except ValueError:
            print("❌ Invalid input! Enter a number.")
    
    print(f"✅ {name} NEUTRAL set to {neutral}μs")
    
    # Step 2: Find minimum (reverse)
    print("\n" + "-" * 60)
    print("STEP 2: Find MINIMUM (FULL REVERSE) position")
    print("-" * 60)
    print("Typical values: 1000μs (standard) or 900μs (BlueRobotics)")
    print("⚠️  Start with value close to neutral, gradually decrease!")
    
    while True:
        try:
            minimum = int(input(f"\nEnter MINIMUM pulse width for {name} (μs) [default {neutral-100}]: ") or str(neutral-100))
            test_thruster(pwm_obj, name, minimum)
            
            confirm = input(f"Is this full reverse for {name}? (y/n): ").lower()
            if confirm == 'y':
                break
        except ValueError:
            print("❌ Invalid input! Enter a number.")
    
    print(f"✅ {name} MINIMUM set to {minimum}μs")
    
    # Step 3: Find maximum (forward)
    print("\n" + "-" * 60)
    print("STEP 3: Find MAXIMUM (FULL FORWARD) position")
    print("-" * 60)
    print("Typical values: 2000μs (standard) or 1200μs (BlueRobotics)")
    print("⚠️  Start with value close to neutral, gradually increase!")
    
    while True:
        try:
            maximum = int(input(f"\nEnter MAXIMUM pulse width for {name} (μs) [default {neutral+100}]: ") or str(neutral+100))
            test_thruster(pwm_obj, name, maximum)
            
            confirm = input(f"Is this full forward for {name}? (y/n): ").lower()
            if confirm == 'y':
                break
        except ValueError:
            print("❌ Invalid input! Enter a number.")
    
    print(f"✅ {name} MAXIMUM set to {maximum}μs")
    
    return {
        'min': minimum,
        'neutral': neutral,
        'max': maximum
    }

def main():
    print("=" * 60)
    print("ESC CALIBRATION TOOL - KAMATECH ASV")
    print("=" * 60)
    print("\n⚠️  PENTING: Pastikan thruster di air atau di tempat aman!")
    print("⚠️  PENTING: Siap untuk mematikan power jika ada masalah!")
    print("\n📝 Kalibrasi akan dilakukan untuk LEFT dan RIGHT thruster secara terpisah")
    
    input("\nTekan ENTER untuk mulai kalibrasi...")
    
    # Start PWM at neutral (1500μs = safe for most ESC)
    left_pwm.start(pulse_width_to_duty_cycle(1500, PWM_FREQUENCY))
    right_pwm.start(pulse_width_to_duty_cycle(1500, PWM_FREQUENCY))
    
    print("\n🔧 Starting PWM at 1500μs (neutral for most ESC)")
    time.sleep(2)
    
    # Calibrate LEFT thruster
    left_config = calibrate_thruster(left_pwm, "LEFT")
    
    # Calibrate RIGHT thruster
    right_config = calibrate_thruster(right_pwm, "RIGHT")
    
    # Summary and save
    print("\n" + "=" * 60)
    print("CALIBRATION SUMMARY")
    print("=" * 60)
    print(f"PWM_FREQUENCY: {PWM_FREQUENCY} Hz")
    print("\nLEFT THRUSTER:")
    print(f"  PWM_MIN:     {left_config['min']}μs (full reverse)")
    print(f"  PWM_NEUTRAL: {left_config['neutral']}μs (stop)")
    print(f"  PWM_MAX:     {left_config['max']}μs (full forward)")
    print("\nRIGHT THRUSTER:")
    print(f"  PWM_MIN:     {right_config['min']}μs (full reverse)")
    print(f"  PWM_NEUTRAL: {right_config['neutral']}μs (stop)")
    print(f"  PWM_MAX:     {right_config['max']}μs (full forward)")
    print("=" * 60)
    
    save = input("\nSave this configuration? (y/n): ").lower()
    if save == 'y':
        save_config(left_config, right_config, PWM_FREQUENCY)
        print("\n✅ Configuration saved! You can now use raspi6.py")
    else:
        print("\n⚠️  Configuration not saved.")
    
    # Cleanup
    print("\n🛑 Returning to neutral and stopping...")
    set_pulse_width(left_pwm, left_config['neutral'])
    set_pulse_width(right_pwm, right_config['neutral'])
    time.sleep(1)
    
    left_pwm.stop()
    right_pwm.stop()
    GPIO.cleanup()
    print("✅ Cleanup done. Calibration complete!")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n🛑 Calibration interrupted!")
        left_pwm.stop()
        right_pwm.stop()
        GPIO.cleanup()
        print("✅ Cleanup done.")
