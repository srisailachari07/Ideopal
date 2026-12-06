"""
hardware_guide.py - step by step set-up for the hardware a student actually has on the table.

Each entry says: what it is, how to connect and install it (in order), a short test program or test procedure,
what the student should see, what to do if it fails, and the safety points. Used by the Lab setup page, the plan page
(matched to the student's own parts list) and the build sections (matched to the words in the section).
"""
import re

HW = {}


def H(key, name, words, what, steps, test, expect, fails, safety=""):
    HW[key] = {"name": name, "words": words, "what": what, "steps": steps, "test": test, "expect": expect,
               "fails": fails, "safety": safety}


UNO_NOTE = "Test with an Arduino Uno. For an ESP32 use the pin numbers printed on your board."

H("breadboard", "Breadboard and jumper wires", r"bread ?board|jumper|prototyp",
  "The plug-in board where you build circuits without soldering.",
  ["Look at the board: the two long rows at the edges (marked + and -) are the power rails and run along the whole board. "
   "In the middle, each short column of 5 holes (a to e, and f to j) is connected inside. The gap in the middle is not connected.",
   "Plug the + wire from your supply or board into a + rail and the - wire into a - rail. Red is + and black is - by habit.",
   "Place a part so that its legs sit in different columns, never two legs in the same column (that joins them).",
   "Connect an LED: long leg (anode) to a column, a 220 ohm resistor from that column to the + rail; short leg to the - rail. "
   "Never connect an LED without a resistor.",
   "Check every wire against your circuit diagram before you switch the power on."],
  "Power the rail from 5V of the board: the LED with its resistor should glow.",
  "The LED glows steadily.",
  "LED does not glow: turn it around (it only works one way), check the resistor is in the same column as the LED leg, "
  "and check the - rail is connected to GND of the board.",
  "Switch the power off before you change any wiring. Never put the + and - rails together.")

H("multimeter", "Digital multimeter", r"multi ?meter|\bdmm\b|continuity",
  "The tool that tells you whether a wire is connected and what voltage is present.",
  ["Plug the black probe into COM and the red probe into the socket marked V (or VΩmA).",
   "Voltage: turn the dial to V with a straight line (DC) at 20 V. Touch red to + and black to - of the battery or supply. "
   "The screen shows the voltage. A 5 V board pin should read about 4.8 to 5.2 V.",
   "Continuity (is this wire broken?): turn the dial to the beep symbol. Touch both ends of the wire. A beep means connected.",
   "Resistance: switch the power OFF, turn the dial to the ohm symbol, touch both ends of the resistor and read the value.",
   "Always measure voltage before you connect an expensive sensor, so you know the supply is right."],
  "Measure a 1.5 V AA cell on the 20 V DC range.",
  "The screen shows about 1.4 to 1.6.",
  "Reads 0: the probes are in the wrong sockets or the dial is on the wrong range. Reads a negative number: the probes are swapped, "
  "which is harmless.",
  "Never measure resistance or continuity on a circuit that is powered. Never use the current (A) socket to measure voltage.")

H("power", "Power supply and safe wiring", r"power supply|adapter|battery|supply|voltage regulator|buck|boost|7805|\bvcc\b",
  "Giving every part the right voltage, which is the most common reason parts burn out.",
  ["Write down the voltage each part needs, from its datasheet or the seller's page: Arduino Uno 5 V, ESP32 3.3 V logic, "
   "most sensor modules 3.3 V or 5 V, motors 6 to 12 V, SIM800L 3.7 to 4.2 V.",
   "Use USB (5 V) for the microcontroller and sensors. Use a separate supply or battery for motors, relays and anything that "
   "pulls more than 500 mA.",
   "Join the GND of every supply together (common ground). Without this the signals do not work.",
   "ESP32, ESP8266 and Raspberry Pi pins are 3.3 V only: never connect 5 V to their input pins. Use a voltage divider "
   "(10 k and 20 k resistors) or a level-shifter module.",
   "Check polarity with the multimeter before you connect a battery: a reversed battery can destroy the board in a second."],
  "Measure the board's 5V pin and GND pin with a multimeter after you plug in USB.",
  "About 5 V.",
  "Board gets hot or smells: unplug at once and check for a short between + and - and for reversed polarity.",
  "Never work on mains (230 V AC) wiring. Test with a low-voltage load. Use a fuse or a USB port that is current-limited.")

H("soldering", "Soldering iron (only if your project needs it)", r"solder|pcb|veroboard|perfboard",
  "Joining parts permanently on a PCB or perf board.",
  ["Work in a ventilated place. Set the iron to about 350 degrees C. Wet the sponge.",
   "Heat the pad and the leg together for 2 seconds, touch the solder to the joint (not to the iron) for 1 second.",
   "Remove the solder, then the iron. Do not move the part for 3 seconds. The joint should be shiny and cone shaped.",
   "Solder the lowest parts first (resistors), then the taller ones. Trim legs with a cutter, eyes protected.",
   "Check each joint with the multimeter continuity beep and look for solder bridges between pads."],
  "Solder a header pin onto a spare board.",
  "A shiny cone of solder around the pin and a beep on continuity.",
  "Dull, ball-shaped solder is a cold joint: reheat it and add a little fresh solder.",
  "The tip is hot enough to burn. Always put the iron in its stand. Wash hands after handling leaded solder.")

