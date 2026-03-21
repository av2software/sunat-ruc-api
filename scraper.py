import requests
import random
import string
import json
import sys
import re
from datetime import datetime
from bs4 import BeautifulSoup

BASE_URL = "https://e-consultaruc.sunat.gob.pe/cl-ti-itmrconsruc"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
    "Referer": f"{BASE_URL}/FrameCriterioBusquedaWeb.jsp",
    "Origin": "https://e-consultaruc.sunat.gob.pe",
    "Content-Type": "application/x-www-form-urlencoded",
}

DEPARTMENTS = [
    "AMAZONAS", "ANCASH", "APURIMAC", "AREQUIPA", "AYACUCHO",
    "CAJAMARCA", "CUSCO", "HUANCAVELICA", "HUANUCO",
    "ICA", "JUNIN", "LA LIBERTAD", "LAMBAYEQUE", "LIMA",
    "LORETO", "MADRE DE DIOS", "MOQUEGUA", "PASCO", "PIURA",
    "PUNO", "SAN MARTIN", "TACNA", "TUMBES", "UCAYALI",
    "PROV. CONST. DEL CALLAO"
]

def generate_token(length=52):
    chars = string.ascii_lowercase + string.digits
    return ''.join(random.choices(chars, k=length))

def validate_ruc(ruc):
    if not ruc.isdigit() or len(ruc) != 11:
        return False
    total = 0
    x = 6
    for i in range(10):
        if i == 4:
            x = 8
        x -= 1
        total += int(ruc[i]) * x
    remainder = 11 - (total % 11)
    if remainder >= 10:
        remainder -= 10
    return remainder == int(ruc[10])

def clean(text):
    if not text:
        return None
    result = " ".join(text.split()).strip()
    if result == "-":
        return None
    return result or None

def normalize(text):
    """Quita tildes y pasa a minúsculas para comparación tolerante"""
    for orig, repl in [('á','a'),('é','e'),('í','i'),('ó','o'),('ú','u'),
                        ('Á','a'),('É','e'),('Í','i'),('Ó','o'),('Ú','u'),
                        ('ñ','n'),('Ñ','n')]:
        text = text.replace(orig, repl)
    return text.lower()

def find_key(data, *possible_keys):
    """Busca un valor probando varios nombres de key, ignorando tildes"""
    for key in possible_keys:
        key_norm = normalize(key)
        for k, v in data.items():
            if key_norm in normalize(k):
                return v
    return None

def as_list(value):
    if not value:
        return []
    if isinstance(value, list):
        return value
    return [value]

def fetch(ruc):
    session = requests.Session()
    session.headers.update(HEADERS)
    payload = {
        "accion":   "consPorRuc",
        "nroRuc":   ruc,
        "razSoc":   "",
        "nrodoc":   "",
        "token":    generate_token(),
        "contexto": "ti-it",
        "modo":     "1",
        "tipdoc":   "1",
        "search1":  ruc,
        "codigo":   "",
    }
    response = session.post(f"{BASE_URL}/jcrS00Alias", data=payload, timeout=15)
    response.encoding = "ISO-8859-1"
    return response.text

def parse(html):
    """
    Extrae datos crudos del HTML de SUNAT.
    Si SUNAT cambia su HTML, solo editar esta función.
    """
    soup = BeautifulSoup(html, "html.parser")

    if "no se encontraron" in soup.get_text().lower():
        return None

    raw_data = {}

    for item in soup.find_all("div", class_="list-group-item"):
        for row in item.find_all("div", class_="row"):
            cols = row.find_all("div", recursive=False)
            i = 0
            while i < len(cols) - 1:
                label = clean(cols[i].get_text())
                if label:
                    label = label.rstrip(":")
                value_div = cols[i + 1]
                table = value_div.find("table")
                if table:
                    rows = [clean(td.get_text()) for td in table.find_all("td")]
                    value = [r for r in rows if r and r != "NINGUNO"]
                else:
                    value = clean(value_div.get_text())
                if label and value:
                    raw_data[label] = value
                i += 2

    return raw_data or None

def split_ruc_name(text):
    """'12345678901 - EMPRESA S.A.' -> ('12345678901', 'EMPRESA S.A.')"""
    if not text:
        return None, None
    if " - " in text:
        parts = text.split(" - ", 1)
        return parts[0].strip(), parts[1].strip()
    return text.strip(), None

