# BROKER en el móvil

Simulador educativo de bolsa con 10.000 € ficticios. No es asesoramiento financiero.

- `index.html`: la app (la cartera se guarda solo en el teléfono).
- `precios.py` + `.github/workflows/precios.yml`: descargan los precios de Yahoo Finance cada 15 minutos durante la sesión de EE.UU. y publican la web.
- `opiniones.py`: una vez al día, tras el cierre, descarga la opinión de los analistas profesionales (Yahoo Finance: recomendación media, precio objetivo y revisiones del último mes) y el sentimiento en redes (tono de StockTwits y menciones en Reddit vía ApeWisdom). Se guarda en `opiniones.json` y se ve en la ficha de cada empresa.
