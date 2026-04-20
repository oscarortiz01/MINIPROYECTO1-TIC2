import sys
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QSpinBox, QSlider, QMessageBox
from PyQt6.QtCore import QTimer, Qt
from scipy.signal import convolve2d
import serial 

# --- CONSTANTES DEL JUEGO ---
VACIO = 0
SOL = 1
PLANTA = 2
ZOMBIE = 3

class GameOfLifeGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("The Game of Life - Plantas vs Zombies")
        
        self.resize(800, 650)
        self.centrar_ventana()

        self.N = 100
        self.is_playing = False 
        
        self.cmap_pvz = ListedColormap(['black', 'yellow', 'limegreen', 'darkgreen', 'mediumorchid', 'indigo'])

        self.arduino = None
        try:
            self.arduino = serial.Serial('COM5', 9600, timeout=0)
            print("Conectado al Arduino exitosamente.")
        except Exception as e:
            print(f"ADVERTENCIA: No se detectó Arduino. Error: {e}")

        self.randomizar_estadisticas()
        self.crear_tableros()

        widget_principal = QWidget()
        self.setCentralWidget(widget_principal)
        layout_principal = QVBoxLayout(widget_principal)
        layout_controles = QHBoxLayout()

        self.fig, self.ax = plt.subplots()
        self.img = self.ax.imshow(self.obtener_tablero_visual(), cmap=self.cmap_pvz, vmin=0, vmax=5, interpolation='nearest')
        self.canvas = FigureCanvas(self.fig)
        layout_principal.addWidget(self.canvas)

        self.lbl_plantas = QLabel("Plantas: 0")
        self.lbl_plantas.setStyleSheet("color: green; font-weight: bold; font-size: 14px;")
        self.lbl_zombies = QLabel("Zombies: 0")
        self.lbl_zombies.setStyleSheet("color: purple; font-weight: bold; font-size: 14px;")
        layout_controles.addWidget(self.lbl_plantas)
        layout_controles.addWidget(self.lbl_zombies)

        layout_controles.addWidget(QLabel(" Tamaño:"))
        self.spin_tamano = QSpinBox()
        self.spin_tamano.setRange(21, 200) 
        self.spin_tamano.setValue(self.N)
        layout_controles.addWidget(self.spin_tamano)

        layout_controles.addWidget(QLabel(" Velocidad:"))
        self.slider_velocidad = QSlider(Qt.Orientation.Horizontal)
        self.slider_velocidad.setRange(10, 500)
        self.slider_velocidad.setValue(400) 
        self.slider_velocidad.valueChanged.connect(self.cambiar_velocidad)
        layout_controles.addWidget(self.slider_velocidad)

        self.btn_pausa = QPushButton("Iniciar Juego")
        self.btn_pausa.clicked.connect(self.toggle_pausa)
        layout_controles.addWidget(self.btn_pausa)

        self.btn_reiniciar = QPushButton("Reiniciar Tablero")
        self.btn_reiniciar.clicked.connect(self.reiniciar_juego)
        layout_controles.addWidget(self.btn_reiniciar)

        layout_principal.addLayout(layout_controles)

        self.timer = QTimer()
        self.timer.timeout.connect(self.update_grid)
        self.actualizar_contadores()

    def centrar_ventana(self):
        geometria_ventana = self.frameGeometry()
        centro_pantalla = self.screen().availableGeometry().center()
        geometria_ventana.moveCenter(centro_pantalla)
        self.move(geometria_ventana.topLeft())

    def randomizar_estadisticas(self):
        """Genera estadísticas forzando a un ganador distinto cada vez."""
        # 1. Base Equitativa Inicial
        self.dano_p_aislada = np.random.randint(5, 10)
        self.dano_z_aislada = np.random.randint(5, 10)
        
        self.dano_p_grupo = self.dano_p_aislada + np.random.randint(4, 8)
        self.dano_z_grupo = self.dano_z_aislada + np.random.randint(4, 8)
        
        self.dano_p_evo = np.random.randint(25, 40)
        self.dano_z_evo = np.random.randint(25, 40)

        self.energia_evo_p = np.random.randint(5, 9) 
        self.energia_evo_z = np.random.randint(15, 25) 
        
        self.prob_noche_p = 0.20
        self.prob_noche_z = 0.20

        # 2. EL DADO DEL DESTINO (Fuerza asimetría para variar el ganador)
        self.ventaja_actual = np.random.choice(["PLANTAS", "ZOMBIES", "EMPATE TÉCNICO"])
        
        if self.ventaja_actual == "PLANTAS":
            self.dano_p_aislada += 6
            self.dano_p_evo += 15
            self.prob_noche_p = 0.28
            self.prob_noche_z = 0.12
        elif self.ventaja_actual == "ZOMBIES":
            self.dano_z_aislada += 6
            self.dano_z_evo += 15
            self.energia_evo_z = np.random.randint(8, 14) # Evolución súper rápida
            self.prob_noche_p = 0.12
            self.prob_noche_z = 0.28

        print("\n" + "="*45)
        print(f"🎲 EL DESTINO FAVORECE A: {self.ventaja_actual} 🎲")
        print("="*45)
        print(f"🌱 PLANTAS: Daño {self.dano_p_aislada}-{self.dano_p_grupo} | Evo: {self.dano_p_evo} (Cuesta {self.energia_evo_p} soles)")
        print(f"🧟 ZOMBIES: Daño {self.dano_z_aislada}-{self.dano_z_grupo} | Evo: {self.dano_z_evo} (Cuesta {self.energia_evo_z} mordiscos)")
        print("="*45 + "\n")

    def crear_tableros(self):
        probabilidades = [0.43, 0.15, 0.30, 0.12]
        self.tablero_tipos = np.random.choice([VACIO, SOL, PLANTA, ZOMBIE], self.N*self.N, p=probabilidades).reshape(self.N, self.N)
        self.tablero_vida = np.zeros((self.N, self.N), dtype=np.int64)
        self.tablero_vida[self.tablero_tipos == PLANTA] = 100
        self.tablero_vida[self.tablero_tipos == ZOMBIE] = 100
        self.tablero_energia = np.zeros((self.N, self.N), dtype=np.int64)
        self.tablero_subtipos = np.zeros((self.N, self.N), dtype=np.int64) 
        self.tablero_edades = np.zeros((self.N, self.N), dtype=np.int64)   
        self.tablero_bonus_dano = np.zeros((self.N, self.N), dtype=np.int64)

    def obtener_tablero_visual(self):
        visual = np.zeros((self.N, self.N), dtype=int)
        visual[self.tablero_tipos == SOL] = 1
        visual[(self.tablero_tipos == PLANTA) & ((self.tablero_subtipos == 0) | (self.tablero_subtipos == 2))] = 2 
        visual[(self.tablero_tipos == PLANTA) & ((self.tablero_subtipos == 1) | (self.tablero_subtipos == 3))] = 3 
        visual[(self.tablero_tipos == ZOMBIE) & (self.tablero_subtipos == 0)] = 4 
        visual[(self.tablero_tipos == ZOMBIE) & (self.tablero_subtipos == 1)] = 5 
        return visual

    def activar_poder(self, tipo):
        if not self.is_playing: return

        if tipo == "VENGANZA ZOMBIE":
            x = np.random.randint(10, self.N - 10)
            y = np.random.randint(10, self.N - 10)
            x_ini, x_fin = max(0, x - 10), min(self.N, x + 11)
            y_ini, y_fin = max(0, y - 10), min(self.N, y + 11)

            self.tablero_tipos[x_ini:x_fin, y_ini:y_fin] = VACIO
            self.tablero_vida[x_ini:x_fin, y_ini:y_fin] = 0
            self.tablero_energia[x_ini:x_fin, y_ini:y_fin] = 0
            self.tablero_subtipos[x_ini:x_fin, y_ini:y_fin] = 0
            self.tablero_bonus_dano[x_ini:x_fin, y_ini:y_fin] = 0
            
            centro_x, centro_y = (x_ini + x_fin) // 2, (y_ini + y_fin) // 2
            zx_ini, zx_fin = max(0, centro_x - 4), min(self.N, centro_x + 5)
            zy_ini, zy_fin = max(0, centro_y - 4), min(self.N, centro_y + 5)

            self.tablero_tipos[zx_ini:zx_fin, zy_ini:zy_fin] = ZOMBIE
            self.tablero_vida[zx_ini:zx_fin, zy_ini:zy_fin] = 150
            self.tablero_bonus_dano[zx_ini:zx_fin, zy_ini:zy_fin] = 30 
            
            cruces = [(0,0), (-3,0), (3,0), (0,-3), (0,3)]
            for dx, dy in cruces:
                nx, ny = centro_x + dx, centro_y + dy
                if 0 <= nx < self.N and 0 <= ny < self.N:
                    self.tablero_subtipos[nx, ny] = 1
                    self.tablero_vida[nx, ny] = 500 

            print(f"¡VENGANZA ZOMBIE! Escuadrón potenciado desplegado (+30 Daño).")
            self.img.set_data(self.obtener_tablero_visual())
            self.canvas.draw()

        elif tipo == "BOMBA SOLAR":
            tablero_flash = self.obtener_tablero_visual().copy()

            for _ in range(3):
                x = np.random.randint(10, self.N - 10)
                y = np.random.randint(10, self.N - 10)
                x_ini, x_fin = max(0, x - 10), min(self.N, x + 11)
                y_ini, y_fin = max(0, y - 10), min(self.N, y + 11)

                zona = (slice(x_ini, x_fin), slice(y_ini, y_fin))
                
                mask_plantas = self.tablero_tipos[zona] == PLANTA
                self.tablero_bonus_dano[zona][mask_plantas] = 30 
                self.tablero_subtipos[zona][mask_plantas] = 1 
                self.tablero_vida[zona][mask_plantas] = 450 

                mask_vacias = self.tablero_tipos[zona] == VACIO
                self.tablero_tipos[zona][mask_vacias] = SOL
                
                centro_x, centro_y = (x_ini + x_fin) // 2, (y_ini + y_fin) // 2
                px_ini, px_fin = max(0, centro_x - 2), min(self.N, centro_x + 3)
                py_ini, py_fin = max(0, centro_y - 2), min(self.N, centro_y + 3)
                
                self.tablero_tipos[px_ini:px_fin, py_ini:py_fin] = PLANTA
                self.tablero_subtipos[px_ini:px_fin, py_ini:py_fin] = 1 
                self.tablero_vida[px_ini:px_fin, py_ini:py_fin] = 450
                self.tablero_energia[px_ini:px_fin, py_ini:py_fin] = 0
                self.tablero_bonus_dano[px_ini:px_fin, py_ini:py_fin] = 30

                tablero_flash[x_ini:x_fin, y_ini:y_fin] = 1

            print("¡BOMBA SOLAR! Refuerzos botánicos invocados y potenciados (+30 Daño).")
            self.img.set_data(tablero_flash)
            self.canvas.draw()
            QTimer.singleShot(300, self.restaurar_pantalla_post_bomba)

    def restaurar_pantalla_post_bomba(self):
        if self.is_playing:
            self.img.set_data(self.obtener_tablero_visual())
            self.canvas.draw()

    def update_grid(self):
        if self.arduino and self.arduino.in_waiting > 0:
            try:
                comando = self.arduino.readline().decode('utf-8').strip()
                if comando == "BOMBA":
                    self.activar_poder("BOMBA SOLAR")
                    return 
                elif comando == "VENGANZA":
                    self.activar_poder("VENGANZA ZOMBIE")
                    return 
            except:
                pass 

        kernel = np.array([[1, 1, 1], [1, 0, 1], [1, 1, 1]])
        mask_plantas = self.tablero_tipos == PLANTA
        mask_zombies = self.tablero_tipos == ZOMBIE
        mask_soles = self.tablero_tipos == SOL

        v_p_total = convolve2d(mask_plantas, kernel, mode='same', boundary='fill')
        v_s_total = convolve2d(mask_soles, kernel, mode='same', boundary='fill')

        self.tablero_edades[mask_soles] += 1 
        self.tablero_energia[mask_plantas] += v_s_total[mask_plantas]
        
        soles_consumidos = mask_soles & (v_p_total > 0)
        self.tablero_tipos[soles_consumidos] = VACIO
        self.tablero_edades[soles_consumidos] = 0
        
        # Soles duran un poco más para que las plantas no pasen hambre
        soles_viejos = mask_soles & (self.tablero_edades >= 10)
        self.tablero_tipos[soles_viejos] = VACIO

        evo_p = mask_plantas & (self.tablero_energia >= self.energia_evo_p) & (self.tablero_subtipos == 0)
        self.tablero_subtipos[evo_p] = 1 
        self.tablero_vida[evo_p] = np.maximum(self.tablero_vida[evo_p], 250)

        # Ganancia de energía zombie controlada (máximo 2 por turno)
        energia_ganada_z = np.minimum(v_p_total[mask_zombies], 2)
        self.tablero_energia[mask_zombies] += energia_ganada_z

        evo_z = mask_zombies & (self.tablero_energia >= self.energia_evo_z) & (self.tablero_subtipos == 0)
        self.tablero_subtipos[evo_z] = 1
        self.tablero_vida[evo_z] = np.maximum(self.tablero_vida[evo_z], 300)
        self.tablero_energia[evo_z] = 0

        v_z_base = convolve2d(mask_zombies & (self.tablero_subtipos == 0), kernel, mode='same', boundary='fill')
        v_z_evo = convolve2d(mask_zombies & (self.tablero_subtipos == 1), kernel, mode='same', boundary='fill')
        v_p_base = convolve2d(mask_plantas & (self.tablero_subtipos == 0), kernel, mode='same', boundary='fill')
        v_p_evo = convolve2d(mask_plantas & (self.tablero_subtipos == 1), kernel, mode='same', boundary='fill')

        dano_z = np.where(v_z_base + v_z_evo >= 3, self.dano_z_grupo, self.dano_z_aislada) * v_z_base
        dano_z += (self.dano_z_evo * v_z_evo)
        dano_z += convolve2d(self.tablero_bonus_dano * mask_zombies, kernel, mode='same', boundary='fill')
        self.tablero_vida[mask_plantas] -= dano_z[mask_plantas]

        dano_p = np.where(v_p_base + v_p_evo >= 3, self.dano_p_grupo, self.dano_p_aislada) * v_p_base
        dano_p += (self.dano_p_evo * v_p_evo)
        dano_p += convolve2d(self.tablero_bonus_dano * mask_plantas, kernel, mode='same', boundary='fill')
        self.tablero_vida[mask_zombies] -= dano_p[mask_zombies]

        muertos = (self.tablero_vida <= 0) & (mask_plantas | mask_zombies)
        self.tablero_tipos[muertos] = VACIO
        self.tablero_vida[muertos] = 0
        self.tablero_bonus_dano[muertos] = 0
        self.tablero_subtipos[muertos] = 0

        mask_vacios = self.tablero_tipos == VACIO
        nuevos_soles = (np.random.rand(self.N, self.N) < 0.12) & mask_vacios
        self.tablero_tipos[nuevos_soles] = SOL

        v_s_final = convolve2d(self.tablero_tipos == SOL, kernel, mode='same', boundary='fill')
        mask_vacios_f = self.tablero_tipos == VACIO
        
        # Reproducción con probabilidades variables según el Destino
        cond_dia = mask_vacios_f & (v_s_final >= 2)
        self.tablero_tipos[cond_dia] = PLANTA
        self.tablero_vida[cond_dia] = 100
        
        cond_noche = mask_vacios_f & (v_s_final >= 1) & (v_s_final <= 2)
        rand = np.random.rand(self.N, self.N)
        n_p = cond_noche & (rand < self.prob_noche_p)
        n_z = cond_noche & (rand >= self.prob_noche_p) & (rand < (self.prob_noche_p + self.prob_noche_z))
        
        self.tablero_tipos[n_p] = PLANTA
        self.tablero_vida[n_p] = 100
        self.tablero_subtipos[n_p] = 2
        
        self.tablero_tipos[n_z] = ZOMBIE
        self.tablero_vida[n_z] = 100

        self.img.set_data(self.obtener_tablero_visual())
        total_p, total_z = self.actualizar_contadores()
        
        if (total_p == 0 or total_z == 0) and self.is_playing:
            self.timer.stop() 
            self.is_playing = False
            msg = QMessageBox()
            msg.setWindowTitle("¡Batalla Finalizada!")
            msg.setText("¡LOS ZOMBIES HAN DOMINADO!" if total_p == 0 else "¡LAS PLANTAS HAN DEFENDIDO EL JARDÍN!")
            msg.exec()
        self.canvas.draw()

    def actualizar_contadores(self):
        total_p = int(np.sum(self.tablero_tipos == PLANTA))
        total_z = int(np.sum(self.tablero_tipos == ZOMBIE))
        self.lbl_plantas.setText(f"Plantas: {total_p}")
        self.lbl_zombies.setText(f"Zombies: {total_z}")
        if self.arduino and self.arduino.is_open:
            self.arduino.write(f"P:{total_p},Z:{total_z}\n".encode('utf-8'))
        return total_p, total_z

    def toggle_pausa(self):
        if self.is_playing: self.timer.stop()
        else: self.timer.start(510 - self.slider_velocidad.value())
        self.is_playing = not self.is_playing
        self.btn_pausa.setText("Pausar" if self.is_playing else "Reanudar")

    def cambiar_velocidad(self):
        if self.is_playing: self.timer.setInterval(510 - self.slider_velocidad.value())

    def reiniciar_juego(self):
        self.randomizar_estadisticas()
        self.N = self.spin_tamano.value()
        self.crear_tableros()
        self.ax.clear()
        self.img = self.ax.imshow(self.obtener_tablero_visual(), cmap=self.cmap_pvz, vmin=0, vmax=5, interpolation='nearest')
        self.btn_pausa.setText("Iniciar Juego")
        self.is_playing = False
        self.timer.stop()
        self.actualizar_contadores()
        self.canvas.draw()

    def closeEvent(self, event):
        if self.arduino: self.arduino.close()
        event.accept()

app = QApplication(sys.argv)
ventana = GameOfLifeGUI()
ventana.show()
sys.exit(app.exec())