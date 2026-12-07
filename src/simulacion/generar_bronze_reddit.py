"""
Genera las dos fuentes de Reddit de la capa Bronce (datos SIMULADOS, reproducibles).

Fuente A  data/bronze/reddit/reddit_api_posts.jsonl
          Volcado de la API (PRAW): JSON anidado {kind, data}, created_utc en epoch UTC,
          upvote_ratio en [0,1], subreddit sin prefijo. Cubre 20-oct a 30-nov-2026.
Fuente B  data/bronze/reddit/reddit_export_legacy.csv
          Exportación de la herramienta anterior: columnas en español, fecha local en texto
          dd/mm/aaaa HH:MM, votos como texto ("1.2k"), ratio en porcentaje ("93%"),
          ciudad capturada a mano. Cubre 1-oct a 10-nov-2026 (traslape con A).

Se siembran a propósito los problemas que debe resolver el pipeline E1:
faltantes MCAR / MAR / MNAR, atípicos reales (posts virales) y erróneos, ruido de texto,
duplicados entre fuentes con valores en conflicto y registros inválidos para cuarentena.

La señal de interés es real: la probabilidad de que un post hable del clima depende del
clima diario REAL de Open-Meteo (data/bronze/clima).
"""
import csv, glob, json, math, random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parents[2]
BRONZE = RAIZ / "data" / "bronze"
TZ = ZoneInfo("America/Mexico_City")
rnd = random.Random(2602)

# --- clima real para inducir la señal
clima = {}
for f in glob.glob(str(BRONZE / "clima" / "*.json")):
    j = json.load(open(f, encoding="utf-8"))
    nombre = {"colima": "Colima", "guadalajara": "Guadalajara", "ciudad_de_mexico": "Ciudad de México",
              "monterrey": "Monterrey"}[Path(f).stem.split("_2026")[0].replace("openmeteo_", "")]
    d = j["daily"]
    for i, t in enumerate(d["time"]):
        clima[(nombre, t)] = (d["temperature_2m_max"][i], d["precipitation_sum"][i])

SUBS = {"Colima": "Colima", "Guadalajara": "Guadalajara", "Ciudad de México": "mexicocity", "Monterrey": "Monterrey"}
PESO_CIUDAD = {"Ciudad de México": 0.40, "Guadalajara": 0.25, "Monterrey": 0.22, "Colima": 0.13}
VARIANTES = {"Ciudad de México": ["CDMX", "Ciudad de México", "cdmx", "Cd. de México", "CIUDAD DE MEXICO", "DF"],
             "Guadalajara": ["Guadalajara", "GDL", "guadalajara", "Guadalajara, Jal."],
             "Monterrey": ["Monterrey", "MTY", "monterrey", "Monterrey N.L."],
             "Colima": ["Colima", "colima", "Colima, Col.", "COLIMA"]}

T_CALOR = ["¿Alguien más muriéndose de calor en {c}?", "{t}°C hoy en {c}, esto ya no es normal",
           "Recomendaciones para sobrevivir el calor en {c}", "Apagones por el calor en {c}"]
T_LLUVIA = ["Se inundó otra vez la avenida principal en {c}", "Tormenta fuerte ahorita en {c} &amp; sin luz",
            "¿Cómo están las calles después de la lluvia en {c}?", "Baches por las lluvias en {c}, cuidado"]
T_FRIO = ["Por fin hace frío en {c}", "Frente frío en {c}: ¿dónde compran cobijas baratas?"]
T_OTRO = ["¿Dónde comer buenos tacos en {c}?", "Busco depa cerca del centro de {c}",
          "Tráfico horrible hoy en {c}", "Recomienden dentista en {c}", "Concierto este fin en {c}, ¿quién va?",
          "¿Qué tal es vivir en {c}?", "Robo en transporte público en {c}", "Trabajo remoto desde {c}: experiencias",
          "Fotos del atardecer en {c}", "¿Vale la pena el nuevo centro comercial en {c}?"]
FLAIRS = ["Pregunta", "Noticia", "Discusión", "Recomendación", "Queja", None]
TEXTOS = ["Pues eso, ¿qué opinan?", "Llevo dos semanas aquí y no me acostumbro.", "Cualquier recomendación se agradece 🙏",
          "Les comparto mi experiencia por si a alguien le sirve.", "Edit: gracias a todos por las respuestas!!",
          "   Vean   esto  https://example.com/foto   ", "Ya reporté al municipio pero nada."]

def titulo(ciudad, fecha):
    tmax, lluvia = clima[(ciudad, fecha)]
    p_calor = 1 / (1 + math.exp(-(tmax - 29) / 1.5)) * 0.45
    p_lluvia = min(lluvia / 25, 1) * 0.55
    p_frio = 0.30 if tmax < 19 else 0.0
    u = rnd.random()
    if u < p_calor:
        plantilla, tema = rnd.choice(T_CALOR), "calor"
    elif u < p_calor + p_lluvia:
        plantilla, tema = rnd.choice(T_LLUVIA), "lluvia"
    elif u < p_calor + p_lluvia + p_frio:
        plantilla, tema = rnd.choice(T_FRIO), "frio"
    else:
        plantilla, tema = rnd.choice(T_OTRO), "otro"
    return plantilla.format(c=ciudad, t=round(tmax)), tema

