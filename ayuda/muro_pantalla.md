### Muro pantalla anclado en estratos

Pantalla de concreto con una fila de anclas, en un perfil de estratos con $c$ y $\phi$, terreno
inclinado detrás y excavación seca. Para tablestacas en arena, en voladizo o con agua
libre delante está el módulo Pantallas.

#### Presiones

**Estrato con $\phi > 0$**, en esfuerzos efectivos. A las presiones se les suma la del agua:

$$\sigma_a = \max\left(K_a\,\sigma'_v - 2c'K_{ac},\; k_{min}\,\sigma'_v\right) \qquad \sigma_p = \frac{K_p\,\sigma'_v + 2c'K_{pc}}{FS}$$

- $K_a$ es el de Coulomb, con el terreno inclinado $\beta$ y $\delta = r\,\phi$, en dirección horizontal.
- $K_{ac} = \dfrac{\cos\phi\,\cos\beta\,\cos\delta}{1 + \operatorname{sen}(\phi + \delta - \beta)}$
- $K_p$ sale de las tablas de **Caquot y Kérisel**: el valor con $\delta = \phi$ por el coeficiente de
  reducción $\psi$. La superficie de falla es curva, así que no exagera el pasivo como Coulomb
  cuando hay fricción. Con $\delta = 0$ coincide con Rankine.

**Estrato con $\phi = 0$**, en esfuerzos totales (el agua ya va incluida), con $c = S_u$ y la
adhesión $a$ entre el suelo y la pantalla:

$$\sigma_a = \max\left(\sigma_v - 2S_u\sqrt{1 + a/S_u},\; k_{min}\,\sigma_v\right) \qquad \sigma_p = \sigma_v + 2\frac{S_u}{FS}\sqrt{1 + a/S_u}$$

**No use $S_u$ como $c'$ junto con $\phi'$.** Son dos maneras de medir la misma resistencia, y
sumarlas deja un empotramiento muy pequeño. Para el corto plazo, $\phi = 0$ y $c = S_u$; para el
largo plazo, $\phi'$ y $c'$ de ensayos drenados (a menudo $c'$ es casi cero).

$k_{min}$ es la presión mínima de diseño: evita que la cohesión anule el empuje. Con 0.2, la presión
activa es al menos el 20 % de la vertical.

#### Equilibrio

Soporte libre: la punta no tiene empotramiento. La profundidad teórica $D$ anula el momento respecto al
ancla, y la fuerza del ancla equilibra las horizontales. Para construir se aumenta 30 a 40 %
(Das), o se usa un $FS$ de 1.5 a 2 en el pasivo.

#### Verificaciones

- **Estabilidad general**: círculo crítico de Bishop por la punta o más abajo, sin contar el ancla.
  Mínimo de la Tabla H.6.9-1 de la NSR-10: 1.50 permanente y 1.30 temporal.
- **Arrancamiento del bulbo**: $FS = \pi\,d\,l\,\tau / T$ (Das), con $T = F s/\cos\psi$. En arcilla Das toma
  $\tau = 2/3\,S_u$.
- **Longitud libre**: el bulbo empieza 1.5 m más allá de la cuña activa de Coulomb, que sale del punto
  donde la presión neta es nula.
- **Concreto**: flexión y cortante con $1.6H$ (B.2.4-2), por metro de muro, con el momento máximo en las dos
  caras y recubrimiento de 75 mm (C.7.7.1).
- **Sifonamiento**: solo si el suelo del fondo no tiene cohesión.

#### Diferencias con GEO5

- El $K_a$ de Coulomb no se multiplica por el coeficiente de Caquot, porque la ayuda de GEO5 no publica su
  exponente. Con $\delta = 0$ ese coeficiente es casi 1.
- GEO5 puede redistribuir las presiones por el ancla y resolver la punta empotrada. Aquí no.

#### Alcance

Una fila de anclas, sin sobrecargas ni sismo. El agua es hidrostática a los dos lados, sin flujo bajo
la punta: en arena eso deja el pasivo del lado inseguro. La pendiente del terreno es continua.
