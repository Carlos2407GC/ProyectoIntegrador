// Genera docs/reporte-final.docx (después se convierte a PDF con LibreOffice).
// Uso: node herramientas/reporte_final/construir_reporte.js   (requiere: npm install docx)
const fs = require("fs");
const path = require("path");
const d = require("docx");
const { Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, Table, TableRow, TableCell, WidthType,
  ShadingType, BorderStyle, ImageRun, PageBreak, Footer, Header, PageNumber, LevelFormat, TableOfContents } = d;

const RAIZ = path.resolve(__dirname, "..", "..");
const R = (p) => path.join(RAIZ, p);
const res = JSON.parse(fs.readFileSync(R("docs/E1/reportes/resumen_ejecucion.json"), "utf8"));
const bench = (n) => JSON.parse(fs.readFileSync(R(`docs/E3/benchmark/${n}.json`), "utf8"));
const antes = bench("antes"), frio = bench("despues_frio"), cal = bench("despues_caliente");
const pages = fs.existsSync(R("herramientas/reporte_final/paginas.json")) ? JSON.parse(fs.readFileSync(R("herramientas/reporte_final/paginas.json"))) : {};
const FONT = "Calibri";
const fmt = (n) => n.toLocaleString("es-MX");
const pct = (a, b) => `${b >= a ? "+" : "−"}${Math.abs(Math.round(100 * (b - a) / a))} %`;

// ---------------- helpers
const P = (t, o = {}) => new Paragraph({ spacing: { after: 120, line: 290 }, alignment: AlignmentType.JUSTIFIED, ...o,
  children: Array.isArray(t) ? t : [new TextRun(t)] });
const B = (t) => new TextRun({ text: t, bold: true });
const T = (t) => new TextRun(t);
const bl = (c) => new Paragraph({ numbering: { reference: "b", level: 0 }, spacing: { after: 70, line: 280 }, children: Array.isArray(c) ? c : [T(c)] });
const nl = (c) => new Paragraph({ numbering: { reference: "n", level: 0 }, spacing: { after: 70, line: 280 }, children: Array.isArray(c) ? c : [T(c)] });
const secciones = [];
const H1 = (t) => { secciones.push(t); return new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: true, children: [new TextRun(t)] }); };
const H2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });
const code = (s) => s.split("\n").map((l, i, a) => new Paragraph({
  shading: { type: ShadingType.CLEAR, color: "auto", fill: "F3F4F6" },
  border: { left: { style: BorderStyle.SINGLE, size: 18, color: "0F766E", space: 6 } },
  spacing: { before: i === 0 ? 60 : 0, after: i === a.length - 1 ? 140 : 0, line: 240 }, indent: { left: 160 },
  children: [new TextRun({ text: l || " ", font: "Consolas", size: 17 })] }));
const bd = { style: BorderStyle.SINGLE, size: 4, color: "C7CDD4" };
function tabla(head, rows, w) {
  const W = w.reduce((a, b) => a + b, 0);
  const cell = (t, i, h) => new TableCell({ borders: { top: bd, bottom: bd, left: bd, right: bd }, width: { size: w[i], type: WidthType.DXA },
    shading: h ? { fill: "0F3D3A", type: ShadingType.CLEAR, color: "auto" } : undefined, margins: { top: 50, bottom: 50, left: 90, right: 90 },
    children: [new Paragraph({ children: [new TextRun({ text: String(t), bold: h, color: h ? "FFFFFF" : undefined, size: 19 })] })] });
  return new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: w,
    rows: [new TableRow({ tableHeader: true, children: head.map((h, i) => cell(h, i, true)) }),
      ...rows.map(r => new TableRow({ children: r.map((c, i) => cell(c, i, false)) }))] });
}
const cap = (t) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 60, after: 200 },
  children: [new TextRun({ text: t, italics: true, size: 18, color: "4B5563" })] });
