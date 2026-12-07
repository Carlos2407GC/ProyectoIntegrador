# Demo Day · Guion del pitch (7 min) y preparación de preguntas (5 min)

**Observatorio de conversación ciudadana y clima urbano**
Proyecto Integrador · Ingeniería de Datos (ATD-2602) · Grupo LCS2 · TecNM Instituto Tecnológico de Colima

---

## Antes de entrar (checklist técnico, 10 min antes)

```bash
cd ProyectoIntegrador
python -m src.pipeline                       # corrida limpia (≈ 5 s) para que el log y la cuarentena estén frescos
streamlit run app/observatorio.py            # abrir http://localhost:8501 y dejar la pestaña "Clima intraurbano"
```
- Pestaña 2 del navegador: `docs/E2/mapas/clima_municipal_2026-11.html` (respaldo si falla Streamlit).
- Pestaña 3: el repositorio en GitHub con los Releases `e1`…`e4`.
- Terminal con letra grande (Ctrl + `+`) y el comando `python -m src.linaje <id>` ya escrito.
- **Plan B sin internet:** todo corre en local; si falla la laptop, mostrar las capturas de `docs/reporte-final.pdf`.

## Guion cronometrado

| Tiempo | Bloque | Qué se dice | Qué se muestra |
|---|---|---|---|
| 0:00-0:45 | **Gancho** | "Si les pregunto qué temperatura hizo ayer en la Ciudad de México, me van a dar un número. Nuestro observatorio muestra que ese número esconde **7 °C de diferencia** entre Iztacalco y Tlalpan el mismo mes. Y la gente habla del calor justo donde y cuando más se siente." | Mapa de anomalía de CDMX (pestaña 1) |
| 0:45-1:30 | **Problema** | Las decisiones urbanas (alertas de calor, protección civil, salud) usan promedios de ciudad y no escuchan a la ciudadanía. Los datos existen, pero están dispersos, sucios y sin trazabilidad. | — |
| 1:30-2:30 | **Solución y arquitectura** | Un observatorio que integra conversación en redes (Reddit), clima real (Open-Meteo) y límites municipales (geoBoundaries) en una arquitectura medallón Bronce → Plata → Oro, con puerta de calidad, linaje y publicación abierta. | Diagrama de arquitectura (reporte, figura 1) |
| 2:30-5:00 | **Demo en vivo** | 1) **Clima intraurbano:** cambiar de zona a Monterrey (Apodaca frente a Santa Catarina). 2) **Conversación vs clima:** los picos de lluvia coinciden con los picos de posts sobre clima (aclarar: Reddit es sintético). 3) **Linaje:** elegir una fila de Oro y llegar a la línea exacta del archivo crudo y su fecha de ingesta. 4) **Calidad:** 34 registros en cuarentena, cada uno con su motivo; nada se borra en silencio. | Streamlit pestañas 1 → 2 → 3 → 4 |
| 5:00-5:45 | **Ingeniería que lo sostiene** | Diagnóstico MCAR/MAR/MNAR, 3 detectores de atípicos, contrato estricto con Pandera, 27 pruebas automáticas, re-ejecución en 2.2 s (−63 %) y un error de seguridad encontrado y corregido al medir. | Gráfica de `docs/E3/optimizacion.md` |
| 5:45-6:30 | **Modelo de sostenibilidad** | Núcleo abierto (dataset CC BY 4.0) + servicios: tableros para municipios y protección civil, convenios de investigación y reportes para periodismo de datos. Costo de operación casi nulo hoy; los costos aparecen con el uso comercial (Open-Meteo y la API de Reddit tienen planes de pago). | Tabla de modelo de negocio (reporte §11) |
| 6:30-7:00 | **Cierre** | "Datos abiertos, trazables y éticos para que las ciudades sepan dónde hace calor y quién lo está diciendo. El dataset ya está publicado y cualquiera puede reproducir el pipeline con tres comandos." | Release del dataset en GitHub |

**Reparto sugerido (equipo de 3):** A abre y cierra (gancho, problema, cierre); B hace la arquitectura y la demo;
C cubre la ingeniería y el modelo de sostenibilidad. Ensayar con cronómetro: la demo es lo que más se alarga.

## Preguntas cruzadas probables (5 min)

| Pregunta del jurado | Respuesta corta |
|---|---|
| ¿Los datos de Reddit son reales? | No. Desde nov-2025 la API de Reddit requiere aprobación previa; mientras llega, usamos datos simulados con la misma estructura y lo declaramos en el manifiesto, el datasheet y la app. El clima y los límites sí son reales. El pipeline no cambia al conectar la fuente real. |
| ¿Cómo garantizan que no hay datos personales? | El usuario se seudonimiza con SHA-256 y un salt secreto; Oro y el dataset publicado no tienen textos, ids ni autores (hay una prueba automática que lo verifica); las celdas con menos de 5 posts se marcan `baja_confianza`. |
| ¿Por qué hashear no es anonimizar? | Con el salt se puede recalcular el hash de un usuario conocido; por eso es seudonimización (GDPR art. 4(5)) y el salt se trata como secreto. Lo demostramos en la Sesión 52. |
| ¿Qué pasa si un archivo crudo se corrompe o alguien lo edita? | Una línea corrupta va a cuarentena con su motivo y el resto continúa. Si un archivo Bronce cambia después de su ingesta, el manifiesto SHA-256 lo detecta y el pipeline se detiene. |
| ¿Cómo eligieron qué imputar? | Diagnosticamos el mecanismo: comentarios MCAR → mediana del subreddit; upvote_ratio MAR → KNN; texto borrado MNAR → no se imputa. |
| ¿La correlación lluvia-conversación es causal? | No, es exploratoria (ρ de Spearman = 0.37 con datos sintéticos y 61 días). Con datos reales habría que controlar día de la semana, eventos y tamaño de la comunidad. |
| ¿Por qué geoBoundaries y no el INEGI? | El portal del INEGI no fue accesible desde nuestro entorno; geoBoundaries publica los municipios de México con licencia CC BY 4.0. Están documentados como límites de 2012 y su actualización es un pendiente. |
| ¿La resolución del clima alcanza para alcaldías? | Parcialmente: 16 de 80 registros comparten celda con un vecino y lo marcamos. Para decisiones operativas se necesitarían estaciones o modelos de mayor resolución. |
| ¿Cómo se sostiene económicamente? | Núcleo abierto y gratuito (costo marginal casi cero con GitHub y niveles gratuitos) más servicios a gobiernos, universidades y medios. El uso comercial exige planes de pago de las fuentes, ya contemplados en el modelo. |
| ¿Qué mejoraron en la optimización? | Vectorización de conflictos (−68 %) y linaje (−64 %), cachés con clave SHA-256, una sola pasada de Isolation Forest y tipos categóricos (−44 % de memoria en Plata). Re-ejecución en 2.2 s frente a 6.0 s. |
