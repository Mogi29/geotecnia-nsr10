#### Asentamiento elástico (Vesić)

$s_e = s_{e1} + s_{e2} + s_{e3}$ bajo la carga de servicio:

- Acortamiento del pilote: $s_{e1} = (Q_{wp} + \xi\,Q_{ws})\,L/(A_pE_p)$, con $\xi$
  entre 0.5 y 0.67 según cómo se reparta la fricción a lo largo del fuste.
- Por la carga en la punta: $s_{e2} = \dfrac{q_{wp}\,D}{E_s}(1 - \mu_s^2)\,I_{wp}$,
  con $q_{wp} = Q_{wp}/A_p$ e $I_{wp} = 0.85$.
- Por la carga que baja por el fuste:
  $s_{e3} = \dfrac{Q_{ws}}{p\,L}\,\dfrac{D}{E_s}(1 - \mu_s^2)\,I_{ws}$, con
  $I_{ws} = 2 + 0.35\sqrt{L/D}$.

La carga de servicio, más la carga de arrastre si hay fricción negativa, se
reparte entre punta y fuste en proporción a $Q_p$ y $Q_s$. En la realidad la
fricción se moviliza primero, así que este reparto carga más la punta y
$s_{e2}$ queda del lado seguro. $E_s$ es el módulo del suelo en la punta (por
defecto, el E del estrato de la punta). $E_p$ sale del material: concreto
$E_c = 4700\sqrt{f'_c}$ MPa (NSR-10 C.8.5.1) y acero 200 000 MPa (C.8.5.2).

#### Carga lateral

El suelo se reemplaza por resortes horizontales independientes (modelo de
Winkler): la reacción por metro de pilote es $p = k\,y$ y el pilote cumple
$E_pI_p\,y'''' + k\,y = 0$. Dos modelos de $k$ [kN/m2]:

- $k = n_h\,z$, que crece con la profundidad (arenas y arcillas normalmente
  consolidadas). Valores de $n_h$ en kN/m3 (Tabla 11.15 de Das):

| Arena | Seca o húmeda | Sumergida |
|---|---|---|
| Suelta | 1800 a 2200 | 1000 a 1400 |
| Media | 5500 a 7000 | 3500 a 4500 |
| Densa | 15 000 a 18 000 | 9000 a 12 000 |

- $k = k_h\,D$, constante (arcillas preconsolidadas), con $k_h$ el módulo de
  reacción horizontal en kN/m3.

La aplicación resuelve la viga por elementos finitos (unos 20 elementos por
metro), así que sirve para pilotes cortos y largos, con la cabeza **libre**
(gira) o **empotrada** en un dado rígido (no gira). Da el desplazamiento, el
giro, el momento, el cortante y la reacción del suelo a lo largo del pilote;
el momento máximo es el que se usa para el refuerzo.

Convención de signos: $H$ positiva empuja la cabeza en el sentido de $y$, y
$M$ positivo actúa en el mismo sentido que $H$ (aumenta el desplazamiento).

Comprobaciones de pilote largo que muestra la aplicación:

- $k = n_h z$: Matlock y Reese, con $T = (E_pI_p/n_h)^{1/5}$; el pilote es largo
  si $L \ge 5T$ y rígido si $L \le 2T$. Cabeza libre:
  $y_0 = 2.435\,HT^3/E_pI_p + 1.623\,MT^2/E_pI_p$ y momento máximo $0.772\,HT$
  cuando $M = 0$ (Tabla 11.14 de Das).
- $k$ constante: viga semi-infinita, $\beta = (k/4E_pI_p)^{1/4}$. Cabeza libre:
  $y_0 = 2H\beta/k$ y $M_{max} = 0.3224\,H/\beta$; cabeza empotrada:
  $y_0 = H\beta/k$ y $M_0 = H/2\beta$.

La NSR-10 (H.4.4.1 y H.4.4.2) pide revisar el suelo y el pilote ante las
cargas horizontales y que el desplazamiento lateral y el giro no sean
excesivos; en sismo actúa además la carga del propio suelo sobre el pilote.
Con $k$ el modelo es lineal: con cargas grandes el suelo cerca de la superficie
plastifica y los desplazamientos reales son mayores. Para eso están las curvas p-y.

#### Curvas p-y

La reacción $p$ deja de crecer al llegar a la resistencia última $p_u$ del suelo. Depende
de cada estrato del perfil:

- Arena (API): $p = A\,p_u\tanh\dfrac{k\,z\,y}{A\,p_u}$, con $A = 3 - 0.8z/D \ge 0.9$ y $p_u$ la menor
  entre la cuña superficial $(C_1z + C_2D)\sigma'_v$ y el flujo alrededor del pilote
  $C_3D\sigma'_v$. El módulo inicial $k$ es el mismo $n_h$: con cargas pequeñas da el modelo lineal.
- Arcilla (Matlock): $p = 0.5p_u(y/y_{50})^{1/3} \le p_u$, con $y_{50} = 2.5\varepsilon_{50}D$ y
  $p_u = (3 + \sigma'_v/c_u + 0.5z/D)\,c_uD \le 9c_uD$.

El pilote se resuelve varias veces con la rigidez secante $p/y$ hasta que el
desplazamiento no cambia.

Con **carga cíclica** (viento, oleaje, sismo) el suelo pierde resistencia cerca de la superficie:

- Arena: $A = 0.9$ en toda la profundidad.
- Arcilla: $p \le 0.72p_u$. Con $y > 3y_{50}$, por encima de la profundidad $z_r$ donde $p_u$ llega a
  $9c_uD$, baja en línea recta hasta $0.72\,p_u\,z/z_r$ con $y = 15y_{50}$, y ahí se queda.

El efecto de grupo está en la página de grupos de pilotes, en el método de resortes.

#### Validación

Reproduce los ejemplos resueltos de Das de asentamiento y de carga lateral
(perfil H en arena, con Matlock y Reese), la solución exacta de la viga
semi-infinita y la del pilote rígido.

Referencia: Das, *Principles of Foundation Engineering*, edición SI,
capítulo 11 (pilotes).
