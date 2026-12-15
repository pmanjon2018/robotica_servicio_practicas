---
layout: default
title: "P1 · Aspiradora localizada"
nav_order: 2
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
| **Enfoque** | Registro del mapa en rejilla → plan de cobertura BSA → control reactivo hacia cada waypoint |
| **Cobertura del plan** | 728 de 728 celdas libres (100 %) |
| **Limpieza real** | **84,41 %** al terminar el plan completo |
| **Tiempo** | unos 30 minutos |

<video src="../videos/p1_x10.mp4" controls width="100%"></video>
*Vídeo de la solución, grabado acelerado ×10.*

---

## 1. El problema

La aspiradora tiene un algoritmo de autolocalización robusto, así que en todo momento conozco su posición y orientación en el mundo de Gazebo. Con eso y con el plano de la casa hay que resolver tres tareas:

1. **Registro del mapa**: relacionar el plano (una imagen en píxeles) con el mundo (en metros) y convertirlo en algo sobre lo que se pueda planificar.
2. **Planificación**: calcular un recorrido que pase por toda la superficie libre, con el algoritmo BSA visto en clase.
3. **Ejecución**: seguir ese recorrido con un controlador reactivo que corrija las desviaciones debidas al ruido de los actuadores.

![Arquitectura de la solución](../images/p1/01_esquema_arquitectura.png)
*Figura 1. Las dos primeras tareas se resuelven una sola vez antes de moverse (nivel deliberativo). El control se repite en cada iteración con la posición que devuelve el robot (nivel reactivo).*

---

## 2. Registro del mapa

### 2.1 De la imagen a una rejilla

El plano es una imagen de 1012 × 1012 píxeles. Lo preparo en tres pasos:

1. **Binarizar**: cada píxel pasa a ser libre (blanco) u obstáculo (negro), con umbral 127.
2. **Engordar los obstáculos**: aplico una erosión con un núcleo de 21 × 21 píxeles. Así cada obstáculo crece 10 píxeles por cada lado, unos 10 cm a la escala del plano (100 píxeles por metro). Sirve de margen de seguridad: el robot planifica por el centro de las celdas y, aunque se desvíe un poco, no roza las paredes ni las patas de los muebles.
3. **Dividir en celdas**: rejilla de 46 × 46 celdas de 22 píxeles. Una celda es obstáculo si tiene **algún** píxel ocupado. Es un criterio conservador: prefiero perder un poco de superficie junto a las paredes antes que planificar por una celda donde el robot pueda chocar.

**Tamaño de celda.** El tamaño de celda decide la separación entre dos pasadas contiguas del robot, porque el plan pasa por el centro de cada celda. Lo elegí ligeramente menor que el robot, que mide unos 33 cm de diámetro (unos 33 píxeles en el plano). Con 22 cm:

- **Cabe por los pasillos**: con celdas del tamaño del robot, algunos pasillos estrechos quedarían sin ninguna celda libre una vez engordados los obstáculos.
- **Las pasadas se solapan** unos 11 cm, así que aunque el robot se desvíe un poco no quedan franjas sin limpiar entre una pasada y la siguiente.
- **No quedan celdas cortadas**: 1012 / 22 = 46 exactas, así que la rejilla de 46 × 46 cubre el plano entero sin celdas a medias en los bordes.
- **El precio es el tiempo**: más celdas significa más recorrido. Una celda igual al diámetro del robot sería más rápida pero dejaría más huecos.

Que el robot no choque no depende del tamaño de celda, sino del engordado de obstáculos del paso 2.

**Celda de salida.** Es la celda donde está el robot al empezar: la calculo a partir de su posición en Gazebo con la conversión del apartado 2.2, así que el plan empieza exactamente donde está el robot.

![Preparación del mapa](../images/p1/02_preparacion_mapa.png)
*Figura 2. Mapa binarizado → obstáculos engordados (en naranja, el margen añadido) → rejilla. Las mesas y sillas, que en el plano son puntos pequeños, se convierten en bloques que el robot rodea.*

Durante la planificación cada celda está en uno de estos tres estados:

- **Obstáculo real**: pared o mueble.
- **Libre**: todavía no la ha pisado el plan.
- **Obstáculo virtual**: celda libre que el plan ya ha recorrido. Para el BSA cuenta como obstáculo, para no repetirla.

### 2.2 Conversión entre Gazebo y el mapa

