# Kode-TA-Kamatech

Folder ini berisi kode utama untuk sistem ASV KAMATECH untuk TA Nadhir dulu sementara:

- program Raspberry Pi untuk kontrol kapal, pembacaan sensor, dan komunikasi ke dashboard/VPS,
- program Arduino untuk membaca sensor air dan mengirimkan data mentah via serial,
- skrip pengiriman GPS berbasis HTTP,
- utilitas kalibrasi sensor dan ESC/thruster,
- utilitas server/database untuk menerima data dari Raspberry Pi.

## Ringkasan Alur Sistem

1. Arduino menjalankan `sensor_air.ino` untuk membaca sensor TDS, pH, dan turbidity.
2. Arduino mengirim data tegangan sensor ke Raspberry Pi melalui serial USB.
3. Raspberry Pi menjalankan `raspi6.py` untuk:
	- membaca data serial dari Arduino,
	- mengonversi tegangan menjadi nilai sensor menggunakan file kalibrasi,
	- mengontrol thruster kiri dan kanan lewat PWM GPIO,
	- menerima perintah dari dashboard melalui WebSocket,
	- mengirim data hasil sampling ke server/database.
4. Posisi GPS dapat dikirim terpisah melalui `sendgps.sh`.
5. Server FastAPI pada `main5.py` menjadi penghubung dashboard, Raspberry Pi, dan database MariaDB.

## Daftar File dan Fungsinya

### 1. Kode Raspberry Pi

#### `raspi6.py`
Program utama Raspberry Pi.

Fungsi utama:
- menghubungkan Raspberry Pi ke VPS/dashboard lewat WebSocket (`/ws/raspi`),
- menerima mode operasi manual dan automatic,
- mengontrol dua thruster melalui GPIO 12 dan GPIO 13 dengan PWM,
- membaca data serial Arduino dari `/dev/ttyACM0`,
- mem-parse format serial seperti `TDS: ... | pH: ... | Turbidity: ...`,
- memuat hasil kalibrasi dari file `kalibrasi_ph.txt`, `kalibrasi_tds.txt`, dan `kalibrasi_turbidity.txt`,
- melakukan sampling kualitas air sebanyak 2 kali, lalu mengirim hasil akhirnya ke database melalui WebSocket,
- menjalankan kalibrasi sensor pH, TDS, atau turbidity saat diminta dashboard,
- memantau koneksi internet/WebSocket dan mengaktifkan `auto-thrust` saat koneksi terputus.

File ini adalah entry point utama sistem di Raspberry Pi.

#### `bacaserial.py`
Skrip sederhana untuk debug pembacaan serial dari Arduino.

Fungsi utama:
- membuka port `/dev/ttyACM0` pada baudrate 9600,
- menampilkan semua baris data serial yang diterima,
- dipakai untuk memastikan Arduino sudah mengirim data sensor dengan format yang benar.

Gunakan file ini saat ingin mengecek koneksi serial saja, tanpa menjalankan seluruh sistem `raspi6.py`.

#### `kalibrasi_ph.py`
Skrip kalibrasi sensor pH.

Fungsi utama:
- membaca tegangan pH dari Arduino melalui serial,
- meminta pengukuran pada dua larutan referensi: pH 4.01 dan pH 9.18,
- menghitung persamaan linear kalibrasi `pH = a * V + b`,
- menyimpan koefisien ke file `kalibrasi_ph.txt`.

#### `kalibrasi_tds.py`
Skrip kalibrasi sensor TDS.

Fungsi utama:
- membaca tegangan TDS dari Arduino,
- menggunakan dua titik kalibrasi: 0 ppm dan 300 ppm,
- menghitung persamaan linear `TDS = a * V + b`,
- menyimpan koefisien ke file `kalibrasi_tds.txt`.

#### `kalibrasi_turbidity.py`
Skrip kalibrasi sensor turbidity.

Fungsi utama:
- membaca tegangan turbidity dari Arduino,
- menggunakan dua titik kalibrasi: 0 NTU dan 4000 NTU,
- menghitung persamaan linear `Turbidity = a * V + b`,
- menyimpan koefisien ke file `kalibrasi_turbidity.txt`.

#### `calibrate_esc.py`
Program utama untuk kalibrasi ESC/thruster.

Fungsi utama:
- menguji thruster kiri dan kanan secara terpisah,
- membantu mencari nilai PWM minimum, netral, dan maksimum,
- menggunakan GPIO 12 untuk thruster kiri dan GPIO 13 untuk thruster kanan,
- menyimpan hasil kalibrasi ke file `esc_config.txt`.

File ini dipakai sebelum `raspi6.py` jika karakter ESC atau thruster belum diketahui dengan pasti.

#### `esc_config.txt`
File konfigurasi hasil kalibrasi ESC.

Berisi parameter:
- `PWM_FREQUENCY`,
- `LEFT_PWM_MIN`, `LEFT_PWM_NEUTRAL`, `LEFT_PWM_MAX`,
- `RIGHT_PWM_MIN`, `RIGHT_PWM_NEUTRAL`, `RIGHT_PWM_MAX`.

File ini dibaca oleh `raspi6.py` saat startup untuk menentukan mapping kecepatan thruster kiri dan kanan.