function img(rel, w) {
  const f = R(rel);
  if (!fs.existsSync(f)) return P(`[figura no disponible: ${rel}]`);
  const buf = fs.readFileSync(f);
  const W = buf.readUInt32BE(16), H = buf.readUInt32BE(20);         // dimensiones del PNG
  return new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 100 },
    children: [new ImageRun({ type: "png", data: buf, transformation: { width: w, height: Math.round(w * H / W) } })] });
}

const pc = res.puerta_calidad, fal = res.faltantes, at = res.atipicos, oro = res.oro, geo = res.geo;
const body = [];

// ================= 1. Resumen ejecutivo
body.push(H1("1. Resumen ejecutivo"));
body.push(P("El Observatorio de conversación ciudadana y clima urbano es una canalización de datos reproducible que integra tres tipos de fuente (publicaciones de comunidades de Reddit, clima diario de Open-Meteo y límites municipales de geoBoundaries) para cuatro zonas metropolitanas de México: Colima, Guadalajara, Ciudad de México y Monterrey. Sigue una arquitectura medallón Bronce → Plata → Oro con una puerta de calidad automática, linaje de cada registro hasta su origen, una declaración de ética y legalidad, y un dataset publicado con licencia abierta."));
body.push(tabla(["Indicador", "Valor"], [
  ["Registros crudos de Reddit (API + export)", fmt(res.bronce.api + res.bronce.legacy_csv)],
  ["Posts únicos tras integración", fmt(res.integracion.posts_unicos)],
  ["Posts válidos en Plata", fmt(res.plata.filas)],
  ["Registros en cuarentena (con motivo)", fmt(pc.cuarentena)],
  ["Municipios con clima y geometría", String(geo.municipios)],
  ["Tablas Oro / filas", `5 / ${fmt(res.linaje.filas_oro)}`],
  ["Referencias de linaje Oro → Bronce", fmt(res.linaje.referencias)],
  ["Tiempo de ejecución (re-ejecución, mediana)", `${cal.total_s_mediana.toFixed(2)} s (${pct(antes.total_s_mediana, cal.total_s_mediana)} vs. E2)`],
  ["Pruebas automáticas", "27"],
], [6200, 3000]));
body.push(P([B("Hallazgo principal. "), T(`Dentro de una misma zona metropolitana, la temperatura máxima media mensual varía hasta ${Math.max(...Object.values(geo.rango_intraurbano)).toFixed(1)} °C entre municipios (Ciudad de México, octubre de 2026). Hablar del "clima de la ciudad" con un solo dato oculta diferencias que importan para salud y protección civil.`)], { spacing: { before: 160, after: 120 } }));
body.push(P([B("Advertencia de datos. "), T("El clima y los límites municipales son reales. Los posts de Reddit son simulados porque, desde noviembre de 2025, las credenciales nuevas de la API de Reddit requieren aprobación; la simulación reproduce la estructura de la API y el pipeline no cambia al conectar la fuente real. Todo indicador de conversación de este reporte debe leerse como demostración del método.")]));

// ================= 2. Problema
body.push(H1("2. Problema y propuesta de valor"));
body.push(P("Las decisiones urbanas sobre calor, lluvia e infraestructura suelen apoyarse en promedios de ciudad y en estaciones aisladas, y rara vez incorporan lo que la ciudadanía reporta. Los datos para hacerlo existen, pero están dispersos en APIs con términos de uso distintos, llegan con errores y, una vez procesados, no se puede saber de dónde salió cada número."));
body.push(P("El observatorio resuelve tres cosas:"));
body.push(bl([B("Integración: "), T("une conversación, clima y territorio en tablas listas para analizar, a nivel ciudad-día, ciudad-mes y municipio-mes.")]));
body.push(bl([B("Confianza: "), T("cada número de Oro es rastreable hasta la línea del archivo crudo y su fecha de ingesta, y ningún registro se descarta sin dejar un motivo.")]));
body.push(bl([B("Apertura responsable: "), T("publica un dataset CC BY 4.0 sin datos personales, con su ficha técnica y sus usos no recomendados.")]));