H("arduino_uno", "Arduino Uno / Nano", r"arduino|atmega|uno\b|nano\b",
  "The beginner microcontroller board, programmed with the Arduino IDE.",
  ["Download Arduino IDE 2 from arduino.cc/en/software and run the installer with the default options. Allow the driver install when asked.",
   "Plug the board into the laptop with a USB cable that carries data (some cables only charge). The power LED on the board lights up.",
   "Open Arduino IDE. In Tools > Board choose Arduino AVR Boards > Arduino Uno (or Nano). Under Tools > Port choose the new COM port.",
   "If no port appears and your board is a low-cost clone, install the CH340 driver (search: CH340 driver Windows), unplug, plug in again.",
   "Open File > Examples > 01.Basics > Blink and click the Upload arrow (top left). Wait for Done uploading.",
   "Take a screenshot of the IDE showing Done uploading and the blinking LED photo: this is your proof for the first section."],
  "File > Examples > 01.Basics > Blink, then Upload.",
  "The small LED marked L next to pin 13 blinks once every second.",
  "avrdude: stk500_getsync(): not in sync: wrong board or port selected. Port greyed out: bad cable or missing CH340 driver. "
  "Access denied: close the Serial Monitor of another program.",
  "Do not power the board from USB and a 12 V adapter at the same time while wiring.")

H("esp32", "ESP32 board", r"esp-?32|esp32|wroom|devkit",
  "A Wi-Fi and Bluetooth microcontroller board. Programmed from the Arduino IDE.",
  ["Install Arduino IDE 2 (see the Arduino entry) and open File > Preferences.",
   "In Additional boards manager URLs paste: https://espressif.github.io/arduino-esp32/package_esp32_index.json and click OK.",
   "Open Tools > Board > Boards Manager, search esp32, and install esp32 by Espressif Systems (it is large: wait).",
   "Plug the ESP32 in with a data USB cable. Choose Tools > Board > esp32 > ESP32 Dev Module and the new COM port. "
   "If no port appears, install the CP210x or CH340 driver that matches the chip on your board.",
   "Paste the test program below, set your Wi-Fi name and password, and click Upload. When the IDE shows Connecting........, "
   "press and hold the BOOT button on the board until upload starts.",
   "Open Tools > Serial Monitor and set 115200 baud."],
  '#include <WiFi.h>\nconst char* ssid = "YOUR_WIFI_NAME";\nconst char* password = "YOUR_WIFI_PASSWORD";\n'
  'void setup() {\n  Serial.begin(115200);\n  WiFi.begin(ssid, password);\n  while (WiFi.status() != WL_CONNECTED) { delay(500); Serial.print("."); }\n'
  '  Serial.println();\n  Serial.print("Connected, IP address: ");\n  Serial.println(WiFi.localIP());\n}\nvoid loop() {}',
  "The Serial Monitor prints Connected, IP address: followed by an address like 192.168.1.23.",
  "Stuck on Connecting........: hold the BOOT button, or use a different USB cable. Wi-Fi never connects: the ESP32 only supports "
  "2.4 GHz networks (not 5 GHz), and a college Wi-Fi with a login page will not work: use your phone hotspot.",
  "ESP32 pins are 3.3 V only. GPIO 34 to 39 are input only. Do not use GPIO 6 to 11.")

H("nodemcu", "NodeMCU / ESP8266", r"nodemcu|esp8266|wemos|d1 mini",
  "A cheaper Wi-Fi microcontroller board.",
  ["In Arduino IDE open File > Preferences and add this URL to Additional boards manager URLs: "
   "https://arduino.esp8266.com/stable/package_esp8266com_index.json",
   "Tools > Board > Boards Manager: search esp8266 and install esp8266 by ESP8266 Community.",
   "Choose Tools > Board > esp8266 > NodeMCU 1.0 (ESP-12E Module). Select the COM port (install the CH340 or CP210x driver if needed).",
   "Open File > Examples > 01.Basics > Blink and upload. On this board the LED is on pin D4 and works backwards (LOW turns it on)."],
  "File > Examples > 01.Basics > Blink, then Upload.",
  "The blue LED on the board blinks.",
  "Upload fails: choose a lower upload speed in Tools > Upload Speed (115200), and use a data cable.",
  "Pins are 3.3 V only. Pin D0 to D8 names are printed on the board, not the same as GPIO numbers.")

