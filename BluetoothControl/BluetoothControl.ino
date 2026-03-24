#include <Servo.h>

// Motor A (Right)
int enA = 5;
int in1 = 7;
int in2 = 8;

// Motor B (Left)
int enB = 6;
int in3 = 9;
int in4 = 11;

// Ultrasonic Sensor (HC-SR04)
int trigPin = A5;
int echoPin = A4;

// Servo (SG90)
Servo myServo;
int servoPin = 3;
int currentAngle = 90;

// Motor Speed (0-255)
int motorSpeed = 150;

// Movement State
char currentState = 'S'; 
unsigned long lastDistanceTime = 0;
long currentDistance = 0;

void setup() {
  Serial.begin(9600); 

  pinMode(enA, OUTPUT);
  pinMode(enB, OUTPUT);
  pinMode(in1, OUTPUT);
  pinMode(in2, OUTPUT);
  pinMode(in3, OUTPUT);
  pinMode(in4, OUTPUT);

  pinMode(trigPin, OUTPUT);
  pinMode(echoPin, INPUT);

  myServo.attach(servoPin);
  myServo.write(currentAngle);

  stopCar();
}

void loop() {
  // 1. Distance Measurement Logic (Read every 100ms)
  if (millis() - lastDistanceTime > 100) {
    currentDistance = getDistance();
    
    // Safety Reflex: If moving forward and obstacle is too close (< 15cm)
    if (currentState == 'F' && currentDistance > 0 && currentDistance < 15) {
      stopCar();
      currentState = 'S'; // Forcibly reset to stopped
      Serial.print("BLOCKED:");
      Serial.println(currentDistance); // Tell Mac we stopped for safety
    } else {
      // Normal telemetry is only sent on demand when sweep is requested
      // To keep log clean, we optionally just send standard telemetry when stationary or moving
      Serial.print("D:");
      Serial.print(currentDistance);
      Serial.print(",A:");
      Serial.println(currentAngle);
    }
    
    lastDistanceTime = millis();
  }

  // 2. Command Handling
  if (Serial.available() > 0) {
    char command = Serial.read();

    if (command == 'P') {
      // It's a positioning command for the servo, e.g., P090
      delay(5); // Wait for the rest of the bytes
      int h = Serial.read() - '0';
      int t = Serial.read() - '0';
      int u = Serial.read() - '0';
      if (h >= 0 && h <= 9 && t >= 0 && t <= 9 && u >= 0 && u <= 9) {
          int targetAngle = h*100 + t*10 + u;
          if (targetAngle >= 0 && targetAngle <= 180) {
             currentAngle = targetAngle;
             myServo.write(currentAngle);
             // Send back a confirmation explicitly
             delay(50); // let servo move a bit
             long d = getDistance();
             Serial.print("SCAN:");
             Serial.print(d);
             Serial.print(",A:");
             Serial.println(currentAngle);
          }
      }
    } else {
      // Movement Commands
      if (command == 'F') {
         if (currentDistance > 0 && currentDistance < 15) {
            // Ignore if path blocked
            return;
         }
      }

      switch(command) {
        case 'F': currentState = 'F'; moveForward(); break;
        case 'B': currentState = 'B'; moveBackward(); break;
        case 'L': currentState = 'L'; turnLeft(); break;
        case 'R': currentState = 'R'; turnRight(); break;
        case 'S': currentState = 'S'; stopCar(); break;
      }
    }
  }
}

long getDistance() {
  digitalWrite(trigPin, LOW);
  delayMicroseconds(2);
  digitalWrite(trigPin, HIGH);
  delayMicroseconds(10);
  digitalWrite(trigPin, LOW);
  long duration = pulseIn(echoPin, HIGH, 30000); 
  return duration * 0.034 / 2;
}

void moveForward() {
  digitalWrite(in1, HIGH);
  digitalWrite(in2, LOW);
  analogWrite(enA, motorSpeed);
  digitalWrite(in3, LOW);
  digitalWrite(in4, HIGH);  
  analogWrite(enB, motorSpeed);
}

void moveBackward() {
  digitalWrite(in1, LOW);
  digitalWrite(in2, HIGH);
  analogWrite(enA, motorSpeed);
  digitalWrite(in3, HIGH);
  digitalWrite(in4, LOW);
  analogWrite(enB, motorSpeed);
}

void turnLeft() {
  digitalWrite(in1, HIGH);
  digitalWrite(in2, LOW);
  analogWrite(enA, motorSpeed);
  digitalWrite(in3, HIGH);
  digitalWrite(in4, LOW);
  analogWrite(enB, motorSpeed);
}

void turnRight() {
  digitalWrite(in1, LOW);
  digitalWrite(in2, HIGH);
  analogWrite(enA, motorSpeed);
  digitalWrite(in3, LOW);
  digitalWrite(in4, HIGH);
  analogWrite(enB, motorSpeed);
}

void stopCar() {
  digitalWrite(in1, LOW);
  digitalWrite(in2, LOW);
  analogWrite(enA, 0);
  digitalWrite(in3, LOW);
  digitalWrite(in4, LOW);
  analogWrite(enB, 0);
}
