from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from scraper import get_ruc_data

app = FastAPI(
    title="API Consulta RUC - SUNAT",
    description="Consulta datos de contribuyentes peruanos por RUC",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/ruc/{ruc}", summary="Consultar RUC")
def get_ruc(ruc: str):
    """
    Retorna los datos del contribuyente para el RUC dado.
    """
    try:
        result = get_ruc_data(ruc)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e))

    if result is None:
        raise HTTPException(status_code=404, detail=f"RUC {ruc} no encontrado en SUNAT")

    return result

@app.get("/health", summary="Health check")
def health():
    return {"status": "ok"}