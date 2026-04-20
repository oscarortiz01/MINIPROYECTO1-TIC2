// --- PINES DE LOS LEDS (PWM) ---
const int pinLedPlantas = 9;  // LED Verde
const int pinLedZombies = 10; // LED Rojo

// --- PINES DE LOS BOTONES ---
const int pinBtnBomba = 2;    // Botón táctil
const int pinBtnVenganza = 3; // Botón de la perilla

bool estadoBombaAnterior = HIGH;
bool estadoVenganzaAnterior = HIGH;

// --- CALIBRACIÓN EXTREMA DE COLORES ---
// 15 es apenas un 6% de la potencia del Arduino. 
// Si sigue muy fuerte, bájalo a 10 o a 5.
const int MAX_BRILLO_VERDE = 15;  
const int MAX_BRILLO_ROJO = 255;   // El rojo necesita toda la potencia

void setup() {
  Serial.begin(9600);
  pinMode(pinLedPlantas, OUTPUT);
  pinMode(pinLedZombies, OUTPUT);
  pinMode(pinBtnBomba, INPUT_PULLUP);
  pinMode(pinBtnVenganza, INPUT_PULLUP);
}

void loop() {
  // ---------------------------------------------------------
  // 1. ESCUCHAR A PYTHON
  // ---------------------------------------------------------
  if (Serial.available() > 0) {
    String mensaje = Serial.readStringUntil('\n'); 
    
    int indiceP = mensaje.indexOf("P:");
    int indiceZ = mensaje.indexOf(",Z:");

    if (indiceP != -1 && indiceZ != -1) {
      String strPlantas = mensaje.substring(indiceP + 2, indiceZ);
      String strZombies = mensaje.substring(indiceZ + 3);

      long numPlantas = strPlantas.toInt();
      long numZombies = strZombies.toInt();

      // 1. Mapeo estándar de 0 a 255 para ambos
      long vP = map(numPlantas, 0, 4000, 0, 255);
      long vZ = map(numZombies, 0, 4000, 0, 255);

      vP = constrain(vP, 0, 255);
      vZ = constrain(vZ, 0, 255);

      // 2. Curva Gamma perfecta (0 a 255)
      long gammaP = (vP * vP) / 255;
      long gammaZ = (vZ * vZ) / 255;

      // 3. Estrangular el Verde al límite configurado
      int brilloPlantasFinal = map(gammaP, 0, 255, 0, MAX_BRILLO_VERDE);
      int brilloZombiesFinal = map(gammaZ, 0, 255, 0, MAX_BRILLO_ROJO);

      // Enviar la energía a los LEDs
      analogWrite(pinLedPlantas, brilloPlantasFinal);
      analogWrite(pinLedZombies, brilloZombiesFinal);
    }
  }

  // ---------------------------------------------------------
  // 2. HABLARLE A PYTHON
  // ---------------------------------------------------------
  bool estadoBombaActual = digitalRead(pinBtnBomba);
  bool estadoVenganzaActual = digitalRead(pinBtnVenganza);

  if (estadoBombaActual == LOW && estadoBombaAnterior == HIGH) {
    Serial.println("BOMBA"); 
    delay(50); 
  }

  if (estadoVenganzaActual == LOW && estadoVenganzaAnterior == HIGH) {
    Serial.println("VENGANZA"); 
    delay(50); 
  }

  estadoBombaAnterior = estadoBombaActual;
  estadoVenganzaAnterior = estadoVenganzaActual;
}
