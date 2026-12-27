---
layout: default
title: "P5 · Localización Monte Carlo"
nav_order: 6
permalink: /practica_5/
---

# 📍 Práctica 5: Localización Monte Carlo (AMCL)
{: .fs-9 }

Robot de servicio que se localiza solo en una casa con el mapa y su láser, usando un filtro de partículas adaptativo que se recupera cuando lo secuestran.
{: .fs-6 .fw-300 }

[Ver enunciado](https://jderobot.github.io/RoboticsAcademy/exercises/MobileRobots/montecarlo_laser_loc/){: .btn .btn-purple .mr-2 }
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
| **Objetivo** | Que el robot sepa dónde está en la casa sin conocer su posición inicial, y que se recupere si lo cambian de sitio |
| **Algoritmo** | AMCL: modelo de movimiento con la odometría, modelo de observación con el láser, ruleta y partículas aleatorias |
| **Adaptativo** | 6000 partículas buscando y 1000 localizado; reseteo de la población cuando está muy perdido |
| **Navegación** | Deambula evitando obstáculos con el láser mientras el filtro trabaja |
| **Resultado** | Se localiza en unos 20 s con un error de 0,1 a 0,3 m y se relocaliza tras el secuestro |

<video src="../videos/p5/p5_amcl.mp4" controls width="100%"></video>
*Vídeo de la solución: búsqueda inicial, secuestro del robot y relocalización.*

---

## 1. Arquitectura del filtro

Cada partícula es una hipótesis de dónde está el robot, (x, y, θ). Al principio no se sabe nada, así que reparto 6000 partículas al azar por las zonas libres del mapa y con orientación al azar. A partir de ahí el ciclo es siempre el mismo: muevo las partículas con lo que dice la odometría, las peso comparando el láser real con lo que vería cada una en el mapa, estimo la posición con las de más peso y remuestreo con la ruleta para quedarme con las buenas.

![Ciclo del filtro](../images/p5/01_ciclo_amcl.png)
*Figura 1. Ciclo del filtro de partículas con los pasos numerados como en el código.*

El filtro no se actualiza en cada iteración, sino cuando el robot ha avanzado 10 cm o girado 0,15 rad. Si pesara las partículas con la misma lectura una y otra vez estando parado, las acabaría concentrando en un sitio sin tener información nueva. Además así el bucle va más ligero.

Mientras tanto el robot deambula solo. Miro tres sectores del láser, delante, a la derecha y a la izquierda. Si hay algo a menos de 0,6 m delante, se para y gira hacia el lado más libre, y mantiene ese sentido de giro hasta que delante queda libre, para no quedarse oscilando entre izquierda y derecha. Si no, avanza a 0,3 m/s y se separa un poco de la pared que tenga cerca a un lado. Los giros son lentos, de 0,3 rad/s, porque con giros rápidos el modelo de movimiento acumula mucho error y las partículas se dispersan.

---

## 2. Mapa y modelo de observación

El mapa de la casa tiene 1012 × 1012 píxeles, de algo menos de 1 cm cada uno. Para pasar de metros a píxel no supuse la escala: la saco una vez al empezar con tres puntos que convierto con las funciones de la WebGUI, el centro del mapa y dos puntos a 2 m en x y en y. Con ellos tengo la transformación lineal en los dos sentidos. Uso puntos cerca del centro porque la función de la WebGUI recorta los que caen fuera de la imagen y con puntos lejanos la escala salía mal.

Para el modelo de observación uso un campo de verosimilitud. Calculo una sola vez, con la transformada de distancia, a qué distancia está cada píxel de la pared más cercana, y guardo directamente el logaritmo de la probabilidad: una gaussiana de σ = 0,3 m con peso 0,9 más una parte constante de 0,1 para las lecturas que no cuadran, como una persona o un mueble que no está en el mapa. Después, pesar un rayo es mirar una casilla de esa tabla.

Para cada partícula coloco 30 de los 180 rayos del láser sobre ella y miro dónde acaban. Si la partícula está bien colocada, sus rayos terminan justo en las paredes y suma mucho peso; si está mal colocada, muchos rayos acaban en mitad de una habitación o detrás de una pared y su peso cae. Los rayos de más de 8 m o sin lectura no los uso. El peso de la partícula es la suma de los logaritmos de todos sus rayos; así no hay problemas de precisión al multiplicar 30 probabilidades pequeñas. Las partículas que caen encima de una pared o fuera del mapa se quedan con un peso prácticamente nulo. Todo esto se calcula de golpe para las 6000 partículas con matrices de NumPy, sin bucles.

Con 30 rayos la diferencia de peso entre partículas es enorme, y al principio una sola partícula medio buena se llevaba todo el peso y el filtro convergía en el sitio equivocado. Por eso suavizo los pesos dividiendo el logaritmo entre 4 antes de normalizar: las buenas siguen ganando, pero sobreviven más hipótesis hasta que el robot se ha movido lo suficiente para descartarlas.

---

## 3. Modelo de movimiento, estimación y ruleta

En el modelo de movimiento calculo el incremento de la odometría desde la última actualización y lo paso al sistema del robot: cuánto ha avanzado, cuánto se ha desplazado de lado y cuánto ha girado. Ese incremento se aplica a cada partícula girado con su propia orientación, con un ruido gaussiano proporcional al movimiento, el 10 % de lo que avanza y el 20 % de lo que gira, más un mínimo de 2 cm y 0,03 rad. El ruido mínimo mantiene la nube con algo de anchura aunque el robot casi no se mueva, para que el filtro pueda seguir corrigiendo.

Para estimar la posición no hago la media de todas las partículas. En una casa hay zonas que se parecen y es normal tener dos o tres grupos a la vez, y la media caería entre ellos, en mitad de una pared. Divido el mapa en casillas de 0,5 m, me quedo con la casilla que más peso acumula y hago la media ponderada de sus partículas. La orientación se promedia con senos y cosenos, para que 179° y −179° no den 0°.

Para el remuestreo uso el algoritmo de la ruleta: cada partícula ocupa un trozo de ruleta proporcional a su peso y tiro tantas veces como partículas quiero. Lo implemento con la suma acumulada de los pesos y una búsqueda de cada número aleatorio en ella, así que las 6000 tiradas se hacen a la vez.

---

## 4. AMCL: partículas aleatorias, número adaptativo y reseteo

La parte adaptativa sigue el AMCL visto en clase. Llevo dos medias de la verosimilitud por rayo: una lenta (α = 0,01) y una rápida (α = 0,2). Si la rápida cae por debajo de la lenta, es que de repente el láser encaja peor que de costumbre, y en el remuestreo meto una fracción de partículas aleatorias igual a 1 − rápida/lenta. Si todo va bien esa fracción es cero.

El número de partículas también se adapta. Mido la dispersión de la nube; si está por debajo de 0,4 m el robot está localizado y basta con 1000 partículas, y si no uso 6000. Con 1000 el filtro va mucho más rápido y sigue siendo preciso, porque todas están en la zona buena.

![Estados del robot](../images/p5/02_estados.png)
*Figura 2. Estados del robot y condición de cada transición.*

Para saber si está perdido miro dos cosas: si la mejor partícula encaja mal, con una verosimilitud media por rayo menor de 0,5, o si AMCL lleva varias actualizaciones metiendo más de un 5 % de partículas aleatorias. Con tres actualizaciones seguidas así pasa a PERDIDO, y con cinco reseteo la población entera: 6000 partículas nuevas al azar por todo el mapa y las medias de AMCL a cero. Durante la búsqueda inicial solo cuenta la primera condición, porque al principio es normal que AMCL meta aleatorias.

El estado y estos valores se imprimen en la terminal en cada actualización. Para depurar imprimo también el error real con la posición de Gazebo, pero esa posición no la usa el filtro para nada.

---

## 5. Resultados

Al arrancar, las partículas forman en pocos segundos varios grupos en las zonas de la casa que se parecen a lo que ve el láser. Según el robot se mueve, los grupos equivocados pierden peso y en unos 20 s queda uno solo: pasa a LOCALIZADO, baja a 1000 partículas y el error se queda entre 0,1 y 0,3 m.

![Localización inicial](../images/p5/03_localizacion_inicial.png)
*Figura 3. Búsqueda inicial: partículas al azar, varios grupos y localizado.*

Para probar la recuperación secuestro el robot moviéndolo a mano en Gazebo a otra habitación. Las partículas siguen en el sitio viejo y el error salta a más de 5 m. El láser deja de encajar, AMCL empieza a meter partículas aleatorias, el robot pasa a PERDIDO y, poco después, resetea la población. Con las partículas otra vez repartidas por toda la casa se vuelve a localizar en unos 10 s, en el sitio correcto.

![Secuestro y relocalización](../images/p5/04_secuestro.png)
*Figura 4. Secuestro, reseteo de la población y relocalización.*

---

[← Práctica 4](../practica_4/){: .btn .mr-2 }
[Práctica 6 →](../practica_6/){: .btn .btn-primary }