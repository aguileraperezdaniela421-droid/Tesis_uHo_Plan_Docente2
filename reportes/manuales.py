"""Convierte los manuales de usuario (Markdown) en PDF con la identidad UHo.

Admite el Markdown que usan los manuales: títulos (#, ##, ###), párrafos, listas con viñetas o
numeradas (con un nivel de anidación y líneas de continuación), tablas, notas (>), bloques de
código, separadores (---), imágenes (![pie](ruta)), **negrita**, *cursiva*, `código` y [enlaces](destino) (se muestra solo el texto).
"""
import re
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    Image,
    KeepTogether,
    LongTable,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.flowables import HRFlowable

AZUL = colors.HexColor('#222E58')
VERDE = colors.HexColor('#93BA21')
GRIS = colors.HexColor('#F4F5F8')

TITULO = re.compile(r'^(#{1,3}) (.*)$')
ELEMENTO = re.compile(r'^(\s*)([-*]|\d+\.)\s+(.*)$')
IMAGEN = re.compile(r'^!\[([^\]]*)\]\(([^)]+)\)$')
# Caracteres que la fuente estándar del PDF (WinAnsi) no incluye.
SUSTITUTOS = {'→': '›'}


def en_linea(texto):
    """Marcado en línea de Markdown a las etiquetas que entiende ReportLab."""
    texto = escape(texto)
    for original, sustituto in SUSTITUTOS.items():
        texto = texto.replace(original, sustituto)
    texto = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', texto)
    texto = re.sub(r'`([^`]+)`', r'<font name="Courier">\1</font>', texto)
    texto = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', texto)
    return re.sub(r'(?<![\w*])\*([^*\s][^*]*?)\*(?![\w*])', r'<i>\1</i>', texto)


def _nivel(sangria):
    return 0 if sangria < 2 else 1 if sangria < 5 else 2


def _inicia_bloque(linea):
    limpia = linea.strip()
    return (
        not limpia or limpia.startswith(('```', '|', '>')) or limpia == '---'
        or TITULO.match(limpia) or ELEMENTO.match(linea) or IMAGEN.match(limpia)
    )


def bloques(texto):
    """Lista de (tipo, datos): h1, h2, h3, p, lista, tabla, nota, codigo, separador."""
    lineas = texto.splitlines()
    resultado, i = [], 0
    while i < len(lineas):
        linea, limpia = lineas[i], lineas[i].strip()
        if not limpia:
            i += 1
        elif limpia.startswith('```'):
            i += 1
            codigo = []
            while i < len(lineas) and not lineas[i].strip().startswith('```'):
                codigo.append(lineas[i])
                i += 1
            resultado.append(('codigo', '\n'.join(codigo)))
            i += 1
        elif TITULO.match(limpia):
            marcas, contenido = TITULO.match(limpia).groups()
            resultado.append((f'h{len(marcas)}', contenido))
            i += 1
        elif IMAGEN.match(limpia):
            resultado.append(('imagen', IMAGEN.match(limpia).groups()))
            i += 1
        elif limpia == '---':
            resultado.append(('separador', None))
            i += 1
        elif limpia.startswith('|'):
            filas = []
            while i < len(lineas) and lineas[i].strip().startswith('|'):
                celdas = [c.strip() for c in lineas[i].strip().strip('|').split('|')]
                if not all(re.fullmatch(r':?-+:?', c) for c in celdas):
                    filas.append(celdas)
                i += 1
            resultado.append(('tabla', filas))
        elif limpia.startswith('>'):
            nota = []
            while i < len(lineas) and lineas[i].strip().startswith('>'):
                nota.append(lineas[i].strip()[1:].strip())
                i += 1
            resultado.append(('nota', ' '.join(parte for parte in nota if parte)))
        elif ELEMENTO.match(linea):
            elementos = []
            while i < len(lineas):
                actual = lineas[i]
                coincide = ELEMENTO.match(actual)
                if coincide:
                    sangria, marca, contenido = coincide.groups()
                    marca = '•' if marca in '-*' else marca
                    elementos.append((_nivel(len(sangria)), marca, contenido.strip()))
                elif actual.strip() and actual[0].isspace() and not actual.strip().startswith('```'):
                    nivel, marca, contenido = elementos[-1]
                    elementos[-1] = (nivel, marca, f'{contenido} {actual.strip()}')
                elif not actual.strip():
                    siguiente = next((l for l in lineas[i + 1:] if l.strip()), '')
                    if not (ELEMENTO.match(siguiente) or siguiente[:1].isspace()):
                        break
                else:
                    break
                i += 1
            resultado.append(('lista', elementos))
        else:
            parrafo = []
            while i < len(lineas) and not _inicia_bloque(lineas[i]):
                parrafo.append(lineas[i].strip())
                i += 1
            if not parrafo:  # Línea que parece bloque pero no lo es: se toma como texto.
                parrafo.append(limpia)
                i += 1
            resultado.append(('p', ' '.join(parrafo)))
    return resultado


