#define TDS_PIN A5
#define PH_PIN A3
#define TURB_PIN A1
#define TURB_CONTROL 7

float readAverage(int pin, int samples) {
  long total = 0;
  for (int i = 0; i < samples; i++) {
    total += analogRead(pin);
    delay(20);
  }
  return (total / (float)samples) * (5.0 / 1023.0);
}

void setup() {
  Serial.begin(9600);
  pinMode(TURB_CONTROL, OUTPUT);
  digitalWrite(TURB_CONTROL, LOW);
}

void loop() {

  // ==== TURBIDITY ====
  digitalWrite(TURB_CONTROL, HIGH);
  delay(1000);  // stabilisasi 1 detik

  float turbVolt = readAverage(TURB_PIN, 15);

  digitalWrite(TURB_CONTROL, LOW);
  delay(2000);  // beri waktu offset benar-benar hilang


  // ==== pH ====
  float phVolt = readAverage(PH_PIN, 15);

  delay(500);

  // ==== TDS ====
  float tdsVolt = readAverage(TDS_PIN, 15);


  // ==== OUTPUT ====
  Serial.print("TDS: ");
  Serial.print(tdsVolt, 3);
  Serial.print(" V | pH: ");
  Serial.print(phVolt, 3);
  Serial.print(" V | Turbidity: ");
  Serial.print(turbVolt, 3);
  Serial.println(" V");

  delay(4000); // jeda antar siklus
}