Para mandar al robot a una celda tengo que saber a qué posición de Gazebo corresponde, y para pintar el robot en el mapa necesito lo contrario. La relación entre los dos es una **transformación afín**: una escala, una inversión de ejes y un desplazamiento del origen. En mi caso queda así:

| | |
|---|---|
| Escala | 100 píxeles por metro en los dos ejes |
| Eje x de Gazebo | va hacia la **izquierda** del plano (sentido contrario a u) |
| Eje y de Gazebo | va hacia **abajo** en el plano (mismo sentido que v) |
| Origen de Gazebo (0, 0) | píxel (566, 406) del plano |

Es decir: u = 566 − 100·x y v = 406 + 100·y, y su inversa para pasar de píxel a Gazebo. Los parámetros los obtuve experimentalmente, comparando dónde estaba el robot en Gazebo con dónde aparecía en el plano y ajustando hasta que coincidían en distintos puntos de la casa (apartado 6.1).

![El robot del mapa y el del mundo coinciden](../images/p1/03_mapa_y_mundo_coinciden.png)
*Figura 3. Comprobación con la conversión final: a la izquierda, el robot real en la interfaz del ejercicio; a la derecha, en mi plan (punto naranja al final del rastro magenta). Los dos están en el mismo sitio de la casa.*

El profesor indicó un método más riguroso: medir 12 puntos experimentales (posición en Gazebo y píxel del plano) y calcular la transformación con un motor de ajuste, que además da el error de la conversión en toda la casa. Yo me quedé con el ajuste experimental, comprobado sobre la simulación (figura 3).

---

## 3. Planificación de la cobertura con BSA

### 3.1 La idea

El BSA (*Backtracking Spiral Algorithm*) combina dos comportamientos:

- **Espiral**: el robot avanza recto mientras puede y, cuando se encuentra un obstáculo real o virtual, gira. Al ir marcando como obstáculo virtual lo ya recorrido, las vueltas se van cerrando hacia dentro y forman una espiral.
- **Vuelta atrás**: cuando el robot se queda encerrado, con todas las celdas vecinas ocupadas o ya visitadas, vuelve al **punto de retorno** más cercano y empieza otra espiral desde allí.

El orden en que se prueban las celdas vecinas es lo que da forma a la espiral:

![Prioridad de las celdas vecinas](../images/p1/04_esquema_prioridad_bsa.png){: width="380" }
*Figura 4. Orden en que el BSA prueba las celdas vecinas, siempre relativo a hacia dónde va el robot.*

Aquí hay dos decisiones distintas:

- **Dirección inicial: oeste.** El robot arranca mirando hacia el oeste, así que la primera espiral empieza en esa dirección y no tiene que girar antes de salir.
- **Orden de prioridad: recto, derecha, izquierda y atrás.** Es relativo a la dirección actual y es lo que forma la espiral. El robot sigue recto mientras puede. Cuando se encuentra algo, gira siempre primero hacia el **mismo lado**, así que va rodeando lo que ya ha limpiado y las vueltas se cierran hacia dentro. Si alternase los lados, haría zigzags y dejaría huecos sueltos. Atrás va en último lugar porque casi siempre es una celda ya recorrida.

### 3.2 Puntos de retorno y vuelta atrás

Cada vez que el robot pasa por una celda con más de una vecina libre, la guardo como posible punto de retorno. Antes de volver a uno, descarto los que ya no tienen vecinas libres, porque esa zona ya la ha cubierto otra espiral.

Para volver al punto de retorno más cercano uso una **búsqueda en anchura** que solo avanza por celdas ya recorridas:

- Al expandirse por capas, el primer punto de retorno que encuentra es el más cercano en número de celdas.
- Solo pasa por celdas que el robot ya ha recorrido sin problemas, así que el camino de vuelta es seguro.

### 3.3 Resultado del plan

| | |
|---|---|
| Celdas libres alcanzables | 728 |
| Celdas que recorre el plan | 728 (100 %) |
| Vueltas atrás | 38 |
| Celdas repetidas en las vueltas atrás | 163 |

![Plan BSA completo](../images/p1/05_plan_bsa.png){: width="520" }
*Figura 5. Plan final dibujado en la interfaz: camino en azul, esquinas en rojo y salida en verde.*

---

## 4. De celdas a waypoints

El plan es una lista de celdas contiguas. Si mandase al robot de celda en celda, frenaría y corregiría en cada una aunque vaya en línea recta. Por eso me quedo solo con las celdas donde cambia la dirección (las esquinas) y las convierto a coordenadas de Gazebo con la conversión del apartado 2.2.

