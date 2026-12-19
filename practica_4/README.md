---
layout: default
title: "P4 · Almacén con OMPL"
nav_order: 5
permalink: /practica_4/
---

# 📦 Práctica 4: Almacén con OMPL
{: .fs-9 }

Robot logístico que recoge las 6 estanterías del almacén Warehouse 1 y las lleva a su destino, planificando cada trayecto con OMPL y siguiéndolo con un pilotaje reactivo basado solo en posición.
{: .fs-6 .fw-300 }

[Ver enunciado](https://jderobot.github.io/RoboticsAcademy/exercises/MobileRobots/amazon_warehouse/){: .btn .btn-purple .mr-2 }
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
| **Objetivo** | Mover las 6 estanterías de Warehouse 1 a la disposición del profesor y volver a la base |
| **Planificación** | OMPL con RRT*: punto en R² (a), Dubins con huella real (b) y Dubins o Reeds-Shepp para el Ackermann (c) |
| **Control** | Reactivo por posición: ir a punto en (a) y pure pursuit en (b) y (c), replanificando si se desvía |
| **Mapa** | Se actualiza cada vez que se suelta una estantería, con su posición real |
| **Modos resueltos** | Los tres apartados, cada uno con las 6 estanterías |

<video src="../videos/p4/p4_modo_c_x10.mp4" controls width="100%"></video>
*Vídeo del modo c (Ackermann), acelerado ×10. Los modos a y b están en Resultados.*

---

## 1. Un programa para los tres modos

Los tres apartados comparten casi todo: el mapa, la conversión de coordenadas, la tarea de recoger, llevar y soltar, y la forma de navegar en cada tramo. Lo que cambia es cómo se comprueba si una posición está libre, qué espacio de estados se le da a OMPL y cómo se sigue la ruta. Por eso hice un solo programa y el apartado se elige con una línea, `MODO = "a"`, `"b"` o `"c"`. Así no repito código en tres ficheros, cualquier arreglo vale para los tres a la vez y cambiar de modo es cambiar esa línea.

Para cada estantería el robot navega vacío hasta ella, se mete debajo, la levanta, navega cargado hasta el destino y la suelta. Cada uno de esos trayectos se planifica de nuevo con el mapa tal como está en ese momento. Si el robot se separa de la ruta o deja de avanzar, se para y vuelve a planificar desde donde está, hasta 4 veces y dando más tiempo a RRT* en cada intento.

![Esquema de la solución](../images/p4/01_esquema.png)
*Figura 1. Esquema de la solución, común a los tres modos.*

---

## 2. Mapa, coordenadas y mapa dinámico

El mapa de la WebGUI tiene unos 20 píxeles por metro. Las filas crecen hacia la x negativa de Gazebo y las columnas hacia la y negativa, así que la conversión es una escala y un origen por eje: columna = (10,31 − y) · 20,17 y fila = (6,8 − x) · 20,22. Los valores salen de comparar posiciones de Gazebo con su píxel en el mapa, y con ellos la ruta que dibujo en la WebGUI cae encima de lo que hace el robot en el simulador.

![Mapa y conversión](../images/p4/02_mapa_y_conversion.png)
*Figura 2. Estanterías, destinos elegidos y ejes de Gazebo sobre el mapa.*

Los destinos son los del vídeo del profesor: la estantería 2 en vertical, como las originales, y las demás tumbadas junto a la pared de abajo.

El mapa del ejercicio trae dibujadas las estanterías en su sitio original, así que las borro del mapa fijo y las pinto aparte en la posición que tienen en cada momento. Para el robot vacío solo estorban las cuatro patas, porque cabe por debajo; para el robot cargado estorba la estantería entera. La que lleva encima no cuenta como obstáculo. Al soltar una, leo la posición del robot, le resto el giro que tenía la estantería respecto a él al recogerla y la guardo ahí. Así el mapa tiene la estantería donde ha quedado de verdad, aunque no sea exactamente el destino, y las siguientes rutas la esquivan.

---

## 3. Planificación con OMPL

En los tres modos uso RRT* con el objetivo de camino más corto. Antes de lanzarlo compruebo si la conexión directa entre inicio y destino está libre; si lo está, la uso tal cual y me ahorro el tiempo de planificar. Si no, RRT* tiene 2 s en el primer intento, la ruta se simplifica y en (b) y (c) se interpola con un punto cada 3 cm. Una zona de 10 cm alrededor del inicio se da siempre por válida, porque el robot puede haber quedado un poco metido en la zona prohibida por error de posición y entonces OMPL no encontraría ninguna ruta.

### Modo a: punto y obstáculos engordados

El robot es un punto en R² y la comprobación es si el píxel está a más de cierta distancia del obstáculo más cercano. Esa distancia sale de la transformada de distancia del mapa: 0,46 m vacío, que es media diagonal del robot cuadrado más 5 cm, y 0,75 m cargado. Este último es mayor que medio ancho de la estantería (0,43 m) y menor que su media diagonal (1,12 m): un círculo no representa bien un rectángulo tan largo, y con la media diagonal completa casi no quedarían pasillos libres. Es la limitación que resuelve el modo b. Esa zona engordada es la franja gris que se ve alrededor de los obstáculos en la WebGUI del modo a (figura 4).

El engorde tiene una consecuencia: alrededor de cada pata hay un círculo de 0,46 m y el punto ya no cabe entre las patas. Para recogerla, el robot navega a un punto 1,5 m delante del extremo de la estantería, se orienta con su eje y entra en recta. Para dejarla hace lo mismo al revés: planifica hasta el inicio de una recta libre que acaba en el destino y la recorre.

### Modo b: huella real

Aquí el estado es (x, y, θ) y cuenta la forma real del robot: el cuadrado de 0,56 × 0,60 m vacío y el rectángulo de la estantería, de 2,06 × 0,86 m, cargado. Sin engordar los obstáculos, hay que saber para cada orientación dónde cabe esa huella, así que calculo el espacio de configuraciones. Lo divido en 72 capas, una cada 5°, y cada capa sale de convolucionar el mapa con la huella girada ese ángulo. A la huella le sumo una holgura de 2 cm vacío y 4 cm cargado, más lo que barre al girar media capa. Después, comprobar un estado es mirar una casilla de esa tabla.

![Huellas de los robots](../images/p4/03_huellas.png)
*Figura 3. Huellas usadas en cada modo.*

Con esa tabla el robot vacío puede pasar por debajo de las estanterías, porque su huella cabe entre las patas, y cargado el sitio libre depende mucho de la orientación: en un pasillo puede caber en paralelo y no de lado. Para planificar uso el espacio de Dubins, que solo va hacia delante, con radio de 0,40 m vacío y 0,60 m cargado. Como este robot sí puede girar en el sitio, antes de planificar gira, si cabe, a la orientación que más mira hacia el destino de entre las cuatro separadas 90°, y así la ruta sale más recta. La ruta acaba con una recta de 0,9 m alineada con la orientación final, para llegar derecho. Como RRT* es aleatorio, si la primera ruta no es la directa planifico otra y me quedo la más corta. Si con Dubins no hay solución, pruebo con Reeds-Shepp, que permite marcha atrás.

Para dejarla, primero intento ir directo al destino con la orientación final, eligiendo entre θ y θ + π la que mira hacia allí, y la suelto donde llegue si está a menos de 15 cm. Si no puede, busca una entrada en recta: de frente por cualquiera de los dos extremos o de lado, girando 90° al llegar si ese giro cabe.

### Modo c: Ackermann

El robot Ackermann no gira en el sitio y tiene un radio mínimo de 0,82 m. Planifico y controlo el eje trasero, que en este modelo es el punto que sigue los arcos, y le paso a OMPL un radio un 35 % mayor que el mínimo para que el controlador tenga margen al seguir las curvas. Planifico dos rutas, una con Dubins y otra con Reeds-Shepp, y me quedo la de solo hacia delante salvo que la de marcha atrás sea bastante más corta. Las maniobras con marcha atrás son lentas y fáciles de desviar, así que solo compensan cuando ahorran mucho camino.

Como no puede corregir girando en el sitio, la ruta termina, siempre que cabe, con una recta de 1,5 m alineada con la orientación final. Para meterse debajo de una estantería entra en recta y, si queda torcido más de 4° o desplazado más de 5 cm, sale marcha atrás 1,6 m y vuelve a entrar, hasta tres veces. Al dejarla, si no cabe una entrada de frente, la deja girada 90°.

---

## 4. Pilotaje reactivo

El pilotaje usa solo la posición y la orientación del robot, que se leen en cada iteración a 30 Hz.

En el modo a la ruta son unos pocos puntos y el robot va de uno a otro: se orienta hacia el siguiente y avanza con una velocidad proporcional al coseno del error de orientación. Si el error pasa de 0,5 rad, se para y gira antes de seguir. En los puntos intermedios basta con pasar a 15 cm; en el último se pide 8 cm.

En los modos b y c divido la ruta en tramos hacia delante y marcha atrás y sigo cada uno con pure pursuit. El robot busca el punto de la ruta que está a una distancia fija por delante, 0,30 m en b y 0,60 m en c, y calcula la curvatura del arco que pasa por él. En el Ackermann esa curvatura se limita a la que permite su radio mínimo. La velocidad baja cerca del final del tramo y en las curvas cerradas, para no pasar de la velocidad de giro máxima. Si se separa de la ruta más de 0,35 m (0,50 m en c) o lleva 15 s sin acercarse al final, se para y replanifica.

![Los tres modos con la estantería 1](../images/p4/04_tres_modos_estanteria_1.png)
*Figura 4. Los tres modos llevando la estantería 1 a su destino.*

En la figura 4 se ve la diferencia entre modos: en a la ruta va por fuera de la zona gris del engorde, en b sigue la huella real con curvas de Dubins y en c el Ackermann hace curvas más abiertas.

La velocidad es de 0,50 m/s vacío y 0,30 m/s cargado en a y b, y de 0,35 y 0,25 m/s en c, que es menos estable. Debajo de la estantería va a 0,20 m/s, porque si entra torcido o la levanta descentrada, la estantería se balancea. Tras levantarla o soltarla espera 2 s parado para que el simulador termine el movimiento.

![Ackermann con la estantería 6](../images/p4/05_ackermann_estanteria_6.png)
*Figura 5. Recogida, transporte y maniobra final del Ackermann con la estantería 6.*

---

## 5. Resultados

En los tres modos el robot mueve las 6 estanterías a su destino y vuelve a la base. Cada recorrido completo lleva entre 18 y 25 minutos de simulación; el modo c es el más lento por las maniobras y la menor velocidad.

![Mapas finales](../images/p4/06_mapas_finales.png)
*Figura 6. Mapa con todas las rutas al terminar cada modo (en c, la primera ejecución completa).*

En el modo c, la estantería 6 de la primera ejecución hizo una maniobra rara y no me convenció. La repetí en otra ejecución con las otras cinco ya colocadas. El vídeo del modo c junta las dos: la primera ejecución hasta la estantería 5 y, tras un cartel, la repetición de la 6.

**Modo a (punto y obstáculos engordados):**

<video src="../videos/p4/p4_modo_a_x10.mp4" controls width="100%"></video>
*Vídeo acelerado ×10.*

**Modo b (huella real, vacío y cargado):**

<video src="../videos/p4/p4_modo_b_x10.mp4" controls width="100%"></video>
*Vídeo acelerado ×10.*

---

[← Práctica 3](../practica_3/){: .btn .mr-2 }
[Práctica 5 →](../practica_5/){: .btn .btn-primary }
