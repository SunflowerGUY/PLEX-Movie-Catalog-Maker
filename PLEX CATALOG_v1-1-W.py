# PLEX CATALOG_v1-1-W.py
# A GUI for making a printable PDF catalog of a Plex movie library.
# (py -m pip install customtkinter requests reportlab pillow)
import base64, ctypes, io, json, os, queue, re, subprocess, sys, threading, unicodedata
import xml.etree.ElementTree as ET
from datetime import date
from tkinter import filedialog

import customtkinter as ctk
import requests
from PIL import Image, ImageFont
from reportlab import rl_config
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import registerFont, stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

import jj_storybook_ctk as jj
# The About window takes its colours from jj_stylish_dashboard_ctk; point it at the storybook palette
sys.modules["jj_stylish_dashboard_ctk"] = jj
import jj_about_coffee_light_ctk as about      # the About window, with its title in ink instead of white

APP_NAME = "PLEX CATALOG"
APP_VERSION = "1.1.W"
BUILD_DATE = "12 December 2026"

rl_config.useA85 = 0      # store images as binary (about 20% smaller PDF)

# Where this app lives (the script's folder, or the EXE's folder once built)
APP_DIR = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
SETTINGS_FILE = os.path.join(APP_DIR, "plex-catalog-settings.json")

DEFAULTS = {
    "server": "http://127.0.0.1:32400",
    "library": "1",
    "token": "",
    "remember_token": False,
    "title": "PLEX Movie Catalog",       # becomes "<server name> PLEX Movie Catalog" once connected
    "save_folder": APP_DIR,      # the PDFs' file names are made from the Plex server's name
    "hide_tab_notice": False,    # True once "Don't show this again" was ticked
    "captions": True,
    "text_scale_4": 1.05,      # View > Text size (its own key, so older versions keep their own size)
}

# ---------------------------------------------------------------- layout of the PDF
COLS, MARGIN, GAP, CAPTION = 6, 10*mm, 3*mm, 8*mm
LIST_COLS, LIST_GAP, LIST_LINE = 3, 6*mm, 4*mm     # the text listing at the end
HEADER = 22*mm         # extra space reserved at the top of page 1 only
# The letter tile that starts each group, as in "alphabet example.psd"
TILE_BORDER, TILE_INK = "#0000FF", "#212528"
TILE_STRETCH = 1.25     # letters are 125% tall (Photoshop's vertical scale)
# Letter tile fonts, best first: Book Antiqua Bold (comes with Office), then Palatino Linotype Bold, then Times New Roman Bold (both come with Windows)
FONTS = (("Book Antiqua", "ANTQUAB.TTF"), ("Palatino Linotype", "palab.ttf"),
         ("Times New Roman", "timesbd.ttf"))
NOTE = ('NOTE: Movie titles beginning with the word "The" are sorted by the 2nd word in the title.',
        """ie: 'The Mating Season', would be found under the letter "M\"""")


BASE_W, BASE_H = 664, 688     # window size at 100% text (the window grows and shrinks with the text size)
TEXT_SIZES = (("Small", 0.9), ("Medium", 1.05), ("Large", 1.25), ("Extra large", 1.5))


# The wording of the coffee card in Help > About ({app} becomes the app's name)
SUPPORT_WORDS = ("{app} is free, brought to you by JELLY JAZZ.\n\n"
                 "If it helps you keep your movie collection catalogued, you can buy us a coffee - "
                 "any amount, any time, entirely optional. It helps keep the app updated and improving.")


class Cancelled(Exception):
    pass


def find_font():
    """Returns (font name, path) of the first tile font that is installed, or (None, None).
    Fonts may be installed for this user only, or for everyone."""
    folders = (os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts"),
               os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))
    for name, file in FONTS:
        for folder in folders:
            path = os.path.join(folder, file)
            if os.path.exists(path):
                return name, path
    return None, None


def clean_token(text):
    """The token itself, from whatever was pasted: a bare token, "X-Plex-Token=abc", or a whole
    address ending in ...&X-Plex-Token=abc&other=stuff. Quotes and spaces are dropped."""
    text = text.strip().strip("\"'")
    m = re.search(r"X-Plex-Token=([^&\s\"']+)", text, re.I)
    if m:
        return m.group(1)
    return re.split(r"[&\s]", text, maxsplit=1)[0]


def plex_get(session, base, token, path, **params):
    r = session.get(base.rstrip("/") + path, params={"X-Plex-Token": token, **params}, timeout=30)
    r.raise_for_status()
    return r


def friendly_error(exc, base):
    """Turn a requests error into a sentence a person can act on."""
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        code = exc.response.status_code
        if code == 401:
            return "Plex rejected the token (401 Unauthorized). Check it is correct and has not been reset."
        if code == 404:
            return "Plex couldn't find that library (404). Use 'Find libraries' to pick the right one."
        return f"Plex answered with an error: HTTP {code}."
    if isinstance(exc, requests.ConnectionError):
        return f"Can't reach Plex at {base}. Is Plex Media Server running, and is the address right?"
    if isinstance(exc, requests.Timeout):
        return f"Plex at {base} took too long to answer."
    return str(exc)


def list_libraries(base, token):
    """Returns (server name, [(section_key, title)]): the server's own name, and its movie libraries."""
    with requests.Session() as s:
        root = ET.fromstring(plex_get(s, base, token, "/library/sections").content)
        try:
            name = (ET.fromstring(plex_get(s, base, token, "/").content).get("friendlyName") or "").strip()
        except Exception:
            name = ""                     # the name is a nicety: never stop the connection over it
    return name, [(d.get("key"), d.get("title")) for d in root.iter("Directory") if d.get("type") == "movie"]


def file_safe(text):
    """The text with the characters Windows doesn't allow in a file name taken out."""
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", text).strip(" .") or "Plex"


def catalog_file(server_name):
    """The catalog PDF's file name, made from the Plex server's name."""
    return f"__{file_safe(server_name)}-Movie-Catalog.pdf" if server_name else "__Movie-Catalog.pdf"


def letter_of(sort_title):
    """The heading a movie goes under: A-Z, or 0-9 for numbers and symbols."""
    first = unicodedata.normalize("NFKD", sort_title.lstrip(" '\"([.")[:1])[:1].upper()
    return first if "A" <= first <= "Z" else "0-9"


def fit(text, font, size, width):
    while text and stringWidth(text, font, size) > width:
        text = text[:-2].rstrip() + "…" if not text.endswith("…") else text[:-2] + "…"
    return text