![Simplificación del camino](../images/p1/06_simplificacion_camino.png)
*Figura 6. Primeros 45 pasos del plan. Las celdas intermedias de una recta no aportan nada: en total se pasa de 891 pasos a 183 waypoints.*

---

## 5. Control reactivo

El robot recorre los waypoints de uno en uno. En cada iteración leo su posición y la comparo con el **tramo recto** que va del waypoint anterior al siguiente:

- **Separación lateral (ℓ)**: lo que se ha apartado el robot de la recta.
- **Lo que falta (f)**: la distancia que le queda hasta el final del tramo, medida a lo largo de la recta.
- **Rumbo deseado**: la dirección del tramo, corregida hacia la recta según la separación lateral (− atan(ℓ)). Si el robot se ha apartado de la recta, el rumbo deseado lo devuelve a ella; si va justo sobre ella, es la dirección del tramo.

El error de orientación es la diferencia entre el rumbo deseado y la orientación del robot, normalizada entre −π y π para que gire siempre por el lado más corto.

![Esquema del controlador](../images/p1/07_esquema_controlador.png)
*Figura 7. Controlador basado en posición que sigue la recta entre dos waypoints.*

- **Waypoint alcanzado**: cuando falta menos de 10 cm, o si ya lo ha pasado, se pasa al siguiente tramo.
- **Girar sin avanzar**: si el error de orientación supera 0,35 rad (≈ 20°), el robot se para y gira sobre sí mismo, y no vuelve a avanzar hasta que el error baja de 0,08 rad (≈ 5°). Estos dos umbrales distintos (histéresis) evitan que alterne entre parar y avanzar cuando el error ronda un único valor. Pasa sobre todo en las esquinas, donde el siguiente tramo forma 90° con el anterior. El giro es proporcional al error (1,5·e), entre 0,2 y 1,0 rad/s: cerca del objetivo gira despacio para no pasarse.
- **Avanzar siguiendo la recta**: si está bien orientado, avanza a 0,5 m/s y corrige con un control proporcional sobre el error de orientación (w = 1,0·e). En los últimos 30 cm del tramo reduce la velocidad para no pasarse.

Este bucle es el que corrige el ruido de los actuadores: si el robot se desvía, en la siguiente iteración la separación lateral crece y el controlador lo devuelve a la recta.

---

## 6. Problemas encontrados y cómo los resolví

### 6.1 El principal: que el robot del mapa coincidiese con el del mundo

Fue lo que más me costó. El plano y Gazebo usan sistemas de referencia distintos:

| | Plano (imagen) | Gazebo (mundo) |
|---|---|---|
| Unidades | píxeles | metros |
| Origen | esquina superior izquierda | píxel (566, 406) del plano |
| Ejes | u hacia la derecha, v hacia abajo | x e y del mundo |

Si la conversión entre los dos falla, todo lo demás falla con ella:

- el robot va a puntos de Gazebo que no corresponden a las celdas del plan, y roza paredes o se mete en obstáculos;
- el robot dibujado en el mapa no está donde está el de verdad, así que tampoco se puede comprobar si el plan se cumple.

![Fallo de coordinación entre mapa y mundo](../images/p1/08_fallo_coordinacion.png)
*Figura 8. Versión con el fallo: a la izquierda, el robot real en la interfaz del ejercicio; a la derecha, la celda en magenta donde lo situaba mi plan. Están en sitios distintos, así que el robot iba a puntos de Gazebo que no correspondían con las celdas del plan.*

Lo resolví experimentalmente, comparando dónde estaba el robot en Gazebo y dónde lo pintaba en el mapa:

1. Vi que el **eje X de Gazebo va en sentido contrario al eje u** de la imagen, así que había que invertirlo.
2. Fijé una **escala de 100 píxeles por metro**.
3. Ajusté el desplazamiento del origen probando hasta que el robot del mapa y el del mundo coincidían en distintos puntos de la casa. El origen de Gazebo quedó en el píxel (566, 406).

Con la conversión corregida, el robot del plan sigue al real (figura 3).

### 6.2 Otros problemas