// ================= 3. Arquitectura
body.push(H1("3. Arquitectura"));
body.push(img("docs/E4/arquitectura.png", 600));
body.push(cap("Figura 1. Arquitectura medallón del observatorio."));
body.push(tabla(["Capa", "Contenido", "Garantías"], [
  ["Bronce", "Archivos crudos inmutables: Reddit API (JSONL), export CSV, clima por ciudad (JSON), clima municipal (JSON), geoBoundaries (GeoJSON)", "Manifiesto con fuente, licencia, SHA-256 y fecha de ingesta; el pipeline se detiene si un archivo cambia"],
  ["Plata", "Posts integrados, limpios y seudonimizados (2 tablas: posts y municipios)", "Contrato estricto Pandera (columnas cerradas, tipos y rangos); referencia exacta a Bronce por registro"],
  ["Cuarentena", "Registros inválidos con todas sus columnas y motivo", "Conservación: válidos + cuarentena = entrada"],
  ["Oro", "5 tablas analíticas: actividad ciudad-día/semana, clima municipal y metro por mes, observatorio ciudad-mes", "id_linaje por fila, sin datos personales, celdas pequeñas marcadas"],
  ["Publicación", "Dataset CC BY 4.0 (CSV, Parquet, GeoJSON), diccionario, cita y sumas SHA-256", "Datasheet for Datasets"],
], [1500, 4300, 3500]));
body.push(H2("Módulos del código (src/)"));
body.push(tabla(["Módulo", "Responsabilidad"], [
  ["ingesta.py", "Manifiesto de Bronce e integridad SHA-256"], ["integracion.py", "Lectores por fuente, tipos, conflictos, respaldo por campo, seudonimización"],
  ["calidad.py", "Puerta de calidad y contrato de Plata (Pandera)"], ["limpieza.py", "Faltantes, atípicos y ruido"],
  ["transformacion.py", "Normalización, discretización, jerarquías y agregación"], ["geoespacial.py", "Fuente geoespacial y Oro municipal"],
  ["linaje.py", "Tabla de linaje, rastreo y verificación"], ["mapas.py", "Mapas estáticos e interactivos"],
  ["pipeline.py", "Orquestador"], ["benchmark*.py · publicar.py", "Medición de rendimiento, inyección de fallas y publicación del dataset"],
], [2600, 6700]));

// ================= 4. Fuentes y gobernanza
body.push(H1("4. Fuentes, ética y legalidad"));
body.push(tabla(["Fuente", "Acceso", "Licencia / términos", "Estado"], [
  ["Reddit (r/Colima, r/Guadalajara, r/mexicocity, r/Monterrey)", "Data API OAuth 2.0 (PRAW)", "Data API Terms · Responsible Builder Policy", "Simulada hasta aprobar credenciales"],
  ["Open-Meteo Historical Weather", "REST sin clave", "CC BY 4.0, gratuito solo no comercial", "Real"],
  ["geoBoundaries MEX ADM2 (World Bank, 2012)", "Descarga de archivo", "CC BY 4.0", "Real"],
], [3000, 1900, 2700, 1700]));
body.push(P("La declaración completa está en docs/etica-datos.md. Puntos clave:", { spacing: { before: 140, after: 80 } }));
body.push(bl("robots.txt: Reddit bloquea todo rastreo desde julio de 2024, por lo que solo se usa la API oficial; el host de archivo de Open-Meteo prohíbe indexar, por lo que se hacen únicamente llamadas documentadas dentro de los límites."));
body.push(bl("Privacidad (LFPDPPP 2025 y principios del GDPR): seudonimización SHA-256 con salt secreto obligatorio, Oro y dataset sin datos personales (verificado por prueba), umbral de 5 registros para celdas publicables y procedimiento para derechos ARCO."));
body.push(bl("Sesgos documentados: representatividad de Reddit, tamaño desigual de comunidades, moderación (MNAR), lenguaje, resolución del reanálisis, límites de 2012 y datos sintéticos."));

