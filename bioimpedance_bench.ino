/*
  Bioimpedance bench acquisition prototype
  ESP32 DevKit V1 + ADS1115 + conditioned analog outputs from an AD620/LM358 front end.

  SAFETY / SCOPE:
  - BENCH PHANTOM ONLY. Never connect this prototype to a person or animal.
  - This is NOT a medical device and does NOT detect or diagnose internal bleeding.
  - ADS1115 inputs must remain between GND and VDD (3.3 V in this setup).
  - A0: conditioned AD620 output, biased within 0..3.3 V.
  - A1: conditioned shunt-voltage output, biased within 0..3.3 V.
  - Both channels must be low-pass/anti-alias filtered and safely scaled.
  - No electrode multiplexer or current-source switching is implemented here.
    Eight-electrode EIT scanning requires a separately designed and verified
    switching/current-injection circuit and cannot be inferred from the parts list.

  Serial protocol:
  RAW,millis,ad620_V,shunt_V
  Send 'b' to set a new baseline from the current impedance estimate.
*/

#include <Wire.h>
#include <Adafruit_ADS1X15.h>

Adafruit_ADS1115 ads;

static const int I2C_SDA = 21;
static const int I2C_SCL = 22;

// Set these only from measurements of your BENCH phantom circuit.
static const float AD620_GAIN = 10.0f;       // Replace with measured gain.
static const float SHUNT_OHMS = 1000.0f;     // Replace with actual bench shunt.
static const float ADS_FSR_VOLTS = 4.096f;   // PGA setting below; inputs still must stay 0..3.3 V.

float baselineOhms = NAN;
const uint16_t WINDOW_SAMPLES = 160;

float readVoltage(uint8_t channel) {
  int16_t raw = ads.readADC_SingleEnded(channel);
  return ads.computeVolts(raw);
}

float getRmsAc(uint8_t channel, uint16_t n) {
  // Remove DC bias, then calculate AC RMS.
  double sum = 0.0;
  double sumSq = 0.0;
  float samples[WINDOW_SAMPLES];

  for (uint16_t i = 0; i < n; i++) {
    float v = readVoltage(channel);
    samples[i] = v;
    sum += v;
    delayMicroseconds(500);
  }

  double mean = sum / n;
  for (uint16_t i = 0; i < n; i++) {
    double ac = samples[i] - mean;
    sumSq += ac * ac;
  }
  return sqrt(sumSq / n);
}

void setup() {
  Serial.begin(115200);
  delay(500);

  Wire.begin(I2C_SDA, I2C_SCL);
  if (!ads.begin(0x48, &Wire)) {
    Serial.println("ERROR,ADS1115_NOT_FOUND");
    while (true) delay(1000);
  }

  ads.setGain(GAIN_ONE);       // +/-4.096 V range; never exceed the 3.3 V supply rails.
  ads.setDataRate(RATE_ADS1115_860SPS);

  Serial.println("# Bioimpedance bench acquisition started");
  Serial.println("# A0=AD620 conditioned output; A1=shunt conditioned output");
  Serial.println("# Send b to set baseline. No human connection.");
}

void loop() {
  if (Serial.available()) {
    char c = Serial.read();
    if (c == 'b' || c == 'B') {
      // Baseline is set on the next valid measurement.
      baselineOhms = -1.0f;
      Serial.println("# BASELINE_REQUESTED");
    }
  }

  float ad620Rms = getRmsAc(0, WINDOW_SAMPLES);
  float shuntRms = getRmsAc(1, WINDOW_SAMPLES);

  if (AD620_GAIN <= 0 || SHUNT_OHMS <= 0 || shuntRms < 0.00001f) {
    Serial.println("ERROR,INVALID_CALIBRATION_OR_LOW_SIGNAL");
    delay(100);
    return;
  }

  float tissueVoltageRms = ad620Rms / AD620_GAIN;
  float currentRms = shuntRms / SHUNT_OHMS;
  float impedanceOhms = tissueVoltageRms / currentRms;

  if (baselineOhms == -1.0f || isnan(baselineOhms)) {
    baselineOhms = impedanceOhms;
    Serial.println("# BASELINE_SET");
  }

  float deltaPct = 100.0f * (impedanceOhms - baselineOhms) / baselineOhms;

  Serial.print("RAW,");
  Serial.print(millis());
  Serial.print(",");
  Serial.print(ad620Rms, 6);
  Serial.print(",");
  Serial.print(shuntRms, 6);
  Serial.print(",");
  Serial.print(impedanceOhms, 3);
  Serial.print(",");
  Serial.println(deltaPct, 3);

  delay(50);
}
