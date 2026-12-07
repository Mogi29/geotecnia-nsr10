Análisis de equilibrio límite con **superficies de falla circulares** y el
**método de dovelas**: la masa sobre el círculo se divide en dovelas verticales
de ancho b, cada una con peso W, ángulo de la base $\alpha$, longitud de la
base l y presión de poros u en la base.

#### Fellenius (método ordinario)

$$FS = \frac{\sum \left[c\,l + (W\cos\alpha - u\,l)\tan\phi\right]}{\sum W\sin\alpha}$$

Ignora las fuerzas entre dovelas; suele dar valores conservadores.

#### Bishop simplificado

$$FS = \frac{\sum \dfrac{c\,b + (W - u\,b)\tan\phi}{m_\alpha}}{\sum W\sin\alpha} \qquad m_\alpha = \cos\alpha + \frac{\sin\alpha\tan\phi}{FS}$$

Como FS aparece a los dos lados, se itera desde el valor de Fellenius. En las
dovelas del pie con la base muy inclinada hacia arriba, $m_\alpha$ tiende a cero
y pierde sentido físico; se limita a 0.2. Con $\phi = 0$ los dos métodos coinciden.

#### Spencer

Cumple el equilibrio completo: fuerzas en las dos direcciones y momentos. Las
fuerzas entre dovelas son paralelas, inclinadas un ángulo $\theta$ respecto a la
horizontal. La resultante de las fuerzas laterales sobre cada dovela es

$$Q = \frac{c\,l + (W\cos\alpha - u\,l)\tan\phi - FS\,W\sin\alpha}{FS\left[\cos(\alpha-\theta) + \dfrac{\sin(\alpha-\theta)\tan\phi}{FS}\right]}$$

y se exige $\sum Q = 0$ (fuerzas) y $\sum Q\cos(\alpha-\theta) = 0$ (momentos
respecto al centro). Para cada $\theta$ salen un FS de fuerzas y uno de
momentos; la solución es el $\theta$ en que coinciden. Con $\theta = 0$, el FS
de momentos es el de Bishop. En círculos, Spencer y Bishop suelen diferir
menos del 1 %, así que el círculo crítico se busca con Bishop y en él se
calcula Spencer. Con $\phi = 0$ el FS no depende de $\theta$.

#### Sobrecarga

La sobrecarga actúa en la corona: uniforme en toda la corona, en una franja (zapata
corrida, vía, acopio) o las dos. La parte que cae sobre cada dovela se suma a su
peso W. En suelos con fricción también aumenta la resistencia, así que una
franja puede no cambiar el círculo crítico si este no la alcanza.

#### Sismo (análisis seudoestático)

En cada dovela actúa una fuerza horizontal $E = k_h W$ hacia afuera del talud, a
una altura e sobre la base: el suelo a media altura de la dovela y la sobrecarga
en la superficie. El momento actuante dividido por R pasa a ser

$$\sum \left[W\sin\alpha + k_h W\left(\cos\alpha - \frac{e}{R}\right)\right]$$

En Fellenius y Spencer la normal baja a $W\cos\alpha - k_h W\sin\alpha$; en Bishop
sale del equilibrio vertical y no cambia. Con sismo, el talud infinito en arena seca da

$$FS = \frac{(\cos\beta - k_h\sin\beta)\tan\phi}{\sin\beta + k_h\cos\beta}$$

El coeficiente es $k_h = K_{ST}$, una fracción de $a_{max}$ (NSR-10 H.5.2.5). Valores
mínimos de $K_{ST}/a_{max}$ de la Tabla H.5.2-1:

| Material | Análisis de amplificación | Mínimo |
|---|---|---|
| Suelos, enrocados y roca muy fracturada (RQD < 50 %) | Ninguno | 0.80 |
| Macizos rocosos (RQD > 50 %) | Ninguno | 1.00 |
| Todos | Unidimensional en dos columnas, promediado | 0.67 |
| Todos | Bidimensional | 0.50 |

La condición estática y la seudoestática tienen FS mínimos distintos: cada una va
en su propia **etapa**.

#### Agua

Hay tres formas de dar el agua. El **nivel freático horizontal** va a la altura del
pie o más abajo. Si el agua sube dentro del talud se usa la **línea piezométrica**,
una serie de puntos (x, y). La presión de poros es el peso unitario del agua por la
altura vertical entre la base de la dovela y la línea, lo que es conservador cuando el
agua fluye paralela al talud. Bajo la línea el suelo pesa su valor saturado.

Con **embalse** hay agua libre sobre el terreno hasta el nivel dado, y el agua dentro del
talud queda a ese nivel. Su presión es normal al terreno: el peso del agua se suma a las
dovelas y la parte horizontal empuja hacia adentro del talud, así que ayuda a la
estabilidad. Lo crítico suele ser el **desembalse rápido**, cuando baja el embalse y el
talud sigue lleno de agua: va en otra etapa, con una línea piezométrica que siga la cara
del talud hasta el nivel que tenía el embalse. Con presiones de poros altas Fellenius da un
FS demasiado bajo: use Bishop o Spencer.

#### Probabilidad de falla

El cuadro **Probabilidad de falla** repite el cálculo miles de veces con valores de c
y phi al azar (distribución lognormal) alrededor de los del perfil. La probabilidad
de falla es la fracción de simulaciones con FS < 1 y el índice de confiabilidad es
(FS medio - 1) / desviación. Dos taludes con el mismo FS pueden tener
probabilidades muy distintas si un suelo es más variable que el otro. El círculo es
siempre el crítico de los valores medios y cada estrato varía como un bloque.

#### Búsqueda del círculo crítico

Malla de centros sobre el talud, refinada dos veces alrededor del mejor
centro. Para cada centro se prueban círculos que pasan por el pie y por puntos
bajo el pie, lo que genera círculos de pie, de cara y de base. Se reporta el de
menor FS.

#### Factores de seguridad mínimos (NSR-10, Tabla H.2.4-1)

| Condición | Diseño | Construcción |
|---|---|---|
| Estática con agua subterránea normal | 1.50 | 1.25 |
| Seudoestática con coeficiente sísmico de diseño | 1.05 | 1.00 |

#### Limitaciones del módulo

- No se calcula la red de flujo: la línea piezométrica la da el usuario. Con embalse y
  sismo no se incluye la presión hidrodinámica.
- El sismo no incluye coeficiente vertical ni el exceso de presión de poros. En
  arenas sueltas saturadas se revisa aparte la licuación.
- La sobrecarga solo actúa en la corona, no en la cara ni en el pie.
- Validado contra el número de estabilidad de Taylor ($\phi = 0$) y contra el
  talud infinito en arena seca, estático y con sismo. Con $\phi = 0$, sismo y
  sobrecargas, contra la integración directa de los momentos.

Referencia: Das, capítulo de estabilidad de taludes.
