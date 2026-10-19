import WebGUI
import HAL
import Frequency
import numpy as np
import cv2

def cargar_y_binarizar(ruta_mapa):
    mapa_img = cv2.imread(ruta_mapa, cv2.IMREAD_GRAYSCALE)
    if mapa_img is None:
        raise ValueError(f"No se pudo cargar la imagen en la ruta: {ruta_mapa}")
        
    mapa_bin = cv2.threshold(mapa_img, 127, 255, cv2.THRESH_BINARY)
    return mapa_bin

def aumentar_obstaculos(mapa_bin, tam_robot):
    # El radio de inflado es la mitad del tamaño del robot más un pequeño margen
    radio_inflado = (tam_robot // 2) + 2 
    kernel = np.ones((radio_inflado * 2, radio_inflado * 2), np.uint8)
    mapa_inflado = cv2.erode(mapa_bin, kernel, iterations=1)
    return mapa_inflado

def construir_mapa_rejilla(mapa_inflado, tam_celda):
    alto, ancho = mapa_inflado.shape
    filas_grid = alto // tam_celda
    cols_grid = ancho // tam_celda
    grid = np.zeros((filas_grid, cols_grid), dtype=int)
    for i in range(filas_grid):
        for j in range(cols_grid):
            y_inicio, y_fin = i * tam_celda, (i + 1) * tam_celda
            x_inicio, x_fin = j * tam_celda, (j + 1) * tam_celda
            region = mapa_inflado[y_inicio:y_fin, x_inicio:x_fin]
            if np.any(region == 0):
                grid[i, j] = 0
            else:
                grid[i, j] = 1
    return grid

# Función principal que ejecuta los 3 pasos
def generar_mapa_rejilla(ruta_mapa, tam_celda=15, tam_robot=35):
    # 1. Cargar imagen y binarizar
    mapa_bin = cargar_y_binarizar(ruta_mapa)
    # 2. Aumentar los obstáculos para esquivarlos mejor
    mapa_inflado = aumentar_obstaculos(mapa_bin, tam_robot)
    # 3. Construir el mapa de rejilla
    grid = construir_mapa_rejilla(mapa_inflado, tam_celda)
    return grid, mapa_inflado

# Create a 400x400 matrix with random values between 0 and 127 (grayscale)
matrix = np.random.randint(0, 128, (400, 400), dtype=np.uint8)
# Add a red square region to the matrix
x = np.random.randint(0, 391)
y = np.random.randint(0, 391)
matrix[x:x+10, y:y+10] = 128

# Enter sequential code!
array = WebGUI.getMap('/resources/exercises/vacuum_cleaner_loc/images/mapgrannyannie.png')

WebGUI.showNumpy(array)

grid, mapa_procesado = generar_mapa_rejilla(array)

while True:
    Frequency.tick()

    # Enter iterative code!
    