H("rpi", "Raspberry Pi (3, 4, 5, Zero)", r"raspberry|rpi\b|raspi|pi 4|pi 3|pi zero",
  "A small Linux computer with GPIO pins.",
  ["On your laptop install Raspberry Pi Imager from raspberrypi.com/software. Insert a microSD card (16 GB or more) with a card reader.",
   "Open Imager: choose your Pi model, Raspberry Pi OS (64-bit), and your SD card. Click Next and choose Edit Settings.",
   "In settings set a hostname (for example ideopal), a username and password, your Wi-Fi name and password, and tick Enable SSH. Save and write.",
   "Put the card in the Pi, connect power. Wait 2 minutes for the first start.",
   "In PowerShell on your laptop (same Wi-Fi) type: ssh YOURUSER@ideopal.local and enter the password. If .local does not work, find the Pi's IP in your router page.",
   "Update it: sudo apt update && sudo apt full-upgrade -y"],
  "In SSH run:  python3 -c \"from gpiozero import LED; from time import sleep; l=LED(17); l.on(); sleep(3); l.off()\"  "
  "with an LED and 330 ohm resistor from GPIO17 (physical pin 11) to GND (pin 9).",
  "The LED lights for 3 seconds. Run `hostname -I` to see the Pi's address.",
  "ssh: could not resolve hostname: use the IP address from your router. Permission denied: the username or password is wrong, write the "
  "card again. Pi does not boot: reflash the card and use a 5 V 3 A supply.",
  "Always shut down with `sudo shutdown now` before you unplug the power. GPIO pins are 3.3 V only.")

H("pico", "Raspberry Pi Pico", r"pico\b|rp2040",
  "A small microcontroller board that runs MicroPython.",
  ["Install Thonny from thonny.org.",
   "Hold the BOOTSEL button on the Pico, plug the USB cable into the laptop, then release. A drive named RPI-RP2 appears.",
   "Download the MicroPython .uf2 file for your Pico from micropython.org/download (Pico or Pico W) and drag it onto the RPI-RP2 drive. The drive closes by itself.",
   "In Thonny choose Run > Configure interpreter > MicroPython (Raspberry Pi Pico) and the right port.",
   "Paste the test program and press the green Run button."],
  "from machine import Pin\nimport time\nled = Pin(25, Pin.OUT)   # use Pin('LED') on a Pico W\nwhile True:\n    led.toggle()\n    time.sleep(0.5)",
  "The green LED on the Pico blinks twice a second.",
  "No RPI-RP2 drive: you did not hold BOOTSEL while plugging in, or the cable is charge-only.",
  "Pins are 3.3 V only.")

H("stm32", "STM32 Nucleo / Blue Pill", r"stm32|nucleo|blue ?pill|st-?link|cortex",
  "An ARM Cortex-M board programmed with STM32CubeIDE.",
  ["Create a free account at st.com and download STM32CubeIDE for Windows. Install with the defaults, including the ST-Link driver.",
   "Plug the Nucleo board into the laptop with a USB cable. The ST-Link on the board shows as a drive.",
   "Open STM32CubeIDE, click File > New > STM32 Project, choose your board in Board Selector (for example NUCLEO-F446RE), name the project, and accept the default setup.",
   "In the .ioc screen make sure PA5 is GPIO_Output (the user LED LD2). Save to generate code.",
   "In main.c, inside while(1), write the two lines of the test below. Click the green Run button."],
  "HAL_GPIO_TogglePin(GPIOA, GPIO_PIN_5);\nHAL_Delay(500);",
  "The green user LED LD2 blinks.",
  "No ST-Link found: update the ST-Link firmware from Help > ST-Link Upgrade, try another USB cable.",
  "Pins are 3.3 V. Some pins are 5 V tolerant: check the datasheet before connecting 5 V sensors.")

H("dht", "DHT11 / DHT22 temperature and humidity sensor", r"dht ?-?(11|22)|temperature and humidity|humidity sensor|am2302",
  "A sensor that reports temperature and humidity on one data wire.",
  ["Wiring (module with 3 pins): + to 5V (or 3.3V on ESP32), - to GND, S or OUT to pin D2. A bare 4-pin sensor also needs a 10 k resistor between + and DATA.",
   "In Arduino IDE open Sketch > Include Library > Manage Libraries. Install DHT sensor library by Adafruit and, when asked, Adafruit Unified Sensor.",
   "Paste the test program, choose the right board and port, upload.",
   "Open the Serial Monitor at 9600 baud."],
  '#include "DHT.h"\n#define DHTPIN 2\n#define DHTTYPE DHT11   // use DHT22 for the white DHT22\nDHT dht(DHTPIN, DHTTYPE);\n'
  'void setup() { Serial.begin(9600); dht.begin(); }\nvoid loop() {\n  delay(2000);\n  float h = dht.readHumidity();\n  float t = dht.readTemperature();\n'
  '  if (isnan(h) || isnan(t)) { Serial.println("Read failed: check wiring"); return; }\n'
  '  Serial.print("Temp C: "); Serial.print(t); Serial.print("  Humidity %: "); Serial.println(h);\n}',
  "Every 2 seconds a line like Temp C: 28.00  Humidity %: 55.00. Breathe on the sensor: the humidity rises.",
  "Read failed: wiring on the wrong pin, DATA pin not matching DHTPIN, or DHT11 selected for a DHT22. Wait 2 seconds between readings.",
  "")

