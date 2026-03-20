# sunat-ruc-api

API REST para consulta de contribuyentes peruanos por RUC desde SUNAT.

## Instalación

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Correr el servidor

**Desarrollo:**
```bash
uvicorn main:app --reload
```
 
**Producción:**
```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

El servidor queda en: http://localhost:8000

## Endpoints

### Consultar RUC
```
GET /ruc/{ruc}
```

Ejemplo:
```bash
curl http://localhost:8000/ruc/{ruc}
```

### Documentación interactiva
```
http://localhost:8000/docs
```

### Health check
```
GET /health
```

## Estructura del proyecto

```
sunat-ruc-api/
├── main.py          # FastAPI — endpoints
├── scraper.py # Scraping y parseo de SUNAT
├── requirements.txt
└── README.md
```

## Estructura de respuesta

```json
{
  "ruc":                          "string",
  "razon_social":                 "string",
  "nombre_comercial":             "string | null",
  "tipo_contribuyente":           "string",
  "estado":                       "string",
  "condicion":                    "string",
  "direccion":                    "string",
  "departamento":                 "string",
  "provincia":                    "string",
  "distrito":                     "string",
  "sistema_emision_comprobante":  "string",
  "actividad_comercio_exterior":  "string",
  "sistema_contabilidad":         "string",
  "actividades_economicas":       "array[string]",
  "sistema_emision_electronica":  "array[string]",
  "emisor_electronico_desde":     "string | null",
  "comprobantes_electronicos":    "string | null",
  "afiliado_ple_desde":           "string | null",
  "fecha_inscripcion":            "string | null",
  "fecha_inicio_actividades":     "string | null",
  "fecha_baja":                   "string | null",
  "padrones":                     "array[string]",
  "comprobantes_pago_fisicos":    "array[string]",
  "consultado_en":                "string (ISO 8601)"
}
```

## Códigos de respuesta

| Código | Significado |
|--------|-------------|
| 200 | OK — datos encontrados |
| 400 | RUC inválido |
| 404 | RUC no encontrado en SUNAT |
| 503 | Error conectando con SUNAT |