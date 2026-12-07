#### Columna en el borde

Si la columna no puede quedar en el centro de la zapata, por el lindero, la
excentricidad es $e = (B - c_1)/2$, y en una esquinera hay otra en la dirección y.

**Con viga de contrapeso.** La viga une la zapata con una columna interior a una
distancia $s$ entre ejes y toma el momento, así que la presión queda uniforme. Por
equilibrio, la columna interior se descarga y la zapata recibe un poco más que P:

$$\Delta P = \frac{P\,e - M_x}{s - e}, \qquad R = P + \Delta P, \qquad q = \frac{R}{BL} \le q_{adm} - \gamma_{prom}D_f$$

La viga se diseña con $M_u = P_u e - M_{ux}$, con el acero arriba, y $V_u = \Delta P_u$.
Lleva el acero mínimo de C.10.5.1 y estribos #3 de dos ramas con las separaciones de
C.11.4.5 y C.11.4.6.3. La zapata de la columna interior no se debe reducir por esa
descarga. La altura de la viga debe ser suficiente para que sea rígida.

**Sin viga.** La resultante queda bajo la columna y el suelo no resiste tracción: solo
hay contacto en $1.5\,c_1$ y $q_{max} = 2P/(1.5\,c_1 L)$. Agrandar B no ayuda. Sirve con
cargas pequeñas, con una zapata larga a lo largo del lindero, y la columna debe resistir
el momento $P\,e$.

La flexión y el cortante en una dirección se calculan como voladizos desde la cara de
la columna con toda la reacción, sin la ayuda de la viga (conservador).

#### Punzonamiento cerca de un borde (C.11.11)

La sección crítica está a $d/2$ de la columna. Si hay un borde cerca, sus lados se pueden
prolongar hasta él; se usa la sección de menor perímetro $b_0$ (C.11.11.1.2), que tiene
4, 3 o 2 lados. El cortante $V_u$ y el momento $M$ que pasan por la sección salen del
equilibrio del bloque que encierra: la carga de la columna menos la presión del suelo
dentro de la sección, con el momento respecto a su centroide. Con C.11.11.7:

$$v_u = \frac{V_u}{b_0 d} + \frac{\gamma_{vx} M_x c_x}{J_x} + \frac{\gamma_{vy} M_y c_y}{J_y} \le \frac{\phi V_c}{b_0 d}$$

En la dirección de una viga de contrapeso el momento lo toma la viga, y no pasa por la
sección.

#### Zapata combinada (C.15.10)

Una zapata rectangular para dos columnas a una distancia $s$, con la columna 1 a $a_1$
del borde. Para que la presión sea uniforme, el centro debe quedar en la resultante:

$$L = 2\left(a_1 + \frac{P_2\,s + M_1 + M_2}{P_1 + P_2}\right)$$

Si con esa longitud no se cubre la columna 2, porque la del borde tiene más carga, la
zapata se alarga hasta cubrirla y la presión queda trapezoidal. No se acepta que parte
de la base se despegue.

- **A lo largo** es una viga rígida apoyada en las columnas y cargada por la presión del
  suelo mayorada. El momento entre columnas pide acero arriba, y los voladizos, abajo.
  El cortante se revisa a $d$ de las caras.
- **A lo ancho**, cada columna reparte su carga en una franja de $c_1 + d$, con voladizos
  desde su cara. Fuera de esas franjas va el acero mínimo.

#### Alcance

La presión admisible se da como dato. No se calculan asentamientos, zapatas trapezoidales
ni la rigidez relativa entre la zapata y el suelo.