H("ultrasonic", "HC-SR04 ultrasonic distance sensor", r"hc-?sr04|ultrasonic|distance sensor|sonar",
  "Measures distance from 2 cm to 400 cm using sound.",
  ["Wiring (Arduino Uno): VCC to 5V, GND to GND, TRIG to D9, ECHO to D10.",
   "On an ESP32 the ECHO pin outputs 5 V: put a divider before the ESP32 pin (ECHO to a 1 k resistor to the pin, and a 2 k resistor from the pin to GND).",
   "Paste the test program, upload, and open the Serial Monitor at 9600 baud.",
   "Hold a book 20 cm in front of the sensor and move it back and forth."],
  "const int trig = 9, echo = 10;\nvoid setup() { Serial.begin(9600); pinMode(trig, OUTPUT); pinMode(echo, INPUT); }\n"
  "void loop() {\n  digitalWrite(trig, LOW); delayMicroseconds(2);\n  digitalWrite(trig, HIGH); delayMicroseconds(10); digitalWrite(trig, LOW);\n"
  "  long us = pulseIn(echo, HIGH, 30000);\n  float cm = us * 0.0343 / 2;\n  Serial.print(cm); Serial.println(\" cm\");\n  delay(300);\n}",
  "The distance in cm changes as you move the book, and reads about 20 at 20 cm.",
  "Always 0: TRIG and ECHO swapped or loose. Random jumps: soft or angled objects reflect poorly, point it at a flat surface.",
  "")

H("pir", "PIR motion sensor (HC-SR501)", r"\bpir\b|motion sensor|hc-?sr501",
  "Detects a person moving in front of it.",
  ["Wiring: VCC to 5V, GND to GND, OUT to D2.",
   "Wait 30 to 60 seconds after power on: the sensor is calibrating and may trigger by itself.",
   "Paste the test program, upload, open the Serial Monitor at 9600 baud, and wave your hand."],
  "void setup() { Serial.begin(9600); pinMode(2, INPUT); }\nvoid loop() { Serial.println(digitalRead(2) ? \"Motion\" : \"No motion\"); delay(300); }",
  "The monitor shows Motion when you move and No motion after a few seconds of stillness.",
  "Always Motion: the sensitivity or time knob is at maximum, turn it left. Never Motion: it is still warming up.",
  "")

H("soil", "Soil moisture sensor", r"soil|moisture",
  "Gives a number that goes down when the soil is wet.",
  ["Wiring: VCC to 5V (3.3V for ESP32), GND to GND, AO to A0. A capacitive sensor lasts much longer than the cheap two-prong type.",
   "Paste the test program and open the Serial Monitor at 9600 baud.",
   "Note the value in dry air (dry), then put the sensor in a glass of water up to the line (wet). Write both numbers down: "
   "your project's wet and dry thresholds come from these."],
  "void setup() { Serial.begin(9600); }\nvoid loop() { Serial.println(analogRead(A0)); delay(500); }",
  "A number between 0 and 1023 that is high in dry air and clearly lower in water.",
  "Value never changes: AO is not on A0 or the board has no power. Two-prong sensors corrode: do not leave them powered in wet soil.",
  "")

H("mq", "MQ gas sensors (MQ-2, MQ-135 and others)", r"\bmq-?\d+|gas sensor|smoke|air quality|co2",
  "Sensors whose reading rises with gas or smoke.",
  ["Wiring: VCC to 5V (the heater needs 5 V), GND to GND, AO to A0.",
   "Preheat: leave it powered for at least 5 minutes before reading (new sensors need 24 hours once). The sensor body gets warm: this is normal.",
   "Paste the test program and read the value in clean air, then bring a lit incense stick or lighter gas (without flame) near it.",
   "The value in clean air is your baseline. The alarm threshold is baseline plus a margin you choose."],
  "void setup() { Serial.begin(9600); }\nvoid loop() { Serial.println(analogRead(A0)); delay(500); }",
  "A steady number in clean air that rises when smoke or gas is present.",
  "Readings drift for the first minutes: wait for the preheat. These sensors give a relative level, not an exact ppm, unless you calibrate them.",
  "Test with a small amount of smoke only, in a ventilated room.")

H("ldr", "LDR light sensor", r"\bldr\b|photoresistor|light sensor|lux",
  "A resistor whose value falls in bright light.",
  ["Build a divider: 5V to the LDR, the other leg of the LDR to A0 and to a 10 k resistor, and the other end of the resistor to GND.",
   "Paste the test program and open the Serial Monitor.",
   "Cover the LDR with your hand, then shine a torch on it."],
  "void setup() { Serial.begin(9600); }\nvoid loop() { Serial.println(analogRead(A0)); delay(300); }",
  "The number is high in bright light and low when covered.",
  "Number does not change: the LDR and resistor must meet at the A0 wire.",
  "")

H("relay", "Relay module", r"relay",
  "An electronic switch that lets a small signal turn a bigger load on and off.",
  ["Wiring (1 channel module): VCC to 5V, GND to GND, IN to D7.",
   "Most modules switch ON when the pin is LOW. Paste the test program.",
   "Upload and listen for a click every 2 seconds. Test the load side only with a low-voltage load, for example a 5 V or 12 V bulb on a battery: "
   "connect it through COM and NO."],
  "void setup() { pinMode(7, OUTPUT); }\nvoid loop() {\n  digitalWrite(7, LOW);  delay(2000);   // relay ON\n  digitalWrite(7, HIGH); delay(2000);   // relay OFF\n}",
  "The relay clicks and its small LED turns on and off every 2 seconds.",
  "No click: the module may need a separate 5 V supply (with common ground). Works backwards: your module is active HIGH, swap LOW and HIGH.",
  "Do not touch mains (230 V) wiring. For a demo with mains ask your lab in-charge to wire it inside an insulated box with a fuse.")

