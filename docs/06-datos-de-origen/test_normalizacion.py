from normalizacion import normalizar_telefono as n, perfil_columna, normalizar_texto
# Casos con la misma forma que los de los Excel de ejemplo (diciembre 2026).
# Números y nombres ficticios: el repositorio es público.
def test_bolivia():
    assert n(59171234567).e164 == "+59171234567"          # campaña: número con 591
    assert n(71234567).e164 == "+59171234567"             # inscritos: 8 dígitos
    assert n("7123 4567").e164 == "+59171234567"
    assert n("+591 71234567").estado == "valido"
def test_invalidos():
    assert n(57770000).estado == "invalido"               # inscritos: empieza en 5
    assert n("68 51234 5678", "BR").estado == "invalido"  # colegio: celular de Brasil sin 9
    assert n(None).estado == "vacio"
def test_brasil_y_peru():
    assert n(5569991234567).e164 == "+5569991234567"      # preuniversitario
    assert n("68 991234567", "BR").e164 == "+5568991234567"
    assert n("68 991234567", "BO").estado == "probable"   # sin país por defecto correcto: a revisión
    assert n(51912345678).e164 == "+51912345678"          # Perú, no Brasil
def test_identificadores_internos():
    assert n(2051234567890).estado == "no_es_telefono"    # reporte de chats
    col = perfil_columna([2051234567890, 3141234567890, 3191234567890, 5491112345678, 5519912345678])
    assert col["columna_sospechosa"]
    assert all(r.estado != "valido" for r in col["resultados"])
def test_texto():
    assert normalizar_texto("INGENIERÍA DE SONIDO") == "ingenieria de sonido"
    assert normalizar_texto(" Ana Rojas de Lima") == "ana rojas de lima"
    assert normalizar_texto("🥰Sofi Vargas🩷") == "sofi vargas"
