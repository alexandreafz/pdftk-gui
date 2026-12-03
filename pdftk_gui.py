#!/usr/bin/env python3
"""Interface gráfica (Qt6) para o pdftk.

Abra um ou mais PDFs, veja as páginas em miniatura e:
  - rotacione (90° à esquerda/direita, 180°)
  - remova ou duplique páginas
  - reordene (arrastando com o mouse ou pelos atalhos)
  - mescle outros PDFs (inclusive arrastando arquivos do Dolphin)
  - extraia as páginas selecionadas para um novo PDF
  - divida o documento em um PDF por página

  - faça cartazes gigantes: amplie as páginas e divida-as em folhas para
    imprimir e colar, com sobreposição, marcas de corte e guia de montagem
  - aplique OCR (ocrmypdf + tesseract) para tornar o texto pesquisável
  - remova a senha de PDFs protegidos (qpdf), sabendo a senha

Dependências: pdftk, pdftoppm (poppler-utils), python3-pyqt6
Opcional para cartazes: python3-pikepdf; pdfcrop (texlive-extra-utils) para cortar margens
Opcional para OCR: ocrmypdf, tesseract-ocr-por (e outros idiomas), unpaper
Opcional para remover senha: qpdf
"""
import os
import re
import shutil
import subprocess
import sys
import math
import tempfile
import threading

from PyQt6.QtCore import QObject, QProcess, QSize, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QDesktopServices, QFontDatabase, QIcon, QImage, QKeySequence, QPixmap, QTransform
from PyQt6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog,
                             QDialogButtonBox, QDoubleSpinBox, QGroupBox, QFileDialog, QFormLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
                             QListView, QListWidget, QListWidgetItem, QMainWindow, QMessageBox,
                             QPlainTextEdit, QProgressBar, QPushButton, QRadioButton, QSizePolicy, QSpinBox, QStyle,
                             QStyledItemDelegate, QStyleOptionViewItem, QTextBrowser, QVBoxLayout)

APP_NAME = "PDFtk GUI"
VERSION = "1.0.0"
AUTHOR = "Alexandre Ferreira"
AUTHOR_URL = "https://github.com/alexandreafz/alexandreafz"
PROJECT_URL = "https://github.com/alexandreafz/pdftk-gui"