H("motor", "DC motor with L298N / L293D driver", r"l298|l293|motor driver|dc motor|geared motor|h-bridge|bo motor",
  "Runs one or two DC motors in both directions with speed control.",
  ["Wiring (L298N, one motor): motor wires to OUT1 and OUT2. Battery pack + (7 to 12 V) to the 12V terminal, battery - to GND, and Arduino GND to the same GND.",
   "Control wires: ENA to D5 (speed, PWM), IN1 to D7, IN2 to D8. Remove the ENA jumper so that D5 controls speed.",
   "Never power the motor from the Arduino 5V pin.",
   "Paste the test program and upload."],
  "void setup() { pinMode(5, OUTPUT); pinMode(7, OUTPUT); pinMode(8, OUTPUT); }\nvoid loop() {\n  digitalWrite(7, HIGH); digitalWrite(8, LOW);\n"
  "  analogWrite(5, 200); delay(2000);               // forward\n  digitalWrite(7, LOW); digitalWrite(8, HIGH); delay(2000);   // backward\n  analogWrite(5, 0); delay(1000);\n}",
  "The motor turns forward for 2 seconds, backward for 2 seconds, then stops for 1 second.",
  "Motor only hums: battery is weak, or you forgot the common GND. Wrong direction: swap OUT1 and OUT2 wires. Driver very hot: the motor draws more current than the driver can give.",
  "Disconnect the battery before changing wires. A stalled motor draws high current.")

H("servo", "Servo motor (SG90 / MG995)", r"servo|sg90|mg995",
  "A motor that moves to an angle you choose.",
  ["Wiring: brown or black wire to GND, red wire to 5V, orange or yellow wire to D9. A small SG90 can use the Arduino 5V for a short test; "
   "a bigger servo needs its own 5 V supply with common GND.",
   "In Arduino IDE the Servo library is already installed: Sketch > Include Library > Servo.",
   "Paste the test program and upload."],
  "#include <Servo.h>\nServo s;\nvoid setup() { s.attach(9); }\nvoid loop() {\n  for (int a = 0; a <= 180; a += 10) { s.write(a); delay(100); }\n"
  "  for (int a = 180; a >= 0; a -= 10) { s.write(a); delay(100); }\n}",
  "The servo arm sweeps from 0 to 180 degrees and back.",
  "Servo jitters or the board resets: the servo draws too much current from USB. Use a separate 5 V supply.",
  "")

H("lcd", "16x2 LCD with I2C backpack", r"lcd|16x2|20x4|i2c display",
  "A two-line text display that needs only 4 wires.",
  ["Wiring: GND to GND, VCC to 5V, SDA to A4 and SCL to A5 on an Uno (on an ESP32: SDA GPIO21, SCL GPIO22).",
   "Install the library: Sketch > Include Library > Manage Libraries, search LiquidCrystal I2C (by Frank de Brabander) and install.",
   "Find the address: upload an I2C scanner (File > Examples > Wire > i2c_scanner) and read it in the Serial Monitor. It is usually 0x27 or 0x3F.",
   "Paste the test program with your address, upload, and turn the small blue screw on the back until the letters show clearly."],
  '#include <Wire.h>\n#include <LiquidCrystal_I2C.h>\nLiquidCrystal_I2C lcd(0x27, 16, 2);   // change 0x27 to your address\n'
  'void setup() { lcd.init(); lcd.backlight(); lcd.setCursor(0, 0); lcd.print("Hello Ideopal"); }\nvoid loop() {}',
  "The first line of the screen shows Hello Ideopal.",
  "Screen lit but no letters: turn the contrast screw, or the address is wrong. Nothing lit: check SDA and SCL are not swapped.",
  "")

H("oled", "OLED display (SSD1306, 0.96 inch)", r"oled|ssd1306",
  "A small sharp display for text and simple graphics.",
  ["Wiring: GND to GND, VCC to 3.3V (or 5V on most modules), SDA to A4 and SCL to A5 on Uno (ESP32: GPIO21 and GPIO22).",
   "Install the libraries Adafruit SSD1306 and Adafruit GFX Library from Manage Libraries.",
   "Scan the I2C address (usually 0x3C), paste the program, upload."],
  '#include <Adafruit_GFX.h>\n#include <Adafruit_SSD1306.h>\nAdafruit_SSD1306 d(128, 64, &Wire, -1);\n'
  'void setup() { d.begin(SSD1306_SWITCHCAPVCC, 0x3C); d.clearDisplay(); d.setTextSize(2); d.setTextColor(WHITE);\n'
  '  d.setCursor(0, 0); d.println("Hello"); d.display(); }\nvoid loop() {}',
  "The word Hello appears on the screen.",
  "Blank screen: wrong address (try 0x3D) or SDA and SCL swapped.",
  "")

