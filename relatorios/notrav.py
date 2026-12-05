"""Troca o travessão (—) por hífen em todo texto de parágrafo dos relatórios (regra de redação do usuário)."""
from reportlab.platypus import paragraph as _p
_init = _p.Paragraph.__init__
def _ini(self, text, *a, **k):
    if isinstance(text, str): text = text.replace(' — ', ' - ').replace('—', '-')
    _init(self, text, *a, **k)
_p.Paragraph.__init__ = _ini