def post(i, ciudad, momento):
    fecha = momento.astimezone(TZ).date().isoformat()
    t, tema = titulo(ciudad, fecha)
    viral = rnd.random() < 0.03
    score = int(rnd.lognormvariate(3.2, 1.1) * (25 if viral else 1))
    if tema != "otro":
        score = int(score * 1.6)
    comments = max(0, int(score * rnd.uniform(0.15, 0.6) + rnd.gauss(3, 2)))
    ratio = round(min(0.99, max(0.35, rnd.gauss(0.88, 0.07))), 2)
    removido = rnd.random() < (0.30 if ratio < 0.65 else 0.04)       # MNAR: lo polémico se borra
    return {"id": f"1q{i:05x}", "ciudad": ciudad, "momento": momento, "titulo": t, "tema": tema,
            "texto": "[removed]" if removido else rnd.choice(TEXTOS), "score": score, "ratio": ratio,
            "comments": comments, "flair": rnd.choice(FLAIRS),
            "autor": "[deleted]" if removido and rnd.random() < 0.6 else f"user_{rnd.randint(1, 900)}"}

def generar(n, inicio, fin):
    out, seg = [], int((fin - inicio).total_seconds())
    for _ in range(n):
        ciudad = rnd.choices(list(PESO_CIUDAD), list(PESO_CIUDAD.values()))[0]
        out.append((ciudad, inicio + timedelta(seconds=rnd.randint(0, seg))))
    return out

utc = timezone.utc
base = [post(i, c, m) for i, (c, m) in enumerate(generar(2400, datetime(2026, 10, 1, 6, tzinfo=utc),
                                                            datetime(2026, 12, 1, 5, 59, tzinfo=utc)))]
ini_A, fin_B = datetime(2026, 10, 20, 6, tzinfo=utc), datetime(2026, 11, 11, 6, tzinfo=utc)
A = [p for p in base if p["momento"] >= ini_A]
B = [p for p in base if p["momento"] < fin_B]

# ------------------------------------------------------------------ Fuente A (API JSONL)
(BRONZE / "reddit").mkdir(parents=True, exist_ok=True)
with open(BRONZE / "reddit" / "reddit_api_posts.jsonl", "w", encoding="utf-8") as f:
    for p in A:
        d = {"id": p["id"], "name": "t3_" + p["id"], "subreddit": SUBS[p["ciudad"]], "author": p["autor"],
             "created_utc": p["momento"].timestamp(), "title": p["titulo"], "selftext": p["texto"],
             "score": p["score"], "upvote_ratio": p["ratio"], "num_comments": p["comments"],
             "link_flair_text": p["flair"], "over_18": False, "is_self": True,
             "permalink": f"/r/{SUBS[p['ciudad']]}/comments/{p['id']}/"}
        if rnd.random() < 0.05:
            d["num_comments"] = None                                   # MCAR: fallo aleatorio de la API
        # errores de captura (atípicos no válidos -> cuarentena)
        r = rnd.random()
        if r < 0.004: d["score"] = 999999                              # valor centinela
        elif r < 0.008: d["upvote_ratio"] = 1.7
        elif r < 0.011: d["num_comments"] = -5
        elif r < 0.013: d["created_utc"] = 0.0                         # epoch 0 -> 1970
        elif r < 0.015: d["subreddit"] = "mexico_memes"                # fuera del alcance
        elif r < 0.017: d["id"] = None
        captura = (p["momento"] + timedelta(days=rnd.uniform(1, 3))).isoformat()
        f.write(json.dumps({"kind": "t3", "data": d, "_capturado_en": captura}, ensure_ascii=False) + "\n")
    for p in rnd.sample(A, 6):                                          # duplicados dentro de la misma fuente
        d = {"id": p["id"], "subreddit": SUBS[p["ciudad"]], "author": p["autor"], "created_utc": p["momento"].timestamp(),
             "title": p["titulo"], "selftext": p["texto"], "score": p["score"] + rnd.randint(1, 40),
             "upvote_ratio": p["ratio"], "num_comments": p["comments"] + 2, "link_flair_text": p["flair"]}
        f.write(json.dumps({"kind": "t3", "data": d,
                            "_capturado_en": (p["momento"] + timedelta(days=5)).isoformat()}, ensure_ascii=False) + "\n")

# ------------------------------------------------------------------ Fuente B (CSV legacy)
def votos_txt(s):
    if s >= 1000 and rnd.random() < 0.7:
        return f"{s/1000:.1f}k"
    return str(s)

with open(BRONZE / "reddit" / "reddit_export_legacy.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["ID_Post", "Comunidad", "Usuario", "Fecha", "Titulo", "Texto", "Votos", "Ratio", "Comentarios", "Ciudad", "Etiqueta"])
    for p in B:
        local = p["momento"].astimezone(TZ)
        votos = p["score"] - rnd.randint(0, 15) if p["momento"] >= ini_A else p["score"]   # captura más vieja
        ratio = f"{round(p['ratio'] * 100)}%"
        if votos < 15 and rnd.random() < 0.55:
            ratio = ""                                                  # MAR: depende de los votos observados
        titulo_ruido = rnd.choice([p["titulo"], "  " + p["titulo"] + "  ", p["titulo"].upper() if rnd.random() < 0.1 else p["titulo"]])
        fila = [p["id"], "r/" + SUBS[p["ciudad"]].lower() if rnd.random() < 0.5 else "r/" + SUBS[p["ciudad"]],
                p["autor"], local.strftime("%d/%m/%Y %H:%M"), titulo_ruido,
                "" if p["texto"] == "[removed]" else p["texto"], votos_txt(max(votos, 0)), ratio,
                str(p["comments"]), rnd.choice(VARIANTES[p["ciudad"]]), p["flair"] or ""]
        r = rnd.random()
        if r < 0.006: fila[3] = "31/11/2026 10:00"                      # fecha imposible
        elif r < 0.011: fila[6] = "N/D"
        elif r < 0.015: fila[3] = "15/01/2027 09:00"                    # fecha futura
        w.writerow(fila)

print(f"Fuente A: {len(A) + 6} líneas | Fuente B: {len(B)} filas | traslape: {len({p['id'] for p in A} & {p['id'] for p in B})} ids")