H("rfid", "RFID reader RC522", r"rfid|rc522|mfrc522|nfc",
  "Reads the ID number of a card or tag.",
  ["Power it from 3.3V only. 5 V will damage it.",
   "Wiring on Uno: SDA (SS) to D10, SCK to D13, MOSI to D11, MISO to D12, RST to D9, GND to GND, 3.3V to 3.3V. IRQ stays unconnected.",
   "Install the library MFRC522 by GithubCommunity from Manage Libraries.",
   "Open File > Examples > MFRC522 > DumpInfo, upload, open the Serial Monitor at 9600 and touch a card to the reader."],
  "File > Examples > MFRC522 > DumpInfo",
  "The monitor prints Card UID followed by 4 hexadecimal numbers. Write them down: this is the ID your project stores.",
  "Nothing prints: pins do not match the sketch, or the reader is on 5 V. Check each wire against the list above.",
  "3.3 V only for VCC.")

H("gps", "GPS module NEO-6M", r"gps|neo-?6m|location tracking|tracking",
  "Gives latitude, longitude and time from satellites.",
  ["Wiring on Uno: VCC to 5V, GND to GND, module TX to D4, module RX to D3. (TX of the module goes to the board's receive pin.)",
   "Install the library TinyGPSPlus by Mikal Hart from Manage Libraries.",
   "Take the sensor outdoors or to a window with open sky. The first fix can take 2 to 10 minutes (cold start).",
   "Paste the program, upload, open the Serial Monitor at 9600."],
  '#include <TinyGPSPlus.h>\n#include <SoftwareSerial.h>\nSoftwareSerial gpsSerial(4, 3);   // RX, TX\nTinyGPSPlus gps;\n'
  'void setup() { Serial.begin(9600); gpsSerial.begin(9600); }\nvoid loop() {\n  while (gpsSerial.available()) gps.encode(gpsSerial.read());\n'
  '  if (gps.location.isUpdated()) { Serial.print(gps.location.lat(), 6); Serial.print(", "); Serial.println(gps.location.lng(), 6); }\n}',
  "Numbers such as 12.971600, 77.594600 appear, close to your real position when you check them on Google Maps.",
  "Blinking LED on the module means it is still searching: wait outdoors. Nothing prints at all: TX and RX are swapped.",
  "")

H("gsm", "GSM module (SIM800L / SIM900A)", r"gsm|sim ?800|sim ?900|sms|sim card",
  "Sends SMS and makes calls with a SIM card.",
  ["Power is the problem here: SIM800L needs 3.7 to 4.2 V and up to 2 A in bursts. Use a Li-ion cell or a proper 4 V supply with a big capacitor, not the Arduino 5V pin. "
   "SIM900A modules need 5 V 2 A.",
   "Insert a working SIM with the PIN lock turned off and an active SMS pack. A 2G network must be available in your area.",
   "Wiring on Uno: module TX to D7, module RX to D8 through a divider (1 k and 2 k) because Arduino TX is 5 V, and common GND.",
   "Upload a pass-through sketch, open the Serial Monitor at 9600 with Both NL & CR, type AT and press Send."],
  "AT      (should answer OK)\nAT+CSQ  (signal quality, a number above 10 is fine)\nAT+CREG?  (answer +CREG: 0,1 means registered on the network)",
  "The module answers OK to AT and +CREG: 0,1 to AT+CREG?.",
  "No answer: wrong baud rate or TX and RX swapped. Module keeps restarting: the power supply is too weak.",
  "A Li-ion cell must never be shorted or overcharged.")

H("bluetooth", "Bluetooth module HC-05 / HC-06", r"hc-?0[56]|bluetooth",
  "Wireless serial link to a phone.",
  ["Wiring on Uno: VCC to 5V, GND to GND, module TX to D2, module RX to D3 through a divider (1 k and 2 k).",
   "Install the Android app Serial Bluetooth Terminal.",
   "Pair the phone: in Bluetooth settings choose HC-05 with the PIN 1234 (or 0000).",
   "Upload the echo program, then connect from the app and type a letter."],
  "#include <SoftwareSerial.h>\nSoftwareSerial bt(2, 3);   // RX, TX\nvoid setup() { Serial.begin(9600); bt.begin(9600); }\n"
  "void loop() {\n  if (bt.available()) Serial.write(bt.read());\n  if (Serial.available()) bt.write(Serial.read());\n}",
  "A letter typed in the phone app appears in the Serial Monitor, and the other way round.",
  "Cannot pair: wrong PIN. Garbage characters: the module's baud rate is not 9600 (HC-05 factory is 9600 in data mode).",
  "")