// ================= 5. Pipeline
body.push(H1("5. Pipeline de datos"));
body.push(H2("5.1 Integración (E1)"));
body.push(P(`Las dos fuentes de Reddit se llevan a un esquema canónico (fechas a hora local, votos "1.2k" a entero, "93%" a fracción, ciudades en texto libre a un catálogo). De ${fmt(res.integracion.posts_unicos)} posts únicos, ${fmt(res.integracion.en_ambas_fuentes)} llegaron por ambas fuentes; se resolvieron ${fmt(res.integracion.conflictos_valor)} conflictos de valor con la regla "gana la API y la captura más reciente", con respaldo por campo cuando el valor ganador es inválido (${pc.recuperados_por_respaldo ?? 0} registros recuperados).`));
body.push(H2("5.2 Puerta de calidad y cuarentena"));
body.push(tabla(["Regla violada", "Registros"], Object.entries(pc.fallos_por_regla).map(([k, v]) => [k, String(v)]), [7600, 1700]));
body.push(cap(`Tabla. Reglas de la puerta de entrada: ${fmt(pc.validos)} válidos y ${fmt(pc.cuarentena)} en cuarentena.`));
body.push(H2("5.3 Limpieza estadística"));
body.push(tabla(["Variable", "% faltante", "Diagnóstico (AUC del indicador)", "Mecanismo", "Tratamiento"], [
  ["num_comentarios", `${fal.perfil_pct.num_comentarios}`, `${fal.diagnostico.num_comentarios.auc_logistica}`, "MCAR", "Mediana del subreddit"],
  ["upvote_ratio", `${fal.perfil_pct.upvote_ratio}`, `${fal.diagnostico.upvote_ratio.auc_logistica}`, "MAR", "KNN (k = 7)"],
  ["texto", `${fal.perfil_pct.texto}`, `${fal.diagnostico.texto.auc_logistica}`, "MNAR (dominio)", "No se imputa; bandera"],
], [1800, 1100, 2400, 1600, 2400]));
body.push(P(`Atípicos: IQR sobre log(score) = ${at.iqr_log_score}, Z robusto (MAD) = ${at.z_robusto_comentarios}, Isolation Forest = ${at.isolation_forest}; los tres coinciden en ${at.coinciden_3_metodos}. Son publicaciones virales legítimas: se marcan y se conservan, y para modelado se usa score_winsor (percentiles 1-99). Además: Min-Max y Z-score, jerarquías conceptuales (hora → franja → periodo; ciudad → estado → región; fecha → semana → mes) y reducción por selección, muestreo estratificado y agregación.`, { spacing: { before: 120 } }));
body.push(H2("5.4 Fuente geoespacial (E2)"));
body.push(P(`Se seleccionan los ${geo.municipios} municipios de las cuatro zonas metro en geoBoundaries (nombre + caja envolvente), se calcula su área en EPSG:6372, se verifica que el punto consultado caiga dentro del polígono y se mide la distancia a la celda del reanálisis (máximo ${geo.dist_max_celda_km} km). La puerta geo validó ${geo.puerta.validos} de ${geo.puerta.entrada} registros.`));
body.push(img("docs/E2/mapas/anomalia_tmax_2026-11.png", 520));
body.push(cap("Figura 2. Anomalía de la temperatura máxima de cada municipio respecto a su zona metro, noviembre de 2026."));
body.push(H2("5.5 Linaje y trazabilidad"));
body.push(P(`Cada archivo Bronce se registra con su huella SHA-256 y fecha de ingesta; cada registro de Plata conserva el archivo y la línea (o posición) de origen; cada fila de Oro tiene un id_linaje y columnas resumen. El detalle (${fmt(res.linaje.referencias)} referencias) está en data/oro/linaje/linaje_oro.parquet, y linaje.verificar() comprueba en cada corrida que toda fila de Oro tenga linaje íntegro.`));
body.push(...code("python -m src.linaje <id_linaje>      # devuelve cada referencia Bronce y su contenido crudo (usuario oculto)"));

