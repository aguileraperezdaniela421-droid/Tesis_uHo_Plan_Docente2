"""Generación de informes en XLSX y PDF a partir de tablas.

Cada informe arma sus tablas (título, encabezados y filas) y elige el formato; aquí se resuelve
el aspecto común: cabecera institucional, fecha de emisión, números de página y tipos de celda.
"""
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
from pathlib import Path

from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone
from django.utils.text import slugify
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    Image,
    LongTable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)
from xml.sax.saxutils import escape

AZUL = '222E58'
VERDE = '93BA21'
TIPOS = {
    'pdf': 'application/pdf',
    'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
}
# Un texto que empieza así se interpretaría como fórmula en una hoja de cálculo.
INICIO_FORMULA = ('=', '+', '-', '@', '\t', '\r')


@dataclass
class Tabla:
    titulo: str
    encabezados: list
    filas: list = field(default_factory=list)


def _texto(valor):
    if valor is None:
        return ''
    if isinstance(valor, datetime):
        return f'{timezone.localtime(valor) if timezone.is_aware(valor) else valor:%d/%m/%Y %H:%M}'
    if isinstance(valor, date):
        return f'{valor:%d/%m/%Y}'
    if isinstance(valor, Decimal):
        return f'{valor.normalize():f}'
    return str(valor)


def _celda(valor):
    """Valor seguro para openpyxl: números y fechas con su tipo, textos sin fórmulas."""
    if isinstance(valor, Decimal):
        return float(valor)
    if isinstance(valor, datetime) and timezone.is_aware(valor):
        return timezone.localtime(valor).replace(tzinfo=None)
    if isinstance(valor, str) and valor.startswith(INICIO_FORMULA):
        return f"'{valor}"
    return valor


def _nombre_hoja(titulo, usados):
    base = ''.join(c for c in titulo if c not in '[]:*?/\\')[:31] or 'Hoja'
    nombre, numero = base, 2
    while nombre in usados:
        sufijo = f' ({numero})'
        nombre, numero = base[:31 - len(sufijo)] + sufijo, numero + 1
    usados.add(nombre)
    return nombre


def a_xlsx(tablas):
    libro = Workbook()
    libro.remove(libro.active)
    usados = set()
    cabecera = Font(bold=True, color='FFFFFF')
    relleno = PatternFill('solid', fgColor=AZUL)
    for tabla in tablas:
        hoja = libro.create_sheet(_nombre_hoja(tabla.titulo, usados))
        hoja.append(tabla.encabezados)
        for celda in hoja[1]:
            celda.font, celda.fill = cabecera, relleno
            celda.alignment = Alignment(vertical='center', wrap_text=True)
        for fila in tabla.filas:
            hoja.append([_celda(valor) for valor in fila])
            for celda in hoja[hoja.max_row]:
                if isinstance(celda.value, str):
                    celda.data_type = 's'
                elif isinstance(celda.value, datetime):
                    celda.number_format = 'DD/MM/YYYY' if not celda.value.time() else 'DD/MM/YYYY HH:MM'
        for indice, titulo in enumerate(tabla.encabezados, start=1):
            valores = [len(_texto(titulo))] + [
                len(_texto(f[indice - 1])) for f in tabla.filas if len(f) >= indice
            ]
            hoja.column_dimensions[get_column_letter(indice)].width = min(max(valores) + 2, 60)
        hoja.freeze_panes = 'A2'
    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _estilos():
    base = getSampleStyleSheet()
    return {
        'titulo': ParagraphStyle('t', parent=base['Title'], fontSize=15, alignment=TA_LEFT,
                                 textColor=colors.HexColor(f'#{AZUL}'), spaceAfter=2),
        'subtitulo': ParagraphStyle('s', parent=base['Normal'], fontSize=9.5,
                                    textColor=colors.HexColor('#555555')),
        'seccion': ParagraphStyle('h', parent=base['Heading2'], fontSize=11.5,
                                  textColor=colors.HexColor(f'#{AZUL}'), spaceBefore=10),
        'celda': ParagraphStyle('c', parent=base['Normal'], fontSize=8, leading=10),
        'cabecera': ParagraphStyle('e', parent=base['Normal'], fontSize=8, leading=10,
                                   textColor=colors.white, fontName='Helvetica-Bold'),
        'nota': ParagraphStyle('n', parent=base['Normal'], fontSize=8.5),
    }