# ---------------------------------------------------------------- the catalog maker
def build_catalog(cfg, log, progress, cancelled):
    """Reads the Plex library and writes the PDF.
    log(text) and progress(done, total) report back; cancelled() says whether to stop."""
    base, token = cfg["server"].rstrip("/"), cfg["token"]
    title, pdf_file, captions = cfg["title"], cfg["pdf_file"], cfg["captions"]

    font_name, font_path = find_font()
    if not font_path:
        raise RuntimeError("None of the tile fonts (Book Antiqua, Palatino Linotype, Times New Roman) is installed, so the letter tiles can't be drawn.")
    if font_name != FONTS[0][0]:
        log(f"Book Antiqua isn't installed, so the letter tiles will use {font_name} instead.")
    registerFont(TTFont("TileFont", font_path))
    measure = ImageFont.truetype(font_path, 1000)      # for the true size of each letter's shape

    session = requests.Session()
    log("Asking Plex for the movie list...")
    root = ET.fromstring(plex_get(session, base, token, f"/library/sections/{cfg['library']}/all",
                                  sort="titleSort").content)

    # Plex's titleSort (when it has one) is the title without its leading "The"
    movies = [(v.get("title"), v.get("year") or "", v.get("thumb"),
               letter_of(v.get("titleSort") or v.get("title"))) for v in root.iter("Video")]
    log(f"{len(movies)} movies found")
    if not movies:
        raise RuntimeError("That library has no movies in it.")

    W, H = A4
    cell_w = (W - 2*MARGIN - (COLS-1)*GAP) / COLS
    poster_h = cell_w * 1.5
    row_h = poster_h + CAPTION + GAP

    # Group by letter, keeping Plex's order inside each group
    sections = {}
    for movie in movies:
        sections.setdefault(movie[3], []).append(movie)

    # Plan the pages first, so the footer can say "of N".
    # Each group is its letter tile (None) followed by its movies, starting on a new row.
    pages = [[]]                       # each page: list of (letter or None, y_top, slots in the row)
    y = H - MARGIN - HEADER
    for letter, group in sections.items():
        slots = [None] + group
        for start in range(0, len(slots), COLS):
            if y - (row_h - GAP) < MARGIN - 0.1 and pages[-1]:
                pages.append([])
                y = H - MARGIN
            pages[-1].append((letter if start == 0 else None, y, slots[start:start+COLS]))
            y -= row_h
    image_pages = len(pages)

    # The text listing that follows the posters: letter headings and "title ... year" lines,
    # flowed down LIST_COLS columns per page. A heading never ends a column on its own.
    list_w = (W - 2*MARGIN - (LIST_COLS-1)*LIST_GAP) / LIST_COLS
    list_top = 12*mm                      # extra room for the "Movie list" heading on its first page
    entries = []
    for letter, group in sections.items():
        entries.append(("letter", letter))
        entries.extend(("movie", m) for m in group)
    list_pages = [[[]]]                   # pages -> columns -> entries
    per_col = lambda first: int((H - 2*MARGIN - (list_top if first else 0)) / LIST_LINE)
    for i, entry in enumerate(entries):
        first = len(list_pages) == 1
        col = list_pages[-1][-1]
        room = per_col(first) - len(col)
        if room < (2 if entry[0] == "letter" else 1):
            if len(list_pages[-1]) < LIST_COLS:
                list_pages[-1].append([])
            else:
                list_pages.append([[]])
            col = list_pages[-1][-1]
        col.append(entry)
    total_pages = image_pages + len(list_pages)

    c = canvas.Canvas(pdf_file, pagesize=A4)
    c.setTitle(title)

    def letter_tile(text, x, y):
        """A poster-sized tile: white, blue border, big letter. (x, y) is its bottom left."""
        c.saveState()
        border = cell_w * 0.017
        c.setStrokeColor(TILE_BORDER)
        c.setLineWidth(border)
        c.rect(x + border/2, y + border/2, cell_w - border, poster_h - border)

        cap = -measure.getbbox("A", anchor="ls")[1] / 1000          # height of "A" at size 1
        size = poster_h * 0.638 / (cap * TILE_STRETCH)              # every letter the same height
        left, top, right, _ = (v / 1000 for v in measure.getbbox(text, anchor="ls"))
        width, max_width = (right - left) * size, cell_w * 0.84
        squeeze = min(1, max_width / width)
        baseline = y + poster_h * (1 - 0.753)
        if len(text) > 1:            # "0-9": shrink evenly, keeping it centred where a letter would be
            middle = baseline + cap * size * TILE_STRETCH / 2
            size *= squeeze
            baseline, squeeze = middle - cap * size * TILE_STRETCH / 2, 1
        c.translate(x + cell_w/2 - (left + right)/2 * size * squeeze, baseline)
        c.scale(squeeze, TILE_STRETCH)      # wide letters (M, W) are narrowed to fit
        c.setFillColor(TILE_INK)
        c.setFont("TileFont", size)
        c.drawString(0, 0, text)
        c.restoreState()

    def footer(page_no):
        c.setFont("Helvetica", 7)
        c.drawCentredString(W/2, 6*mm, f"Page {page_no} of {total_pages}")

    # Page 1 header
    c.setFont("Helvetica-Bold", 18)
    c.drawString(MARGIN, H - MARGIN - 6*mm, title)
    today = date.today()
    date_x = MARGIN + stringWidth(title, "Helvetica-Bold", 18) + stringWidth(" ", "Helvetica", 12)   # one space after the title
    c.setFont("Helvetica", 12)
    c.drawString(date_x, H - MARGIN - 6*mm, f"- {today.day} {today:%B %Y}")   # e.g. - 12 December 2026
    c.setFont("Helvetica", 8)
    c.drawString(MARGIN, H - MARGIN - 10.5*mm, f"{len(movies)} movies")
    c.drawString(MARGIN, H - MARGIN - 14.5*mm, NOTE[0])
    c.drawString(MARGIN, H - MARGIN - 18*mm, NOTE[1])

    done = 0
    progress(0, len(movies))
    for page_no, page in enumerate(pages, 1):
        for letter, y_top, row in page:
            if letter:
                # PDF bookmark to the row that starts with this letter's tile
                key = f"letter-{letter}"
                c.bookmarkPage(key, fit="XYZ", left=0, top=y_top + 3*mm)
                c.addOutlineEntry(letter, key, level=0)
            for col, movie in enumerate(row):
                if cancelled():
                    raise Cancelled()
                x = MARGIN + col * (cell_w + GAP)
                if movie is None:
                    letter_tile(letter, x, y_top - poster_h)
                    continue
                name, year, thumb, _ = movie
                if thumb:
                    img = Image.open(io.BytesIO(plex_get(session, base, token, thumb).content)).convert("RGB")
                    img.thumbnail((400, 600))
                    buf = io.BytesIO(); img.save(buf, "JPEG", quality=80, optimize=True); buf.seek(0)
                    c.drawImage(ImageReader(buf), x, y_top - poster_h, cell_w, poster_h)
                if captions:
                    c.setFont("Helvetica-Bold", 6.5)
                    c.drawString(x, y_top - poster_h - 3*mm, fit(name, "Helvetica-Bold", 6.5, cell_w))
                    c.setFont("Helvetica", 6)
                    c.drawString(x, y_top - poster_h - 6*mm, str(year))
                done += 1
                progress(done, len(movies))
                log(f"{done}/{len(movies)}  {name}")
        footer(page_no)
        c.showPage()

    # The text listing
    for n, page in enumerate(list_pages):
        if n == 0:
            c.bookmarkPage("movie-list", fit="XYZ", left=0, top=H)
            c.addOutlineEntry("Movie list", "movie-list", level=0)
            c.setFont("Helvetica-Bold", 14)
            c.drawString(MARGIN, H - MARGIN - 5*mm, "Movie list")
        y0 = H - MARGIN - (list_top if n == 0 else 0)
        for ci, col in enumerate(page):
            x = MARGIN + ci * (list_w + LIST_GAP)
            for li, (kind, item) in enumerate(col):
                y = y0 - (li + 1) * LIST_LINE + 1*mm
                if kind == "letter":
                    c.setFont("Helvetica-Bold", 10)
                    c.drawString(x, y, item)
                    c.setStrokeColor(TILE_BORDER)
                    c.setLineWidth(0.4)
                    c.line(x + 6*mm, y + 1*mm, x + list_w, y + 1*mm)
                else:
                    name, year = item[0], str(item[1])
                    c.setFont("Helvetica", 7.5)
                    c.drawString(x, y, fit(name, "Helvetica", 7.5, list_w - 9*mm))
                    c.drawRightString(x + list_w, y, year)
        footer(image_pages + n + 1)
        c.showPage()

    c.showOutline()             # open the PDF with the bookmarks panel showing
    log("Saving the PDF...")
    c.save()
    log(f"Done: {pdf_file}")