// ================= 6. Resultados
body.push(H1("6. Resultados"));
body.push(tabla(["Zona metro", "Rango intraurbano oct (°C)", "Rango intraurbano nov (°C)"], ["Ciudad de México", "Monterrey", "Colima", "Guadalajara"].map(z =>
  [z, geo.rango_intraurbano[`${z} 2026-10`].toFixed(1), geo.rango_intraurbano[`${z} 2026-11`].toFixed(1)]), [3500, 2900, 2900]));
body.push(bl("En la Ciudad de México el contraste separa a las alcaldías del centro y oriente de las de montaña del sur y poniente (Tlalpan, Milpa Alta, Cuajimalpa, Magdalena Contreras)."));
body.push(bl("En Monterrey, Santa Catarina (zona serrana) es la más fresca y Apodaca la más cálida; en Colima, Coquimatlán registra 24 días de 30 °C o más por mes."));
body.push(bl(`Con los datos sintéticos de Reddit, el porcentaje diario de posts sobre clima se asocia con la lluvia (ρ de Spearman = ${oro.spearman_pct_posts_clima.lluvia_mm}) y con la temperatura máxima (ρ = ${oro.spearman_pct_posts_clima.temp_max_c}). Esto valida que el pipeline recupera una señal conocida; no es un hallazgo sobre la conversación real.`));

// ================= 7. Optimización
body.push(H1("7. Optimización medida (E3)"));
body.push(img("docs/E3/comparativa_rendimiento.png", 600));
body.push(cap("Figura 3. Tiempo total y por etapa, mediana de 5 corridas (versión E2 vs. optimizada)."));
body.push(tabla(["Métrica", "Antes (E2)", "Después · frío", "Después · caliente"], [
  ["Tiempo total (s)", antes.total_s_mediana.toFixed(2), `${frio.total_s_mediana.toFixed(2)} (${pct(antes.total_s_mediana, frio.total_s_mediana)})`, `${cal.total_s_mediana.toFixed(2)} (${pct(antes.total_s_mediana, cal.total_s_mediana)})`],
  ["RSS máximo (MB)", antes.rss_max_mb_mediana.toFixed(0), `${frio.rss_max_mb_mediana.toFixed(0)} (${pct(antes.rss_max_mb_mediana, frio.rss_max_mb_mediana)})`, `${cal.rss_max_mb_mediana.toFixed(0)} (${pct(antes.rss_max_mb_mediana, cal.rss_max_mb_mediana)})`],
  ["Advertencias", String(antes.advertencias), String(frio.advertencias), String(cal.advertencias)],
  ["Cuarentena", String(antes.cuarentena), String(frio.cuarentena), String(cal.cuarentena)],
], [2700, 2000, 2300, 2300]));
body.push(P("Técnicas: vectorización de conflictos (−68 %) y del linaje (−64 %), una sola pasada de Isolation Forest, cachés con clave SHA-256 para el GeoJSON nacional y los mapas, memo de huellas y tipos categóricos (−44 % de memoria en Plata). Además se corrigió un error de seguridad silencioso (salt vacío aceptado), ahora el pipeline falla cerrado, y la lectura de Bronce tolera líneas corruptas enviándolas a cuarentena.", { spacing: { before: 140 } }));

