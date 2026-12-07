Capacidad portante última de una zapata rectangular B x L (B el lado menor)
desplantada a la profundidad Df, con la ecuación general de Meyerhof:

$$q_u = c\,N_c F_{cs} F_{cd} F_{ci} + q\,N_q F_{qs} F_{qd} F_{qi} + \tfrac{1}{2}\,\gamma\,B\,N_\gamma F_{\gamma s} F_{\gamma d} F_{\gamma i}$$

#### Factores de capacidad

$$N_q = e^{\pi \tan\phi}\tan^2\!\left(45 + \tfrac{\phi}{2}\right) \qquad N_c = (N_q - 1)\cot\phi \qquad N_\gamma = 2\,(N_q + 1)\tan\phi$$

($N_q$ de Prandtl y Reissner, $N_c$ de Prandtl, $N_\gamma$ de Vesić; con
$\phi = 0$, $N_c = 5.14$.)

#### Factores de forma (De Beer)

$$F_{cs} = 1 + \frac{B}{L}\frac{N_q}{N_c} \qquad F_{qs} = 1 + \frac{B}{L}\tan\phi \qquad F_{\gamma s} = 1 - 0.4\,\frac{B}{L}$$

#### Factores de profundidad (Hansen)

Con $k = D_f/B$ si $D_f/B \le 1$, o $k = \arctan(D_f/B)$ si es mayor:

$$F_{qd} = 1 + 2\tan\phi\,(1 - \sin\phi)^2\,k \qquad F_{cd} = F_{qd} - \frac{1 - F_{qd}}{N_c\tan\phi} \qquad F_{\gamma d} = 1$$

y con $\phi = 0$, $F_{cd} = 1 + 0.4\,k$.

#### Factores de inclinación (Meyerhof)

Para una resultante inclinada $\psi$ grados respecto a la vertical (base de los
muros de contención):

$$F_{ci} = F_{qi} = \left(1 - \frac{\psi}{90}\r\right)^2 \qquad F_{\gamma i} = \left(1 - \frac{\psi}{\phi}\right)^2 \;(\text{cero si } \psi \ge \phi)$$

En los muros la base es una cimentación corrida (factores de forma iguales a
1) y se usa el ancho efectivo $B' = B - 2e$.

#### Nivel freático

Con un perfil de suelo, la sobrecarga es el esfuerzo efectivo al nivel de
desplante, $q = \sigma'_v(D_f)$, y el peso unitario del término de $N_\gamma$
es el promedio efectivo en la zona de falla:

$$\gamma_{eq} = \frac{\sigma'_v(D_f + B) - \sigma'_v(D_f)}{B}$$

Esto reproduce los tres casos clásicos: nivel freático sobre la base (se usa
$\gamma'$), a una distancia menor que B bajo la base (interpolación) y a más de
B (sin efecto).

#### Estrato firme sobre uno más débil (Meyerhof y Hanna)

Si a una distancia H bajo la base hay un estrato más débil, la zapata puede punzonar el
de apoyo y fallar en el de abajo:

$$q_u = q_b + \left(1 + \frac{B}{L}\right)\frac{2c_aH}{B} + \left(1 + \frac{B}{L}\right)\gamma_1H^2\left(1 + \frac{2D_f}{H}\right)\frac{K_s\tan\phi_1}{B} - \gamma_1H \le q_t$$

$q_b$ es la capacidad del estrato de abajo en $D_f + H$ y $q_t$ la del estrato de apoyo si
fuera muy grueso. $K_s$ y $c_a/c_1$ dependen de $\phi_1$ y de $q_2/q_1$, la relación entre las
capacidades de los dos suelos en la superficie, y salen de las figuras de Das. Con
nivel freático los pesos se reemplazan por esfuerzos efectivos. Si el estrato de abajo no
tiene $c$ ni $\phi$ no se puede revisar, y la aplicación lo advierte.

#### Estrato débil sobre uno más firme

Si el estrato firme está a una distancia H menor que B bajo la base, la capacidad aumenta:

$$q_u = q_t + (q_b - q_t)\left(1 - \frac{H}{B}\right)^2 \ge q_t$$

$q_b$ es la capacidad de la misma zapata apoyada en el suelo firme. En arena densa la
superficie de falla llega hasta 2B y el aumento sería mayor; se usa B, que es conservador.

#### Factor de seguridad (NSR-10, Tabla H.4.7-1)

| Condición | FS mínimo |
|---|---|
| Carga muerta + carga viva normal | 3.0 |
| Carga muerta + carga viva máxima | 2.5 |
| Carga muerta + carga viva normal + sismo de diseño seudoestático | 1.5 |

#### Limitaciones

Con varios estratos, cada uno más débil se revisa como si todo el suelo
sobre él fuera el de apoyo.

Referencia: Das, *Principios de ingeniería de cimentaciones*, capítulo de
capacidad portante de cimentaciones superficiales.