# ---------------------------------------------------------------- the collections maker
class NoCollections(RuntimeError):
    pass


def collections_title(title):
    """The Collections PDF's title, made from the catalog's: "... Catalog" becomes "... Collections"."""
    if re.search(r"\bcatalog(ue)?\b", title, re.I):
        return re.sub(r"\bcatalog(ue)?\b", "Collections", title, count=1, flags=re.I)
    return f"{title} Collections"


def collections_file(path):
    """The Collections PDF's file name, made from the catalog's the same way."""
    folder, name = os.path.split(path)
    stem, ext = os.path.splitext(name)
    if re.search(r"catalog(ue)?", stem, re.I):
        stem = re.sub(r"catalog(ue)?", "Collections", stem, count=1, flags=re.I)
    else:
        stem += "-Collections"
    return os.path.join(folder, stem + (ext or ".pdf"))


def build_collections(cfg, log, progress, cancelled):
    """Reads the library's Plex collections and writes a second PDF in the catalog's design: each
    collection starts with its own poster (in a blue frame) followed by the posters of its movies, and
    a text list of every collection and its movies ends the PDF. Returns the PDF's path."""
    base, token, captions = cfg["server"].rstrip("/"), cfg["token"], cfg["captions"]
    title, pdf_file = collections_title(cfg["title"]), collections_file(cfg["pdf_file"])

    session = requests.Session()
    log("Asking Plex for the collections...")
    root = ET.fromstring(plex_get(session, base, token, f"/library/sections/{cfg['library']}/collections",
                                  sort="titleSort").content)
    groups = []                      # (name, poster, [(title, year, poster)]) in Plex's own order
    for d in root.iter("Directory"):
        if cancelled():
            raise Cancelled()
        kids = ET.fromstring(plex_get(session, base, token, f"/library/collections/{d.get('ratingKey')}/children").content)
        movies = [(v.get("title"), v.get("year") or "", v.get("thumb")) for v in kids.iter("Video")]
        if movies:
            groups.append((d.get("title"), d.get("thumb"), movies))
    if not groups:
        raise NoCollections("That library has no collections with movies in them, so there is no Collections PDF.")
    distinct = len({(m[0], m[1]) for g in groups for m in g[2]})
    total = sum(1 + len(g[2]) for g in groups)
    log(f"{len(groups)} collections found, holding {distinct} different movies")

    W, H = A4
    cell_w = (W - 2*MARGIN - (COLS-1)*GAP) / COLS
    poster_h = cell_w * 1.5
    row_h = poster_h + CAPTION + GAP

    # Plan the pages: each collection is its own poster (None) followed by its movies, starting on a new row.
    pages = [[]]                       # each page: list of (collection number or None, y_top, slots in the row)
    y = H - MARGIN - HEADER
    for gi, (_name, _thumb, movies) in enumerate(groups):
        slots = [None] + movies
        for start in range(0, len(slots), COLS):
            if y - (row_h - GAP) < MARGIN - 0.1 and pages[-1]:
                pages.append([])
                y = H - MARGIN
            pages[-1].append((gi if start == 0 else None, y, slots[start:start+COLS]))
            y -= row_h
    image_pages = len(pages)

    # The text listing: a heading for each collection, then "title ... year" lines, down LIST_COLS columns.
    list_w = (W - 2*MARGIN - (LIST_COLS-1)*LIST_GAP) / LIST_COLS
    list_top = 12*mm
    entries = []
    for gi, (name, _thumb, movies) in enumerate(groups):
        if gi:
            entries.append(("gap", None))
        entries.append(("head", (name, len(movies))))
        entries.extend(("movie", m) for m in movies)
    list_pages = [[[]]]                   # pages -> columns -> entries
    per_col = lambda first: int((H - 2*MARGIN - (list_top if first else 0)) / LIST_LINE)
    for kind, item in entries:
        col = list_pages[-1][-1]
        if kind == "gap" and not col:     # a column never starts with a blank line
            continue
        room = per_col(len(list_pages) == 1) - len(col)
        if room < {"gap": 3, "head": 2, "movie": 1}[kind]:      # a heading never ends a column on its own
            if len(list_pages[-1]) < LIST_COLS:
                list_pages[-1].append([])
            else:
                list_pages.append([[]])
            col = list_pages[-1][-1]
            if kind == "gap":
                continue
        col.append((kind, item))
    total_pages = image_pages + len(list_pages)

    c = canvas.Canvas(pdf_file, pagesize=A4)
    c.setTitle(title)
    posters = {}                          # posters already fetched (a movie can be in several collections)

    def poster(thumb):
        if thumb not in posters:
            try:
                img = Image.open(io.BytesIO(plex_get(session, base, token, thumb).content)).convert("RGB")
            except requests.HTTPError as exc:
                if exc.response is not None and exc.response.status_code == 404:
                    return None           # Plex has no picture for it
                raise
            img.thumbnail((400, 600))
            buf = io.BytesIO(); img.save(buf, "JPEG", quality=80, optimize=True)
            posters[thumb] = buf.getvalue()
        return ImageReader(io.BytesIO(posters[thumb]))

    def footer(page_no):
        c.setFont("Helvetica", 7)
        c.drawCentredString(W/2, 6*mm, f"Page {page_no} of {total_pages}")

    # Page 1 header
    c.setFont("Helvetica-Bold", 18)
    c.drawString(MARGIN, H - MARGIN - 6*mm, title)
    today = date.today()
    date_x = MARGIN + stringWidth(title, "Helvetica-Bold", 18) + stringWidth(" ", "Helvetica", 12)
    c.setFont("Helvetica", 12)
    c.drawString(date_x, H - MARGIN - 6*mm, f"- {today.day} {today:%B %Y}")
    c.setFont("Helvetica", 8)
    c.drawString(MARGIN, H - MARGIN - 10.5*mm, f"{len(groups)} collections, holding {distinct} different movies")
    c.drawString(MARGIN, H - MARGIN - 14.5*mm, "NOTE: Each collection starts with its own poster, in a blue frame, followed by the movies in it.")
    c.drawString(MARGIN, H - MARGIN - 18*mm, "A movie that belongs to more than one collection is shown in each of them.")

    def draw_head(gi, x, y_top):
        """The collection's own poster, in the tile's blue frame, with its name and size underneath."""
        name, thumb, movies = groups[gi]
        y = y_top - poster_h
        img = poster(thumb) if thumb else None
        if img:
            c.drawImage(img, x, y, cell_w, poster_h)
        border = cell_w * 0.017
        c.saveState()
        c.setStrokeColor(TILE_BORDER)
        c.setLineWidth(border)
        c.rect(x + border/2, y + border/2, cell_w - border, poster_h - border)
        c.restoreState()
        c.setFillColor(TILE_BORDER)
        c.setFont("Helvetica-Bold", 6.5)
        c.drawString(x, y - 3*mm, fit(name, "Helvetica-Bold", 6.5, cell_w))
        c.setFillColor("#000000")
        c.setFont("Helvetica", 6)
        c.drawString(x, y - 6*mm, f"{len(movies)} movie{'s' if len(movies) != 1 else ''}")

    done = 0
    progress(0, total)
    for page_no, page in enumerate(pages, 1):
        for lead, y_top, row in page:
            if lead is not None:
                key = f"collection-{lead}"          # PDF bookmark to the row that starts with this collection
                c.bookmarkPage(key, fit="XYZ", left=0, top=y_top + 3*mm)
                c.addOutlineEntry(groups[lead][0], key, level=0)
            for col, movie in enumerate(row):
                if cancelled():
                    raise Cancelled()
                x = MARGIN + col * (cell_w + GAP)
                if movie is None:
                    # a continued row never has a None slot: it is always the collection's own poster
                    gi = lead
                    draw_head(gi, x, y_top)
                    log(f"Collection: {groups[gi][0]}")
                else:
                    name, year, thumb = movie
                    img = poster(thumb) if thumb else None
                    if img:
                        c.drawImage(img, x, y_top - poster_h, cell_w, poster_h)
                    if captions:
                        c.setFont("Helvetica-Bold", 6.5)
                        c.drawString(x, y_top - poster_h - 3*mm, fit(name, "Helvetica-Bold", 6.5, cell_w))
                        c.setFont("Helvetica", 6)
                        c.drawString(x, y_top - poster_h - 6*mm, str(year))
                    log(f"{done + 1}/{total}  {name}")
                done += 1
                progress(done, total)
        footer(page_no)
        c.showPage()

    # The text listing
    for n, page in enumerate(list_pages):
        if n == 0:
            c.bookmarkPage("collection-list", fit="XYZ", left=0, top=H)
            c.addOutlineEntry("Collection list", "collection-list", level=0)
            c.setFont("Helvetica-Bold", 14)
            c.drawString(MARGIN, H - MARGIN - 5*mm, "Collection list")
        y0 = H - MARGIN - (list_top if n == 0 else 0)
        for ci, col in enumerate(page):
            x = MARGIN + ci * (list_w + LIST_GAP)
            for li, (kind, item) in enumerate(col):
                y = y0 - (li + 1) * LIST_LINE + 1*mm
                if kind == "head":
                    name, count = item
                    size_text = f"{count} movie{'s' if count != 1 else ''}"
                    c.setFont("Helvetica-Bold", 8.5)
                    c.drawString(x, y, fit(name, "Helvetica-Bold", 8.5, list_w - 17*mm))
                    c.setFont("Helvetica", 6.5)
                    c.drawRightString(x + list_w, y, size_text)
                    c.setStrokeColor(TILE_BORDER)
                    c.setLineWidth(0.4)
                    c.line(x, y - 0.9*mm, x + list_w, y - 0.9*mm)
                elif kind == "movie":
                    name, year = item[0], str(item[1])
                    c.setFont("Helvetica", 7.5)
                    c.drawString(x, y, fit(name, "Helvetica", 7.5, list_w - 9*mm))
                    c.drawRightString(x + list_w, y, year)
        footer(image_pages + n + 1)
        c.showPage()

    c.showOutline()
    log("Saving the Collections PDF...")
    c.save()
    log(f"Done: {pdf_file}")
    return pdf_file