def _estilos():
    base = {'fontName': 'Helvetica', 'fontSize': 10, 'leading': 14}
    return {
        'h1': ParagraphStyle('h1', fontName='Helvetica-Bold', fontSize=20, leading=24,
                             textColor=AZUL, spaceAfter=4),
        'h2': ParagraphStyle('h2', fontName='Helvetica-Bold', fontSize=13.5, leading=17,
                             textColor=AZUL, spaceBefore=14, spaceAfter=4, keepWithNext=1),
        'h3': ParagraphStyle('h3', fontName='Helvetica-Bold', fontSize=11.5, leading=15,
                             textColor=AZUL, spaceBefore=10, spaceAfter=2, keepWithNext=1),
        'p': ParagraphStyle('p', spaceAfter=6, **base),
        'celda': ParagraphStyle('celda', fontName='Helvetica', fontSize=9, leading=12),
        'cabecera': ParagraphStyle('cab', fontName='Helvetica-Bold', fontSize=9, leading=12,
                                   textColor=colors.white),
        'pie': ParagraphStyle('pie', fontName='Helvetica-Oblique', fontSize=8.5, leading=11,
                              textColor=colors.HexColor('#555555'), alignment=1),
        'codigo': ParagraphStyle('codigo', fontName='Courier', fontSize=8.5, leading=11,
                                 backColor=GRIS, borderPadding=6, spaceBefore=4, spaceAfter=10),
    }


def _anchos(filas, disponible):
    columnas = max(len(f) for f in filas)
    pesos = [
        min(max([len(f[c]) for f in filas if len(f) > c] + [8]), 60) for c in range(columnas)
    ]
    return [disponible * p / sum(pesos) for p in pesos]


def _imagen(pie, ruta, base, estilos, ancho):
    archivo = Path(base) / ruta
    if not archivo.exists():
        return [Paragraph(f'<i>[Falta la imagen {escape(ruta)}]</i>', estilos['pie'])]
    alto_max = 17 * cm
    original_ancho, original_alto = ImageReader(str(archivo)).getSize()
    escala = min(ancho / original_ancho, alto_max / original_alto)
    imagen = Image(str(archivo), width=original_ancho * escala, height=original_alto * escala)
    marco = Table([[imagen], [Paragraph(en_linea(pie), estilos['pie'])]])
    marco.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 0),
        ('TOPPADDING', (0, 0), (0, 0), 0), ('BOTTOMPADDING', (0, 0), (0, 0), 0),
    ]))
    # La imagen y su pie nunca se separan de página.
    return [Spacer(1, 4), KeepTogether([marco]), Spacer(1, 10)]


