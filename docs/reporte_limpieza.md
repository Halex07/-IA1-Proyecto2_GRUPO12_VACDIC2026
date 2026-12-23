# Reporte de limpieza

| Medida | Valor |
|---|---|
| cliente: duplicados exactos | 0 |
| cliente: duplicados lógicos | 4 |
| cliente: filas antes | 124 |
| cliente: filas después | 120 |
| cliente: nulos antes | 27 |
| cliente: nulos después | 25 |
| detalle_venta: cantidades desde el total | 83 |
| detalle_venta: cantidades imputadas | 1 |
| detalle_venta: duplicados exactos | 80 |
| detalle_venta: filas antes | 8942 |
| detalle_venta: filas después | 8862 |
| detalle_venta: líneas sin venta válida | 0 |
| detalle_venta: nulos antes | 0 |
| detalle_venta: nulos después | 0 |
| detalle_venta: precios corregidos | 27 |
| fecha: fechas rechazadas | 0 |
| fecha: formatos corregidos | 1484 |
| fecha_apertura: fechas rechazadas | 0 |
| fecha_apertura: formatos corregidos | 0 |
| fecha_nacimiento: fechas rechazadas | 0 |
| fecha_nacimiento: formatos corregidos | 38 |
| fecha_registro: fechas rechazadas | 0 |
| fecha_registro: formatos corregidos | 0 |
| laboratorio: nombres unificados | 8 |
| nombre: nombres unificados | 0 |
| principio_activo: nombres unificados | 0 |
| producto: duplicados exactos | 1 |
| producto: filas antes | 20 |
| producto: filas después | 19 |
| producto: nulos antes | 0 |
| producto: nulos después | 0 |
| producto: precios corregidos | 2 |
| sucursal: duplicados exactos | 0 |
| sucursal: filas antes | 4 |
| sucursal: filas después | 4 |
| sucursal: nulos antes | 0 |
| sucursal: nulos después | 0 |
| venta: duplicados exactos | 60 |
| venta: duplicados lógicos | 0 |
| venta: filas antes | 6160 |
| venta: filas después | 6100 |
| venta: nulos antes | 2495 |
| venta: nulos después | 2345 |
| venta: sin sucursal (se conservan) | 53 |
| venta: totales calculados | 126 |

## Decisiones
- Duplicados: exactos se eliminan; lógicos de venta (misma fecha, sucursal, cliente y canasta) y de cliente (mismo correo) conservan uno.
- Precios atípicos (<= 0, o 10 veces lo normal): se corrigen con la mediana de las ventas del producto.
- Cantidades fuera de 1 a 100: se recuperan del total de la venta; si no es posible, mediana del producto.
- Totales nulos: se calculan desde el detalle.
- Fechas: se unifican (día/mes/año); las imposibles se rechazan.
- Sucursal, cliente, correo y municipio vacíos: se dejan nulos para no inventar datos.