# ---------------------------------------------------------------- settings
ENTROPY = b"PLEX CATALOG token"      # extra secret mixed in, so other programs' DPAPI calls don't unlock it


class _Blob(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi(function, data):
    """Windows DPAPI: encrypts/decrypts with a key tied to this Windows account."""
    from ctypes import wintypes
    crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
    blob_p = ctypes.POINTER(_Blob)
    function.argtypes = [blob_p, wintypes.LPCWSTR, blob_p, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, blob_p]
    function.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]

    def blob(raw):
        buf = ctypes.create_string_buffer(raw, len(raw))
        return _Blob(len(raw), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf
    source, keep1 = blob(data)
    entropy, keep2 = blob(ENTROPY)
    result = _Blob()
    if not function(ctypes.byref(source), None, ctypes.byref(entropy), None, None, 0, ctypes.byref(result)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(result.pbData, result.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(result.pbData, ctypes.c_void_p))


def encrypt_token(token):
    return base64.b64encode(_dpapi(ctypes.windll.crypt32.CryptProtectData, token.encode("utf-8"))).decode("ascii")


def decrypt_token(text):
    return _dpapi(ctypes.windll.crypt32.CryptUnprotectData, base64.b64decode(text)).decode("utf-8")


def load_settings():
    settings = dict(DEFAULTS)
    loaded = {}
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            loaded = json.load(f)
    except (OSError, ValueError):
        pass
    settings.update(loaded)
    if "save_folder" not in loaded and loaded.get("pdf_file"):      # an older version saved a whole file path
        settings["save_folder"] = os.path.dirname(loaded["pdf_file"]) or settings["save_folder"]
    settings.pop("pdf_file", None)
    settings["token_problem"] = False
    encrypted = settings.pop("token_enc", "")
    if encrypted:
        try:
            settings["token"] = decrypt_token(encrypted)
        except Exception:        # made by another Windows account or PC, or damaged
            settings["token"] = ""
            settings["token_problem"] = True
    return settings


def save_settings(settings):
    data = {k: v for k, v in settings.items() if k not in ("token_problem", "pdf_file")}
    token = data.pop("token", "") if data.get("remember_token") else ""
    data["token"] = ""
    if token:
        if sys.platform == "win32":
            data["token_enc"] = encrypt_token(token)      # never written to disk as plain text
        else:
            data["token"] = token          # no Windows DPAPI here
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except OSError:
        pass


# ---------------------------------------------------------------- the window
class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} {APP_VERSION}")
        self.settings = load_settings()
        self.text_scale = float(self.settings["text_scale_4"])
        self._size_window()
        self.messages = queue.Queue()
        self.stop_flag = threading.Event()
        self.worker = None
        self.last_pdf = None
        self.last_collections = None
        self.hide_tab_notice = bool(self.settings["hide_tab_notice"])
        self.check_serial = 0          # which connection check is the latest
        self.check_timer = None
        self.auto_title = None         # the last title filled in from the server's name
        self.server_name = ""          # the Plex server's name, once connected
        self._build()
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(100, self._pump)
        self.after(250, self._set_icon)    # CustomTkinter puts its own icon on at start-up, so this comes after

    def _size_window(self):
        """The usual size, centred on the screen (and no taller than the screen allows)."""
        w, h = round(BASE_W * self.text_scale), round(BASE_H * self.text_scale)
        h = min(h, self.winfo_screenheight() - 90)
        x = max(0, (self.winfo_screenwidth() - w) // 2)
        y = max(0, (self.winfo_screenheight() - h) // 2 - 30)
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.minsize(round(570 * self.text_scale / 1.25), round(480 * self.text_scale / 1.25))

    # ---- layout
    def _build(self):
        # The artwork stands against the right edge, the full height of the window; the app sits beside it
        art = jj.SideArt(self, about.resource_path("film strip cat 04.jpg", dev_folder="ARTWORK"))
        art.pack(side="right", fill="y")
        main = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        main.pack(side="left", fill="both", expand=True)
        jj.Bunting(main).pack(fill="x")          # the string of pennants across the top
        bar = jj.MenuBar(main)
        self.menus = []
        _add = bar.add_menu
        bar.add_menu = lambda *a: self.menus.append(_add(*a)) or self.menus[-1]
        file_menu = bar.add_menu("File", "f")
        file_menu.add_command(label="Open the Library PDF", command=self._open_pdf)
        file_menu.add_command(label="Open the Collections PDF", command=self._open_collections_pdf)
        file_menu.add_command(label="Open the PDF's folder", command=self._open_folder)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=lambda: self.after(10, self._close))
        view_menu = bar.add_menu("View", "v")
        self.scale_var = ctk.StringVar(value=str(self.text_scale))
        for label, value in TEXT_SIZES:
            view_menu.add_radiobutton(label=label, value=str(value), variable=self.scale_var,
                                      command=self._set_text_size)
        help_menu = bar.add_menu("Help", "h")
        help_menu.add_command(label="Finding your Plex token", command=self._token_help)
        help_menu.add_separator()
        help_menu.add_command(label=f"About {APP_NAME}  ☕…", command=self._about)

        self._style_menus()

        chips = ctk.CTkFrame(bar, fg_color="transparent")      # the connection light lives in the menu bar row
        chips.pack(side="right")
        self.heading = jj.Heading(main, "PLEX", "Cat-a-Log", f"your movies, all in a row  ·  v{APP_VERSION}")
        self.heading.pack(fill="x", padx=12, pady=(2, 6))
        self.server_dot, self.server_label = jj.status_chip(chips, "not connected")
        self.server_dot.configure(text_color=jj.MUTED)

        content = ctk.CTkFrame(main, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        # -- Plex connection
        _c, conn = jj.card(content, "Plex server", jj.MINT, jj.TOMATO)
        self.server_var = ctk.StringVar(value=self.settings["server"])
        self.token_var = ctk.StringVar(value=self.settings["token"])
        self.library_var = ctk.StringVar(value=self.settings["library"])
        self.remember_var = ctk.BooleanVar(value=self.settings["remember_token"])
        self.show_var = ctk.BooleanVar(value=False)

        self.server_var.trace_add("write", self._connection_edited)
        self.token_var.trace_add("write", self._connection_edited)

        row = self._row(conn, "Server address:")
        ctk.CTkEntry(row, textvariable=self.server_var).pack(side="left", fill="x", expand=True)

        row = self._row(conn, "Plex token:")
        self.token_entry = ctk.CTkEntry(row, textvariable=self.token_var, show="•",
                                        placeholder_text="Paste your Plex token here")
        self.token_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkCheckBox(row, text="Show", variable=self.show_var, width=60, command=self._toggle_token
                        ).pack(side="left")

        row = self._row(conn, "")
        ctk.CTkCheckBox(row, text="Remember token (encrypted)",
                        variable=self.remember_var, text_color=jj.MUTED,
                        font=ctk.CTkFont(size=12)).pack(side="left")
        jj.warning_button(row, "Find my token", command=self._token_help, width=140
                          ).pack(side="right")

        row = self._row(conn, "Library:")
        self.library_box = ctk.CTkComboBox(row, variable=self.library_var, values=[self.settings["library"]], width=200)
        self.library_box.pack(side="left", padx=(0, 8))
        self.find_btn = ctk.CTkButton(row, text="Find libraries", width=124, command=self._find_libraries)
        self.find_btn.pack(side="left")

        # -- Output
        _c, out = jj.card(content, "Catalog", jj.SKY, jj.PLUM)
        self.title_var = ctk.StringVar(value=self.settings["title"])
        self.folder_var = ctk.StringVar(value=self.settings["save_folder"])
        self.captions_var = ctk.BooleanVar(value=self.settings["captions"])
        row = self._row(out, "Title:", 132)       # a wider label column in this card, for "Choose Save Folder:"
        ctk.CTkEntry(row, textvariable=self.title_var).pack(side="left", fill="x", expand=True)
        row = self._row(out, "Choose Save Folder:", 132)
        ctk.CTkEntry(row, textvariable=self.folder_var).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkButton(row, text="Browse", width=80, command=self._browse).pack(side="left")
        row = self._row(out, "", 132)
        ctk.CTkCheckBox(row, text="Print the title and year under each poster",
                        variable=self.captions_var).pack(side="left")

        actions = ctk.CTkFrame(out, fg_color="transparent")
        actions.pack(anchor="e", pady=(8, 0))
        self.open_btn = ctk.CTkButton(actions, text="Open PDF Folder", width=150, height=36,
                                      command=self._open_folder)
        self.open_btn.pack(side="left", padx=(0, 6))
        self.run_btn = jj.AccentButton(actions, text="Create catalogs", width=160, command=self._start)
        self.run_btn.pack(side="left", padx=(0, 6))
        self.abort_btn = jj.AccentButton(actions, text="Abort", width=110, kind="danger", state="disabled",
                                         command=self._abort)
        self.abort_btn.pack(side="left")

        self.bar = jj.PawTrail(content)
        self.bar.pack(fill="x", padx=2, pady=(2, 8))
        self.log_box = jj.log_box(content)
        self.log_box.pack(fill="both", expand=True)
        self._log("Enter your Plex token and it will be checked automatically, then press 'Create catalog'.")
        if self.settings["token_problem"]:
            self._log("The remembered token couldn't be unlocked (it was saved by another Windows account "
                      "or PC), so please enter it again.")
        if self.token_var.get().strip():
            self._connection_edited()

    def _row(self, parent, label, label_w=98):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=2)
        ctk.CTkLabel(row, text=label, width=label_w, anchor="w").pack(side="left", padx=(0, 5))
        return row

    # ---- small helpers
    def _log(self, text):
        self.log_box.insert("end", text + "\n")
        self.log_box.see("end")

    def _set_text_size(self):
        self.text_scale = float(self.scale_var.get())
        ctk.set_widget_scaling(self.text_scale)
        self._size_window()
        self._style_menus()

    def _style_menus(self):
        for menu in self.menus:
            menu.configure(font=(jj.UI_FONT, round(10 * self.text_scale)))

    def _progress(self, fraction):
        self.bar.set(fraction)

    def _toggle_token(self):
        self.token_entry.configure(show="" if self.show_var.get() else "•")

    def _browse(self):
        path = filedialog.askdirectory(title="Choose the folder to save the PDFs in", mustexist=True,
                                       initialdir=self.folder_var.get().strip() or APP_DIR)
        if path:
            self.folder_var.set(os.path.normpath(path))

    def _open_pdf(self, automatic=False, path=None):
        """Opens the PDF in the PC's PDF viewer. Any failure is shown to the user, not swallowed."""
        path = os.path.abspath(path or self.last_pdf or self._pdf_path())
        what = "The PDF was made, but it couldn't be opened automatically." if automatic \
            else "The PDF couldn't be opened."
        try:
            if not os.path.exists(path):
                raise FileNotFoundError(f"There's no file at {path}")
            os.startfile(path)
        except Exception as exc:
            if isinstance(exc, OSError) and getattr(exc, "winerror", None) == 1155:
                reason = "Windows has no program set to open PDF files."
            elif isinstance(exc, FileNotFoundError):
                reason = str(exc)
            else:
                reason = f"{type(exc).__name__}: {exc}"
            self._log(f"{what} {reason}")
            self._show_message("Couldn't open the PDF", f"{what}\n\n{reason}\n\nThe PDF is saved at:\n{path}\n\n"
                               "You can find it with File > Open the PDF's folder.")
            return
        if automatic:
            self._log("Opening the PDF...")

    def _open_collections_pdf(self):
        self._open_pdf(path=self.last_collections or collections_file(self._pdf_path()))

    def _open_folder(self):
        path = os.path.abspath(self.last_pdf or self._pdf_path())
        try:
            if os.path.exists(path):
                subprocess.Popen(["explorer", "/select,", path])
            elif os.path.isdir(os.path.dirname(path)):
                os.startfile(os.path.dirname(path))
            else:
                raise FileNotFoundError(f"The folder {os.path.dirname(path)} doesn't exist")
        except Exception as exc:
            self._log(f"The folder couldn't be opened. {exc}")
            self._show_message("Couldn't open the folder", str(exc))

    def _show_message(self, title, text):
        """A small dark message window (the plain Windows message box is always light)."""
        win = ctk.CTkToplevel(self)
        win.title(title)
        win.geometry("520x300")
        win.transient(self)
        win.after(100, win.focus)
        ctk.CTkLabel(win, text=title, font=ctk.CTkFont(size=16, weight="bold"), text_color=jj.AMBER
                     ).pack(anchor="w", padx=20, pady=(16, 6))
        ctk.CTkLabel(win, text=text, justify="left", anchor="nw", wraplength=470
                     ).pack(fill="both", expand=True, padx=20)
        ctk.CTkButton(win, text="OK", width=100, command=win.destroy).pack(anchor="e", padx=20, pady=16)

    def _set_icon(self):
        try:
            self.iconbitmap(about.resource_path("PLEX Catalog Icon (v2).ico", dev_folder="ARTWORK"))
        except Exception:
            pass          # a missing icon is not worth stopping for

    def _about(self):
        about.show_about(
            self, app_name=APP_NAME, version=APP_VERSION, build=BUILD_DATE,
            blurb="Makes a printable PDF catalog of your Plex movie library: posters in alphabetical "
                  "order, with bookmarks and a text listing at the end, plus a second PDF of your Plex "
                  "collections.",
            art=about.resource_path("PLEX Catalog Icon (v2).png", dev_folder="ARTWORK"),
            cup=about.resource_path("cup-of-coffee.png", dev_folder="ARTWORK"),
            support_words=SUPPORT_WORDS)

    def _open_both(self, catalog, collections):
        """Opens the Collections PDF, then (after a pause) the catalog, so the catalog is the one in front.
        The pause also keeps a PDF viewer that is only starting up from losing the second file."""
        self._open_pdf(automatic=True, path=collections)
        self.after(3000, lambda: self._open_second(catalog, collections))

    def _open_second(self, catalog, collections):
        self._open_pdf(automatic=True, path=catalog)
        if not self.hide_tab_notice:
            self.after(1200, lambda: self._tabs_notice(catalog, collections))

    def _centre_over_app(self, win, width, height):
        """Sizes a pop-up window and puts it in the middle of this window (not the middle of the screen)."""
        self.update_idletasks()
        scale = ctk.ScalingTracker.get_widget_scaling(win)
        x = self.winfo_rootx() + (self.winfo_width() - round(width * scale)) // 2
        y = self.winfo_rooty() + (self.winfo_height() - round(height * scale)) // 2
        win.geometry(f"{width}x{height}+{max(0, x)}+{max(0, y)}")
        win.update()            # shown now, so its real position (title bar included) can be measured and corrected
        dx = (self.winfo_rootx() + self.winfo_width() // 2) - (win.winfo_rootx() + win.winfo_width() // 2)
        dy = (self.winfo_rooty() + self.winfo_height() // 2) - (win.winfo_rooty() + win.winfo_height() // 2)
        win.wm_geometry(f"+{max(0, win.winfo_x() + dx)}+{max(0, win.winfo_y() + dy)}")

    def _tabs_notice(self, catalog, collections):
        """Two PDFs were opened: most PDF viewers show them as tabs in one window, which can be confusing."""
        win = ctk.CTkToplevel(self)
        win.title("Two PDFs have been opened")
        self._centre_over_app(win, 540, 350)
        win.transient(self)
        win.attributes("-topmost", True)          # the PDF viewer may have just come to the front
        win.after(100, win.focus)
        ctk.CTkLabel(win, text="Two PDFs have been opened", font=ctk.CTkFont(size=16, weight="bold"),
                     text_color=jj.AMBER).pack(anchor="w", padx=20, pady=(16, 6))
        text = ("Most PDF viewers show the two documents as TABS in one window, not as separate windows. "
                "Look at the tab bar along the top of your PDF viewer to switch between them:\n\n"
                f"   {os.path.basename(catalog)}   (the one in front)\n"
                f"   {os.path.basename(collections)}\n\n"
                "If you can only see one, click the other tab.")
        ctk.CTkLabel(win, text=text, justify="left", anchor="nw", wraplength=490).pack(fill="x", padx=20)
        hide = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(win, text="Don't show this again", variable=hide, text_color=jj.MUTED,
                        font=ctk.CTkFont(size=12)).pack(anchor="w", padx=20, pady=(14, 0))

        def close():
            if hide.get():
                self.hide_tab_notice = True
                save_settings({**self._gather(), "library": self.library_var.get()})
            win.destroy()
        win.protocol("WM_DELETE_WINDOW", close)
        ctk.CTkButton(win, text="OK", width=100, command=close).pack(anchor="e", padx=20, pady=16)

    def _token_help(self):
        win = ctk.CTkToplevel(self)
        win.title("Finding your Plex token")
        win.geometry("560x330")
        win.transient(self)
        win.after(100, win.focus)
        ctk.CTkLabel(win, text="Finding your Plex token", font=ctk.CTkFont(size=16, weight="bold")
                     ).pack(anchor="w", padx=20, pady=(16, 6))
        text = ("1.  Open Plex in your browser and sign in.\n"
                "2.  Open any movie, click the  ⋯  menu and choose  Get Info.\n"
                "3.  In the window that opens, click  View XML  (bottom left).\n"
                "4.  Look at the address bar of the new tab. Near the end of the\n"
                "     address is  X-Plex-Token=  followed by letters and numbers.\n"
                "5.  Copy just that part (without the  &  or anything after it)\n"
                "     and paste it into the token box.\n\n"
                "Treat the token like a password: anyone who has it can use your\n"
                "Plex account. If it is ever shared by mistake, sign out of all\n"
                "devices in your Plex account settings to make a new one.")
        ctk.CTkLabel(win, text=text, justify="left", anchor="w").pack(fill="x", padx=20)
        ctk.CTkButton(win, text="Close", width=100, command=win.destroy).pack(anchor="e", padx=20, pady=16)

    def _gather(self):
        return {"server": self.server_var.get().strip() or DEFAULTS["server"],
                "library": self.library_var.get().strip(),
                "token": clean_token(self.token_var.get()),
                "remember_token": self.remember_var.get(),
                "title": self.title_var.get().strip() or "Plex Movie Catalog",
                "save_folder": self.folder_var.get().strip(),
                "hide_tab_notice": self.hide_tab_notice,
                "pdf_file": self._pdf_path() if self.folder_var.get().strip() else "",
                "captions": self.captions_var.get(),
                "text_scale_4": self.text_scale}

    def _library_id(self, text):
        m = re.match(r"\s*(\d+)", text)
        return m.group(1) if m else None

    # ---- finding libraries
    def _connection_edited(self, *_):
        """The token or address changed: the old result no longer applies. Check again shortly
        after the typing stops."""
        cleaned = clean_token(self.token_var.get())
        if cleaned != self.token_var.get().strip() and cleaned:
            self._log("Tidied the pasted text down to just the token.")
            self.token_var.set(cleaned)        # Tk won't re-run this trace from inside itself, so carry on
        self.check_serial += 1
        if self.check_timer:
            self.after_cancel(self.check_timer)
            self.check_timer = None
        self.server_dot.configure(text_color=jj.MUTED)
        self.server_label.configure(text="not connected")
        if not self.worker_running():
            self.find_btn.configure(state="normal")
        if self.token_var.get().strip():
            self.check_timer = self.after(800, lambda: self._find_libraries(auto=True))

    def _find_libraries(self, auto=False):
        self.check_timer = None
        cfg = self._gather()
        if not cfg["token"]:
            self._log("Paste your Plex token first.")
            self.server_dot.configure(text_color=jj.AMBER)
            self.server_label.configure(text="token needed")
            return
        self.check_serial += 1
        serial = self.check_serial
        self.find_btn.configure(state="disabled")
        self.server_dot.configure(text_color=jj.MUTED)
        self.server_label.configure(text="checking...")
        if not auto:
            self._log(f"Connecting to {cfg['server']} ...")

        def work():
            try:
                self.messages.put(("libraries", (serial, list_libraries(cfg["server"], cfg["token"]))))
            except Exception as exc:
                self.messages.put(("libraries_error", (serial, friendly_error(exc, cfg["server"]))))
        threading.Thread(target=work, daemon=True).start()

    def _name_from_server(self, name):
        """The Plex server's own name goes into the catalog's title (unless the person has typed their
        own) and into the PDF file names. Untouched title means: empty, the plain default, one this
        method made earlier (the server may have been renamed), or one from an older version of this
        app (anything like "<Name>'s PLEX Movie Catalog")."""
        if not name:
            return
        self.server_name = name
        title = f"{name} PLEX Movie Catalog"
        current_title = self.title_var.get().strip()
        plain_title = current_title in ("", DEFAULTS["title"], self.auto_title) or \
            re.fullmatch(r".+'s PLEX Movie Catalog", current_title)
        if plain_title and current_title != title:
            self.title_var.set(title)
            self._log(f"Titled the catalog after your Plex server, {name}. You can change it in the Title box.")
        self.auto_title = title

    def _pdf_path(self):
        """Where the catalog PDF goes: the chosen folder, and a file name made from the server's name."""
        return os.path.join(self.folder_var.get().strip(), catalog_file(self.server_name))

    # ---- running
    def _start(self):
        cfg = self._gather()
        cfg["library"] = self._library_id(cfg["library"])
        problems = []
        if not cfg["token"]:
            problems.append("Paste your Plex token first.")
        if not cfg["library"]:
            problems.append("Pick a library (press 'Find libraries'), or type its number.")
        if not cfg["save_folder"]:
            problems.append("Choose the folder to save the PDFs in.")
        elif not os.path.isdir(cfg["save_folder"]):
            problems.append("The save folder doesn't exist.")
        if problems:
            for p in problems:
                self._log(p)
            return
        cfg["pdf_file"] = os.path.abspath(cfg["pdf_file"])
        save_settings({**cfg, "library": self.library_var.get()})

        self.stop_flag.clear()
        self.run_btn.configure(state="disabled")
        self.abort_btn.configure(state="normal")
        self.find_btn.configure(state="disabled")
        self._progress(0)
        self.heading.set_busy(True)          # the letters start bouncing
        self._log("-" * 40)

        def work():
            made = {}                    # the PDFs written so far: "catalog" and/or "collections"
            log = lambda t: self.messages.put(("log", t))
            report = lambda d, t: self.messages.put(("progress", (d, t)))
            try:
                build_catalog(cfg, log, report, self.stop_flag.is_set)
                made["catalog"] = cfg["pdf_file"]
                try:
                    made["collections"] = build_collections(cfg, log, report, self.stop_flag.is_set)
                except NoCollections as exc:
                    log(str(exc))                # the catalog is still made
                self.messages.put(("finished", made))
            except Cancelled:
                self.messages.put(("cancelled", made))
            except Exception as exc:
                self.messages.put(("failed", friendly_error(exc, cfg["server"])))
        self.worker = threading.Thread(target=work, daemon=True)
        self.worker.start()

    def worker_running(self):
        return bool(self.worker and self.worker.is_alive())

    def _abort(self):
        self.stop_flag.set()
        self.abort_btn.configure(state="disabled")
        self._log("Aborting...")

    def _idle(self):
        self.run_btn.configure(state="normal")
        self.abort_btn.configure(state="disabled")
        self.find_btn.configure(state="normal")
        self.heading.set_busy(False)

    def _pump(self):
        """Handle messages from the background threads (Tk widgets are only touched here)."""
        try:
            while True:
                kind, data = self.messages.get_nowait()
                if kind == "log":
                    self._log(data)
                elif kind == "progress":
                    done, total = data
                    self._progress(done / total if total else 0)
                elif kind == "finished":
                    self.last_pdf = data["catalog"]
                    self.last_collections = data.get("collections")
                    self._idle()
                    self._progress(0)
                    self.heading.celebrate()          # the letters jump: it's done
                    if self.last_collections:
                        self._open_both(self.last_pdf, self.last_collections)
                    else:
                        self._open_pdf(automatic=True)
                elif kind == "cancelled":
                    self._log("Aborted. " + ("The catalog was saved, but the Collections PDF was not." if data else "No PDFs were written."))
                    self._idle()
                    self._progress(0)
                elif kind == "failed":
                    self._log("Failed: " + data)
                    self._idle()
                    self._progress(0)
                elif kind in ("libraries", "libraries_error") and data[0] != self.check_serial:
                    pass        # the token or address was edited since: this answer is out of date
                elif kind == "libraries":
                    server_name, data = data[1]
                    self._name_from_server(server_name)
                    self.find_btn.configure(state="normal" if not self.worker_running() else "disabled")
                    if data:
                        values = [f"{key}  ·  {name}" for key, name in data]
                        self.library_box.configure(values=values)
                        current = self._library_id(self.library_var.get())
                        self.library_var.set(next((v for v in values if self._library_id(v) == current), values[0]))
                        self.server_dot.configure(text_color=jj.GREEN)
                        self.server_label.configure(text="connected")
                        self._log(f"Connected. {len(data)} movie librar{'y' if len(data) == 1 else 'ies'} found.")
                    else:
                        self.server_dot.configure(text_color=jj.AMBER)
                        self.server_label.configure(text="no movie libraries")
                        self._log("Connected, but the server has no movie libraries.")
                elif kind == "libraries_error":
                    data = data[1]
                    self.find_btn.configure(state="normal" if not self.worker_running() else "disabled")
                    self.server_dot.configure(text_color=jj.RED)
                    self.server_label.configure(text="can't connect")
                    self._log(data)
        except queue.Empty:
            pass
        self.after(100, self._pump)

    def _close(self):
        self.stop_flag.set()
        save_settings({**self._gather(), "library": self.library_var.get()})
        self.destroy()


if __name__ == "__main__":
    jj.apply_theme()
    ctk.set_widget_scaling(float(load_settings()["text_scale_4"]))
    App().mainloop()
