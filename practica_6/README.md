---
layout: default
title: "P6 · End-to-end visual control"
nav_order: 7
permalink: /practica_6/
---

# 🏎️ Práctica 6: End-to-end visual control
{: .fs-9 }

Un Fórmula 1 con cámara frontal que sigue la línea roja del circuito conducido por una red neuronal, PilotNet, que ha aprendido imitando a un experto.
{: .fs-6 .fw-300 }

[Ver enunciado](https://jderobot.github.io/RoboticsAcademy/exercises/AutonomousCars/end_to_end_visual_control/){: .btn .btn-purple .mr-2 }
[Volver al índice](../){: .btn }

---

<details open markdown="block">
  <summary>Contenido</summary>
  {: .text-delta }
1. TOC
{:toc}
</details>

---

## Resumen

| | |
|---|---|
| **Objetivo** | Seguir la línea roja sin programar el control: la red recibe la imagen y devuelve v y w |
| **Dataset** | 20.720 imágenes propias en Montreal, Montmeló y Nürburgring en los dos sentidos, más las 50.000 del dataset oficial |
| **Modelo** | PilotNet en PyTorch con BatchNorm y Dropout, entrenada en Colab y exportada a ONNX |
| **Aplicación** | Bucle infinito en Unibotics con filtro exponencial de v y w y recuperación si se pierde la línea |
| **Resultado** | Vuelta al circuito simple en unos 100 s, a 5-6,4 m/s y sin perder nunca la línea, también en los otros tres circuitos |

<video src="../videos/p6/p6_simple_x2.mp4" controls width="100%"></video>
*Vídeo de la solución (×2): la red conduciendo en el circuito simple, que no está en mi dataset.*

---

## 1. Arquitectura y flujo de trabajo

En Robótica Móvil resolví este mismo circuito con un sigue-línea programado a mano: OpenCV para encontrar la línea y un PD para decidir v y w. Aquí el control no lo programo yo, lo aprende una red copiando a un experto (Behavior Cloning). El trabajo se divide en dos partes que no se mezclan: lo que se hace una sola vez, grabar el dataset y entrenar la red, y el bucle que se ejecuta en cada iteración en Unibotics, donde la red ya entrenada es la que conduce.

![Esquema de la solución](../images/p6/01_esquema.png)
*Figura 1. Esquema de la solución: arriba, dataset y entrenamiento; abajo, el bucle en Unibotics.*

Grabo con el experto en Unibotics, subo las grabaciones a un repositorio privado de Hugging Face, entreno en Google Colab con una GPU T4 y el modelo resultante, model.onnx, lo subo a Unibotics. El profesor confirmó que se puede entrenar fuera siempre que la red se pruebe en Unibotics, y era la única opción: el PC del laboratorio no tiene GPU y mi cuota de disco no alcanzaba para el dataset.

---

## 2. Dataset propio

El dataset oficial de JdeRobot tiene 50.000 imágenes de cuatro circuitos, pero al analizarlo vi dos problemas. Su experto va casi siempre a 4 m/s, unas 20.000 de las 50.000 muestras, así que una red entrenada solo con él conduce despacio. Y casi no hay ejemplos de coche separado de la línea volviendo a ella: lo medí y el experto apenas corrige cuando se aparta. Por eso grabé mi propio dataset.

Para elegir el experto probé dos en Montreal y medí en el vídeo cuánto variaba la posición de la línea en la imagen:

| Experto | Variación de la posición de la línea | Comportamiento |
|---|---|---|
| Mi sigue-línea de Robótica Móvil (centroide del contorno mayor + PD) | 0,245 | 3-5 s de eses al salir de cada curva |
| PD que mide la línea en 4 alturas de la imagen (cerca y lejos) | **0,166** | 1-2 vaivenes y se estabiliza |

Me quedé con el segundo, porque la red copia los defectos del experto: si el experto oscila, la red también. Mide el centro de la línea en cuatro filas; la de abajo corrige la posición y la de arriba anticipa la curva, y con ella frena de 7 m/s en recta a 4 m/s en las curvas cerradas. Al adaptar mi sigue-línea de Robótica Móvil encontré además varios fallos: el rango de rojo cogía también la hierba, la derivada no hacía nada porque el error anterior nunca se actualizaba, el programa se caía al perder la línea y la velocidad de 1 m/s era demasiado lenta para un experto. El código final solo incluye este segundo experto, que es con el que grabé todo el dataset.

Para que el dataset sea variado, el grabador coloca el coche solo al arrancar con el servicio de Gazebo que cambia su posición: lo gira 180º para el sentido horario y en cada salida lo desplaza hasta ±0,6 m y lo tuerce hasta ±17º respecto a la línea. Grabé en Montreal, Montmeló y Nürburgring en los dos sentidos y dejé el circuito simple solo para evaluar.

De vez en cuando el coche recibe además un giro brusco breve, pero se guarda la orden del experto, lo que habría que hacer. Así el dataset tiene imágenes fuera de la línea con la acción correcta para volver; sin ellas la red solo ve el coche centrado y cuando se desvía no sabe recuperarse (covariate shift). Al principio los giros llegaban a unos 100º y el coche se salía de la pista, así que los limité a unos 23º y solo en tramos casi rectos. Si aun así se sale, el coche para y deja de grabar, para que no entren imágenes de hierba con etiquetas sin sentido.

| Grabación | Imágenes |
|---|---|
| Montreal antihorario | 4.852 |
| Montreal horario | 4.042 |
| Montmeló antihorario | 2.432 |
| Montmeló horario | 2.882 |
| Nürburgring antihorario | 3.043 |
| Nürburgring horario | 3.469 |
| **Total** | **20.720** |

Con el dataset oficial suman 70.720 muestras. Sacar las grabaciones del contenedor fue un problema: en el laboratorio no tengo permisos de docker y una vez se reinició el contenedor y perdí una grabación. Para resolverlo pedí un script auxiliar, que no es mío, que desde dentro de Unibotics empaqueta las grabaciones en un solo fichero y las sube a Hugging Face, de donde las descarga Colab. Unibotics revisa el código con pylint antes de ejecutarlo y bloquea los imports de librerías que no están instaladas, así que la librería de Hugging Face se instala y se importa mientras se ejecuta.

---

## 3. Preprocesado, balanceo y aumentado

El horizonte está en la fila 240 de la imagen, así que me quedo con las filas de 250 a 480, donde solo hay asfalto y línea, y redimensiono a 66 × 200, la entrada de PilotNet. La red trabaja en BGR, el mismo formato que da la cámara en Unibotics, y el recorte es exactamente el mismo en el entrenamiento y en la aplicación.

La mayor parte del tiempo el coche va recto y w ≈ 0 domina el dataset; sin balancear, la red tiende a ir siempre recto. Divido w en 16 intervalos y en cada época elijo las muestras con una probabilidad inversamente proporcional a lo poblado de su intervalo, así que las curvas salen más veces y las rectas menos.

![Histogramas](../images/p6/02_histogramas.png)
*Figura 2. w antes y después de balancear, y v, donde se ven el experto oficial a 4 m/s y el mío de 4 a 7 m/s.*

El aumentado de datos solo se aplica al entrenar. El espejo horizontal con w cambiada de signo equivale a recorrer el circuito en el otro sentido. Los cambios de brillo, contraste y tono imitan otra iluminación, y el desenfoque y el ruido, el movimiento y el sensor. El más importante es el desplazamiento lateral sintético del artículo de PilotNet: deformo la imagen como si el coche estuviera desplazado respecto a la línea. Para ello muevo cada fila de la imagen hacia un lado, más cuanto más abajo está: el horizonte se queda quieto y el asfalto cercano es lo que más se desplaza, que es lo que vería la cámara si el coche se apartara de lado. Después corrijo la etiqueta en consecuencia: si la línea queda a la derecha, hay que girar a la derecha. Junto con las perturbaciones, esto es lo que enseña a la red a volver a la línea.

---

## 4. PilotNet y entrenamiento

Implementé PilotNet en PyTorch añadiendo BatchNorm y Dropout. Tiene unos 253.000 parámetros y la normalización de la imagen va dentro de la propia red.

| Capa | Salida |
|---|---|
| Entrada (normalizada a [−1, 1] dentro de la red) | 3 × 66 × 200 |
| Conv 5×5, stride 2, 24 filtros + BN + ELU | 24 × 31 × 98 |
| Conv 5×5, stride 2, 36 filtros + BN + ELU | 36 × 14 × 47 |
| Conv 5×5, stride 2, 48 filtros + BN + ELU | 48 × 5 × 22 |
| Conv 3×3, 64 filtros + BN + ELU | 64 × 3 × 20 |
| Conv 3×3, 64 filtros + BN + ELU | 64 × 1 × 18 |
| FC 100 + ELU + Dropout 0,3, FC 50 + ELU + Dropout 0,2, FC 10 + ELU | |
| FC 2 | **(v, w)** |

La red predice v y w normalizadas y el modelo exportado las devuelve ya en unidades reales. Lo exporto a ONNX, el formato que acepta Unibotics, y compruebo que da lo mismo que en PyTorch.

La pérdida es el error cuadrático medio de v y w normalizadas, con el doble de peso para w, que es lo que decide si se sigue la línea. Uso Adam con lr = 10⁻³, que se reduce a la mitad cuando la validación deja de mejorar, y paro el entrenamiento si no mejora en 8 épocas. Para validar reservo grabaciones enteras y no frames sueltos: los frames seguidos son casi iguales y, si los separara al azar, la validación tendría imágenes casi vistas y daría resultados demasiado optimistas. Quedan 55.720 muestras para entrenar y 15.000 para validar. Como Colab se desconecta, el dataset oficial lo guardo una vez en Drive como un solo fichero y lo recupero en unos minutos en vez de volver a descargarlo.

![Curvas de entrenamiento](../images/p6/03_curvas.png)
*Figura 3. Error de entrenamiento y de validación por época, con la mejor época marcada.*

El error de entrenamiento baja de forma continua. El de validación oscila, porque son pocos recorridos completos y ninguno visto, y después de la época 17 ya no mejora: la red empieza a memorizar y el entrenamiento se para 8 épocas después, en la 25.

| | MAE | R² |
|---|---|---|
| **w** | 0,19 rad/s | **0,94** |
| v | 0,42 m/s | −0,38 |

El R² de v sale negativo porque los recorridos de validación son del dataset oficial, donde v vale casi siempre 4 m/s: con tan poca variación, muy poco error ya da un R² malo. Además mi experto va a 7 m/s en las rectas, así que la red aprende a ir algo más rápido que el experto oficial, que es justo lo que buscaba.

---

## 5. Aplicación y resultados

La aplicación es un bucle infinito. En cada iteración recorta y redimensiona la imagen de la cámara igual que en el entrenamiento, la red da v y w y las suavizo con un filtro exponencial para reducir oscilaciones. Si la línea roja no se ve en 5 frames seguidos, entra en recuperación: baja a 1,5 m/s y gira hacia el lado donde la vio por última vez. Es solo una red de seguridad y en las pruebas no ha llegado a activarse. La inferencia va en CPU: la red es pequeña y va a más de 40 fps, y al buscar CUDA la carga del modelo se quedaba colgada. En la imagen se ven v, w, los fps y la desviación respecto a la línea, y cada 5 s se escriben estadísticas en la terminal.

![La red conduciendo](../images/p6/04_red_conduciendo.png)
*Figura 4. La red conduciendo en el circuito simple, con las estadísticas cada 5 s en la terminal.*

Primero entrené solo con el dataset oficial. El coche daba la vuelta al circuito simple, pero lento y casi siempre desplazado hacia el mismo lado de la línea. Con mi dataset la vuelta baja de unos 145 s a unos 100 s:

| | Primer modelo (solo oficial) | **Modelo final** (oficial + propio) |
|---|---|---|
| Velocidad media | 4,0-4,9 m/s | **5,0-6,4 m/s** |
| Tiempo de vuelta | ~145 s | **~100-105 s** |
| Desviación media respecto a la línea | 0,18-0,45, hacia un lado | **0,03-0,35**; en rectas, 0,03-0,06 |
| Línea perdida | 0 % | 0 % |

Para entender la mejora desplacé artificialmente la línea en 800 imágenes y medí cuánto corregía cada red. El primer modelo casi no reaccionaba, w cambiaba ±0,04 y además hacia el lado equivocado. El final gira +0,43 con la línea a la izquierda y −0,46 con la línea a la derecha: corrige unas 10 veces más y hacia el lado correcto, que es el efecto de las perturbaciones y del desplazamiento lateral sintético.

| Circuito | Velocidad | Desviación media | Línea perdida |
|---|---|---|---|
| **Simple** (no está en mi dataset) | 5,0-6,4 m/s | 0,03-0,35 | 0 % |
| Montreal | 4,3-6,6 m/s | 0,02-0,15 | 0 % |
| Montmeló | 4,0-6,6 m/s | 0,02-0,25 | 0 % |
| Nürburgring | 4,0-6,5 m/s | 0,02-0,25 | 0 % |

Como el experto, la red frena a unos 4 m/s en las curvas cerradas y acelera a unos 6,5 m/s en las rectas, y funciona en el circuito simple aunque no esté en mi dataset. El salto del primer modelo al final viene sobre todo de los datos: los de recuperación y un experto más rápido y que oscila menos.

<video src="../videos/p6/p6_montreal_x4.mp4" controls width="100%"></video>
*Montreal (×4).*

<video src="../videos/p6/p6_montmelo_x4.mp4" controls width="100%"></video>
*Montmeló (×4).*

<video src="../videos/p6/p6_nurburgring_x4.mp4" controls width="100%"></video>
*Nürburgring (×4).*

---

[← Práctica 5](../practica_5/){: .btn .mr-2 }