MIT_LICENSE = f"""MIT License

Copyright (c) 2026 {AUTHOR} ({AUTHOR_URL})

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

HELP_HTML = """
<h3>Como usar</h3>
<ul>
<li><b>Abrir</b> (Ctrl+O) um ou mais PDFs, ou arrastá-los do gerenciador de arquivos para a janela.</li>
<li><b>Mesclar</b> (Ctrl+M) acrescenta as páginas de outro PDF ao final.</li>
<li>Clique nas miniaturas para selecionar (Ctrl/Shift para várias); <b>Ctrl+G</b> seleciona por intervalo (ex.: 1-3,7).</li>
<li><b>Girar</b>: Ctrl+L (esquerda), Ctrl+R (direita) ou 180°.</li>
<li><b>Reordenar</b>: arraste as miniaturas ou use Alt+←/→, Alt+Home/End.</li>
<li><b>Remover</b> (Delete) e <b>Duplicar</b> (Ctrl+D) páginas.</li>
<li><b>Visualizar</b>: Enter ou duplo clique na página.</li>
<li><b>Salvar como</b> (Ctrl+S), <b>Extrair selecionadas</b> (Ctrl+E) ou <b>Dividir em páginas</b>.</li>
<li><b>Ferramentas → OCR</b> (Ctrl+Shift+O): torna o texto de páginas digitalizadas pesquisável.</li>
<li><b>Ferramentas → Cartaz gigante</b> (Ctrl+Shift+T): amplia as páginas e divide em folhas para
imprimir e colar, com sobreposição, marcas de corte e guia de montagem.</li>
<li><b>Ferramentas → Remover senha de PDF</b>: salva uma cópia sem senha de um PDF protegido (você precisa saber a senha).</li>
<li>Ctrl+Z / Ctrl+Shift+Z desfazem e refazem. O arquivo original só muda se você salvar por cima dele.</li>
</ul>
<h3>Dependências</h3>
<p><b>Obrigatórias:</b> pdftk, pdftoppm (poppler-utils), python3-pyqt6.<br>
<b>Cartaz:</b> python3-pikepdf; pdfcrop (texlive-extra-utils) para cortar margens.<br>
<b>OCR:</b> ocrmypdf, tesseract-ocr-por (e outros idiomas), unpaper.<br>
<b>Remover senha:</b> qpdf.</p>
"""

THUMB = 160                 # lado maior da miniatura, em pixels
CELL_W = THUMB + 36
CELL_H = THUMB + 48
CHUNK = 10                  # páginas renderizadas por chamada ao pdftoppm

# Sufixo de rotação relativa do pdftk para cada ângulo (sentido horário)
ROT_SUFFIX = {0: "", 90: "right", 180: "down", 270: "left"}
PDF_FILTER = "Documentos PDF (*.pdf *.PDF);;Todos os arquivos (*)"

# Nomes dos idiomas mais comuns do tesseract; os demais aparecem pelo código
LANG_NAMES = {
    "por": "Português", "eng": "Inglês", "spa": "Espanhol", "fra": "Francês", "deu": "Alemão",
    "ita": "Italiano", "lat": "Latim", "nld": "Holandês", "rus": "Russo", "jpn": "Japonês",
    "chi_sim": "Chinês simplificado", "chi_tra": "Chinês tradicional", "ara": "Árabe", "grc": "Grego antigo",
    "ell": "Grego", "pol": "Polonês", "cat": "Catalão", "glg": "Galego",
}


def handle_for(i):
    """0 -> A, 25 -> Z, 26 -> AA ... (handles de arquivo do pdftk)."""
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError((p.stderr or p.stdout).strip() or f"Falha ao executar {cmd[0]}")
    return p.stdout


def page_ranges(nums):
    """[1, 2, 3, 5] -> "1-3,5" (formato do --pages do ocrmypdf)."""
    out, i = [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        out.append(str(nums[i]) if i == j else f"{nums[i]}-{nums[j]}")
        i = j + 1
    return ",".join(out)


def tesseract_langs():
    try:
        out = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True).stdout
    except OSError:
        return []
    langs = [l.strip() for l in out.splitlines()[1:] if l.strip()]
    return [l for l in langs if l not in ("osd", "equ")]


def icon(*names):
    for n in names:
        ic = QIcon.fromTheme(n)
        if not ic.isNull():
            return ic
    return QIcon()


class Source:
    def __init__(self, path, npages, name=None):
        self.path = path
        self.npages = npages
        self.name = name or os.path.basename(path)    # nome exibido (o OCR gera arquivos temporários)
        self.thumbs = {}        # num da página -> QImage


class Page:
    __slots__ = ("src", "num", "rot")

    def __init__(self, src, num, rot=0):
        self.src, self.num, self.rot = src, num, rot

    def copy(self):
        return Page(self.src, self.num, self.rot)


class Renderer(QObject):
    """Gera miniaturas com pdftoppm em uma thread e avisa a interface."""
    ready = pyqtSignal(int, int, dict)      # geração, índice da origem, {página: QImage}

    def start(self, gen, si, path, n, outdir):
        threading.Thread(target=self._work, args=(gen, si, path, n, outdir), daemon=True).start()

    def _work(self, gen, si, path, n, outdir):
        os.makedirs(outdir, exist_ok=True)
        for first in range(1, n + 1, CHUNK):
            last = min(n, first + CHUNK - 1)
            prefix = os.path.join(outdir, f"c{first}")
            try:
                subprocess.run(["pdftoppm", "-png", "-scale-to", str(THUMB), "-f", str(first),
                                "-l", str(last), path, prefix], capture_output=True, check=True)
            except (OSError, subprocess.CalledProcessError):
                continue
            imgs = {}
            for fn in os.listdir(outdir):
                m = re.fullmatch(rf"c{first}-0*(\d+)\.png", fn)
                if m:
                    fp = os.path.join(outdir, fn)
                    imgs[int(m.group(1))] = QImage(fp)
                    os.remove(fp)
            self.ready.emit(gen, si, imgs)


class ThumbDelegate(QStyledItemDelegate):
    """Desenha a miniatura em cima e o rótulo embaixo, centralizados."""

    def initStyleOption(self, opt, index):
        super().initStyleOption(opt, index)
        opt.decorationPosition = QStyleOptionViewItem.Position.Top
        opt.decorationAlignment = Qt.AlignmentFlag.AlignCenter
        opt.displayAlignment = Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter
        # área fixa para a miniatura: rótulos alinhados mesmo com páginas giradas
        opt.decorationSize = QSize(THUMB, THUMB)
        opt.state &= ~QStyle.StateFlag.State_HasFocus

    def sizeHint(self, opt, index):
        return QSize(CELL_W, CELL_H)


class PageList(QListWidget):
    moveRequested = pyqtSignal(int)         # linha de destino das páginas selecionadas
    filesDropped = pyqtSignal(list)

    def __init__(self):
        super().__init__()
        self.setViewMode(QListView.ViewMode.ListMode)
        self.setFlow(QListView.Flow.LeftToRight)
        self.setWrapping(True)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setUniformItemSizes(True)
        self.setIconSize(QSize(THUMB, THUMB))
        self.setGridSize(QSize(CELL_W, CELL_H))
        self.setItemDelegate(ThumbDelegate(self))
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.ActionsContextMenu)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)

    def _external(self, e):
        return e.source() is not self and e.mimeData().hasUrls()

    def dragEnterEvent(self, e):
        if self._external(e):
            e.acceptProposedAction()
        else:
            super().dragEnterEvent(e)

    def dragMoveEvent(self, e):
        if self._external(e):
            e.acceptProposedAction()
        else:
            super().dragMoveEvent(e)

    def dropEvent(self, e):
        if self._external(e):
            files = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
            e.acceptProposedAction()
            self.filesDropped.emit([f for f in files if f.lower().endswith(".pdf")])
            return
        if e.source() is self:
            row = self.drop_row(e.position().toPoint())
            # CopyAction evita que o Qt remova os itens originais; quem reordena é a janela
            e.setDropAction(Qt.DropAction.CopyAction)
            e.accept()
            self.setState(QAbstractItemView.State.NoState)
            self.viewport().update()
            self.moveRequested.emit(row)
            return
        e.ignore()

    def drop_row(self, pos):
        idx = self.indexAt(pos)
        if idx.isValid():
            r = self.visualRect(idx)
            return idx.row() + (1 if pos.x() > r.center().x() else 0)
        # espaço vazio: procura a posição mais próxima na mesma linha da grade
        best = self.count()
        for i in range(self.count()):
            r = self.visualRect(self.model().index(i, 0))
            if r.top() <= pos.y() <= r.bottom():
                if pos.x() <= r.center().x():
                    return i
                best = i + 1
            elif r.top() > pos.y():
                return min(best, i)
        return best


class PreviewDialog(QDialog):
    def __init__(self, win, index):
        super().__init__(win)
        self.win, self.index = win, index
        self.resize(760, 980)
        self.label = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.label.setMinimumSize(200, 200)
        prev_b = QPushButton(icon("go-previous"), "Anterior")
        next_b = QPushButton(icon("go-next"), "Próxima")
        close_b = QPushButton(icon("window-close"), "Fechar")
        prev_b.clicked.connect(lambda: self.go(-1))
        next_b.clicked.connect(lambda: self.go(1))
        close_b.clicked.connect(self.close)
        bar = QHBoxLayout()
        bar.addWidget(prev_b)
        bar.addWidget(next_b)
        bar.addStretch()
        bar.addWidget(close_b)
        lay = QVBoxLayout(self)
        lay.addWidget(self.label, 1)
        lay.addLayout(bar)
        for key, d in ((Qt.Key.Key_Left, -1), (Qt.Key.Key_PageUp, -1),
                       (Qt.Key.Key_Right, 1), (Qt.Key.Key_PageDown, 1)):
            a = QAction(self)
            a.setShortcut(QKeySequence(key))
            a.triggered.connect(lambda _=False, d=d: self.go(d))
            self.addAction(a)
        self.timer = QTimer(self, singleShot=True, interval=120)
        self.timer.timeout.connect(self.render)
        self.timer.start()

    def go(self, d):
        n = len(self.win.pages)
        if n:
            self.index = max(0, min(n - 1, self.index + d))
            self.render()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.timer.start()

    def render(self):
        if not self.win.pages:
            self.close()
            return
        self.index = min(self.index, len(self.win.pages) - 1)
        page = self.win.pages[self.index]
        size = self.label.size()
        try:
            img = self.win.render_large(page, max(size.width(), size.height()))
        except Exception as e:
            QMessageBox.critical(self, "Erro", str(e))
            return
        pm = QPixmap.fromImage(img).scaled(size, Qt.AspectRatioMode.KeepAspectRatio,
                                          Qt.TransformationMode.SmoothTransformation)
        self.label.setPixmap(pm)
        self.setWindowTitle(f"Página {self.index + 1} de {len(self.win.pages)}")


class OcrOptionsDialog(QDialog):
    MODES = [
        ("Pular páginas que já têm texto (recomendado)", "--skip-text"),
        ("Refazer o OCR de páginas que já têm texto", "--redo-ocr"),
        ("Forçar OCR em todas (converte as páginas em imagem)", "--force-ocr"),
    ]

    def __init__(self, parent, nselected):
        super().__init__(parent)
        self.setWindowTitle("Reconhecer texto (OCR)")
        lay = QVBoxLayout(self)
        form = QFormLayout()
        lay.addLayout(form)

        self.r_all = QRadioButton("Todas as páginas")
        self.r_sel = QRadioButton(f"Somente as selecionadas ({nselected})")
        self.r_sel.setEnabled(nselected > 0)
        (self.r_sel if nselected > 1 else self.r_all).setChecked(True)
        box = QVBoxLayout()
        box.addWidget(self.r_all)
        box.addWidget(self.r_sel)
        form.addRow("Páginas:", box)

        self.langs = QListWidget()
        self.langs.setMaximumHeight(130)
        installed = tesseract_langs()
        for code in sorted(installed, key=lambda c: ({"por": 0, "eng": 1}.get(c, 2), LANG_NAMES.get(c, c))):
            it = QListWidgetItem(f"{LANG_NAMES.get(code, code)} ({code})")
            it.setData(Qt.ItemDataRole.UserRole, code)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked if code in ("por", "eng") or len(installed) == 1
                             else Qt.CheckState.Unchecked)
            self.langs.addItem(it)
        form.addRow("Idiomas:", self.langs)

        self.mode = QComboBox()
        for text, _ in self.MODES:
            self.mode.addItem(text)
        form.addRow("Páginas com texto:", self.mode)

        self.c_rotate = QCheckBox("Corrigir orientação de páginas de cabeça para baixo/deitadas")
        self.c_deskew = QCheckBox("Endireitar páginas tortas (deskew)")
        self.c_clean = QCheckBox("Limpar ruído da digitalização antes do OCR (unpaper)")
        self.c_txt = QCheckBox("Salvar também o texto reconhecido em um arquivo .txt")
        self.c_rotate.setChecked(True)
        if not shutil.which("unpaper"):
            self.c_clean.setEnabled(False)
            self.c_clean.setToolTip("Instale o pacote 'unpaper' para usar esta opção")
        for c in (self.c_rotate, self.c_deskew, self.c_clean, self.c_txt):
            lay.addWidget(c)
        self.mode.currentIndexChanged.connect(self._mode_changed)

        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.button(QDialogButtonBox.StandardButton.Ok).setText("Executar OCR")
        bb.accepted.connect(self._accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _mode_changed(self, i):
        # o ocrmypdf não permite deskew/clean junto com --redo-ocr
        redo = self.MODES[i][1] == "--redo-ocr"
        self.c_deskew.setEnabled(not redo)
        self.c_clean.setEnabled(not redo and bool(shutil.which("unpaper")))

    def languages(self):
        return [self.langs.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.langs.count())
                if self.langs.item(i).checkState() == Qt.CheckState.Checked]

    def _accept(self):
        if not self.languages():
            QMessageBox.warning(self, "OCR", "Escolha pelo menos um idioma.")
            return
        self.accept()

    def args(self):
        a = ["-l", "+".join(self.languages()), self.MODES[self.mode.currentIndex()][1],
             "--output-type", "pdf"]
        if self.c_rotate.isChecked():
            a.append("--rotate-pages")
        if self.c_deskew.isEnabled() and self.c_deskew.isChecked():
            a.append("--deskew")
        if self.c_clean.isEnabled() and self.c_clean.isChecked():
            a.append("--clean")
        return a


# ------------------------------------------------------------------ cartazes
MM = 72 / 25.4              # pontos por milímetro

POSTER_PAPERS = [("4A0", 1682, 2378), ("2A0", 1189, 1682), ("A0", 841, 1189),
                 ("A1", 594, 841), ("A2", 420, 594), ("A3", 297, 420)]
SHEET_PAPERS = [("A4", 210, 297), ("A3", 297, 420), ("Carta", 215.9, 279.4), ("Ofício", 215.9, 355.6)]


class PosterOptions:
    def __init__(self, **kw):
        self.size_mode = "paper"        # "paper", "width" ou "original"
        self.paper_mm = (841, 1189)     # cartaz máximo (modo "paper")
        self.poster_landscape = None    # None = automática
        self.width_mm = 1500            # largura do cartaz (modo "width")
        self.sheet_name, self.sheet_mm = "A4", (210, 297)
        self.sheet_landscape = None     # None = a que gastar menos folhas
        self.grid = None                # None = automática pela folha; ou (colunas, linhas)
        self.margin_mm = 5              # área que a impressora não imprime
        self.overlap_mm = 10            # faixa repetida entre folhas vizinhas, para colar
        self.marks = self.labels = self.skip_blank = self.guide = True
        self.__dict__.update(kw)


def _axis(length, vis, overlap, n=None):
    """Divide `length` em `n` faixas de largura `vis` que se sobrepõem em `overlap`.
    Devolve (n, vis, início), com o conjunto centralizado no cartaz."""
    if n is None:
        n = 1 if length <= vis else math.ceil((length - overlap) / (vis - overlap) - 1e-9)
    else:
        vis = (length + (n - 1) * overlap) / n
    covered = n * vis - (n - 1) * overlap
    return n, vis, (length - covered) / 2


def poster_layout(pw, ph, o):
    """Grade de folhas para um cartaz de pw × ph pontos."""
    m, ov = o.margin_mm * MM, o.overlap_mm * MM
    if o.grid:
        cols, visw, x0 = _axis(pw, 0, ov, o.grid[0])
        rows, vish, y0 = _axis(ph, 0, ov, o.grid[1])
        if min(visw, vish) <= 2 * ov:
            raise RuntimeError("A sobreposição é grande demais para pedaços desse tamanho.")
        return dict(sheet=(visw + 2 * m, vish + 2 * m), cols=cols, rows=rows, visw=visw, vish=vish,
                    x0=x0, y0=y0, name="sob medida")
    best = None
    for land in ((False, True) if o.sheet_landscape is None else (o.sheet_landscape,)):
        sw, sh = (o.sheet_mm[1], o.sheet_mm[0]) if land else o.sheet_mm
        sw, sh = sw * MM, sh * MM
        uw, uh = sw - 2 * m, sh - 2 * m
        if min(uw, uh) <= 2 * ov:
            raise RuntimeError("A margem e a sobreposição não cabem na folha escolhida.")
        cols, visw, x0 = _axis(pw, uw, ov)
        rows, vish, y0 = _axis(ph, uh, ov)
        lay = dict(sheet=(sw, sh), cols=cols, rows=rows, visw=visw, vish=vish, x0=x0, y0=y0,
                   name=f"{o.sheet_name} {'paisagem' if land else 'retrato'}")
        if best is None or cols * rows < best["cols"] * best["rows"]:
            best = lay
    return best


def _tile_rect(lay, c, r, ov):
    """Retângulo [x0, y0, x1, y1] do cartaz que a folha (coluna c, linha r de cima) mostra."""
    x = lay["x0"] + c * (lay["visw"] - ov)
    # a grade vai de y0 (≤ 0) até y0 + altura coberta; a linha 0 é a de cima
    top = lay["y0"] + lay["rows"] * lay["vish"] - (lay["rows"] - 1) * ov - r * (lay["vish"] - ov)
    return x, top - lay["vish"], x + lay["visw"], top


def tile_name(c, r):
    return f"{handle_for(r)}{c + 1}"


def _pdf_text(s):
    b = s.encode("cp1252", "replace")
    return b"(" + b.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)") + b")"


def _text(x, y, size, s, gray=0.0):
    return b"BT /F1 %.2f Tf %.3f g %.2f %.2f Td " % (size, gray, x, y) + _pdf_text(s) + b" Tj ET\n"


def _blank_tiles(path, idx, pw, ph, lay, ov):
    """Conjunto de (c, r) das folhas sem nada desenhado, renderizando o cartaz em baixa resolução."""
    with tempfile.TemporaryDirectory() as d:
        run(["pdftoppm", "-gray", "-scale-to", "900", "-f", str(idx + 1), "-l", str(idx + 1),
             "-singlefile", path, os.path.join(d, "p")])
        data = open(os.path.join(d, "p.pgm"), "rb").read()
    hdr = re.match(rb"P5\s+(\d+)\s+(\d+)\s+(\d+)\s", data)
    w, h = int(hdr.group(1)), int(hdr.group(2))
    px = data[hdr.end():]
    blank = set()
    for r in range(lay["rows"]):
        for c in range(lay["cols"]):
            x0, y0, x1, y1 = _tile_rect(lay, c, r, ov)
            a, b = max(0, int(x0 / pw * w)), min(w, math.ceil(x1 / pw * w))
            t, u = max(0, int((ph - y1) / ph * h)), min(h, math.ceil((ph - y0) / ph * h))
            if not any(a < b and min(px[y * w + a:y * w + b]) < 245 for y in range(t, u)):
                blank.add((c, r))
    return blank


def make_poster(src, out, o):
    """Gera `out` com as folhas para imprimir e montar o cartaz das páginas de `src`."""
    import pikepdf
    m, ov = o.margin_mm * MM, o.overlap_mm * MM
    pdf = pikepdf.open(src)
    res = pikepdf.new()
    font = res.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1,
                                                BaseFont=pikepdf.Name.Helvetica,
                                                Encoding=pikepdf.Name.WinAnsiEncoding))
    prev = pikepdf.new()            # cartazes inteiros, para achar as folhas em branco
    posters, summary = [], []

    for page in pdf.pages:
        fx = page.as_form_xobject()
        bx0, by0, bx1, by1 = (float(v) for v in fx.BBox)
        if "/Matrix" in fx:
            a, b, c_, d, e, f = (float(v) for v in fx.Matrix)
            xs = [a * x + c_ * y + e for x in (bx0, bx1) for y in (by0, by1)]
            ys = [b * x + d * y + f for x in (bx0, bx1) for y in (by0, by1)]
            bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
        cw, ch = bx1 - bx0, by1 - by0
        if o.size_mode == "paper":
            land = cw > ch if o.poster_landscape is None else o.poster_landscape
            w, h = (o.paper_mm[1], o.paper_mm[0]) if land else o.paper_mm
            k = min(w * MM / cw, h * MM / ch)
        elif o.size_mode == "width":
            k = o.width_mm * MM / cw
        else:
            k = 1.0
        pw, ph = cw * k, ch * k
        fr = res.copy_foreign(fx)
        fp = prev.copy_foreign(fx)
        pp = prev.add_blank_page(page_size=(pw, ph))
        pp.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(P=fp))
        pp.Contents = prev.make_stream(b"q %f 0 0 %f %f %f cm /P Do Q" % (k, k, -k * bx0, -k * by0))
        posters.append((fr, k, bx0, by0, pw, ph, poster_layout(pw, ph, o)))

    fd, tmp = tempfile.mkstemp(suffix=".pdf")
    os.close(fd)
    prev.save(tmp)
    try:
        for idx, (fr, k, bx0, by0, pw, ph, lay) in enumerate(posters):
            blank = _blank_tiles(tmp, idx, pw, ph, lay, ov) if o.skip_blank else set()
            total = lay["cols"] * lay["rows"]
            if len(blank) == total:
                blank = set()       # página toda em branco: imprime assim mesmo
            nprint = total - len(blank)
            summary.append(f"Cartaz {idx + 1}: {pw / MM / 10:.1f} × {ph / MM / 10:.1f} cm, "
                           f"{lay['cols']} × {lay['rows']} folhas {lay['name']} "
                           f"({lay['sheet'][0] / MM:.0f} × {lay['sheet'][1] / MM:.0f} mm)"
                           + (f" — {nprint} impressas, {len(blank)} em branco puladas" if blank else ""))
            if o.guide:
                _guide_page(res, font, prev, idx, pw, ph, lay, o, blank, summary[-1])
            sw, sh = lay["sheet"]
            for r in range(lay["rows"]):
                for c in range(lay["cols"]):
                    if (c, r) in blank:
                        continue
                    x0, y0, x1, y1 = _tile_rect(lay, c, r, ov)
                    tx, ty = m - x0 - k * bx0, m - y0 - k * by0
                    s = b"q %f %f %f %f re W n %f 0 0 %f %f %f cm /P Do Q\n" % (
                        m, m, lay["visw"], lay["vish"], k, k, tx, ty)
                    if o.marks:
                        s += _marks(lay, c, r, m, ov)
                    if o.labels:
                        lbl = f"{tile_name(c, r)}   (linha {handle_for(r)}, coluna {c + 1}"
                        lbl += f", cartaz {idx + 1})" if len(posters) > 1 else ")"
                        lx = m + (ov if c else 0) + 2 * MM
                        ly = m + lay["vish"] - (ov if r else 0) - 2 * MM - 7
                        s += b"q 1 g %f %f %f 10 re f Q\n" % (lx - 2, ly - 2.5, len(lbl) * 3.9 + 4)
                        s += _text(lx, ly, 7, lbl, 0.35)
                    pg = res.add_blank_page(page_size=(sw, sh))
                    pg.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(P=fr),
                                                      Font=pikepdf.Dictionary(F1=font))
                    pg.Contents = res.make_stream(s)
        res.save(out)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return summary


def _marks(lay, c, r, m, ov):
    """Linhas tracejadas no meio da sobreposição (onde cortar e alinhar) e cruzes de registro."""
    w, h = lay["visw"], lay["vish"]
    xs = ([m + ov / 2] if c else []) + ([m + w - ov / 2] if c < lay["cols"] - 1 else [])
    ys = ([m + h - ov / 2] if r else []) + ([m + ov / 2] if r < lay["rows"] - 1 else [])
    s = b"q 0.45 G 0.5 w [4 3] 0 d\n"
    for x in xs:
        s += b"%f %f m %f %f l S\n" % (x, m, x, m + h)
    for y in ys:
        s += b"%f %f m %f %f l S\n" % (m, y, m + w, y)
    s += b"[] 0 d 0 G 0.6 w\n"
    q = 3 * MM
    for x in xs:
        for y in ys:
            s += b"%f %f m %f %f l %f %f m %f %f l S\n" % (x - q, y, x + q, y, x, y - q, x, y + q)
            s += (b"%f %f m %f %f %f %f %f %f c %f %f %f %f %f %f c "
                  b"%f %f %f %f %f %f c %f %f %f %f %f %f c S\n") % _circle(x, y, q * 0.6)
    return s + b"Q\n"


def _circle(x, y, r):
    k = 0.5523 * r
    return (x + r, y, x + r, y + k, x + k, y + r, x, y + r, x - k, y + r, x - r, y + k, x - r, y,
            x - r, y - k, x - k, y - r, x, y - r, x + k, y - r, x + r, y - k, x + r, y)


def _guide_page(res, font, prev, idx, pw, ph, lay, o, blank, info):
    """Página A4 com a miniatura do cartaz, a grade numerada e as instruções de montagem."""
    import pikepdf
    W, H = 210 * MM, 297 * MM
    ov = o.overlap_mm * MM
    s = _text(15 * MM, H - 22 * MM, 18, f"Guia de montagem — cartaz {idx + 1}")
    y = H - 31 * MM
    sheets = lay["cols"] * lay["rows"]
    lines = [f"Tamanho final: {pw / MM / 10:.1f} × {ph / MM / 10:.1f} cm",
             f"{lay['cols']} colunas × {lay['rows']} linhas = {sheets} folhas {lay['name']}"
             + (f" ({sheets - len(blank)} impressas; {len(blank)} em branco não incluídas)" if blank else ""),
             f"Sobreposição para colar: {o.overlap_mm:g} mm · margem da impressora: {o.margin_mm:g} mm"]
    for ln in lines:
        s += _text(15 * MM, y, 10, ln, 0.15)
        y -= 5.5 * MM

    # área da miniatura
    gx0, gy0, gx1, gy1 = lay["x0"], lay["y0"], pw - lay["x0"], ph - lay["y0"]
    bw, bh = W - 30 * MM, y - 75 * MM
    g = min(bw / (gx1 - gx0), bh / (gy1 - gy0))
    ox = 15 * MM + (bw - g * (gx1 - gx0)) / 2 - g * gx0
    oy = 72 * MM + (bh - g * (gy1 - gy0)) / 2 - g * gy0
    fp = res.copy_foreign(prev.pages[idx].as_form_xobject())
    s += b"q %f 0 0 %f %f %f cm /G Do Q\n" % (g, g, ox, oy)
    s += b"q 0.6 G 0.5 w %f %f %f %f re S Q\n" % (ox, oy, g * pw, g * ph)
    fs = max(5, min(11, g * lay["vish"] / 4, g * lay["visw"] / 6))
    for r in range(lay["rows"]):
        for c in range(lay["cols"]):
            x0, y0, x1, y1 = _tile_rect(lay, c, r, ov)
            # cada folha "fica" com o trecho entre os meios das sobreposições
            a = x0 + (ov / 2 if c else 0)
            b = x1 - (ov / 2 if c < lay["cols"] - 1 else 0)
            t = y1 - (ov / 2 if r else 0)
            u = y0 + (ov / 2 if r < lay["rows"] - 1 else 0)
            X, Y, Wc, Hc = ox + g * a, oy + g * u, g * (b - a), g * (t - u)
            if (c, r) in blank:
                s += b"q 0.85 g 0.5 G %f %f %f %f re B Q\n" % (X, Y, Wc, Hc)
            s += b"q 0.8 0 0 RG 0.6 w %f %f %f %f re S Q\n" % (X, Y, Wc, Hc)
            name = tile_name(c, r)
            tw = len(name) * fs * 0.6
            s += b"q 1 g %f %f %f %f re f Q\n" % (X + Wc / 2 - tw / 2 - 1.5, Y + Hc / 2 - fs * 0.35,
                                                  tw + 3, fs * 1.05)
            s += _text(X + Wc / 2 - tw / 2, Y + Hc / 2 - fs * 0.1, fs, name,
                       0.55 if (c, r) in blank else 0.0)

    steps = ["Como montar:",
             ("1. Imprima em tamanho real (100%) — desligue \"ajustar à página\"." if not o.grid else
              "1. As folhas têm tamanho sob medida: use papel desse tamanho ou \"ajustar à página\"."),
             "2. A primeira folha é A1 (canto superior esquerdo); as letras são as linhas,",
             "    os números são as colunas.",
             "3. Corte cada folha na linha tracejada da esquerda e na de cima",
             "    (as da primeira coluna/linha só perdem a margem branca).",
             "4. Cole a folha cortada por cima da vizinha, encaixando a borda cortada",
             "    na linha tracejada dela; as cruzes marcam os cantos.",
             "5. Monte uma linha inteira de cada vez e depois una as linhas."]
    if blank:
        steps.append("Folhas cinza ficaram em branco e não foram impressas.")
    y = 64 * MM
    for i, ln in enumerate(steps):
        s += _text(15 * MM, y, 11 if i == 0 else 9.5, ln, 0.0 if i == 0 else 0.2)
        y -= 5.2 * MM
    pg = res.add_blank_page(page_size=(W, H))
    pg.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(G=fp), Font=pikepdf.Dictionary(F1=font))
    pg.Contents = res.make_stream(s)


class TileDialog(QDialog):
    """Opções do cartaz: tamanho final, folha da impressora, emendas e extras."""
    SIZE_CUSTOM, SIZE_ORIG = len(POSTER_PAPERS), len(POSTER_PAPERS) + 1

    def __init__(self, parent, nselected):
        super().__init__(parent)
        self.setWindowTitle("Cartaz gigante (ladrilhar)")
        lay = QVBoxLayout(self)

        self.r_all = QRadioButton("Todas as páginas")
        self.r_sel = QRadioButton(f"Somente as selecionadas ({nselected})")
        self.r_sel.setEnabled(nselected > 0)
        (self.r_sel if nselected > 1 else self.r_all).setChecked(True)
        row = QHBoxLayout()
        row.addWidget(QLabel("Páginas:"))
        row.addWidget(self.r_all)
        row.addWidget(self.r_sel)
        row.addStretch()
        lay.addLayout(row)

        # --- tamanho do cartaz
        box = QGroupBox("Tamanho do cartaz")
        f = QFormLayout(box)
        self.size = QComboBox()
        for n, w, h in POSTER_PAPERS:
            self.size.addItem(f"{n} (até {w / 10:g} × {h / 10:g} cm)")
        self.size.addItem("Largura escolhida…")
        self.size.addItem("Tamanho original")
        self.size.setCurrentIndex(2)        # A0
        f.addRow("Ampliar para:", self.size)
        self.width = QDoubleSpinBox(suffix=" cm", decimals=1, minimum=10, maximum=5000, value=150)
        self.width.setToolTip("A altura acompanha a proporção do conteúdo")
        f.addRow("Largura:", self.width)
        self.orient = QComboBox()
        self.orient.addItems(["Automática (segue o formato do conteúdo)", "Retrato", "Paisagem"])
        f.addRow("Orientação:", self.orient)
        self.c_crop = QCheckBox("Cortar margens em branco antes de ampliar")
        self.c_crop.setToolTip("O conteúdo da página passa a ocupar o cartaz inteiro (usa o pdfcrop)")
        self.c_crop.setChecked(bool(shutil.which("pdfcrop")))
        if not shutil.which("pdfcrop"):
            self.c_crop.setEnabled(False)
            self.c_crop.setToolTip("Instale o pacote 'texlive-extra-utils' para usar esta opção")
        f.addRow("", self.c_crop)
        lay.addWidget(box)

        # --- impressão
        box = QGroupBox("Impressão")
        f = QFormLayout(box)
        self.r_auto = QRadioButton("Pelo tamanho da folha da impressora")
        self.r_manual = QRadioButton("Em um número fixo de pedaços")
        self.r_auto.setChecked(True)
        g = QVBoxLayout()
        g.addWidget(self.r_auto)
        g.addWidget(self.r_manual)
        f.addRow("Dividir:", g)
        self.sheet = QComboBox()
        for n, w, h in SHEET_PAPERS:
            self.sheet.addItem(f"{n} ({w:g} × {h:g} mm)")
        self.sheet_or = QComboBox()
        self.sheet_or.addItems(["Automática (menos folhas)", "Retrato", "Paisagem"])
        row = QHBoxLayout()
        row.addWidget(self.sheet, 1)
        row.addWidget(self.sheet_or, 1)
        f.addRow("Folha:", row)
        self.sx, self.sy = QSpinBox(minimum=1, maximum=40, value=4), QSpinBox(minimum=1, maximum=40, value=4)
        row = QHBoxLayout()
        row.addWidget(self.sx)
        row.addWidget(QLabel("colunas  ×"))
        row.addWidget(self.sy)
        row.addWidget(QLabel("linhas"))
        row.addStretch()
        f.addRow("Pedaços:", row)
        self.margin = QDoubleSpinBox(suffix=" mm", decimals=0, minimum=0, maximum=30, value=5)
        self.margin.setToolTip("Faixa da borda que a impressora não consegue imprimir")
        self.overlap = QDoubleSpinBox(suffix=" mm", decimals=0, minimum=0, maximum=50, value=10)
        self.overlap.setToolTip("Trecho repetido em folhas vizinhas, para colar uma sobre a outra")
        f.addRow("Margem da impressora:", self.margin)
        f.addRow("Sobreposição para colar:", self.overlap)
        lay.addWidget(box)

        # --- extras
        box = QGroupBox("Extras")
        v = QVBoxLayout(box)
        self.c_marks = QCheckBox("Linhas de corte e cruzes de alinhamento")
        self.c_labels = QCheckBox("Nome de cada folha (A1, A2, B1…)")
        self.c_blank = QCheckBox("Pular folhas em branco")
        self.c_guide = QCheckBox("Página-guia de montagem no início")
        for c in (self.c_marks, self.c_labels, self.c_blank, self.c_guide):
            c.setChecked(True)
            v.addWidget(c)
        lay.addWidget(box)

        self.info = QLabel(wordWrap=True)
        lay.addWidget(self.info)

        for sig in (self.size.currentIndexChanged, self.orient.currentIndexChanged, self.sheet.currentIndexChanged,
                    self.sheet_or.currentIndexChanged, self.sx.valueChanged, self.sy.valueChanged,
                    self.margin.valueChanged, self.overlap.valueChanged, self.width.valueChanged,
                    self.r_auto.toggled):
            sig.connect(self._update)
        self._update()

        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.button(QDialogButtonBox.StandardButton.Ok).setText("Gerar cartaz…")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def options(self):
        i = self.size.currentIndex()
        o = PosterOptions()
        if i < len(POSTER_PAPERS):
            o.paper_mm = POSTER_PAPERS[i][1:]
            o.poster_landscape = {0: None, 1: False, 2: True}[self.orient.currentIndex()]
        else:
            o.size_mode = "width" if i == self.SIZE_CUSTOM else "original"
        o.width_mm = self.width.value() * 10
        o.sheet_name, *o.sheet_mm = SHEET_PAPERS[self.sheet.currentIndex()]
        o.sheet_mm = tuple(o.sheet_mm)
        o.sheet_landscape = {0: None, 1: False, 2: True}[self.sheet_or.currentIndex()]
        o.grid = None if self.r_auto.isChecked() else (self.sx.value(), self.sy.value())
        o.margin_mm, o.overlap_mm = self.margin.value(), self.overlap.value()
        o.marks, o.labels = self.c_marks.isChecked(), self.c_labels.isChecked()
        o.skip_blank, o.guide = self.c_blank.isChecked(), self.c_guide.isChecked()
        return o

    def _update(self):
        i = self.size.currentIndex()
        auto = self.r_auto.isChecked()
        self.width.setEnabled(i == self.SIZE_CUSTOM)
        self.orient.setEnabled(i < len(POSTER_PAPERS))
        for w in (self.sheet, self.sheet_or):
            w.setEnabled(auto)
        for w in (self.sx, self.sy):
            w.setEnabled(not auto)
        o = self.options()
        if i >= len(POSTER_PAPERS):
            self.info.setText("A grade de folhas é calculada pelo tamanho do conteúdo ao gerar o cartaz.")
            return
        # estimativa com o conteúdo ocupando o papel inteiro (o máximo possível)
        w, h = o.paper_mm
        if o.poster_landscape:
            w, h = h, w
        try:
            lay = poster_layout(w * MM, h * MM, o)
        except RuntimeError as e:
            self.info.setText(f"<b>{e}</b>")
            return
        if o.grid:
            self.info.setText(f"Pedaços de até {lay['sheet'][0] / MM:.0f} × {lay['sheet'][1] / MM:.0f} mm "
                              "(tamanho sob medida, não é uma folha padrão).")
            return
        self.info.setText(f"No máximo: {lay['cols']} × {lay['rows']} = {lay['cols'] * lay['rows']} folhas "
                          f"{lay['name']} ({lay['sheet'][0] / MM:.0f} × {lay['sheet'][1] / MM:.0f} mm)"
                          + (" — orientação do cartaz em retrato; pode mudar conforme o conteúdo."
                             if o.poster_landscape is None else ""))


class OcrRunDialog(QDialog):
    """Executa o ocrmypdf mostrando o andamento, com opção de cancelar."""

    def __init__(self, parent, args):
        super().__init__(parent)
        self.setWindowTitle("OCR em andamento")
        self.resize(640, 380)
        lay = QVBoxLayout(self)
        self.info = QLabel("Reconhecendo o texto… isso pode levar alguns minutos.")
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        self.log = QPlainTextEdit(readOnly=True)
        self.log.setMaximumBlockCount(2000)
        self.button = QPushButton(icon("dialog-cancel", "process-stop"), "Cancelar")
        self.button.clicked.connect(self._cancel)
        lay.addWidget(self.info)
        lay.addWidget(self.bar)
        lay.addWidget(self.log, 1)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(self.button)
        lay.addLayout(row)

        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self._read)
        self.proc.finished.connect(self._finished)
        self.proc.errorOccurred.connect(self._error)
        self.log.appendPlainText("$ ocrmypdf " + " ".join(args) + "\n")
        self.proc.start("ocrmypdf", args)

    def _read(self):
        text = bytes(self.proc.readAllStandardOutput()).decode(errors="replace")
        for line in text.replace("\r", "\n").splitlines():
            if line.strip():
                self.log.appendPlainText(line)

    def _finished(self, code, status):
        self._read()
        if code == 0 and status == QProcess.ExitStatus.NormalExit:
            self.accept()
            return
        self.bar.setRange(0, 1)
        self.info.setText(f"O OCR falhou (código {code}). Veja os detalhes abaixo.")
        self._done_button()

    def _error(self, err):
        if err == QProcess.ProcessError.FailedToStart:
            self.info.setText("Não foi possível executar o ocrmypdf. Ele está instalado?")
            self.bar.setRange(0, 1)
            self._done_button()

    def _done_button(self):
        self.button.setText("Fechar")
        self.button.setIcon(icon("window-close"))
        self.button.clicked.disconnect()
        self.button.clicked.connect(self.reject)

    def _cancel(self):
        self.proc.finished.disconnect()
        self.proc.kill()
        self.proc.waitForFinished(3000)
        self.reject()

    def closeEvent(self, e):
        if self.proc.state() != QProcess.ProcessState.NotRunning:
            self._cancel()
        super().closeEvent(e)


class MainWindow(QMainWindow):
    def __init__(self, files):
        super().__init__()
        self.resize(1100, 760)
        self.tmpdir = tempfile.mkdtemp(prefix="pdftk_gui_")
        self.sources = []
        self.pages = []
        self.undo_stack = []
        self.redo_stack = []
        self.dirty = False
        self.gen = 0                    # descarta miniaturas de documentos já fechados
        self.pix_cache = {}
        self.ocr_count = 0

        self.renderer = Renderer()
        self.renderer.ready.connect(self.on_thumbs)

        self.view = PageList()
        self.view.moveRequested.connect(self.move_selection_to)
        self.view.filesDropped.connect(self.add_files)
        self.view.itemSelectionChanged.connect(self.update_status)
        self.view.itemDoubleClicked.connect(lambda _: self.cmd_preview())
        self.setCentralWidget(self.view)

        self.placeholder = QPixmap(THUMB * 3 // 4, THUMB)
        self.placeholder.fill(QColor("#e8e8e8"))

        self._build_actions()
        self.update_status()
        self.add_files(files)

    # ------------------------------------------------------------- UI
    def _act(self, text, icons, slot, shortcut=None, tip=None):
        a = QAction(icon(*icons), text, self)
        if shortcut is not None:
            a.setShortcuts(shortcut if isinstance(shortcut, list) else [QKeySequence(shortcut)])
        a.triggered.connect(lambda _=False: slot())
        if tip:
            a.setToolTip(tip)
        return a

    def _build_actions(self):
        SK = QKeySequence.StandardKey
        A = self._act
        self.a_open = A("&Abrir…", ["document-open"], self.cmd_open, SK.Open)
        self.a_append = A("&Mesclar PDF…", ["list-add", "document-import"], self.cmd_append, "Ctrl+M",
                          "Adicionar as páginas de outro PDF ao final")
        self.a_save = A("&Salvar como…", ["document-save-as", "document-save"], self.cmd_save,
                        [QKeySequence(SK.Save), QKeySequence(SK.SaveAs)])
        self.a_extract = A("&Extrair selecionadas…", ["document-export"], self.cmd_extract, "Ctrl+E",
                           "Salvar as páginas selecionadas em um novo PDF")
        self.a_burst = A("&Dividir em páginas…", ["edit-cut"], self.cmd_burst, None,
                         "Criar um PDF para cada página")
        self.a_close = A("&Fechar documento", ["document-close"], self.cmd_close_doc, SK.Close)
        self.a_quit = A("Sai&r", ["application-exit"], self.close, SK.Quit)

        self.a_undo = A("&Desfazer", ["edit-undo"], self.cmd_undo, SK.Undo)
        self.a_redo = A("&Refazer", ["edit-redo"], self.cmd_redo, SK.Redo)
        self.a_all = A("Selecionar &tudo", ["edit-select-all"], self.view.selectAll, SK.SelectAll)
        self.a_invert = A("&Inverter seleção", ["edit-select-invert"], self.cmd_invert, "Ctrl+I")
        self.a_range = A("Selecionar &páginas…", ["edit-select"], self.cmd_select_range, "Ctrl+G")

        self.a_rl = A("Girar à &esquerda", ["object-rotate-left"], lambda: self.cmd_rotate(270), "Ctrl+L")
        self.a_rr = A("Girar à &direita", ["object-rotate-right"], lambda: self.cmd_rotate(90), "Ctrl+R")
        self.a_r180 = A("Girar &180°", ["object-flip-vertical"], lambda: self.cmd_rotate(180))
        self.a_del = A("&Remover", ["edit-delete"], self.cmd_delete,
                       [QKeySequence(SK.Delete), QKeySequence("Backspace")])
        self.a_dup = A("D&uplicar", ["edit-copy"], self.cmd_duplicate, "Ctrl+D")
        self.a_left = A("Mover para &trás", ["go-previous"], lambda: self.cmd_move(-1), "Alt+Left")
        self.a_right = A("Mover para &frente", ["go-next"], lambda: self.cmd_move(1), "Alt+Right")
        self.a_first = A("Mover para o &início", ["go-first"], lambda: self.move_selection_to(0), "Alt+Home")
        self.a_last = A("Mover para o f&im", ["go-last"], lambda: self.move_selection_to(len(self.pages)), "Alt+End")
        self.a_reverse = A("In&verter ordem", ["view-sort-descending"], self.cmd_reverse)
        self.a_preview = A("&Visualizar", ["document-preview", "zoom-in"], self.cmd_preview, "Return")
        self.a_ocr = A("Reconhecer &texto (OCR)…", ["document-scan", "scanner", "edit-find"], self.cmd_ocr,
                       "Ctrl+Shift+O", "Tornar o texto das páginas digitalizadas pesquisável e copiável")
        self.a_tile = A("&Cartaz gigante (ladrilhar)…", ["view-grid", "view-split-left-right", "transform-scale"],
                        self.cmd_tile, "Ctrl+Shift+T",
                        "Ampliar as páginas e dividi-las em folhas para imprimir e colar")
        self.a_decrypt = A("Remover &senha de PDF…", ["document-decrypt", "dialog-password", "unlock"],
                           self.cmd_decrypt, None, "Salvar uma cópia sem senha de um PDF protegido (qpdf)")

        mb = self.menuBar()
        m = mb.addMenu("&Arquivo")
        m.addActions([self.a_open, self.a_append])
        m.addSeparator()
        m.addActions([self.a_save, self.a_extract, self.a_burst])
        m.addSeparator()
        m.addActions([self.a_close, self.a_quit])
        m = mb.addMenu("&Editar")
        m.addActions([self.a_undo, self.a_redo])
        m.addSeparator()
        m.addActions([self.a_all, self.a_invert, self.a_range])
        m = mb.addMenu("&Páginas")
        m.addAction(self.a_preview)
        m.addSeparator()
        m.addActions([self.a_rl, self.a_rr, self.a_r180])
        m.addSeparator()
        m.addActions([self.a_del, self.a_dup])
        m.addSeparator()
        m.addActions([self.a_left, self.a_right, self.a_first, self.a_last, self.a_reverse])
        m = mb.addMenu("&Ferramentas")
        m.addActions([self.a_ocr, self.a_tile, self.a_decrypt])
        m = mb.addMenu("A&juda")
        m.addAction(A("&Ajuda", ["help-contents"], self.cmd_help, SK.HelpContents))
        m.addAction(A("Página do &projeto", ["internet-web-browser", "applications-internet"],
                      lambda: QDesktopServices.openUrl(QUrl(PROJECT_URL))))
        m.addSeparator()
        m.addAction(A("&Licença…", ["license", "text-x-generic"], self.cmd_license))
        m.addAction(A(f"&Sobre o {APP_NAME}…", ["help-about"], self.cmd_about))

        for a, t in ((self.a_save, "Salvar"), (self.a_append, "Mesclar"), (self.a_extract, "Extrair"),
                     (self.a_burst, "Dividir"), (self.a_rl, "Esquerda"), (self.a_rr, "Direita"),
                     (self.a_r180, "180°"), (self.a_left, "Para trás"), (self.a_right, "Para frente"),
                     (self.a_ocr, "OCR"), (self.a_tile, "Cartaz")):
            a.setIconText(t)
        tb = self.addToolBar("Principal")
        tb.setObjectName("main_toolbar")
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        for a in (self.a_open, self.a_append, self.a_save, None, self.a_rl, self.a_rr, self.a_r180, None,
                  self.a_del, self.a_left, self.a_right, None, self.a_extract, self.a_burst, self.a_ocr, self.a_tile, None,
                  self.a_undo, self.a_redo):
            if a is None:
                tb.addSeparator()
            else:
                tb.addAction(a)

        def sep():
            s = QAction(self)
            s.setSeparator(True)
            return s
        self.view.addActions([self.a_preview, sep(), self.a_rl, self.a_rr, self.a_r180, sep(),
                              self.a_del, self.a_dup, self.a_extract])

        self.page_actions = [self.a_rl, self.a_rr, self.a_r180, self.a_del, self.a_dup, self.a_left,
                             self.a_right, self.a_first, self.a_last, self.a_extract, self.a_preview]
        self.doc_actions = [self.a_save, self.a_burst, self.a_ocr, self.a_tile, self.a_close, self.a_reverse, self.a_all,
                            self.a_invert, self.a_range]

    # ------------------------------------------------------------ ajuda
    def _text_dialog(self, title, text, html=False):
        d = QDialog(self)
        d.setWindowTitle(title)
        d.resize(640, 520)
        lay = QVBoxLayout(d)
        if html:
            view = QTextBrowser()
            view.setOpenExternalLinks(True)
            view.setHtml(text)
        else:
            view = QPlainTextEdit(text)
            view.setReadOnly(True)
            view.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        lay.addWidget(view)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        bb.rejected.connect(d.reject)
        lay.addWidget(bb)
        d.exec()

    def cmd_help(self):
        self._text_dialog(f"Ajuda — {APP_NAME}", HELP_HTML, html=True)

    def cmd_license(self):
        self._text_dialog(f"Licença — {APP_NAME}", MIT_LICENSE)

    def cmd_about(self):
        d = QMessageBox(self)
        d.setWindowTitle(f"Sobre o {APP_NAME}")
        d.setIconPixmap(self.windowIcon().pixmap(64, 64))
        d.setTextFormat(Qt.TextFormat.RichText)
        d.setText(
            f"<h3>{APP_NAME} {VERSION}</h3>"
            "<p>Editor de páginas de PDF: girar, remover, reordenar, mesclar, extrair, dividir, "
            "aplicar OCR e montar cartazes gigantes, usando o pdftk.</p>"
            f"<p>Autor: <a href='{AUTHOR_URL}'>{AUTHOR}</a> · Licença MIT</p>"
            f"<p><a href='{PROJECT_URL}'>Página do projeto</a></p>")
        lic = d.addButton("Licença", QMessageBox.ButtonRole.ActionRole)
        lic.clicked.connect(self.cmd_license)
        d.addButton(QMessageBox.StandardButton.Close)
        for lb in d.findChildren(QLabel):
            lb.setOpenExternalLinks(True)
        d.exec()

    # -------------------------------------------------------- model/view
    def selected_rows(self):
        return sorted(i.row() for i in self.view.selectionModel().selectedIndexes())

    def _pixmap(self, p):
        key = (p.src, p.num, p.rot)
        pm = self.pix_cache.get(key)
        if pm is None:
            img = self.sources[p.src].thumbs.get(p.num)
            if img is None:
                return self.placeholder
            pm = QPixmap.fromImage(img)
            if p.rot:
                pm = pm.transformed(QTransform().rotate(p.rot), Qt.TransformationMode.SmoothTransformation)
            self.pix_cache[key] = pm
        return pm

    def _item_icon(self, p):
        pm = self._pixmap(p)
        ic = QIcon()
        # mesma imagem em todos os modos, para o tema não "tingir" a página selecionada
        for mode in (QIcon.Mode.Normal, QIcon.Mode.Selected, QIcon.Mode.Active):
            ic.addPixmap(pm, mode)
        return ic

    def _label(self, i, p, multi):
        s = str(i + 1)
        if multi:
            s += f"  ({handle_for(p.src)}:{p.num})"
        elif p.num != i + 1:
            s += f"  (orig. {p.num})"
        if p.rot:
            s += f"  ↻{p.rot}°"
        return s

    def rebuild(self, selected=()):
        sb = self.view.verticalScrollBar()
        scroll = sb.value()
        self.view.blockSignals(True)
        self.view.clear()
        multi = len({p.src for p in self.pages}) > 1
        for i, p in enumerate(self.pages):
            it = QListWidgetItem(self._item_icon(p), self._label(i, p, multi))
            it.setToolTip(f"{self.sources[p.src].name} — página {p.num}")
            self.view.addItem(it)
        selected = [r for r in selected if 0 <= r < self.view.count()]
        if selected:
            self.view.setCurrentRow(selected[0])
            for r in selected:
                self.view.item(r).setSelected(True)
        self.view.blockSignals(False)
        sb.setValue(scroll)
        self.update_status()

    def on_thumbs(self, gen, si, imgs):
        if gen != self.gen or si >= len(self.sources):
            return
        self.sources[si].thumbs.update(imgs)
        for i, p in enumerate(self.pages):
            if p.src == si and p.num in imgs:
                self.view.item(i).setIcon(self._item_icon(p))

    def update_status(self):
        n, sel = len(self.pages), len(self.view.selectedItems())
        names = ", ".join(dict.fromkeys(self.sources[p.src].name for p in self.pages))
        self.setWindowTitle((f"{names} — " if names else "") + "PDFtk GUI" + (" [modificado]" if self.dirty else ""))
        if n:
            self.statusBar().showMessage(f"{n} página(s)" + (f" — {sel} selecionada(s)" if sel else "")
                                         + "   ·   arraste para reordenar · duplo clique para visualizar")
        else:
            self.statusBar().showMessage("Abra um PDF (Ctrl+O) ou arraste arquivos para a janela")
        for a in self.page_actions:
            a.setEnabled(sel > 0)
        for a in self.doc_actions:
            a.setEnabled(n > 0)
        self.a_undo.setEnabled(bool(self.undo_stack))
        self.a_redo.setEnabled(bool(self.redo_stack))

    # ------------------------------------------------------------ undo
    def _snapshot(self):
        return [p.copy() for p in self.pages], self.selected_rows()

    def commit(self, pages, selected):
        self.undo_stack.append(self._snapshot())
        self.redo_stack.clear()
        self.pages = pages
        self.dirty = True
        self.rebuild(selected)

    def cmd_undo(self):
        if self.undo_stack:
            self.redo_stack.append(self._snapshot())
            self.pages, sel = self.undo_stack.pop()
            self.dirty = True
            self.rebuild(sel)

    def cmd_redo(self):
        if self.redo_stack:
            self.undo_stack.append(self._snapshot())
            self.pages, sel = self.redo_stack.pop()
            self.dirty = True
            self.rebuild(sel)

    # --------------------------------------------------------- loading
    def _open_source(self, path, name=None):
        """Registra um PDF como origem de páginas e começa a gerar as miniaturas."""
        try:
            out = run(["pdftk", path, "dump_data_utf8"])
            n = int(re.search(r"NumberOfPages:\s*(\d+)", out).group(1))
        except Exception as e:
            QMessageBox.critical(self, "Erro ao abrir", f"Não foi possível ler {os.path.basename(path)}:\n\n{e}")
            return None
        si = len(self.sources)
        self.sources.append(Source(path, n, name))
        self.renderer.start(self.gen, si, path, n, os.path.join(self.tmpdir, f"g{self.gen}s{si}"))
        return si

    def add_pdf(self, path):
        si = self._open_source(os.path.abspath(path))
        if si is None:
            return False
        start = len(self.pages)
        self.commit([p.copy() for p in self.pages] + [Page(si, i) for i in range(1, self.sources[si].npages + 1)], [])
        self.view.scrollToItem(self.view.item(start))
        return True

    def add_files(self, files):
        new_doc = not self.pages
        for f in files:
            self.add_pdf(f)
        if new_doc:
            # abrir um documento não conta como alteração (mesclar vários, sim)
            self.undo_stack.clear()
            self.dirty = len(self.sources) > 1
            self.update_status()

    def _reset(self):
        self.gen += 1
        self.sources.clear()
        self.pages.clear()
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.pix_cache.clear()
        self.dirty = False
        self.rebuild()

    def _confirm_discard(self):
        if self.dirty and self.pages:
            r = QMessageBox.question(self, "Alterações não salvas",
                                     "Há alterações não salvas. Deseja descartá-las?",
                                     QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel)
            return r == QMessageBox.StandardButton.Discard
        return True

    def _start_dir(self):
        return os.path.dirname(self.sources[0].path) if self.sources else os.path.expanduser("~")

    def cmd_open(self):
        if not self._confirm_discard():
            return
        paths, _ = QFileDialog.getOpenFileNames(self, "Abrir PDF", self._start_dir(), PDF_FILTER)
        if paths:
            self._reset()
            self.add_files(paths)

    def cmd_append(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Mesclar PDF (adicionar ao final)",
                                                self._start_dir(), PDF_FILTER)
        self.add_files(paths)

    def cmd_close_doc(self):
        if self._confirm_discard():
            self._reset()

    def closeEvent(self, e):
        if self._confirm_discard():
            shutil.rmtree(self.tmpdir, ignore_errors=True)
            e.accept()
        else:
            e.ignore()

    # ---------------------------------------------------- page actions
    def cmd_rotate(self, deg):
        rows = self.selected_rows()
        if not rows:
            return
        pages = [p.copy() for p in self.pages]
        for i in rows:
            pages[i].rot = (pages[i].rot + deg) % 360
        self.commit(pages, rows)

    def cmd_delete(self):
        rows = self.selected_rows()
        if not rows:
            return
        sel = set(rows)
        pages = [p.copy() for i, p in enumerate(self.pages) if i not in sel]
        self.commit(pages, [min(rows[0], len(pages) - 1)] if pages else [])

    def cmd_duplicate(self):
        rows = self.selected_rows()
        if not rows:
            return
        pages = [p.copy() for p in self.pages]
        at = rows[-1] + 1
        pages[at:at] = [self.pages[i].copy() for i in rows]
        self.commit(pages, list(range(at, at + len(rows))))

    def move_selection_to(self, target):
        rows = self.selected_rows()
        if not rows:
            return
        sel = set(rows)
        moving = [self.pages[i].copy() for i in rows]
        rest = [p.copy() for i, p in enumerate(self.pages) if i not in sel]
        target -= sum(1 for i in rows if i < target)
        new_rows = list(range(target, target + len(moving)))
        if new_rows == rows:
            return
        self.commit(rest[:target] + moving + rest[target:], new_rows)
        self.view.scrollToItem(self.view.item(target))

    def cmd_move(self, delta):
        rows = self.selected_rows()
        if rows:
            self.move_selection_to(max(0, rows[0] - 1) if delta < 0 else min(len(self.pages), rows[-1] + 2))

    def cmd_reverse(self):
        rows = self.selected_rows()
        pages = [p.copy() for p in self.pages]
        if len(rows) > 1:
            # inverte só as selecionadas, mantendo-as nas mesmas posições
            for i, j in zip(rows, reversed(rows)):
                pages[i] = self.pages[j].copy()
            self.commit(pages, rows)
        else:
            self.commit(pages[::-1], [len(pages) - 1 - r for r in rows])

    def _select(self, rows):
        self.view.blockSignals(True)
        self.view.clearSelection()
        for i in rows:
            self.view.item(i).setSelected(True)
        self.view.blockSignals(False)
        if rows:
            self.view.scrollToItem(self.view.item(min(rows)))
        self.update_status()

    def cmd_invert(self):
        sel = set(self.selected_rows())
        self._select([i for i in range(len(self.pages)) if i not in sel])

    def cmd_select_range(self):
        n = len(self.pages)
        s, ok = QInputDialog.getText(self, "Selecionar páginas",
                                     f"Intervalos (ex.: 1-3, 5, 8-{n}, ímpares, pares):")
        if not ok or not s.strip():
            return
        sel = set()
        try:
            for part in re.split(r"[,;\s]+", s.strip().lower()):
                if not part:
                    continue
                if part in ("ímpares", "impares", "odd"):
                    sel.update(range(0, n, 2))
                elif part in ("pares", "even"):
                    sel.update(range(1, n, 2))
                elif "-" in part:
                    a, b = part.split("-", 1)
                    a = int(a) if a else 1
                    b = int(b) if b and b not in ("fim", "end") else n
                    sel.update(range(max(1, a) - 1, min(n, b)))
                else:
                    k = int(part)
                    if 1 <= k <= n:
                        sel.add(k - 1)
        except ValueError:
            QMessageBox.warning(self, "Intervalo inválido", f"Não entendi: {s}")
            return
        self._select(sorted(sel))

    # --------------------------------------------------------- preview
    def cmd_preview(self):
        rows = self.selected_rows()
        if rows:
            PreviewDialog(self, rows[0]).show()

    def render_large(self, page, size):
        out = os.path.join(self.tmpdir, "preview")
        run(["pdftoppm", "-png", "-singlefile", "-scale-to", str(max(200, size)), "-f", str(page.num),
             "-l", str(page.num), self.sources[page.src].path, out])
        img = QImage(out + ".png")
        return img.transformed(QTransform().rotate(page.rot)) if page.rot else img

    # -------------------------------------------------------- file ops
    def write_pdf(self, pages, output):
        """Gera `output` com as páginas dadas usando `pdftk ... cat ...`."""
        used = sorted({p.src for p in pages})
        handles = {si: handle_for(k) for k, si in enumerate(used)}
        cmd = ["pdftk"] + [f"{handles[si]}={self.sources[si].path}" for si in used] + ["cat"]
        # agrupa páginas consecutivas da mesma origem e mesma rotação em intervalos
        i = 0
        while i < len(pages):
            p, j = pages[i], i
            while (j + 1 < len(pages) and pages[j + 1].src == p.src and pages[j + 1].rot == p.rot
                   and pages[j + 1].num == pages[j].num + 1):
                j += 1
            rng = str(p.num) if i == j else f"{p.num}-{pages[j].num}"
            cmd.append(f"{handles[p.src]}{rng}{ROT_SUFFIX[p.rot]}")
            i = j + 1
        tmp = os.path.join(self.tmpdir, "out.pdf")
        run(cmd + ["output", tmp])
        shutil.move(tmp, output)

    def _busy(self, fn, *args):
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            fn(*args)
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Erro", str(e))
            return False
        QApplication.restoreOverrideCursor()
        return True

    def _base_name(self, pages):
        return os.path.splitext(self.sources[pages[0].src].name)[0]

    def _ask_save(self, title, name):
        out, _ = QFileDialog.getSaveFileName(self, title, os.path.join(self._start_dir(), name), PDF_FILTER)
        if out and not out.lower().endswith(".pdf"):
            out += ".pdf"
        return out

    def cmd_save(self):
        if not self.pages:
            return
        out = self._ask_save("Salvar PDF", f"{self._base_name(self.pages)}_editado.pdf")
        if out and self._busy(self.write_pdf, self.pages, out):
            self.dirty = False
            self.update_status()
            self.statusBar().showMessage(f"Salvo em {out}", 8000)

    def cmd_extract(self):
        rows = self.selected_rows()
        if not rows:
            return
        pages = [self.pages[i] for i in rows]
        out = self._ask_save("Extrair páginas selecionadas", f"{self._base_name(pages)}_extraido.pdf")
        if out and self._busy(self.write_pdf, pages, out):
            self.statusBar().showMessage(f"{len(pages)} página(s) extraída(s) para {out}", 8000)

    def cmd_burst(self):
        if not self.pages:
            return
        rows = self.selected_rows()
        pages = [self.pages[i] for i in rows] if len(rows) > 1 else self.pages
        d = QFileDialog.getExistingDirectory(self, "Pasta de destino para as páginas", self._start_dir())
        if not d:
            return
        pattern = os.path.join(d, f"{self._base_name(pages)}_%0{max(3, len(str(len(pages))))}d.pdf")

        def burst():
            tmp = os.path.join(self.tmpdir, "burst_src.pdf")
            self.write_pdf(pages, tmp)
            run(["pdftk", tmp, "burst", "output", pattern])
            for doc in (os.path.join(d, "doc_data.txt"), os.path.join(os.getcwd(), "doc_data.txt")):
                if os.path.exists(doc):
                    os.remove(doc)

        if self._busy(burst):
            self.statusBar().showMessage(f"{len(pages)} arquivo(s) criado(s) em {d}", 8000)

    # ---------------------------------------------------------- pôster
    def cmd_tile(self):
        if not self.pages:
            return
        try:
            import pikepdf  # noqa: F401
        except ImportError:
            QMessageBox.critical(self, "Cartaz", "O módulo pikepdf não está instalado.\n\n"
                                 "Instale com: sudo apt install python3-pikepdf")
            return
        rows = self.selected_rows()
        dlg = TileDialog(self, len(rows))
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        opts = dlg.options()
        crop = dlg.c_crop.isEnabled() and dlg.c_crop.isChecked()
        pages = [self.pages[i] for i in rows] if dlg.r_sel.isChecked() and rows else self.pages
        out = self._ask_save("Salvar cartaz", f"{self._base_name(pages)}_cartaz.pdf")
        if not out:
            return
        summary = []

        def tile():
            src = os.path.join(self.tmpdir, "tile_in.pdf")
            cropped = os.path.join(self.tmpdir, "tile_crop.pdf")
            res = os.path.join(self.tmpdir, "tile_out.pdf")
            self.write_pdf(pages, src)
            if crop:
                run(["pdfcrop", "--margins", "5", src, cropped])
                src = cropped
            summary.extend(make_poster(src, res, opts))
            shutil.move(res, out)

        if self._busy(tile):
            self.statusBar().showMessage(f"Cartaz salvo em {out}", 8000)
            QMessageBox.information(self, "Cartaz pronto", "\n".join(summary) + f"\n\nSalvo em:\n{out}")

    # ------------------------------------------------------------- OCR
    def cmd_ocr(self):
        if not self.pages:
            return
        if not shutil.which("ocrmypdf"):
            QMessageBox.critical(self, "OCR", "O ocrmypdf não está instalado.\n\n"
                                 "Instale com: sudo apt install ocrmypdf tesseract-ocr-por")
            return
        if not tesseract_langs():
            QMessageBox.critical(self, "OCR", "Nenhum idioma do tesseract instalado.\n\n"
                                 "Instale com: sudo apt install tesseract-ocr-por")
            return
        rows = self.selected_rows()
        dlg = OcrOptionsDialog(self, len(rows))
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        only_sel = dlg.r_sel.isChecked() and rows
        name = self.sources[self.pages[0].src].name

        # o OCR roda sobre o estado atual do documento (com ordem e rotações aplicadas)
        self.ocr_count += 1
        base = os.path.join(self.tmpdir, f"ocr{self.ocr_count}")
        src, dst, txt = base + "_in.pdf", base + "_out.pdf", base + ".txt"
        if not self._busy(self.write_pdf, self.pages, src):
            return
        args = dlg.args()
        if only_sel:
            args += ["--pages", page_ranges([r + 1 for r in rows])]
        if dlg.c_txt.isChecked():
            args += ["--sidecar", txt]
        if OcrRunDialog(self, args + [src, dst]).exec() != QDialog.DialogCode.Accepted:
            return

        si = self._open_source(dst, name)
        if si is None:
            return
        self.commit([Page(si, i) for i in range(1, self.sources[si].npages + 1)], rows)
        self.statusBar().showMessage("OCR concluído. Salve o documento para manter o texto reconhecido.", 10000)

        if dlg.c_txt.isChecked() and os.path.exists(txt):
            out, _ = QFileDialog.getSaveFileName(
                self, "Salvar texto reconhecido",
                os.path.join(self._start_dir(), os.path.splitext(name)[0] + ".txt"),
                "Texto (*.txt);;Todos os arquivos (*)")
            if out:
                shutil.copy(txt, out)


    # ------------------------------------------------------------- senha
    def _ask_password(self, prompt):
        """Pede a senha mostrando quantos caracteres já foram digitados."""
        dlg = QDialog(self)
        dlg.setWindowTitle("Remover senha")
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel(prompt))
        edit = QLineEdit()
        edit.setEchoMode(QLineEdit.EchoMode.Password)
        lay.addWidget(edit)
        count = QLabel("0 caracteres")
        count.setEnabled(False)          # texto mais discreto
        lay.addWidget(count)
        edit.textChanged.connect(
            lambda t: count.setText(f"{len(t)} caractere" + ("" if len(t) == 1 else "s")))
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        dlg.setMinimumWidth(320)
        return edit.text() if dlg.exec() == QDialog.DialogCode.Accepted else None

    def cmd_decrypt(self):
        if not shutil.which("qpdf"):
            QMessageBox.critical(self, "Remover senha", "O qpdf não está instalado.\n\n"
                                 "Instale com: sudo apt install qpdf")
            return
        src, _ = QFileDialog.getOpenFileName(self, "PDF protegido por senha", self._start_dir(), PDF_FILTER)
        if not src:
            return
        name = os.path.basename(src)
        # --is-encrypted: 0 = criptografado, 2 = sem criptografia
        if subprocess.run(["qpdf", "--is-encrypted", src], capture_output=True).returncode == 2:
            QMessageBox.information(self, "Remover senha", f"{name} não está protegido por senha.")
            return
        prompt = f"Senha de {name}:"
        while True:
            pw = self._ask_password(prompt)
            if pw is None:
                return
            # a senha vai pela entrada padrão, para não aparecer na lista de processos
            r = subprocess.run(["qpdf", "--requires-password", "--password-file=-", src],
                               input=pw, capture_output=True, text=True)
            if r.returncode != 0:      # 0 = senha necessária e incorreta; 3 = a informada abre o arquivo
                break
            prompt = f"Senha incorreta. Tente novamente.\n\nSenha de {name}:"
        out, _ = QFileDialog.getSaveFileName(
            self, "Salvar PDF sem senha",
            os.path.join(os.path.dirname(src), os.path.splitext(name)[0] + "_sem_senha.pdf"), PDF_FILTER)
        if not out:
            return
        if not out.lower().endswith(".pdf"):
            out += ".pdf"
        if os.path.abspath(out) == os.path.abspath(src):
            QMessageBox.warning(self, "Remover senha", "Escolha um nome diferente do arquivo original.")
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        r = subprocess.run(["qpdf", "--decrypt", "--password-file=-", src, out],
                           input=pw, capture_output=True, text=True)
        QApplication.restoreOverrideCursor()
        if r.returncode not in (0, 3):     # 3 = concluído com avisos
            QMessageBox.critical(self, "Remover senha",
                                 f"Não foi possível remover a senha:\n\n{(r.stderr or r.stdout).strip()}")
            return
        if QMessageBox.question(self, "Remover senha", f"PDF sem senha salvo em:\n{out}\n\nAbrir agora?") \
                == QMessageBox.StandardButton.Yes and self._confirm_discard():
            self._reset()
            self.add_files([out])
        else:
            self.statusBar().showMessage(f"PDF sem senha salvo em {out}", 8000)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(VERSION)
    app.setDesktopFileName("pdftk-gui")       # no Wayland, o ícone da barra vem de pdftk-gui.desktop
    app_icon = QIcon.fromTheme("pdftk-gui")
    if app_icon.isNull():
        app_icon = QIcon(os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons", "pdftk-gui.svg"))
    app.setWindowIcon(app_icon)
    for tool in ("pdftk", "pdftoppm"):
        if not shutil.which(tool):
            QMessageBox.critical(None, APP_NAME, f"O programa '{tool}' não foi encontrado no PATH.")
            sys.exit(1)
    w = MainWindow(app.arguments()[1:])
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