#### `ESC_CALIBRATION_README.md`
Dokumentasi tambahan khusus kalibrasi ESC/thruster.

Isinya menjelaskan:
- konsep PWM berbasis pulse width,
- contoh nilai standar ESC,
- cara menjalankan `calibrate_esc.py`,
- troubleshooting dasar saat thruster tidak merespons normal.

### 2. Kode Arduino

#### `sensor_air.ino`
Program Arduino untuk membaca sensor air dan mengirim hasil bacaan ke Raspberry Pi via serial.

Fungsi utama:
- membaca sensor TDS pada pin `A5`,
- membaca sensor pH pada pin `A3`,
- membaca sensor turbidity pada pin `A1`,
- mengontrol pin `TURB_CONTROL` pada pin digital `7` untuk menyalakan/mematikan pembacaan turbidity,
- melakukan averaging beberapa kali pembacaan analog agar data lebih stabil,
- mengirim data serial dalam format teks seperti:

```text
TDS: 0.000 V | pH: 0.000 V | Turbidity: 0.166 V
```

File ini adalah sumber data mentah sensor untuk Raspberry Pi.

### 3. HTTP GPS

#### `sendgps.sh`
Skrip shell untuk mengirim data GPS lewat HTTP secara periodik.

Fungsi utama:
- mengambil lokasi dari perangkat Android/Termux menggunakan `termux-location -p gps`,
- mengekstrak `latitude`, `longitude`, dan `altitude` dengan `jq`,
- mengirim data ke Raspberry Pi melalui HTTP POST ke endpoint `http://PI_IP:PI_PORT/gps`,
- mengulang pengiriman setiap 1 detik.

Skrip ini cocok dipakai jika GPS diambil dari perangkat lain, bukan langsung dari Raspberry Pi.

### 4. Kode Kalibrasi ESC

#### `calibrate_esc.py`
Kode utama kalibrasi ESC.

Penjelasan singkat:
- menjalankan kalibrasi interaktif lewat terminal,
- menguji nilai pulse width dalam mikrodetik,
- mencari titik `neutral`, `full reverse`, dan `full forward`,
- menyimpan hasilnya agar bisa langsung dipakai oleh `raspi6.py`.

#### `esc_config.txt`
File hasil kalibrasi yang dipakai program utama.

#### `ESC_CALIBRATION_README.md`
Dokumentasi detail pendukung untuk proses kalibrasi ESC.

### 5. Server dan Database

#### `main5.py`
Server FastAPI untuk komunikasi dashboard dan Raspberry Pi.

Fungsi utama:
- menyediakan WebSocket `/ws/dashboard` untuk client dashboard,
- menyediakan WebSocket `/ws/raspi` untuk Raspberry Pi,
- meneruskan command dari dashboard ke Raspberry Pi,
- menerima data kualitas air dari Raspberry Pi,
- menyimpan data ke database MariaDB tabel `maindata_kamatech`,
- meneruskan data GPS realtime, hasil sampling, dan output kalibrasi ke dashboard.

File ini berperan sebagai bridge antara frontend dashboard, Raspberry Pi, dan database.

#### `coba_db.py`
Skrip uji koneksi dan insert database.

Fungsi utama:
- membuat koneksi ke MariaDB,
- menjalankan satu perintah `INSERT` contoh ke tabel `maindata_kamatech`,
- digunakan untuk memastikan konfigurasi database sudah benar.

## File Utama yang Paling Sering Dipakai

- `raspi6.py`: program utama di Raspberry Pi.
- `sensor_air.ino`: program utama di Arduino.
- `sendgps.sh`: pengirim GPS via HTTP.
- `calibrate_esc.py`: program utama kalibrasi ESC.
- `kalibrasi_ph.py`, `kalibrasi_tds.py`, `kalibrasi_turbidity.py`: program kalibrasi masing-masing sensor.
- `bacaserial.py`: pengecekan data serial Arduino.

## Cara Pakai Singkat

### Menjalankan Arduino
Upload `sensor_air.ino` ke board Arduino yang terhubung dengan sensor.

### Menjalankan Raspberry Pi utama
```bash
python3 raspi6.py
```

### Mengecek serial dari Arduino
```bash
python3 bacaserial.py
```

### Kalibrasi sensor
```bash
python3 kalibrasi_ph.py
python3 kalibrasi_tds.py
python3 kalibrasi_turbidity.py
```

### Kalibrasi ESC
```bash
python3 calibrate_esc.py
```

### Menjalankan server FastAPI
```bash
uvicorn main5:app --host 0.0.0.0 --port 8000
```

### Menjalankan pengirim GPS HTTP
```bash
bash sendgps.sh
```

## Catatan Penting

- Port serial default di skrip Python adalah `/dev/ttyACM0` dengan baudrate `9600`.
- `raspi6.py` akan tetap berjalan meskipun serial gagal terhubung, tetapi data sensor akan fallback ke nilai dummy/error tertentu.
- File kalibrasi sensor harus tersedia jika ingin hasil pembacaan dikonversi dari tegangan ke satuan nyata dengan benar.
- Kalibrasi ESC kiri dan kanan disimpan terpisah karena respons thruster bisa berbeda.