- **Movimiento a tirones**: al principio el robot iba de celda en celda y frenaba en cada una aunque fuese en línea recta. Lo resolví con los waypoints: me quedo solo con las esquinas del plan (apartado 4) y el controlador solo se para a girar en ellas. En las rectas va a velocidad constante y solo frena en los últimos 30 cm antes de cada esquina.
- **Oscilaciones**: el robot se paraba a girar y volvía a avanzar muchas veces seguidas en el mismo tramo. Pasaba porque el mismo umbral (0,15 rad) decidía cuándo parar a girar y cuándo volver a avanzar: con el error rondando ese valor, el robot alternaba entre los dos modos. Lo resolví con histéresis: se para a girar si el error supera 0,35 rad y vuelve a avanzar cuando baja de 0,08 rad.
- **El robot se curvaba y dejaba franjas sin limpiar**: al principio el controlador apuntaba directamente al siguiente waypoint. Si el robot llegaba a una esquina algo desviado, todo el tramo siguiente salía en diagonal o en curva, y entre una pasada y la siguiente quedaba una franja sin barrer. Lo resolví haciendo que siga la recta entre waypoints y corrija su separación lateral (apartado 5).
- **Zigzag al girar y al avanzar**: con ganancias altas, el robot se pasaba al girar en las esquinas, corregía hacia el otro lado y avanzaba haciendo eses. La causa es el retraso entre que el robot se mueve y que el controlador recibe la nueva posición: cuando "ve" que ya está bien orientado, ya se ha pasado. El bucle de control va a unas 93 iteraciones por segundo, así que el retraso no viene del programa, sino de lo que tardan en llegar la posición y en aplicarse las velocidades. Lo resolví girando más despacio cerca del objetivo (velocidad de giro máxima de 1,0 rad/s y proporcional al error) y bajando las ganancias del avance. Con eso las pasadas salen rectas y los giros de 90° son limpios.
- **La celda de salida no coincidía con el robot**: estaba puesta a mano y quedaba 8 celdas (≈ 1,8 m) al oeste de la posición real, así que el punto verde de salida no aparecía donde estaba el robot. Ahora la calculo a partir de la posición del robot.
- **Atascos**: el robot se quedaba atascado contra esquinas o patas de muebles. Detecto el atasco cuando en 3 s avanza menos de 5 cm intentando avanzar. Entonces hace marcha atrás durante 1,5 s y vuelve a intentar llegar al **mismo** waypoint, para no dejar zonas sin limpiar. Pero si un waypoint es inalcanzable, el robot se quedaba chocando y retrocediendo sin parar: es lo que se ve al final del vídeo, en el último waypoint. Por eso, si se atasca 3 veces seguidas yendo al mismo waypoint, lo da por inalcanzable y pasa al siguiente. El vídeo se grabó antes de este último cambio.
- **Primera posición vacía**: la posición llegaba como (0, 0) antes de que el simulador publicase la real. Espero a recibir una posición válida antes de planificar.

---

## 7. Resultados

![Resultado final](../images/p1/09_resultado_final.png)
*Figura 9. Resultado final: el robot recorre todo el plan (toda la rejilla en magenta) y limpia el **84,41 %** de la casa en unos 30 minutos.*

El plan pasa por el 100 % de las celdas libres de la rejilla y, aun así, la puntuación no llega al 100 %. La diferencia está en lo que la rejilla deja fuera a propósito:

- **Bordes junto a las paredes**: por el margen de seguridad y porque una celda con cualquier píxel ocupado cuenta como obstáculo, queda una franja sin limpiar junto a cada pared.
- **Zona del comedor**: las patas de la mesa y las sillas son puntos pequeños en el plano, pero al engordarlos se convierten en un bloque que el robot rodea sin entrar.
- **Entre el sofá y los sillones** pasa lo mismo: los huecos son más estrechos que una celda libre.

Es el precio de priorizar no chocar.

---

## Extra: versión anterior frente a la final

La versión anterior se quedó en el **78,06 %**. Con las correcciones del control para la oscilación y giros más suaves, la versión final llega al **84,41 %**, con el mismo mapa y el mismo plan:

![Comparativa entre versiones](../images/p1/10_comparativa_versiones.png)
*Figura 10. Arriba, la versión anterior: las pasadas salen curvas y quedan franjas sin limpiar entre ellas, sobre todo en las habitaciones de la izquierda. Abajo, la versión final: las pasadas son rectas y se solapan, y las habitaciones quedan limpias casi por completo.*

---

[← Inicio](../){: .btn .mr-2 }
[Práctica 2 →](../practica_2/){: .btn .btn-primary }
