### Pantallas (tablestacas)

Pantalla delgada que sostiene arena ($c' = 0$). Bajo el fondo de la excavación sigue
la misma arena, o hay arcilla saturada. Las presiones de la arena son las de Rankine:
$K_a = \tan^2(45 - \phi/2)$ y $K_p = \tan^2(45 + \phi/2)/FS$. El nivel
freático está a $L_1$ bajo la corona; si está a la misma altura a los dos lados,
la presión del agua se cancela. $L_2$ es la altura entre el nivel freático
y el fondo de la excavación. Sin nivel freático, $L_2 = 0$ y debajo del fondo
se usa $\gamma$ en lugar de $\gamma'$. El método es el del diagrama de presión
neta de Das (*Principles of Foundation Engineering*, capítulo de tablestacas).

#### Diagrama de presión neta en arena

$$\sigma'_1 = \gamma L_1 K_a \qquad \sigma'_2 = (\gamma L_1 + \gamma' L_2) K_a \qquad L_3 = \frac{\sigma'_2}{\gamma'(K_p - K_a)}$$

Bajo el fondo, la presión neta baja con pendiente $\gamma'(K_p - K_a)$ y se
anula a $L_3$. $P$ es el área del diagrama hasta ese punto y $\bar z$ su brazo.

#### En voladizo, en arena

La pantalla gira alrededor de un punto cerca de la punta; bajo ese punto el
pasivo actúa del lado del relleno. Con el equilibrio de fuerzas y de momentos
respecto a la punta se llega a la ecuación de cuarto grado

$$L_4^4 + A_1 L_4^3 - A_2 L_4^2 - A_3 L_4 - A_4 = 0$$

con $A_1 = \sigma'_5/k$, $A_2 = 8P/k$, $A_3 = 6P(2\bar z k + \sigma'_5)/k^2$,
$A_4 = P(6\bar z\sigma'_5 + 4P)/k^2$, $k = \gamma'(K_p - K_a)$ y
$\sigma'_5 = (\gamma L_1 + \gamma' L_2)K_p + \gamma' L_3 (K_p - K_a)$.

#### Anclada, soporte libre, en arena

La punta no tiene empotramiento: la pantalla se apoya en el ancla y en el
pasivo. Momentos respecto al ancla (a $l_1$ de la corona, $l_2 = L_1 - l_1$):

$$L_4^3 + 1.5 L_4^2 (l_2 + L_2 + L_3) - \frac{3P\left[(L_1 + L_2 + L_3) - (\bar z + l_1)\right]}{k} = 0$$

y la fuerza en el ancla por metro es $F = P - \tfrac{1}{2} k L_4^2$.

#### En arcilla

Con $\phi = 0$ la presión neta bajo el fondo es constante:

$$\sigma_6 = 4c - s \qquad \sigma_7 = 4c + s \qquad s = \gamma L_1 + \gamma' L_2$$

$\sigma_6$ se opone al empuje de la arena, $P_1$. En voladizo, junto a la punta la
presión pasa a $\sigma_7$ del otro lado, y la profundidad sale de

$$D^2\sigma_6 - 2DP_1 - \frac{P_1(P_1 + 12c\,\bar z_1)}{s + 2c} = 0$$

Anclada: $\sigma_6 D^2 + 2\sigma_6 D(L_1 + L_2 - l_1) - 2P_1(L_1 + L_2 - l_1 - \bar z_1) = 0$
y $F = P_1 - \sigma_6 D$. Si $4c \le s$ ninguna profundidad da equilibrio. El factor de
seguridad de la configuración divide a $c$. El método cuenta con que la arcilla se
sostiene sola detrás de la pantalla (empuje activo negativo si $2c > s$), así que en
arcillas firmes conviene un aumento de 40 a 60 % en voladizo, como pide Das.

#### Agua más baja en la excavación

Si el agua está $h$ más baja del lado de la excavación, su empuje no se cancela.

- **En arena** fluye por debajo de la punta. Se supone que pierde presión de manera
  uniforme a lo largo de la pantalla, con un gradiente $i = h/(L_2 + 2D)$. El flujo aumenta el
  peso efectivo detrás, $\gamma' + i\gamma_w$, y lo reduce delante, $\gamma' - i\gamma_w$, y en la
  punta el agua tiene la misma presión a los dos lados.
- **En arcilla** no hay flujo: el empuje llega hasta el fondo y $\gamma_w h$ se suma a $s$.

#### Profundidad y momento

La profundidad teórica es $D = L_3 + L_4$. Para construir se aumenta (Das: 20
a 30 % en voladizo, 30 a 40 % anclada) o se aplica desde el principio un
factor de seguridad de 1.5 a 2 sobre $K_p$. El momento máximo se obtiene
integrando el diagrama (con la fuerza del ancla) y el módulo de sección
requerido es $S = M_{max}/\sigma_{adm}$.

#### Verificaciones

La NSR-10 no fija un método para tablestacas, pero pide la estabilidad general del
conjunto (H.6.7).

- **Estabilidad general**: círculo crítico de Bishop entre los que pasan por la punta de
  la pantalla o más abajo. Mínimo de la Tabla H.6.9-1: 1.50 permanente y 1.30 temporal.
- **Sifonamiento del fondo**: si la excavación se bombea, el agua sube junto a la
  pantalla con un gradiente de salida $i = h/(\pi D)$ (Harr, 1962, estrato profundo). El
  factor de seguridad es $(\gamma'/\gamma_w)/i$; Das recomienda 1.5.
- **Flexión de la tablestaca**: $M \le S\,\sigma_{adm}$. Una pantalla anclada es flexible y su
  momento real es menor que el teórico. La reducción de Rowe depende de
  $\rho = 10.91\times10^{-7}H'^4/(EI)$, con $H'$ la longitud total en m, $E$ en MPa e $I$ en m⁴/m. En
  arcilla depende también de $S_n = 1.25c/s$. Las curvas se leyeron de las figuras de Das;
  si la pantalla es más rígida que las de la figura no se reduce.
- **Tirante inyectado** (Das, Ec. 9.96): $P_{ult} = \pi d l\,\sigma'_v K\tan\phi'$, con $K_0$ si
  se inyecta a presión o $K_a$ si no. La longitud libre llega 1.5 m más allá de la cuña
  activa y el acero trabaja a 0.60 $f_{pu}$.

#### Alcance

No se incluye el método de soporte fijo, ni sobrecargas sobre el terreno, ni varias filas
de anclas.
