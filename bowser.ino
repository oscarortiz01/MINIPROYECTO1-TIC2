// --- CONFIGURACIÓN DE HARDWARE ---
const int numElementos = 4; 
const int pinBotones[numElementos] = {2, 3, 4, 5};
const int pinLEDs[numElementos] = {8, 9, 10, 11};
const int pinBuzzer = 12;

// --- VARIABLES DE ESTADO ---
int bombaIndex;
bool ledEncendido[numElementos];
int aciertosEnRonda = 0;
int rachaTotal = 0; 
bool rondaActiva = false;
bool juegoTerminado = false;
int vidas = 4;

// --- DIFICULTAD Y PUNTAJE ---
unsigned long startTime; 
unsigned long tiempoMaximo = 5000; 
const unsigned long tiempoMinimo = 1500; 
int nivelActual = 1;
long puntajeTotal = 0;

// --- ANTIRREBOTE ---
unsigned long ultimoTiempoRebote[numElementos] = {0, 0, 0, 0};
const unsigned long retardoRebote = 50; 
int estadoAnteriorBoton[numElementos] = {HIGH, HIGH, HIGH, HIGH};

void setup() {
  Serial.begin(9600); 
  randomSeed(analogRead(0)); 

  for (int i = 0; i < numElementos; i++) {
    pinMode(pinBotones[i], INPUT_PULLUP); 
    pinMode(pinLEDs[i], OUTPUT);
  }
  pinMode(pinBuzzer, OUTPUT);

  Serial.println("INICIANDO BOWSER'S BIG BLAST");
  Serial.println("Presiona cualquier boton para comenzar.");
}

void loop() {
  if (!rondaActiva) {
    if (esperarBotonCualquiera()) {
      if (juegoTerminado) {
        Serial.println("--- REINICIANDO EL JUEGO ---");
        rachaTotal = 0;
        tiempoMaximo = 5000;
        nivelActual = 1;
        puntajeTotal = 0;
        vidas = 4;
        juegoTerminado = false;
      }
      iniciarNuevaRonda();
    }
    return;
  }

  // Lógica de Tiempo Agotado
  if ((millis() - startTime) > tiempoMaximo) { 
    Serial.println("¡Tiempo agotado! Bomba por inactividad.");
    ejecutarDerrota();
    return;
  }

  // Escaneo de botones
  for (int i = 0; i < numElementos; i++) {
    int lecturaActual = digitalRead(pinBotones[i]);
    if (lecturaActual != estadoAnteriorBoton[i]) {
      ultimoTiempoRebote[i] = millis();
    }
    if ((millis() - ultimoTiempoRebote[i]) > retardoRebote) {
      if (lecturaActual == LOW && !ledEncendido[i]) {
        if (i == bombaIndex) ejecutarDerrota(); 
        else ejecutarAcierto(i); 
      }
    }
    estadoAnteriorBoton[i] = lecturaActual;
  }
}

void iniciarNuevaRonda() {
  Serial.println("--- NUEVA RONDA ---");
  bombaIndex = random(numElementos); 
  aciertosEnRonda = 0;
  for (int i = 0; i < numElementos; i++) {
    digitalWrite(pinLEDs[i], LOW);
    ledEncendido[i] = false;
  }
  Serial.print("Tiempo limite: ");
  Serial.print(tiempoMaximo / 1000.0);
  Serial.println(" segundos.");
  startTime = millis(); 
  rondaActiva = true;
}

void ejecutarAcierto(int index) {
  digitalWrite(pinLEDs[index], HIGH); 
  ledEncendido[index] = true;
  aciertosEnRonda++;
  rachaTotal++;
  
  unsigned long tiempoReaccion = millis() - startTime;
  unsigned long tiempoSobrante = tiempoMaximo - tiempoReaccion;
  int puntosGanados = (100 + (tiempoSobrante / 10)) * rachaTotal;
  puntajeTotal += puntosGanados;
  
  Serial.print("Eleccion correcta. Racha: "); 
  Serial.print(rachaTotal);
  Serial.print(" | Puntos: ");
  Serial.print(puntosGanados);
  Serial.print(" | Puntaje Total: ");
  Serial.println(puntajeTotal);
  
  if (aciertosEnRonda == (numElementos - 1)) {
    Serial.println("¡Ronda superada!");
    rondaActiva = false;
    nivelActual++;
    if (tiempoMaximo > tiempoMinimo) tiempoMaximo -= 500;
    
    // Riff de victoria (In the End)
    tone(pinBuzzer, 622); delay(600); noTone(pinBuzzer); delay(50); 
    tone(pinBuzzer, 932); delay(300); noTone(pinBuzzer); delay(50); 
    tone(pinBuzzer, 932); delay(300); noTone(pinBuzzer); delay(50); 
    tone(pinBuzzer, 831); delay(400); noTone(pinBuzzer); delay(50); 
    tone(pinBuzzer, 740); delay(600); noTone(pinBuzzer); delay(50); 
    tone(pinBuzzer, 740); delay(300); noTone(pinBuzzer); delay(50); 
    tone(pinBuzzer, 698); delay(800); noTone(pinBuzzer); 

    Serial.println("Presiona cualquier boton para el siguiente nivel.");
  } else {
    tone(pinBuzzer, 880, 100); delay(100);
    tone(pinBuzzer, 1108, 150); delay(150);
    startTime = millis(); 
    Serial.print("Tiempo limite: ");
    Serial.print(tiempoMaximo / 1000.0);
    Serial.println(" segundos.");
    Serial.println("Siguiente cable"); 
  }
}

void ejecutarDerrota() {
  vidas--;
  Serial.print("Vidas restantes: "); 
  Serial.println(vidas);
  
  // Secuencia visual y sonora de explosión
  digitalWrite(pinLEDs[bombaIndex], HIGH);
  tone(pinBuzzer, 150, 300); delay(300);
  tone(pinBuzzer, 100, 500); delay(500);
  digitalWrite(pinLEDs[bombaIndex], LOW);

  // --- LA CORRECCIÓN: Apagar la ronda DEBE ocurrir siempre ---
  rondaActiva = false; 

  if (vidas <= 0) {
    Serial.println("GAME OVER TOTAL");
    Serial.print("PUNTAJE FINAL: ");
    Serial.println(puntajeTotal);
    juegoTerminado = true;
    Serial.println("Presiona cualquier boton para reiniciar todo.");
  } else {
    Serial.println("Presiona cualquier boton para continuar...");
  }
}

bool esperarBotonCualquiera() {
  for (int i = 0; i < numElementos; i++) {
    if (digitalRead(pinBotones[i]) == LOW) {
      delay(200);
      return true;
    }
  }
  return false;
}
