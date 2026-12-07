# BROKER en el móvil

Simulador educativo de bolsa con 10.000 € ficticios. No es asesoramiento financiero.

- `index.html`: la app (la cartera se guarda solo en el teléfono).
- `precios.py` + `.github/workflows/precios.yml`: descargan los precios de Yahoo Finance cada 15 minutos durante la sesión de EE.UU. y publican la web.
- `opiniones.py`: una vez al día, tras el cierre, descarga la opinión de los analistas profesionales (Yahoo Finance: recomendación media, precio objetivo y revisiones del último mes) y el sentimiento en redes (tono de StockTwits y menciones en Reddit vía ApeWisdom). Se guarda en `opiniones.json` y se ve en la ficha de cada empresa.

## Cómo se eligen los valores (modelo de factores)

`factores.py` (una vez al día tras el cierre) puntúa cada empresa de 0 a 100 con cinco factores con respaldo académico y escribe `factores.json`:

| Factor | Peso | Datos | Referencias |
|---|---|---|---|
| Momentum 12-1 | 25 % | Rentabilidad de hace 12 meses a hace 1 mes | Jegadeesh y Titman (1993), Carhart (1997) |
| Valoración | 20 % | 1/PER y caja libre / capitalización, frente a su sector | Fama y French (1992) |
| Calidad | 20 % | ROE, margen bruto y deuda / fondos propios, frente a su sector | Novy-Marx (2013), Asness, Frazzini y Pedersen (2019) |
| Baja volatilidad | 15 % | Volatilidad diaria de un año | Ang et al. (2006), Frazzini y Pedersen (2014) |
| Analistas | 20 % | Revisiones del último mes, precio objetivo y recomendación media (de `opiniones.json`) | Womack (1996), Chan, Jegadeesh y Lakonishok (1996) |

Cada dato se pasa a percentil y la nota es la media ponderada. El 15 % mejor es COMPRAR, el siguiente 20 % VIGILAR y el 15 % peor VENDER. Todo sale gratis de Yahoo Finance (yfinance).

El mismo script hace un backtest mensual desde 2010 de la parte de precio (momentum y baja volatilidad). Tiene sesgo de supervivencia (usa la lista de empresas de hoy), no incluye impuestos ni divisa y no prueba los factores de cuentas ni de analistas porque no hay histórico gratuito. Ningún modelo garantiza beneficios.
