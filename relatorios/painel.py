"""Pedido de confirmação no painel público, comum a todos os relatórios."""
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import Table, TableStyle, Paragraph
URL = 'https://datrf.github.io/monitor-eventos-climaticos-rj/'
TXT = ('<b>CONFIRME NO PAINEL ANTES DE AGIR.</b> Os dados mudam a cada 15 minutos. Confira chuva, rios, avisos e quartéis no painel do monitor: '
       f'<a href="{URL}" color="#1c5fb8"><u>{URL}</u></a>')
def caixa(style, W):
    t = Table([[Paragraph(TXT, style)]], colWidths=[W])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#e7f1fb')), ('LINEBEFORE', (0, 0), (0, -1), 3, colors.HexColor('#1c5fb8')),
                           ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('LEFTPADDING', (0, 0), (-1, -1), 6)]))
    return t
def rodape(c, x, y, W):
    """Linha clicável no rodapé de cada página."""
    c.saveState(); c.setFont('DV', 6.8); c.setFillColor(colors.HexColor('#1c5fb8'))
    s = 'Confirme as informações no painel: ' + URL
    c.drawString(x, y, s); w = c.stringWidth(s, 'DV', 6.8)
    c.linkURL(URL, (x, y - 1, x + w, y + 7), relative=0); c.restoreState()