def _flowables(lista_bloques, estilos, ancho, base='.'):
    historia = []
    for tipo, datos in lista_bloques:
        if tipo in ('h1', 'h2', 'h3', 'p'):
            historia.append(Paragraph(en_linea(datos), estilos[tipo]))
            if tipo == 'h1':
                historia.append(HRFlowable(width='100%', thickness=2, color=VERDE, spaceAfter=8))
        elif tipo == 'lista':
            for nivel, marca, texto in datos:
                estilo = ParagraphStyle(
                    f'lista{nivel}', parent=estilos['p'], leftIndent=16 + 14 * nivel,
                    bulletIndent=4 + 14 * nivel, spaceAfter=3,
                )
                historia.append(Paragraph(en_linea(texto), estilo, bulletText=marca))
            historia.append(Spacer(1, 4))
        elif tipo == 'tabla':
            filas = [
                [Paragraph(en_linea(c), estilos['cabecera' if n == 0 else 'celda']) for c in fila]
                for n, fila in enumerate(datos)
            ]
            tabla = LongTable(filas, colWidths=_anchos(datos, ancho), repeatRows=1)
            tabla.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), AZUL),
                ('LINEBELOW', (0, 0), (-1, 0), 1.5, VERDE),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, GRIS]),
                ('GRID', (0, 1), (-1, -1), 0.25, colors.HexColor('#D5D8E0')),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('TOPPADDING', (0, 0), (-1, -1), 4),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ]))
            historia += [tabla, Spacer(1, 8)]
        elif tipo == 'nota':
            nota = Table([[Paragraph(en_linea(datos), estilos['p'])]], colWidths=[ancho])
            nota.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), GRIS),
                ('LINEBEFORE', (0, 0), (0, -1), 3, VERDE),
                ('LEFTPADDING', (0, 0), (-1, -1), 10),
            ]))
            historia += [nota, Spacer(1, 8)]
        elif tipo == 'codigo':
            historia.append(Preformatted(datos, estilos['codigo']))
        elif tipo == 'imagen':
            historia += _imagen(*datos, base, estilos, ancho)
        elif tipo == 'separador':
            historia.append(HRFlowable(width='100%', thickness=0.5, color=colors.HexColor('#C8CCD6'),
                                       spaceBefore=6, spaceAfter=6))
    return historia


def manual_a_pdf(texto, comun='', base=None):
    """PDF de un manual. `comun` (Markdown) se inserta antes de la primera sección; las
    imágenes se buscan a partir de `base` (por defecto, docs/manuales)."""
    base = base or Path(settings.BASE_DIR) / 'docs' / 'manuales'
    lista = bloques(texto)
    titulo = next((datos for tipo, datos in lista if tipo == 'h1'), 'Manual')
    if comun:
        posicion = next((n for n, (tipo, _) in enumerate(lista) if tipo in ('h2', 'separador')),
                        len(lista))
        lista[posicion:posicion] = bloques(comun)

    salida = BytesIO()
    documento = SimpleDocTemplate(
        salida, pagesize=A4, title=titulo, author='Universidad de Holguín',
        leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.6 * cm, bottomMargin=1.8 * cm,
    )

    def pie(canvas, doc):
        canvas.saveState()
        canvas.setFont('Helvetica', 8)
        canvas.setFillColor(colors.HexColor('#666666'))
        canvas.drawString(doc.leftMargin, 1 * cm, f'UHo PlanDocente · {titulo}')
        canvas.drawRightString(A4[0] - doc.rightMargin, 1 * cm, f'Página {doc.page}')
        canvas.restoreState()

    historia = []
    logo = Path(settings.BASE_DIR) / 'static' / 'img' / 'logo-uho.png'
    if logo.exists():
        ancho, alto = ImageReader(str(logo)).getSize()
        imagen = Image(str(logo), width=ancho * 1.4 * cm / alto, height=1.4 * cm)
        imagen.hAlign = 'LEFT'
        historia += [imagen, Spacer(1, 10)]
    historia += _flowables(lista, _estilos(), documento.width, base)
    documento.build(historia, onFirstPage=pie, onLaterPages=pie)
    return salida.getvalue()
