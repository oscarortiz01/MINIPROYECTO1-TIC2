import sys
import os
import serial
import time
from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
from PyQt6.QtCore import QThread, pyqtSignal, Qt, QTimer, QTime, QSize
from PyQt6.QtGui import QFont, QPixmap, QIcon

# --- BLINDAJE DE RUTAS ABSOLUTAS ---
DIRECTORIO_BASE = os.path.dirname(os.path.abspath(__file__))
def obtener_ruta(nombre):
    return os.path.join(DIRECTORIO_BASE, nombre)

# --- HILO SECUNDARIO: LECTURA SERIAL ---
class LectorSerial(QThread):
    mensaje_recibido = pyqtSignal(str)
    error_conexion = pyqtSignal(str)

    def __init__(self, puerto, baudrate):
        super().__init__()
        self.puerto = puerto
        self.baudrate = baudrate
        self.corriendo = True

    def run(self):
        try:
            arduino = serial.Serial(self.puerto, self.baudrate, timeout=1)
            time.sleep(2) # Tiempo vital para el reinicio del Arduino
            
            while self.corriendo:
                if arduino.in_waiting > 0:
                    linea = arduino.readline().decode('utf-8').strip()
                    if linea:
                        self.mensaje_recibido.emit(linea)
                        
        except Exception as e:
            self.error_conexion.emit(str(e))
        finally:
            if 'arduino' in locals() and arduino.is_open:
                arduino.close()

    def detener(self):
        self.corriendo = False
        self.wait()

