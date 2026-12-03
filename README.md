# PDFtk GUI

🇺🇸 [English](#english) · 🇧🇷 [Português](#português)

---

## English

### What it is

**PDFtk GUI** is a graphical editor for the pages of PDF files, built on top of
[pdftk](https://gitlab.com/pdftk-java/pdftk) with Python and Qt 6. Open one or more PDFs, see
every page as a thumbnail and:

- 🔄 **rotate** pages (90° left/right, 180°);
- 🗑️ **remove** or **duplicate** pages;
- ↔️ **reorder** them by dragging with the mouse or with keyboard shortcuts;
- ➕ **merge** other PDFs (also by dragging files from the file manager);
- 📤 **extract** the selected pages into a new PDF, or **split** the document into one PDF per page;
- 🔍 apply **OCR** (ocrmypdf + tesseract) so the text of scanned pages becomes searchable;
- 🔓 **remove the password** of a protected PDF (qpdf), when you know it;
- 🧩 make **giant posters**: enlarge pages and split them into sheets to print and glue, with
  overlap, cut marks and an assembly guide.

Every change can be undone (Ctrl+Z); the original file only changes if you save over it.

<img src="docs/screenshot-en.png" alt="PDFtk GUI window with page thumbnails" width="800">

### 📥 Download (no building needed)

It is a single Python script. Install the dependencies (Debian/Ubuntu):

```sh
sudo apt install pdftk poppler-utils python3-pyqt6
# optional — posters: python3-pikepdf (texlive-extra-utils too, to crop blank margins)
# optional — OCR:     ocrmypdf tesseract-ocr-eng tesseract-ocr-por unpaper
# optional — remove password: qpdf
```

Then download the code ([**Code → Download ZIP**][zip] or `git clone`) and run, inside the folder:

```sh
./instalar.sh          # installs for your user: ~/.local/bin/pdftk-gui + applications menu entry
```

Open **PDFtk GUI** from the applications menu, or run `pdftk-gui file.pdf`. You can also run it
straight from the folder with `./pdftk_gui.py`.

Requires Python 3 with PyQt6, pdftk and poppler-utils.

> [!NOTE]
> PDFtk GUI **has only been tested on Debian 13.8** (KDE Plasma 6). It should work on other
> distributions and versions, but they have not been tested.

### Using it

| Action | Shortcut |
|---|---|
| Open / merge PDF | Ctrl+O / Ctrl+M |
| Select pages by range (e.g. `1-3,7`) | Ctrl+G |
| Rotate left / right | Ctrl+L / Ctrl+R |
| Move back / forward / to start / to end | Alt+← / Alt+→ / Alt+Home / Alt+End |
| Remove / duplicate | Delete / Ctrl+D |
| Preview | Enter or double click |
| Save as / extract selected | Ctrl+S / Ctrl+E |
| OCR / giant poster | Ctrl+Shift+O / Ctrl+Shift+T |
| Undo / redo | Ctrl+Z / Ctrl+Shift+Z |

The **Help** menu has a quick guide, the license and *About*.

The interface is in English or Brazilian Portuguese, following the system language (force one with
`PDFTK_GUI_IDIOMA=en` or `PDFTK_GUI_IDIOMA=pt`).

### ☕ Support the project

If PDFtk GUI helped you, consider buying me a coffee:

<a href="https://buymeacoffee.com/alexandreafz"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy me a coffee" height="60" width="217"></a>

**Author:** Alexandre Ferreira — [github.com/alexandreafz/alexandreafz](https://github.com/alexandreafz/alexandreafz)

**License:** [MIT](LICENSE). pdftk, poppler, qpdf, ocrmypdf and tesseract are separate projects, each
with its own license; PDFtk GUI only calls them.

---

## Português

### O que é

O **PDFtk GUI** é um editor gráfico das páginas de arquivos PDF, feito sobre o
[pdftk](https://gitlab.com/pdftk-java/pdftk) com Python e Qt 6. Abra um ou mais PDFs, veja cada
página em miniatura e:

- 🔄 **gire** páginas (90° à esquerda/direita, 180°);
- 🗑️ **remova** ou **duplique** páginas;
- ↔️ **reordene** arrastando com o mouse ou pelos atalhos do teclado;
- ➕ **mescle** outros PDFs (também arrastando arquivos do gerenciador de arquivos);
- 📤 **extraia** as páginas selecionadas para um novo PDF, ou **divida** o documento em um PDF por página;
- 🔍 aplique **OCR** (ocrmypdf + tesseract) para tornar pesquisável o texto de páginas digitalizadas;
- 🔓 **remova a senha** de um PDF protegido (qpdf), sabendo a senha;
- 🧩 monte **cartazes gigantes**: amplie as páginas e divida-as em folhas para imprimir e colar,
  com sobreposição, marcas de corte e guia de montagem.

Toda mudança pode ser desfeita (Ctrl+Z); o arquivo original só muda se você salvar por cima dele.

<img src="docs/screenshot-pt.png" alt="Janela do PDFtk GUI com as miniaturas das páginas" width="800">

### 📥 Baixar (sem compilar)

É um único script Python. Instale as dependências (Debian/Ubuntu):

```sh
sudo apt install pdftk poppler-utils python3-pyqt6
# opcional — cartazes: python3-pikepdf (e texlive-extra-utils, para cortar margens em branco)
# opcional — OCR:      ocrmypdf tesseract-ocr-por unpaper
# opcional — remover senha: qpdf
```

Depois baixe o código ([**Code → Download ZIP**][zip] ou `git clone`) e rode, dentro da pasta:

```sh
./instalar.sh          # instala para o seu usuário: ~/.local/bin/pdftk-gui + atalho no menu
```

Abra o **PDFtk GUI** pelo menu de aplicativos, ou rode `pdftk-gui arquivo.pdf`. Também dá para
rodar direto da pasta com `./pdftk_gui.py`.

Requer Python 3 com PyQt6, pdftk e poppler-utils.

> [!NOTE]
> O PDFtk GUI **só foi testado no Debian 13.8** (KDE Plasma 6). Em outras distribuições e versões
> deve funcionar, mas não foi testado.

### Como usar

| Ação | Atalho |
|---|---|
| Abrir / mesclar PDF | Ctrl+O / Ctrl+M |
| Selecionar páginas por intervalo (ex.: `1-3,7`) | Ctrl+G |
| Girar à esquerda / à direita | Ctrl+L / Ctrl+R |
| Mover para trás / frente / início / fim | Alt+← / Alt+→ / Alt+Home / Alt+End |
| Remover / duplicar | Delete / Ctrl+D |
| Visualizar | Enter ou duplo clique |
| Salvar como / extrair selecionadas | Ctrl+S / Ctrl+E |
| OCR / cartaz gigante | Ctrl+Shift+O / Ctrl+Shift+T |
| Desfazer / refazer | Ctrl+Z / Ctrl+Shift+Z |

O menu **Ajuda** tem um guia rápido, a licença e o *Sobre*.

A interface está em português do Brasil ou inglês, seguindo o idioma do sistema (force um deles com
`PDFTK_GUI_IDIOMA=pt` ou `PDFTK_GUI_IDIOMA=en`).

### ☕ Apoie o projeto

Se o PDFtk GUI te ajudou, considere me pagar um café:

<a href="https://buymeacoffee.com/alexandreafz"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Me pague um café" height="60" width="217"></a>

**Autor:** Alexandre Ferreira — [github.com/alexandreafz/alexandreafz](https://github.com/alexandreafz/alexandreafz)

**Licença:** [MIT](LICENSE). pdftk, poppler, qpdf, ocrmypdf e tesseract são projetos à parte, cada um
com a sua licença; o PDFtk GUI apenas os chama.

[zip]: https://github.com/alexandreafz/pdftk-gui/archive/refs/heads/main.zip