H("esp32cam", "ESP32-CAM camera board", r"esp32-?cam|ai thinker",
  "A small Wi-Fi camera board.",
  ["This board has no USB port. Use a USB to serial adapter (FTDI or CP2102) set to 5 V: adapter TX to board U0R, adapter RX to U0T, 5V to 5V, GND to GND.",
   "To upload: connect IO0 to GND, then press the RESET button on the board. After the upload, remove the IO0 to GND wire and press RESET again.",
   "In Arduino IDE (with the ESP32 board package installed) choose Tools > Board > esp32 > AI Thinker ESP32-CAM.",
   "Open File > Examples > ESP32 > Camera > CameraWebServer, set your Wi-Fi in the sketch, uncomment #define CAMERA_MODEL_AI_THINKER, and upload.",
   "Open the Serial Monitor at 115200, press RESET, read the IP address, and type it in your browser."],
  "File > Examples > ESP32 > Camera > CameraWebServer",
  "The browser opens the camera page and Start Stream shows live video.",
  "Brown-out detector error: the power is too weak, use a 5 V supply that gives 500 mA or more. A wait for download message: IO0 is still connected to GND.",
  "")

H("fpga", "FPGA board (Basys 3, Nexys, DE10-Lite)", r"fpga|basys|nexys|artix|de10|cyclone|zynq|xilinx|altera",
  "A board you program by describing hardware in Verilog or VHDL.",
  ["Install the vendor tool: Vivado for Xilinx boards (Basys 3, Nexys) or Quartus for Intel boards (DE10-Lite). The download is 30 to 80 GB: check free disk space first.",
   "Install the board's USB driver (the installer offers it) and connect the board with its USB cable. Switch the board on.",
   "Create a project, choose the exact part number printed on the board, add your Verilog file and the constraints file (.xdc or .qsf) from the board maker.",
   "Run Synthesis, Implementation and Generate Bitstream, then open Hardware Manager, Open Target, Auto Connect and Program Device.",
   "Test design: connect slide switch 0 to LED 0 (the code below)."],
  "module top(input sw0, output led0);\n  assign led0 = sw0;\nendmodule",
  "LED 0 lights when you move slide switch 0 up.",
  "No hardware target found: the cable is power-only, the driver is not installed, or the board is off.",
  "")

H("currentsensor", "Current and voltage sensors (ACS712, voltage divider)", r"acs712|current sensor|voltage sensor|zmpt|energy meter|power meter",
  "Measure current and voltage of a load.",
  ["ACS712 wiring: VCC to 5V, GND to GND, OUT to A0. The load passes through the two screw terminals in series (like an ammeter).",
   "Voltage sensor module (up to 25 V): + and - to the battery or source being measured, S to A1, and its GND to the Arduino GND.",
   "With no load the ACS712 output is about 2.5 V (reads about 512). 5 A version: 185 mV per amp; 20 A: 100 mV; 30 A: 66 mV.",
   "Paste the test program and compare with a multimeter in series with the load."],
  "void setup() { Serial.begin(9600); }\nvoid loop() {\n  int raw = analogRead(A0);\n  float volts = raw * 5.0 / 1023.0;\n"
  "  float amps = (volts - 2.5) / 0.185;   // 5 A module\n  Serial.print(amps); Serial.println(\" A\");\n  delay(500);\n}",
  "About 0 A with no load, and a value close to the multimeter reading when a small load (for example a 12 V lamp) is on.",
  "Reads 0.2 A with no load: subtract your own zero offset. Noisy: average 20 readings.",
  "Do not measure mains with a loose breadboard wire. Keep tests under 12 V unless your lab has an isolated supply.")

H("ecg", "ECG sensor AD8232 / pulse sensor", r"ad8232|ecg|ekg|pulse sensor|heart rate|max30102|spo2",
  "Body signal sensors for biomedical projects.",
  ["AD8232 wiring: 3.3V to 3.3V, GND to GND, OUTPUT to A0, LO+ to D10, LO- to D11.",
   "Place three electrodes: red on the right arm, yellow on the left arm, green on the right leg (or lower right abdomen).",
   "Run the laptop on battery (unplugged from the wall) while it is connected to a person, then paste the program.",
   "Open Tools > Serial Plotter at 9600 baud."],
  "void setup() { Serial.begin(9600); pinMode(10, INPUT); pinMode(11, INPUT); }\nvoid loop() {\n"
  "  if (digitalRead(10) == 1 || digitalRead(11) == 1) Serial.println(0);   // electrode off\n  else Serial.println(analogRead(A0));\n  delay(5);\n}",
  "A repeating heartbeat shape in the plotter once the electrodes are on.",
  "A flat line: the electrodes are not touching skin, press them on and use fresh pads. Large noise: keep away from the charger and your phone.",
  "Use battery power only on the person. Never connect mains-powered equipment to a person. Only test on classmates who agree.")

H("camera", "USB webcam or laptop camera with OpenCV", r"webcam|camera|opencv|vision|image processing|face",
  "Reads video frames into Python.",
  ["Install Python and then in PowerShell: pip install opencv-python",
   "Plug in the webcam (or use the built-in one). Close other programs that use the camera (Teams, Zoom).",
   "Save the test program as camera_test.py and run: python camera_test.py",
   "Press q in the video window to quit."],
  "import cv2\ncap = cv2.VideoCapture(0)      # try 1 if you have two cameras\nwhile True:\n    ok, frame = cap.read()\n"
  "    if not ok:\n        print('Camera not found'); break\n    cv2.imshow('Ideopal camera test', frame)\n    if cv2.waitKey(1) & 0xFF == ord('q'):\n        break\ncap.release()\ncv2.destroyAllWindows()",
  "A window shows your live video.",
  "Camera not found: change 0 to 1, close other apps, or allow camera access in Windows Settings > Privacy > Camera.",
  "")