// ================= 8. Reproducción y operación
body.push(H1("8. Guía de reproducción y operación"));
body.push(H2("8.1 Requisitos"));
body.push(bl("Python 3.11 o superior; 2 núcleos y 2 GB de RAM son suficientes (pico de 0.6 GB)."));
body.push(bl("Dependencias: pandas, numpy, scipy, scikit-learn, pandera, pyarrow, geopandas, shapely, folium, matplotlib, requests (requirements.txt). Para la demo: streamlit."));
body.push(H2("8.2 Instalación y primera ejecución"));
body.push(...code(`git clone https://github.com/Carlos2407GC/ProyectoIntegrador.git
cd ProyectoIntegrador
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
cp .env.example .env                                   # escribir PII_SALT (≥ 16 caracteres, aleatorio)
python -c "import secrets; print(secrets.token_hex(32))"   # genera un salt
python -m src.pipeline                                 # Bronce -> Plata -> Oro + linaje + mapas
python -m pytest -q                                    # 27 pruebas
streamlit run app/observatorio.py                      # tablero del observatorio`));
body.push(H2("8.3 Operación rutinaria"));
body.push(tabla(["Tarea", "Comando / acción", "Frecuencia"], [
  ["Ingerir un lote nuevo de clima/geo", "python -m src.extraccion.extraer_fuentes_geo (nuevo nombre de lote)", "Mensual"],
  ["Ingerir Reddit (con credenciales)", "Script PRAW → data/bronze/reddit/ (archivo nuevo, nunca sobrescribir) y agregarlo a FUENTES_BRONCE en config.py", "Diaria"],
  ["Procesar", "python -m src.pipeline (cron: 0 6 * * *)", "Diaria"],
  ["Revisar cuarentena", "data/cuarentena/cuarentena_ultima.csv, columna motivo_cuarentena", "Cada corrida"],
  ["Rastrear un número", "python -m src.linaje <id_linaje>", "Bajo demanda"],
  ["Medir rendimiento", "python -m src.benchmark . etiqueta 5 salida.json", "Cada cambio de código"],
  ["Publicar nueva versión del dataset", "python -m src.publicar + Release en GitHub con el .zip", "Por versión"],
], [2700, 4900, 1700]));
body.push(H2("8.4 Atención de incidentes"));
body.push(tabla(["Síntoma", "Causa probable", "Acción"], [
  ["RuntimeError: PII_SALT ausente o débil", "Falta .env o el salt es corto", "Crear .env con un salt aleatorio de 64 caracteres hexadecimales"],
  ["RuntimeError: Integridad violada", "Un archivo Bronce cambió después de su ingesta", "Restaurar el original; los datos nuevos entran como archivo nuevo"],
  ["Cuarentena crece de golpe", "Cambio de formato en una fuente", "Revisar motivo_cuarentena por regla y ajustar el lector, no la regla"],
  ["SchemaErrors en el contrato de Plata", "Error del pipeline (columna o tipo inesperado)", "No se escribe Plata; corregir el código y volver a correr las pruebas"],
  ["Municipios no encontrados en geoBoundaries", "Cambio de nombre o de versión de límites", "Actualizar ZONAS_METRO en config.py"],
], [3000, 2900, 3400]));

// ================= 9. Producto publicado
body.push(H1("9. Dataset publicado"));
body.push(P("publicacion/observatorio-clima-urbano-mx/ (v1.0.0, CC BY 4.0): clima diario por ciudad (244 filas), clima mensual de 40 municipios con geometría (80 filas) y resumen por zona metro (8 filas), más el componente sintético en una carpeta separada con advertencia. Incluye diccionario de 72 columnas, CITATION.cff y SHA256SUMS.txt. La ficha completa (Datasheets for Datasets) está en docs/E3/datasheet.md, con usos recomendados y no recomendados."));

