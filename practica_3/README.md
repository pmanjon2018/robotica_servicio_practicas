---
layout: default
title: "P3 · Aparcamiento automático"
nav_order: 4
permalink: /practica_3/
---

# 🚗 Práctica 3: Aparcamiento automático
{: .fs-9 }

Coche con dinámica Ackermann que se alinea con la calle, busca un hueco entre los coches aparcados con su LIDAR 3D y aparca en línea, haya coche delante, detrás o los dos.
{: .fs-6 .fw-300 }

[Ver enunciado](https://jderobot.github.io/RoboticsAcademy/exercises/AutonomousCars/autoparking/){: .btn .btn-purple .mr-2 }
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
| **Objetivo** | Aparcar en línea en una calle con coches aparcados usando el LIDAR, con la calle en cualquier orientación y saliendo torcido o lejos del lateral |
| **Enfoque** | Máquina de estados en tres fases: alinearse, recorrer la calle buscando hueco y aparcar con dos arcos marcha atrás |
| **Sensores** | LIDAR 3D de 360° como sensor principal; GPS y brújula solo de forma incremental |
| **Hueco** | Línea de los aparcados con RANSAC y extremos del hueco en los parachoques, sin medias |
| **Casos resueltos** | Entre dos coches, sin coche delante y sin coche detrás |

<video src="../videos/p3/p3_entre_dos_x2.mp4" controls width="100%"></video>
*Vídeo de la solución entre dos coches, acelerado ×2. Los otros dos casos están en Resultados.*

---

## 1. Arquitectura y sistemas de referencia

El coche se controla en V-W (velocidad lineal y de giro) y tiene dinámica Ackermann, así que no gira sobre sí mismo: cada giro es un arco con un radio mínimo que depende del lado y del sentido de la marcha. Los radios los medí en el simulador con el volante a tope: 11,5 m marcha atrás hacia la derecha, 9,8 m marcha atrás hacia la izquierda y 7,9 m hacia delante a la izquierda.

Como pidió el profesor, el problema va en tres fases: alinearse con la calle, recorrerla hasta encontrar un hueco válido y aparcar. Cada fase son uno o varios estados de una máquina de estados, y todos leen el LIDAR en cada iteración, así que si el coche se desvía o el hueco no es el esperado, la siguiente lectura lo corrige. El estado ESPERA solo deja pasar 1 s al principio, porque la primera posición que da el simulador llega antigua.

![Máquina de estados](../images/p3/01_maquina_estados.png)
*Figura 1. Máquina de estados y condición de cada transición.*

Trabajo con los tres sistemas de referencia vistos en clase y uno auxiliar. El absoluto (GPS y brújula) solo lo uso de forma incremental, para saber cuánto he girado o avanzado desde un punto; nunca comparo con posiciones fijas del mundo, y por eso la solución vale para una calle en cualquier orientación. El solidario al coche tiene el origen en el LIDAR, X hacia delante e Y a la izquierda; en él el parachoques delantero está a 2,95 m y el trasero a 1,55 m. El del LIDAR va girado 90° respecto al coche, así que cada punto pasa al sistema del coche con una rotación fija. El auxiliar es el de la calle: el del coche girado el ángulo ψ entre coche y calle, en el que buscar el hueco o medir cuánto he entrado en la plaza es comparar una sola coordenada.

![Sistemas del coche y del LIDAR](../images/p3/02_sistemas_referencia.png){: width="460" }
*Figura 2. Sistemas del coche y del LIDAR, con origen en el LIDAR.*

---

## 2. Del LIDAR a la línea de los aparcados

Cada nube se reduce a dos conjuntos en 2D en el sistema del coche. El suelo son los puntos a menos de 10 cm del asfalto, y me sirve para saber dónde acaba la pista y dónde está el bordillo, porque la acera está más alta y ya no cuenta como suelo. Los obstáculos son los puntos entre 20 cm y 1,8 m: por debajo quedan el asfalto y el bordillo, y por encima las copas de los árboles y las lámparas de las farolas. Quito los puntos del propio coche y agrupo los obstáculos en celdas de 5 cm para que un coche cercano no pese más que uno lejano solo por tener más puntos.

La nube la leo sin bloquear, porque la función normal se queda esperando si todavía no ha llegado ninguna. Si pasa más de 1 s sin una nube nueva, el coche se para hasta que vuelve a llegar.

![Procesado de la nube](../images/p3/03_procesado_nube.png)
*Figura 3. Clasificación de los puntos según su altura.*

![Visor del LIDAR](../images/p3/04_visor_lidar.png)
*Figura 4. Nube del LIDAR durante la búsqueda.*

Para alinearme necesito la dirección de la calle, y la saco de la línea que forman los laterales de los coches aparcados. Divido el lado derecho en franjas de 10 cm a lo largo del coche y me quedo con el punto más cercano de cada una, que es el lateral de los coches o, donde no hay, la acera. Sobre esa frontera aplico RANSAC buscando rectas una tras otra y afino cada una con todos sus puntos. Solo acepto rectas con un tramo continuo de más de 2,5 m; al principio un árbol o una farola podían tomarse como la línea, y con esa condición ya no. Así la detección es robusta y sin medias: una media de los puntos de la derecha se movería con cada farola, cada hueco o cada esquina de coche.

La recta más cercana puede ser la acera o una pared en vez de coches. Para distinguirlo mido el bordillo como el punto de suelo más lejano hacia la derecha (otra vez un máximo, no una media). Si la recta está a más de 1 m antes del bordillo, son coches. Si está en el bordillo, busco puntos de coches más cerca y, si no hay ninguno, pongo la línea de los aparcados a 2,6 m del bordillo, el ancho de la banda de aparcamiento en el simulador. Antes de esto, sin coches cerca se alineaba con la acera y se quedaba demasiado lejos.

Con el ángulo y la distancia de la recta corrijo a la vez rumbo y distancia para quedar paralelo a 1,5 m de la línea, unos 50 cm entre mi lateral y el de los aparcados. El ángulo de aproximación está limitado a 15° para no cruzarse en la calle si sale lejos, y si al empezar tiene algo delante retrocede enderezándose. Doy el alineamiento por bueno cuando durante 5 ciclos el error de rumbo es menor de 5° y el de distancia menor de 0,8 m.

---

## 3. Búsqueda del hueco

Mientras avanza paralelo a la calle a 1,2 m/s, sigue corrigiendo el rumbo con la línea y en cada iteración busca hueco. Me quedo con los obstáculos de la franja de los aparcados (desde 30 cm antes de la línea hasta 1,2 m después), los ordeno a lo largo de la calle y busco el primer tramo vacío de al menos 5,7 m: los 4,5 m del coche más 1,2 m para maniobrar. Los extremos del hueco son el punto más adelantado del coche de detrás y el más atrasado del de delante, y un solo punto dentro del tramo lo corta. El hueco solo vale si lo veo 6 ciclos seguidos estando paralelo y a la distancia correcta.

La búsqueda incluye lo ya recorrido, así que el hueco puede quedar detrás, al lado o delante; lo que había detrás al arrancar no cuenta. Entre dos coches, el hueco va del morro del de detrás al culo del de delante. Sin coche detrás, empieza donde empecé a buscar. Sin coche delante, al llegar al final de la pista uso mi propio parachoques trasero como delantero virtual. Mientras busca, la línea no se actualiza si se aleja de golpe, porque eso es que empieza un hueco y la línea no debe meterse en él.

![Detección del hueco](../images/p3/05_deteccion_hueco.png)
*Figura 5. Detección del hueco con mis funciones: a) entre dos coches, b) solo coche detrás, c) sin coches.*

