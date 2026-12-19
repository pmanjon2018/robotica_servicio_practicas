---
layout: default
title: "P2 · Rescate de personas"
nav_order: 3
permalink: /practica_2/
---

# 🚁 Práctica 2: Rescate de personas en el mar
{: .fs-9 }

Dron que barre la zona de un accidente aéreo, detecta a los supervivientes con Haar, estima sus coordenadas y vuelve a la lancha a recargar cuando se le acaba la batería.
{: .fs-6 .fw-300 }

[Ver enunciado](https://jderobot.github.io/RoboticsAcademy/exercises/Drones/rescue_people){: .btn .btn-purple .mr-2 }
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
| **Objetivo** | Encontrar a los supervivientes de un accidente conociendo solo las coordenadas GPS del último contacto, y dar la posición de cada uno al equipo de rescate |
| **Enfoque** | Máquina de estados, barrido en pasadas paralelas, detección de caras con Haar girando la imagen, posición en el mundo, filtro de repetidos y vuelta a recargar |
| **Personas encontradas** | **6 de 6**, sin repetidos |
| **Área barrida** | 441 m² (100 %) en 606,8 s |
| **Salidas** | 2: una vuelta a recargar a mitad de la misión |
| **Error de posición** | 1,37 m de media respecto a la posición de referencia de cada persona |

<video src="../videos/p2/p2_x4.mp4" controls width="100%"></video>
*Vídeo de la solución, acelerado ×4.*

---

## 1. Arquitectura y zona de búsqueda

El dron sale de una lancha y solo sabe dónde se perdió el contacto con el avión. Tiene que llegar a esa zona, barrerla con la cámara ventral, detectar las caras en cualquier orientación, dar la posición de cada persona sin contarla dos veces y volver a recargar cuando le quede poca batería, para luego seguir por donde iba.

Lo organizo como una máquina de estados. Cada estado hace una sola cosa y tiene una condición clara para pasar al siguiente, así que la misión se puede cortar para recargar y retomar sin perder el hilo. La detección de caras solo se hace durante el barrido; en los traslados el dron va rápido y no aporta nada.

![Máquina de estados](../images/p2/01_maquina_estados.png)
*Figura 1. Estados de la misión y condición de cada transición.*

Las coordenadas del enunciado vienen en grados, minutos y segundos. Las paso a grados decimales y saco la distancia en metros con la aproximación local plana, que vale de sobra para menos de 100 m:

| | Lancha | Último contacto |
|---|---|---|
| Latitud | 40° 16' 48,2" N | 40° 16' 47,23" N |
| Longitud | 3° 49' 3,5" O | 3° 49' 1,78" O |
| Distancia desde la lancha | — | 30,0 m al sur y 40,6 m al este |

En este mundo de Gazebo el eje X apunta al sur y el Y al oeste (norte = −X, este = −Y), cosa que comprobé volando hacia las personas. Así el último contacto queda en (30,0; −40,6) respecto a la lancha.

Al principio buscaba en una zona de 24 × 24 m centrada ahí. En las pruebas los supervivientes salían desplazados unos (+2,6; +6,3) m, como arrastrados por la corriente, así que centré la zona en ese punto y la bajé a 21 × 21 m. En un rescate real esa deriva no se conocería y habría que buscar en una zona más grande.

![Del GPS a la zona de búsqueda](../images/p2/02_gps_zona_busqueda.png)
*Figura 2. Lancha, último contacto GPS y zona de búsqueda desplazada por la deriva.*

---

## 2. Barrido y control de vuelo

Cubro la zona con pasadas paralelas de ida y vuelta. Frente a una espiral es más sencillo: cada pasada es una recta y todas tienen el mismo solape con la de al lado. Empiezo por la esquina más lejana a la lancha para que el barrido acabe cerca de ella y la última vuelta, con menos batería, sea la más corta. En total salen 14 pasadas y 56 waypoints.

La separación entre pasadas la saco de lo que ve la cámara. Con 60° de campo de visión a 3 m de altura, la imagen cubre 2 · 3 · tan(30°) = 3,46 m de ancho, y como no es cuadrada, el lado corto cubre 2,60 m. Uso el lado corto para no depender de la orientación del dron y dejo un 40 % de solape: 2,60 · 0,6 = 1,56 m entre pasadas. Al principio usaba 2,4 m y las caras que caían entre dos pasadas salían cortadas en las dos imágenes y Haar no las detectaba; con el solape cada cara sale entera al menos una vez.

![Huella de la cámara y solape](../images/p2/03_huella_y_solape.png)
*Figura 3. Ancho que ve la cámara a 3 m y solape entre dos pasadas.*

Vuelo a 3 m porque más alto las caras salen demasiado pequeñas para Haar, y más bajo harían falta muchas más pasadas.

El dron se controla en velocidad con un control de posición en lazo cerrado. En cada iteración descompongo la posición en lo que falta a lo largo de la recta de la pasada y en lo que se ha apartado de ella, y mando una velocidad lateral de 1,5 · desvío (como mucho 1,5 m/s) que lo devuelve a la recta. Así las pasadas salen paralelas y el solape se mantiene.

Los waypoints intermedios de una pasada los cruza a 5 m/s sin frenar. Solo al final de cada pasada frena hasta 1 m/s, con una deceleración constante de 1,5 m/s², lo que le hace empezar a frenar unos 8 m antes de la esquina. Al principio frenaba en todos los waypoints y el barrido iba a tirones. Doy un waypoint por alcanzado si está a menos de 1 m, si faltan menos de 0,3 m a lo largo de la recta o si ya lo ha rebasado; sin esto último, cuando se pasaba de largo se daba la vuelta para alcanzarlo.

La velocidad la calculo en los ejes del mundo y la giro con el yaw del dron, porque las órdenes van en sus ejes. No le mando girar, así la cámara ve siempre con la misma orientación. Los traslados van a 8,5 m/s, y al acercarse a la lancha frena poco a poco y en los últimos 5 m pasa a control de posición para quedarse quieto encima antes de aterrizar.

---

## 3. Visión y posicionamiento

El clasificador Haar de OpenCV (`haarcascade_frontalface_default`) solo reconoce caras frontales y derechas, y en el mar las personas flotan en cualquier orientación. Para cubrirlo, paso cada imagen a gris y la giro 8 veces, cada 45°, aplicando Haar en cada giro. Cuando encuentra una cara, le aplico al centro la transformación afín inversa del giro, así que todas las caras quedan en píxeles de la imagen original. 45° es suficiente porque Haar tolera algo de inclinación, y con menos paso el tiempo de cálculo se dispara.

Pruebo siempre los 8 giros aunque ya haya encontrado una cara. Al principio paraba en el primer giro que detectaba algo y una segunda persona con otra orientación en la misma imagen no salía nunca. Uso factor de escala 1,1, 3 vecinos y tamaño mínimo de 16 × 16 píxeles; con 3 vecinos se cuelan algunos falsos positivos, pero los filtra el paso de repetidos.

Como 8 pasadas de Haar son lentas, la visión va a 10 Hz y el control a 20 Hz. Cuando lo hacía en cada iteración, el control iba lento y el dron se pasaba de los waypoints. A 5 m/s, una imagen cada 0,1 s es una imagen cada 0,5 m, así que cada cara sale en varias imágenes seguidas.

![Detección de un superviviente](../images/p2/04_deteccion_superviviente.png)
*Figura 4. Primera detección durante el barrido.*

Para pasar la cara a coordenadas del mundo aprovecho que la cámara mira hacia abajo, así que el centro de la imagen está justo debajo del dron:

1. Calculo el desplazamiento de la cara en píxeles respecto al centro de la imagen.
2. Lo paso a metros con el modelo estenopeico: a una altura h la imagen cubre 2 · h · tan(30°) m. Uso la altura medida, no la teórica.
3. Lo paso a los ejes del dron: arriba en la imagen es hacia delante y la izquierda es la izquierda del dron.
4. Lo giro con el yaw al mundo y le sumo la posición del dron.

![De píxel a mundo](../images/p2/05_pixel_a_mundo.png)
*Figura 5. Del píxel de la cara a coordenadas del mundo.*

Cada persona aparece en muchas imágenes seguidas y, por el solape, en dos pasadas. Al probarlo vi que la posición sale adelantada hasta 1,5 m en el sentido de la marcha (a 5 m/s el dron va inclinado y la imagen llega con algo de retraso), mientras que en transversal el error es menor de 0,2 m. Por eso la ventana para decidir si es la misma persona es asimétrica: ±1,0 m en X y ±3,5 m en Y. Si una detección cae dentro de la ventana de una persona ya conocida, no crea otra nueva y sirve para afinar su posición.

Como las pasadas contiguas van en sentidos opuestos, el adelanto sale una vez hacia +Y y otra hacia −Y. Guardo las detecciones de cada persona separadas por sentido de pasada, promedio cada sentido y luego hago la media de los dos, así los errores se cancelan y un sentido no pesa más por tener más detecciones. Si solo se vio en un sentido, me quedo con esa media.

Con una ventana tan grande, dos personas a menos de 1 m en X y 3,5 m en Y contarían como una, pero aquí las más cercanas están a más de 4 m. El barrido sigue hasta cubrir el 100 % del área aunque ya haya encontrado a 6 personas, porque en un rescate real no se sabe cuántas hay.

---

## 4. Batería y resultados

La batería la simulo con el tiempo de vuelo: baja un 1 % cada 4 s (400 s con la carga completa) y en la lancha sube un 10 % por segundo desde el nivel con el que aterriza. Elegí esa duración para que el umbral del 25 % salte a los 300 s, más o menos a mitad del barrido (waypoint 32 de 56), y así en la solución final se ve una sola recarga y la misión entera cabe en un vídeo.

Al llegar al 25 % guarda el punto exacto donde estaba y el waypoint al que iba, y vuelve a la lancha; con ese margen aterriza con un 15 %. Antes de aterrizar se queda quieto encima de la cubierta (a menos de 0,35 m del centro durante 1,5 s), y confirma el aterrizaje por el estado del dron, por la altura de la cubierta o porque la altura deja de cambiar. Recarga hasta el 100 %, despega y vuelve al punto de retorno, no al siguiente waypoint. Al principio iba directo al siguiente waypoint, rápido y sin cámara, y el tramo entre el corte y ese waypoint se quedaba sin mirar. Si la batería volviera a bajar en el viaje de vuelta a la zona, se mantiene el punto de retorno anterior.

![Secuencia de recarga](../images/p2/06_secuencia_recarga.png)
*Figura 6. Corte por batería, aterrizaje, recarga y vuelta al punto de retorno.*

El dron encuentra a las 6 personas sin repetidos, barre el 100 % de la zona en 606,8 s con una recarga y aterriza a 0,12 m del centro de la lancha. Para medir la precisión comparo cada posición estimada con el origen del modelo de esa persona en Gazebo:

| Superviviente | Estimada (X, Y) | Referencia (X, Y) | Error | Detecciones | Pasadas |
|---|---|---|---|---|---|
| 1 | (41,55; −39,17) | (42; −40) | 0,94 m | 22 | 2 |
| 2 | (40,06; −32,85) | (40; −34) | 1,15 m | 15 | 2 |
| 3 | (37,87; −31,64) | (37; −31) | 1,08 m | 8 | 1 |
| 4 | (35,93; −33,99) | (35; −35) | 1,37 m | 10 | 1 |
| 5 | (31,42; −40,73) | (32; −39) | 1,82 m | 13 | 1 |
| 6 | (24,05; −33,39) | (25; −35) | 1,87 m | 6 | 1 |

El error medio es de 1,37 m y el máximo de 1,87 m, suficiente para que una lancha vaya directa a cada persona. Parte de ese error no es del algoritmo, porque el dron localiza la cara y la referencia es el origen del modelo, que está en otro punto del cuerpo. Las personas vistas en dos pasadas tienen menos error (1,05 m de media) que las vistas en una sola (1,54 m), que es justo lo que se espera de la media entre sentidos opuestos.

![Resultado final](../images/p2/07_resultado_final.png)
*Figura 7. Fin de la misión: 6 de 6 personas y 100 % del área barrida.*

![Consola final](../images/p2/08_consola_final.png)
*Figura 8. Informe final con la posición de cada superviviente.*

---

[← Práctica 1](../practica_1/){: .btn .mr-2 }
[Práctica 3 →](../practica_3/){: .btn .btn-primary }
