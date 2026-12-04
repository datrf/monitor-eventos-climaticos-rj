import json,sys,os
from reportlab.lib.pagesizes import A4
from reportlab.platypus import BaseDocTemplate,PageTemplate,Frame,Paragraph,Spacer,Table,TableStyle,Image,PageBreak,KeepTogether
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from reg import REG
F='/usr/share/fonts/truetype/dejavu/'
pdfmetrics.registerFont(TTFont('DV',F+'DejaVuSans.ttf')); pdfmetrics.registerFont(TTFont('DVB',F+'DejaVuSans-Bold.ttf')); pdfmetrics.registerFont(TTFont('DVI',F+'DejaVuSans-Oblique.ttf'))
from reportlab.lib.fonts import addMapping
addMapping('DV',0,0,'DV');addMapping('DV',1,0,'DVB');addMapping('DV',0,1,'DVI');addMapping('DV',1,1,'DVB')
D=json.load(open(os.environ.get('MEC_DATA','data.json'))); R=json.load(open('cross.json'))
NAVY=colors.HexColor('#14202b'); RED=colors.HexColor('#c92a2a'); OR=colors.HexColor('#e0701f'); YE=colors.HexColor('#b8900e'); GR=colors.HexColor('#6b9a88'); GY=colors.HexColor('#8a857c'); LINE=colors.HexColor('#d8d3ca'); BG=colors.HexColor('#f4f1ec')
B=ParagraphStyle('b',fontName='DV',fontSize=9,leading=12.2,spaceAfter=3)
SM=ParagraphStyle('s',parent=B,fontSize=7.6,leading=9.6,textColor=colors.HexColor('#4a463f'))
H1=ParagraphStyle('h1',fontName='DVB',fontSize=10.5,leading=13,textColor=NAVY,spaceBefore=8,spaceAfter=4,keepWithNext=1)
TC=ParagraphStyle('tc',fontName='DV',fontSize=7.2,leading=8.6)
TH=ParagraphStyle('th',fontName='DVB',fontSize=7.2,leading=8.6,textColor=colors.white)
BL=ParagraphStyle('bl',parent=B,leftIndent=10,bulletIndent=0)
def P(t,s=B): return Paragraph(t,s)
def bl(items): return [Paragraph(t,BL,bulletText='•') for t in items]
def header(c,doc):
    c.saveState(); W,H=A4
    c.setFillColor(NAVY); c.rect(0,H-22*mm,W,22*mm,fill=1,stroke=0)
    c.setFillColor(colors.white); c.setFont('DVB',11); c.drawString(15*mm,H-10*mm,'CBMERJ · RELATÓRIO ANALÍTICO HIDROMETEOROLÓGICO Nº '+os.environ.get('MEC_NUM','000/2026'))
    c.setFont('DV',8); c.drawString(15*mm,H-15.5*mm,'Gabinete de Crise e monitor de ocorrências · emitido em '+os.environ.get('MEC_EMIT',''))
    c.setFont('DVB',7.5); c.drawRightString(W-15*mm,H-10*mm,'USO INTERNO')
    c.setFont('DV',7); c.drawRightString(W-15*mm,H-15.5*mm,'contém dados do Sisgeo')
    c.setFillColor(GY); c.setFont('DV',6.8)
    c.drawString(15*mm,9*mm,'Documento de apoio à decisão. Não substitui os avisos oficiais do INMET, do CEMADEN, da Defesa Civil estadual e do DRM-RJ.')
    c.drawRightString(W-15*mm,9*mm,f'Página {doc.page}')
    c.restoreState()