// ================= 10. Modelo de negocio
body.push(H1("10. Modelo de negocio y sostenibilidad"));
body.push(P("El observatorio sigue un modelo de núcleo abierto: los datos y el código permanecen abiertos para maximizar su uso público y académico, y la sostenibilidad viene de servicios a organizaciones que necesitan el producto operando, adaptado y con soporte."));
body.push(tabla(["Elemento", "Descripción"], [
  ["Segmentos", "Gobiernos municipales y protección civil; secretarías de salud (calor extremo); universidades y centros de investigación; periodismo de datos; organizaciones civiles de medio ambiente"],
  ["Propuesta de valor", "Clima intraurbano por municipio + señal ciudadana, trazable y ético, listo para tableros y alertas"],
  ["Canales", "Dataset abierto en GitHub/Zenodo, tablero web, convenios institucionales del TecNM, congresos"],
  ["Fuentes de ingreso", "(1) Tableros a la medida para municipios; (2) convenios de investigación y servicio social; (3) reportes temáticos (temporada de calor o lluvias) para medios; (4) fondos concursables de ciencia abierta"],
  ["Recursos clave", "Pipeline reproducible, dataset curado, conocimiento del equipo en ingeniería de datos y gobernanza"],
  ["Actividades clave", "Operación diaria del pipeline, curaduría de fuentes, actualización de límites y ampliación a más ciudades"],
  ["Aliados", "TecNM ITColima, gobiernos locales, Open-Meteo (plan comercial), geoBoundaries/INEGI, comunidades de Reddit (moderadores)"],
  ["Estructura de costos", "Hoy casi nula (niveles gratuitos y GitHub). Con uso comercial: plan de pago de Open-Meteo, acceso comercial a la API de Reddit (contrato; referencia US$0.24 por 1,000 llamadas), hospedaje del tablero y horas de mantenimiento"],
], [2400, 6900]));
body.push(P([B("Restricción clave. "), T("El nivel gratuito de Open-Meteo y el acceso no comercial a Reddit no permiten vender el servicio. Cualquier ingreso por tableros o reportes debe ir acompañado de los planes comerciales de esas fuentes, o limitarse a convenios sin fines de lucro. Por eso el modelo arranca con convenios académicos e institucionales y solo después escala a servicios pagados.")], { spacing: { before: 140 } }));
body.push(P([B("Sostenibilidad técnica. "), T("Ejecución en menos de 3 s, pruebas automáticas, linaje y manifiesto de integridad permiten que otro equipo opere el observatorio sin los autores. El siguiente paso es la ejecución programada con GitHub Actions y la publicación con DOI en Zenodo.")]));

// ================= 11. Relatoría final
body.push(H1("11. Relatoría final de aprendizaje"));
body.push(tabla(["Etapa", "Qué construimos", "Lo que aprendimos"], [
  ["E1", "Integración de fuentes heterogéneas, limpieza estadística y puerta de calidad con cuarentena", "Diagnosticar antes de imputar; un atípico no es un error; validar todas las reglas a la vez para documentar la cuarentena"],
  ["E2", "Fuente geoespacial, linaje Oro → Bronce y declaración de ética", "La trazabilidad se diseña desde la ingesta; robots.txt y términos de uso son cosas distintas; la privacidad también aplica a las herramientas internas"],
  ["E3", "Optimización medida y publicación del dataset", "Sin línea base no hay optimización; perfilar también encuentra errores (salt vacío); un dataset vale lo que su ficha técnica"],
  ["E4", "Reporte final, tablero y Demo Day", "Comunicar límites (datos sintéticos, resolución, ventana corta) da más credibilidad que esconderlos"],
], [900, 4100, 4300]));
body.push(P("Como equipo, el aprendizaje más importante fue que la ingeniería de datos no termina cuando el código corre: termina cuando un tercero puede confiar en el resultado, reproducirlo y saber para qué no debe usarlo.", { spacing: { before: 140 } }));

// ================= 12. Limitaciones
body.push(H1("12. Limitaciones y trabajo futuro"));
body.push(bl("Sustituir los datos sintéticos de Reddit por la extracción real con credenciales aprobadas (dataset v2.0.0, con nueva revisión de privacidad)."));
body.push(bl("Actualizar los límites municipales al Marco Geoestadístico vigente del INEGI y ponderar el clima por población."));
body.push(bl("Guardar el clima municipal diario en Bronce (hoy se guarda el resumen mensual) y ampliar la ventana temporal."));
body.push(bl("Validar la detección de \"tema clima\" con una muestra etiquetada a mano y agregar análisis de sentimiento."));
body.push(bl("Ejecución programada en GitHub Actions, monitoreo de la cuarentena y publicación con DOI."));