def split_address(text):
    """
    Formato SUNAT: 'CALLE DEPARTAMENTO - PROVINCIA - DISTRITO'
    El departamento siempre viene pegado al final de la calle.
    Retorna (calle, departamento, provincia, distrito)
    """
    if not text:
        return None, None, None, None
    text = re.sub(r"\s+", " ", text).strip()
    parts = [p.strip() for p in text.split(" - ") if p.strip()]
    if len(parts) >= 3:
        province = parts[-2]
        district = parts[-1]
        street   = parts[0]
        department = None
        for dep in sorted(DEPARTMENTS, key=len, reverse=True):
            if street.upper().endswith(dep):
                department = dep
                street = street[:-len(dep)].strip()
                break
        return street, department, province, district
    elif len(parts) == 2:
        return parts[0], None, None, parts[1]
    return text, None, None, None

def map_data(raw_data):
    """
    Convierte el dict crudo -> JSON limpio con campos fijos.
    """
    ruc_raw = find_key(raw_data, "Numero de RUC", "RUC")
    ruc, company_name = split_ruc_name(ruc_raw)

    commercial_name = find_key(raw_data, "Nombre Comercial")
    if commercial_name and "Afecto al Nuevo RUS:" in commercial_name:
        commercial_name = commercial_name.split("Afecto al Nuevo RUS:")[0].strip()

    # Estado puede incluir fecha_baja: "BAJA DE OFICIO Fecha de Baja: 30/09/2025"
    status_raw = find_key(raw_data, "Estado del Contribuyente")
    expiry_date = None
    if status_raw and "Fecha de Baja:" in status_raw:
        parts = status_raw.split("Fecha de Baja:")
        status_raw = parts[0].strip()
        expiry_date = parts[1].strip()

    # Condición puede incluir texto explicativo: "NO HABIDO Deberá declarar..."
    condition_raw = find_key(raw_data, "Condicion del Contribuyente")
    if condition_raw:
        for keyword in ["NO HABIDO", "NO HALLADO", "HABIDO"]:
            if condition_raw.upper().startswith(keyword):
                condition_raw = keyword
                break

    address_raw = find_key(raw_data, "Domicilio Fiscal")
    street, department, province, district = split_address(address_raw)

    return {
        "ruc":                          ruc,
        "razon_social":                 company_name,
        "nombre_comercial":             commercial_name,
        "tipo_contribuyente":           find_key(raw_data, "Tipo Contribuyente"),
        "estado":                       status_raw,
        "condicion":                    condition_raw,
        "direccion":                    street,
        "departamento":                 department,
        "provincia":                    province,
        "distrito":                     district,
        "sistema_emision_comprobante":  find_key(raw_data, "Sistema Emision de Comprobante"),
        "actividad_comercio_exterior":  find_key(raw_data, "Actividad Comercio Exterior"),
        "sistema_contabilidad":         find_key(raw_data, "Sistema Contabilidad"),
        "actividades_economicas":       as_list(find_key(raw_data, "Actividad(es) Economica(s)")),
        "sistema_emision_electronica":  as_list(find_key(raw_data, "Sistema de Emision Electronica")),
        "emisor_electronico_desde":     find_key(raw_data, "Emisor electronico desde"),
        "comprobantes_electronicos":    find_key(raw_data, "Comprobantes Electronicos"),
        "afiliado_ple_desde":           find_key(raw_data, "Afiliado al PLE"),
        "fecha_inscripcion":            find_key(raw_data, "Fecha de Inscripcion"),
        "fecha_inicio_actividades":     find_key(raw_data, "Fecha de Inicio de Actividades"),
        "fecha_baja":                   expiry_date or find_key(raw_data, "Fecha de Baja"),
        "padrones":                     as_list(find_key(raw_data, "Padrones")),
        "comprobantes_pago_fisicos":    as_list(find_key(raw_data, "Comprobantes de Pago")),
        "consultado_en":                datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
    }

def validate_result(result):
    """
    Verifica que los campos mínimos estén presentes.
    Si SUNAT cambia algo crítico, lanza error
    en lugar de retornar datos vacíos silenciosamente.
    """
    if not result.get("ruc"):
        raise Exception("Parser roto: RUC no encontrado en la respuesta de SUNAT")
    if not result.get("razon_social"):
        raise Exception("Parser roto: razon_social no encontrada en la respuesta de SUNAT")

def get_ruc_data(ruc):
    ruc = str(ruc).strip()

    if not validate_ruc(ruc):
        raise ValueError(f"RUC '{ruc}' inválido")

    html = fetch(ruc)
    raw_data = parse(html)

    if raw_data is None:
        return None

    result = map_data(raw_data)
    validate_result(result)

    return result

if __name__ == "__main__":
    ruc = sys.argv[1] if len(sys.argv) > 1 else input("RUC: ").strip()
    try:
        result = get_ruc_data(ruc)
        if result:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print("No se encontraron resultados.")
    except ValueError as e:
        print(f"Error de validación: {e}")
    except Exception as e:
        print(f"Error: {e}")
