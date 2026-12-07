#### Unidades

| Magnitud | Unidad |
|---|---|
| Longitudes | m |
| Fuerzas | kN (por metro de longitud en muros y taludes) |
| Esfuerzos y presiones | kPa |
| Pesos unitarios | kN/m³ |
| Ángulos | grados |
| Resistencia del concreto y del acero | MPa |
| Áreas de acero | mm² (mm²/m en losas y muros) |
| Asentamientos | mm en pantalla, m en la librería |

Con el selector **Unidades** del menú lateral los datos de entrada, las tablas de
resultados y las métricas pasan a tonf, tonf·m, tonf/m³ y kgf/cm² (también f'c, fy y E).
El cálculo es el mismo. Los dibujos, las notas y las memorias siguen en kN, kPa y MPa, con
la unidad escrita. 1 tonf = 9.80665 kN y 1 kgf/cm² = 98.0665 kPa.

#### Convenciones

- **Profundidad z**: se mide desde la superficie del terreno hacia abajo.
- **Nivel freático**: se da como profundidad. Si no se da, se supone profundo
  (sin efecto). El peso unitario del agua es 9.81 kN/m³.
- **Zapatas**: B es el lado en la dirección x y L en la dirección y. Las cargas
  son de servicio (muerta D y viva L); la aplicación las mayora.
- **Muros**: origen en la esquina inferior de la puntera, x hacia el relleno y y
  hacia arriba. Los momentos de volcamiento y estabilizantes se toman respecto a
  ese punto. Todo es por metro de muro.
- **Taludes**: el pie está en (0, 0) y la masa desliza hacia la izquierda; las
  profundidades de los estratos se miden desde la corona.
- **Empujes**: la fuerza horizontal se toma positiva hacia el lado excavado.