# --- HILO PRINCIPAL: INTERFAZ GRÁFICA ---
class BowserGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Bowser's Big Blast - Terminal de Control")
        self.setFixedSize(450, 600)
        self.racha_actual = 0
        
        # Variables de tiempo
        self.tiempo_restante = 0.0
        self.tiempo_total = QTime(0, 0, 0)
        
        self.configurar_ui()
        
        # Inicialización de Timers
        self.timer_ronda = QTimer()
        self.timer_ronda.timeout.connect(self.actualizar_cronometro_ronda)
        
        self.timer_global = QTimer()
        self.timer_global.timeout.connect(self.actualizar_tiempo_total)
        self.timer_global.start(1000) 
        
        # Conexión Serial (Asegúrate de que COM8 sea el correcto)
        self.hilo_serial = LectorSerial('COM8', 9600)
        self.hilo_serial.mensaje_recibido.connect(self.procesar_mensaje_arduino)
        self.hilo_serial.error_conexion.connect(self.mostrar_error)
        self.hilo_serial.start()

    def configurar_ui(self):
        widget_central = QWidget()
        self.setCentralWidget(widget_central)
        layout = QVBoxLayout(widget_central)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # 1. Panel Superior (Métricas)
        layout_top = QHBoxLayout()
        self.label_tiempo_total = QLabel("Sesión: 00:00")
        self.label_tiempo_total.setFont(QFont("Arial", 12))
        layout_top.addWidget(self.label_tiempo_total)
        
        self.label_puntaje = QLabel("Puntaje: 0")
        self.label_puntaje.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        layout_top.addWidget(self.label_puntaje, alignment=Qt.AlignmentFlag.AlignRight)
        layout.addLayout(layout_top)

        # 2. Panel Central (Estado e Imágenes)
        self.label_titulo = QLabel("ESTADO DEL JUEGO")
        self.label_titulo.setFont(QFont("Arial", 16, QFont.Weight.Bold))
        layout.addWidget(self.label_titulo, alignment=Qt.AlignmentFlag.AlignCenter)

        self.label_estado_imagen = QLabel()
        # Blindaje aplicado aquí
        self.label_estado_imagen.setPixmap(QPixmap(obtener_ruta("mine.png")).scaled(180, 180, Qt.AspectRatioMode.KeepAspectRatio))
        layout.addWidget(self.label_estado_imagen, alignment=Qt.AlignmentFlag.AlignCenter)

        self.label_estado = QLabel("Esperando inicio...")
        self.label_estado.setFont(QFont("Arial", 14))
        self.label_estado.setStyleSheet("color: gray;")
        layout.addWidget(self.label_estado, alignment=Qt.AlignmentFlag.AlignCenter)

        self.label_tiempo_ronda = QLabel("Tiempo: 0.0s")
        self.label_tiempo_ronda.setFont(QFont("Arial", 22, QFont.Weight.Bold))
        self.label_tiempo_ronda.setStyleSheet("color: #0078D7;")
        layout.addWidget(self.label_tiempo_ronda, alignment=Qt.AlignmentFlag.AlignCenter)

        self.label_racha = QLabel(f"Racha actual: {self.racha_actual}")
        self.label_racha.setFont(QFont("Arial", 14))
        layout.addWidget(self.label_racha, alignment=Qt.AlignmentFlag.AlignCenter)

        # 3. Panel Inferior (Iconos de Selección y Vidas)
        layout_botones = QHBoxLayout()
        self.botones_personajes = [] # Lista para almacenar referencias a los botones
        self.iconos_base = ["mario.png", "luigi.png", "toad.png", "yoshi.png"] 
        
        for icon in self.iconos_base:
            btn = QPushButton()
            # Blindaje aplicado aquí
            btn.setIcon(QIcon(obtener_ruta(icon)))
            btn.setIconSize(QSize(64, 64))
            layout_botones.addWidget(btn)
            self.botones_personajes.append(btn)
        layout.addLayout(layout_botones)

    # --- LÓGICA DE ACTUALIZACIÓN DE TIMERS ---
    def actualizar_cronometro_ronda(self):
        self.tiempo_restante -= 0.1
        if self.tiempo_restante <= 0:
            self.tiempo_restante = 0.0
            self.timer_ronda.stop()
        self.label_tiempo_ronda.setText(f"Tiempo: {self.tiempo_restante:.1f}s")

    def actualizar_tiempo_total(self):
        self.tiempo_total = self.tiempo_total.addSecs(1)
        self.label_tiempo_total.setText(f"Sesión: {self.tiempo_total.toString('mm:ss')}")

    # --- PUENTE DE DATOS: INTERPRETACIÓN DEL ARDUINO ---
    def procesar_mensaje_arduino(self, mensaje):
        print(f"HARDWARE -> {mensaje}") 
        
        # Extracción de Puntaje y Acierto
        if "Puntaje Total:" in mensaje:
            try:
                puntaje = mensaje.split("Puntaje Total: ")[1].strip()
                self.label_puntaje.setText(f"Puntaje: {puntaje}")
                self.racha_actual += 1
                self.actualizar_pantalla("¡SEGURO!", "green", self.racha_actual, "star.png")
                self.timer_ronda.stop() 
            except IndexError:
                pass

        # Extracción de Tiempo Límite
        elif "Tiempo limite:" in mensaje:
            try:
                segundos_str = mensaje.split("Tiempo limite: ")[1].replace(" segundos.", "").strip()
                self.tiempo_restante = float(segundos_str)
                self.label_tiempo_ronda.setText(f"Tiempo: {self.tiempo_restante:.1f}s")
                self.timer_ronda.start(100) 
            except (IndexError, ValueError):
                pass

        # SISTEMA DE VIDAS Y FANTASMAS
        elif "Vidas restantes:" in mensaje:
            try:
                vidas = int(mensaje.split("Vidas restantes: ")[1].strip())
                # Si le quedan 3 vidas, se reemplaza el personaje del índice 3 (el cuarto).
                if 0 <= vidas < 4:
                    self.botones_personajes[vidas].setIcon(QIcon(obtener_ruta("ghost.png")))
                
                self.racha_actual = 0
                self.actualizar_pantalla("¡VIDA PERDIDA!", "orange", self.racha_actual, "explosion.png")
                self.timer_ronda.stop()
            except (IndexError, ValueError):
                pass

        elif "GAME OVER TOTAL" in mensaje:
            self.racha_actual = 0
            self.actualizar_pantalla("¡GAME OVER!", "red", self.racha_actual, "explosion.png")
            self.timer_ronda.stop()

        elif "NUEVA RONDA" in mensaje:
            self.actualizar_pantalla("Elige un cable...", "#0078D7", self.racha_actual, "mine.png")

        # REINICIO DEL SISTEMA
        elif "REINICIANDO EL JUEGO" in mensaje:
            for i in range(4):
                self.botones_personajes[i].setIcon(QIcon(obtener_ruta(self.iconos_base[i])))
            self.label_puntaje.setText("Puntaje: 0")
            self.tiempo_restante = 0.0
            self.label_tiempo_ronda.setText("Tiempo: 0.0s")

    def actualizar_pantalla(self, texto_estado, color, racha, imagen_archivo):
        self.label_estado.setText(texto_estado)
        self.label_estado.setStyleSheet(f"color: {color};")
        self.label_racha.setText(f"Racha actual: {racha}")
        
        pixmap = QPixmap(obtener_ruta(imagen_archivo))
        if not pixmap.isNull():
            self.label_estado_imagen.setPixmap(pixmap.scaled(180, 180, Qt.AspectRatioMode.KeepAspectRatio))

    def mostrar_error(self, error):
        self.timer_ronda.stop()
        self.timer_global.stop()
        self.actualizar_pantalla("ERROR DE CONEXIÓN", "red", 0, "mine.png")
        self.label_tiempo_ronda.setText("Sin señal") # Error de sintaxis corregido aquí

    def closeEvent(self, event):
        self.hilo_serial.detener()
        event.accept()

if __name__ == '__main__':
    app = QApplication(sys.argv)
    ventana = BowserGUI()
    ventana.show()
    sys.exit(app.exec())