---

## 4. Maniobra de aparcamiento

Antes de dar marcha atrás, el coche avanza hasta que su parachoques trasero queda 0,5 m por delante del coche delantero, y en los últimos 4,3 m gira a la izquierda para llegar ya girado 25°. Empezar la marcha atrás con ese ángulo hecho reduce mucho el espacio que necesita detrás. Si al encontrar el hueco no le queda sitio delante para ese giro, primero retrocede en recto (RETRO).

Después vienen dos arcos marcha atrás con el volante a tope: PARK_A con el volante a la derecha hasta un ángulo θ, PARK_S en recto hasta que el eje trasero entra lo suficiente (con mis ángulos casi no hace falta) y PARK_B con el volante a la izquierda hasta quedar recto. θ no es fijo: los dos arcos tienen que desplazar el coche de lado la distancia hasta la línea más lo que me separé al girar 25°, medio ancho y un margen. Igualando ese desplazamiento con el de los dos arcos:

**cos θ = (R_der · cos θ₀ + R_izq − Δy) / (R_der + R_izq)**

Con θ₀ = 25° y Δy ≈ 3,5 m sale θ ≈ 38°. Lo limito entre θ₀ + 5° y 45°, y PARK_A se corta antes si el coche de atrás queda a menos de 30 cm. Durante la maniobra mido con el LIDAR cuánto ha entrado el eje trasero, y cuando el coche va casi recto mido la línea directamente con los coches de delante y de detrás, o con el bordillo si no hay coches.

Si al enderezar le quedan menos de 20 cm detrás, pasa a FIX_FWD: avanza con el volante a la derecha, que también endereza, hasta que le quedan menos de 50 cm delante o vuelve a tener 2,5 m detrás. PARK_B y FIX_FWD se alternan hasta que el coche queda con menos de 2°, y entonces está aparcado. Si en algún momento manda velocidad pero no se mueve durante 1 s, por ejemplo porque toca la esquina de otro coche fuera de su pasillo, lo trato como un obstáculo pegado en ese sentido.

![Maniobra](../images/p3/06_maniobra.png)
*Figura 6. Maniobra simulada con los radios medidos en un hueco de 7 m.*

![Secuencia entre dos coches](../images/p3/07_secuencia_entre_dos.png)
*Figura 7. Las tres fases en el vídeo entre dos coches.*

En el visor del LIDAR se ve la maniobra desde el propio coche, hasta quedar con un coche justo delante y otro justo detrás.

![El LIDAR durante la maniobra](../images/p3/08_lidar_aparcando.png)
*Figura 8. Visor del LIDAR y Gazebo durante la marcha atrás, al enderezar y ya aparcado.*

---

## 5. Resultados

El coche aparca en los tres casos del enunciado. En todos sale torcido o lejos de la línea y se alinea antes de buscar.

![Tres casos](../images/p3/09_tres_casos.png)
*Figura 9. Posición final en los tres casos.*

**Sin coche delante:**

<video src="../videos/p3/p3_sin_delante_x2.mp4" controls width="100%"></video>
*Vídeo acelerado ×2.*

**Sin coche detrás:**

<video src="../videos/p3/p3_sin_detras_x2.mp4" controls width="100%"></video>
*Vídeo acelerado ×2.*

---

[← Práctica 2](../practica_2/){: .btn .mr-2 }
[Práctica 4 →](../practica_4/){: .btn .btn-primary }