H("battery", "Li-ion cell and charging module (TP4056), solar panel", r"tp4056|li-?ion|18650|lipo|solar|charge controller|charging",
  "Battery power for portable projects.",
  ["Use a TP4056 module with protection (it has two ICs) and a 18650 cell in a holder. Never use a bare cell without a protection circuit.",
   "Connect: battery + and - to B+ and B-, load to OUT+ and OUT-. Charge from micro-USB. The red LED means charging, blue or green means full.",
   "A 18650 gives 3.0 to 4.2 V. Use a boost converter (for example MT3608 set to 5.00 V with the multimeter) to power a 5 V board.",
   "For solar: panel to the IN of a charge controller (a 6 V panel into the TP4056 IN works for small projects)."],
  "Measure with a multimeter: battery 3.7 to 4.2 V, boost converter output adjusted to exactly 5.0 V before you connect the board.",
  "The board powers up from the battery with a steady 5 V on the multimeter.",
  "Output voltage wrong: turn the small screw on the boost converter slowly while watching the multimeter.",
  "Never short a Li-ion cell, never charge it unattended on a flammable surface, and stop using a swollen or hot cell.")

HW_DOMAIN_RULES = [
    (r"iot|internet of things|smart|home automation|wireless|sensor|monitor|irrigation|agri|farm|weather|environment",
     ["arduino_uno", "esp32", "dht", "soil", "relay", "lcd", "mq"]),
    (r"embedded|microcontroller|firmware|rtos|arm|stm", ["arduino_uno", "stm32", "lcd", "relay", "servo"]),
    (r"robot|mechatronic|automation|drone|uav|motor|actuator|cnc", ["arduino_uno", "motor", "servo", "ultrasonic", "bluetooth"]),
    (r"vlsi|fpga|verilog|vhdl|digital design|asic|soc", ["fpga"]),
    (r"biomedical|medical|health|ecg|eeg|patient|wearable", ["arduino_uno", "ecg", "oled"]),
    (r"power|energy|solar|smart grid|ev\b|electric vehicle|battery|inverter|drive", ["currentsensor", "battery", "arduino_uno", "relay"]),
    (r"vision|image|camera|surveillance|face|drone|object detection", ["camera", "rpi", "esp32cam"]),
    (r"gps|vehicle|tracking|accident|fleet|navigation", ["gps", "gsm", "arduino_uno"]),
    (r"rfid|attendance|security|access|authentication|lock", ["rfid", "lcd", "relay", "arduino_uno"]),
    (r"gas|pollution|air quality|fire|safety", ["mq", "dht", "esp32"]),
]
HARDWARE_BRANCHES = ("ECE", "EEE", "Mechanical", "Biotechnology / Biomedical", "Agricultural Engineering",
                     "CSE (AI&ML / Data Science / Cyber Security / IoT)", "Cross-branch (team projects)")
BASICS = ["breadboard", "multimeter", "power"]


def for_domain(branch, domain):
    """Hardware ids to set up for a branch and domain, basics first. Empty for pure software branches."""
    text = (domain or "").lower()
    ids = []
    for pattern, items in HW_DOMAIN_RULES:
        if re.search(pattern, text):
            ids += items
    if not ids and branch in HARDWARE_BRANCHES and branch != "CSE (AI&ML / Data Science / Cyber Security / IoT)":
        ids = ["arduino_uno", "esp32", "rpi"]
    if not ids:
        return []
    out = []
    for i in BASICS + ids:
        if i not in out:
            out.append(i)
    return out


def match(text, limit=4):
    """Hardware ids whose words appear in the text, best match first."""
    text = (text or "").lower()
    scored = []
    for key, h in HW.items():
        hits = len(re.findall(h["words"], text))
        if hits:
            scored.append((hits, key))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [k for _, k in scored[:limit]]


def for_plan(plan):
    """Hardware entries that match the parts in the student's own plan (materials and tech stack)."""
    text = " ".join(str(m.get("item", "")) + " " + str(m.get("purpose", "")) for m in plan.get("materials") or [])
    text += " " + " ".join(str(t) for t in plan.get("tech_stack") or [])
    ids = match(text, limit=10)
    if ids:
        ids = [i for i in BASICS if i not in ids] + ids if any(
            i in ids for i in ("arduino_uno", "esp32", "nodemcu", "rpi", "pico", "stm32")) else ids
    return ids


def as_text(ids):
    lines = []
    for i in ids:
        h = HW[i]
        lines += [h["name"].upper(), f"  {h['what']}", ""]
        lines += [f"  {n}. {s}" for n, s in enumerate(h["steps"], 1)]
        lines += ["", "  TEST:", "    " + h["test"].replace("\n", "\n    "), f"  YOU SHOULD SEE: {h['expect']}",
                  f"  IF IT FAILS: {h['fails']}"]
        if h["safety"]:
            lines.append(f"  SAFETY: {h['safety']}")
        lines.append("")
    return "\n".join(lines)