// ================= Anexo
body.push(H1("Anexo A. Estructura del repositorio y tags"));
body.push(...code(`ProyectoIntegrador/
├── src/                  código del pipeline (ver §3)
├── app/observatorio.py   tablero Streamlit
├── tests/                27 pruebas (E1, E2, E3)
├── data/bronze|plata|oro|cuarentena
├── publicacion/          dataset CC BY 4.0
├── docs/E1..E4/          fichas, reportes, mapas, benchmark, datasheet, pitch
├── docs/etica-datos.md   declaración de ética y legalidad
└── docs/reporte-final.pdf`));
body.push(tabla(["Tag", "Entrega"], [["e1", "Limpieza estadística y puerta de calidad"], ["e2", "Fuente geoespacial, linaje y ética"], ["e3", "Optimización medida y dataset publicado"], ["e4", "Cierre: reporte final y Demo Day"]], [1500, 7800]));

// ================= Portada + índice
const toc = secciones.map(t => new Paragraph({ spacing: { after: 90 },
  tabStops: [{ type: d.TabStopType.RIGHT, position: 9640, leader: "dot" }],
  children: [new TextRun({ text: t, size: 22 }), new TextRun({ text: "\t" + (pages[t] || ""), size: 22 })] }));
const cover = [
  new Paragraph({ spacing: { before: 2200 }, children: [] }),
  new Paragraph({ alignment: AlignmentType.LEFT, children: [new TextRun({ text: "REPORTE TÉCNICO FINAL", size: 22, color: "0F766E", bold: true, characterSpacing: 40 })] }),
  new Paragraph({ spacing: { before: 120, after: 160 }, children: [new TextRun({ text: "Observatorio de conversación ciudadana y clima urbano", bold: true, size: 52, color: "0F3D3A" })] }),
  new Paragraph({ spacing: { after: 900 }, border: { bottom: { style: BorderStyle.SINGLE, size: 12, color: "0F766E", space: 10 } },
    children: [new TextRun({ text: "Reddit + Open-Meteo + geoBoundaries · Colima, Guadalajara, Ciudad de México y Monterrey · oct-nov 2026", size: 24, color: "4B5563" })] }),
  ...[["Proyecto Integrador", "Ingeniería de Datos (ATD-2602) · Grupo LCS2"], ["Institución", "TecNM · Instituto Tecnológico de Colima"],
      ["Integrantes", "José Carlos García Chávez (22460289) · ______________________"], ["Repositorio", "github.com/Carlos2407GC/ProyectoIntegrador (tags e1-e4)"],
      ["Fecha", "Diciembre de 2026"]].map(([k, v]) => new Paragraph({ spacing: { after: 120 }, children: [new TextRun({ text: `${k}: `, bold: true, size: 22 }), new TextRun({ text: v, size: 22 })] })),
];
const sizes = { page: { size: { width: 12240, height: 15840 }, margin: { top: 1300, bottom: 1300, left: 1300, right: 1300 } } };
const doc = new Document({
  title: "Reporte técnico final · Observatorio de clima urbano", creator: "Proyecto Integrador ATD-2602",
  styles: { default: { document: { run: { font: FONT, size: 21 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 32, bold: true, color: "0F3D3A" }, paragraph: { spacing: { before: 120, after: 200 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 25, bold: true, color: "0F766E" }, paragraph: { spacing: { before: 220, after: 100 }, keepNext: true, outlineLevel: 1 } }] },
  numbering: { config: [
    { reference: "b", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 500, hanging: 260 } } } }] },
    { reference: "n", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 500, hanging: 300 } } } }] }] },
  sections: [
    { properties: sizes, children: cover },
    { properties: sizes,
      headers: { default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [new TextRun({ text: "Observatorio de clima urbano · Reporte técnico final", size: 16, color: "6B7280" })] })] }) },
      footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT], size: 18, color: "6B7280" })] })] }) },
      children: [new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun("Contenido")] }),
        ...toc, ...body] },
  ],
});
Packer.toBuffer(doc).then(b => {
  fs.writeFileSync(R("docs/reporte-final.docx"), b);
  fs.writeFileSync(R("herramientas/reporte_final/secciones.json"), JSON.stringify(secciones));
  console.log("ok", secciones.length);
});