def _pie(canvas, documento):
    canvas.saveState()
    canvas.setFont('Helvetica', 7.5)
    canvas.setFillColor(colors.HexColor('#666666'))
    ancho, _ = documento.pagesize
    canvas.drawString(documento.leftMargin, 0.8 * cm,
                      f'UHo PlanDocente · Emitido el {timezone.localtime():%d/%m/%Y %H:%M}')
    canvas.drawRightString(ancho - documento.rightMargin, 0.8 * cm, f'Página {documento.page}')
    canvas.restoreState()


def _anchos(tabla, disponible):
    """Reparte el ancho según lo largo del contenido (entre 11 y 40 caracteres por columna)."""
    pesos = []
    for indice, titulo in enumerate(tabla.encabezados):
        largos = [len(_texto(f[indice])) for f in tabla.filas if len(f) > indice]
        pesos.append(min(max([len(str(titulo)) * 0.7, *largos, 11]), 40))
    total = sum(pesos)
    return [disponible * peso / total for peso in pesos]


def a_pdf(titulo, subtitulo, tablas, notas=()):
    salida = BytesIO()
    documento = SimpleDocTemplate(
        salida, pagesize=landscape(A4), title=titulo, author='Universidad de Holguín',
        leftMargin=1.5 * cm, rightMargin=1.5 * cm, topMargin=1.3 * cm, bottomMargin=1.5 * cm,
    )
    estilos = _estilos()
    historia = []
    logo = Path(settings.BASE_DIR) / 'static' / 'img' / 'logo-uho.png'
    if logo.exists():
        ancho, alto = ImageReader(str(logo)).getSize()
        imagen = Image(str(logo), width=ancho * 1.3 * cm / alto, height=1.3 * cm)
        imagen.hAlign = 'LEFT'
        historia.append(imagen)
    historia.append(Spacer(1, 6))
    historia.append(Paragraph(escape(titulo), estilos['titulo']))
    if subtitulo:
        historia.append(Paragraph(escape(subtitulo), estilos['subtitulo']))
    for nota in notas:
        historia.append(Paragraph(escape(nota), estilos['nota']))
    disponible = documento.width
    for tabla in tablas:
        historia.append(Paragraph(escape(tabla.titulo), estilos['seccion']))
        filas = [[Paragraph(escape(str(e)), estilos['cabecera']) for e in tabla.encabezados]]
        filas += [
            [Paragraph(escape(_texto(v)).replace('\n', '<br/>'), estilos['celda']) for v in fila]
            for fila in tabla.filas
        ]
        if len(filas) == 1:
            filas.append([Paragraph('Sin datos.', estilos['celda'])] + [''] * (len(tabla.encabezados) - 1))
        anchos = _anchos(tabla, disponible)
        cuerpo = LongTable(filas, colWidths=anchos, repeatRows=1)
        cuerpo.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(f'#{AZUL}')),
            ('LINEBELOW', (0, 0), (-1, 0), 1.5, colors.HexColor(f'#{VERDE}')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F4F5F8')]),
            ('GRID', (0, 1), (-1, -1), 0.25, colors.HexColor('#D5D8E0')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))
        historia.append(cuerpo)
    documento.build(historia, onFirstPage=_pie, onLaterPages=_pie)
    return salida.getvalue()


def descarga(contenido, nombre, formato):
    respuesta = HttpResponse(contenido, content_type=TIPOS[formato])
    respuesta['Content-Disposition'] = f'attachment; filename="{slugify(nombre) or "informe"}.{formato}"'
    return respuesta
