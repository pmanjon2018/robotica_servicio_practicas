---
layout: default
title: "P1 · Aspiradora localizada"
nav_order: 2
permalink: /practica_1/
---

# 🧹 Práctica 1: Aspiradora localizada
{: .fs-9 }

Aspiradora de gama alta que limpia una casa con un plan de cobertura BSA y un pilotaje basado en su posición.
{: .fs-6 .fw-300 }

[Ver enunciado](https://jderobot.github.io/RoboticsAcademy/exercises/MobileRobots/vacuum_cleaner_loc){: .btn .btn-purple .mr-2 }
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
| **Objetivo** | Limpiar la casa entera de forma sistemática conociendo el mapa y la posición del robot |
| **Enfoque** | Registro del mapa en rejilla, plan de cobertura BSA y control reactivo hacia cada waypoint |
| **Cobertura del plan** | 728 de 728 celdas libres (100 %) |
| **Limpieza real** | **84,41 %** al terminar el plan completo |
| **Tiempo** | unos 30 minutos |

<video src="../videos/p1/p1_x10.mp4" controls width="100%"></video>
*Vídeo de la solución, grabado acelerado ×10.*

---

## 1. El problema

La aspiradora tiene autolocalización robusta, así que en todo momento conozco su posición y orientación en Gazebo. Con eso y con el plano de la casa hay que resolver las tres tareas del enunciado: registrar el mapa (relacionar el plano en píxeles con el mundo en metros y convertirlo en algo sobre lo que planificar), planificar un recorrido que pase por toda la superficie libre con BSA, y ejecutarlo con un controlador reactivo que corrija las desviaciones por el ruido de los actuadores.

![Arquitectura de la solución](../images/p1/01_esquema_arquitectura.png)
*Figura 1. Registro y planificación se hacen una vez al principio; el control se repite en cada iteración.*

---

## 2. Registro del mapa

### 2.1 De la imagen a una rejilla

El plano es una imagen de 1012 × 1012 píxeles y lo preparo en tres pasos:

1. Lo binarizo con umbral 127, de modo que cada píxel queda libre u ocupado.
2. Engordo los obstáculos con una erosión de 21 × 21 píxeles. Cada obstáculo crece unos 10 cm por cada lado, que es el margen para que el robot no roce paredes ni patas de muebles aunque se desvíe un poco del centro de la celda.
3. Divido el plano en una rejilla de 46 × 46 celdas de 22 píxeles. Una celda cuenta como obstáculo si tiene algún píxel ocupado; pierdo algo de superficie junto a las paredes, pero no planifico por celdas donde pueda chocar.

El tamaño de celda marca la separación entre dos pasadas, porque el plan pasa por el centro de cada celda. El robot mide unos 33 cm y elegí celdas de 22 cm, algo menores. Con celdas del tamaño del robot, algunos pasillos estrechos se quedaban sin ninguna celda libre después de engordar los obstáculos, y además así las pasadas se solapan unos 11 cm y no quedan franjas sin limpiar si el robot se desvía un poco. Como 1012 / 22 = 46 exactas, no hay celdas cortadas en los bordes. Con celdas más grandes terminaría antes, pero dejaría más huecos. Que no choque no depende del tamaño de celda sino del engordado.

![Preparación del mapa](../images/p1/02_preparacion_mapa.png)
*Figura 2. Mapa binarizado, obstáculos engordados y rejilla final.*

Durante la planificación cada celda puede ser obstáculo real (pared o mueble), libre, u obstáculo virtual si el plan ya ha pasado por ella, que para el BSA cuenta como obstáculo para no repetirla.

### 2.2 Conversión entre Gazebo y el mapa

Fue lo que más me costó. Para mandar al robot a una celda necesito su posición en Gazebo, y para pintar el robot en el mapa necesito lo contrario. La relación es una transformación afín (escala, inversión de un eje y desplazamiento del origen):

| | |
|---|---|
| Escala | 100 píxeles por metro en los dos ejes |
| Eje x de Gazebo | hacia la izquierda del plano (sentido contrario a u) |
| Eje y de Gazebo | hacia abajo en el plano (mismo sentido que v) |
| Origen de Gazebo (0, 0) | píxel (566, 406) del plano |

Es decir, u = 566 − 100·x y v = 406 + 100·y, y su inversa para ir de píxel a Gazebo. Mientras la conversión estuvo mal, el robot iba a puntos de Gazebo que no correspondían a las celdas del plan y el robot pintado en el mapa no estaba donde el real, así que ni siquiera podía comprobar si el plan se cumplía:

![Fallo de coordinación entre mapa y mundo](../images/p1/03_fallo_coordinacion.png)
*Figura 3. Versión con el fallo: el robot real (izquierda) y donde lo situaba mi plan (derecha) no coinciden.*

Lo ajusté de forma experimental, comparando dónde estaba el robot en Gazebo con dónde aparecía en el plano. Primero vi que el eje x de Gazebo va al revés que u, luego fijé la escala de 100 píxeles por metro y por último fui moviendo el origen hasta que los dos coincidían en distintos puntos de la casa. El profesor propuso medir 12 puntos (posición en Gazebo y píxel) y calcular la transformación con un motor de ajuste, que además da el error de la conversión; yo me quedé con el ajuste experimental y lo comprobé sobre la simulación:

![El robot del mapa y el del mundo coinciden](../images/p1/04_mapa_y_mundo_coinciden.png)
*Figura 4. Con la conversión final, el robot real y el del plan están en el mismo sitio.*

La celda de salida es la del robot al arrancar, calculada con esta conversión. Antes de planificar espero a recibir una posición válida, porque las primeras lecturas llegaban como (0, 0).

---

## 3. Planificación con BSA

Empiezo en dirección oeste, que es hacia donde mira el robot al arrancar, y en cada celda pruebo las vecinas en este orden, siempre relativo a la dirección en la que va: recto, derecha, izquierda y atrás. Girar siempre primero hacia el mismo lado hace que rodee lo ya limpiado y las vueltas se cierren hacia dentro; atrás va al final porque casi siempre es una celda ya recorrida.

![Prioridad de las celdas vecinas](../images/p1/05_esquema_prioridad_bsa.png){: width="380" }
*Figura 5. Orden en que pruebo las celdas vecinas.*

Cada celda con más de una vecina libre la guardo como posible punto de retorno. Cuando el robot se queda encerrado, descarto los puntos que ya no tienen vecinas libres y busco el más cercano con una búsqueda en anchura que solo avanza por celdas ya visitadas, así el camino de vuelta pasa por sitios por los que el robot ya ha ido sin problemas.

| | |
|---|---|
| Celdas libres alcanzables | 728 |
| Celdas que recorre el plan | 728 (100 %) |
| Vueltas atrás | 38 |
| Celdas repetidas en las vueltas atrás | 163 |

![Plan BSA completo](../images/p1/06_plan_bsa.png){: width="520" }
*Figura 6. Plan final: camino en azul, esquinas en rojo y salida en verde.*

El plan sale como una lista de celdas contiguas. Si mandase al robot de celda en celda, frenaría en cada una aunque fuera en línea recta, y al principio iba así, a tirones. Por eso me quedo solo con las celdas donde cambia la dirección y las paso a coordenadas de Gazebo: de 891 pasos quedan 183 waypoints.

![Simplificación del camino](../images/p1/07_simplificacion_camino.png)
*Figura 7. Primeros pasos del plan: solo se conservan las esquinas.*

---

## 4. Control reactivo

El robot recorre los waypoints de uno en uno. En cada iteración comparo su posición con el tramo recto que va del waypoint anterior al siguiente: calculo cuánto se ha apartado de la recta (ℓ) y cuánto le falta hasta el final del tramo (f). El rumbo deseado es la dirección del tramo corregida con − atan(ℓ), de forma que si se ha apartado vuelve a la recta. Al principio apuntaba directamente al waypoint y, si llegaba a una esquina algo desviado, el tramo siguiente salía en diagonal y quedaban franjas sin barrer entre pasadas. El error de orientación lo normalizo entre −π y π para que gire siempre por el lado más corto.

![Esquema del controlador](../images/p1/08_esquema_controlador.png)
*Figura 8. Controlador que sigue la recta entre dos waypoints.*

Si el error de orientación supera 0,35 rad (unos 20°), el robot se para y gira sobre sí mismo, y no vuelve a avanzar hasta que baja de 0,08 rad (unos 5°). Al principio usaba un único umbral de 0,15 rad y, con el error rondando ese valor, alternaba entre parar y avanzar todo el rato; con los dos umbrales (histéresis) eso desaparece. El giro es proporcional al error (1,5·e), entre 0,2 y 1,0 rad/s.

Cuando está bien orientado avanza a 0,5 m/s, corrige con w = 1,0·e y en los últimos 30 cm del tramo reduce la velocidad. Da el waypoint por alcanzado cuando faltan menos de 10 cm o si ya lo ha pasado. Con ganancias más altas el robot hacía zigzag: entre que se mueve y que llega la nueva posición hay un retraso, y cuando el controlador veía que ya estaba orientado ya se había pasado. Girar más despacio cerca del objetivo y bajar las ganancias lo resolvió, y ahora las pasadas salen rectas y los giros de 90° limpios.

Si en 3 s avanza menos de 5 cm intentando avanzar, lo considero atascado: hace marcha atrás 1,5 s y vuelve a intentar el mismo waypoint. Si se atasca 3 veces seguidas en el mismo, lo da por inalcanzable y pasa al siguiente; el vídeo se grabó antes de este cambio y por eso al final se queda insistiendo en el último waypoint.

---

## 5. Resultados

![Resultado final](../images/p1/09_resultado_final.png)
*Figura 9. Resultado final: 84,41 % de la casa limpia en unos 30 minutos.*

El plan pasa por el 100 % de las celdas libres y aun así la puntuación se queda en el 84,41 %. Lo que falta es lo que la rejilla deja fuera a propósito: la franja junto a las paredes, por el margen de seguridad y porque una celda con cualquier píxel ocupado cuenta como obstáculo, y las zonas del comedor y entre el sofá y los sillones, donde las patas de mesas y sillas se convierten al engordarlas en bloques que el robot rodea sin entrar. Prefería eso a que chocara.

Una versión anterior, con el mismo mapa y el mismo plan pero sin las correcciones del control (seguir la recta, histéresis y giros más suaves), se quedaba en el 78,06 %. Las pasadas salían curvas y quedaban franjas sin limpiar entre ellas:

![Comparativa entre versiones](../images/p1/10_comparativa_versiones.png)
*Figura 10. Versión anterior (78,06 %, arriba) frente a la final (84,41 %, abajo).*

---

[← Inicio](../){: .btn .mr-2 }
[Práctica 2 →](../practica_2/){: .btn .btn-primary }
