"""A small synthetic copy of the IVASS listings, used until real pages are saved in tests/fixtures.

Numbers, dates and titles are those of real acts checked on 2026-12-22 where known; the HTML
markup is invented (generic), so these pages test the pipeline logic, not the real markup.
"""
from __future__ import annotations

from notice_site import notice_pages

BASE = "https://www.ivass.it"
REG_LIST = "/normativa/nazionale/secondaria-ivass/regolamenti/index.html"
PROVV_LIST = "/normativa/nazionale/secondaria-ivass/normativi-provv/index.html"

REGS = [  # (authority, number, year, date text, title)
    ("IVASS", 59, 2026, "22 settembre 2026", "Regolamento relativo al modello di relazione in tema di repressione delle frodi"),
    ("IVASS", 56, 2025, "25 marzo 2025", "Regolamento concernente la disciplina del certificato di assicurazione e del modulo di denuncia di sinistro"),
    ("IVASS", 53, 2022, "30 agosto 2022", "Regolamento in materia di utilizzo di incaricati esterni per l'attività di mistery shopping"),
    ("IVASS", 38, 2018, "3 luglio 2018", "Regolamento recante disposizioni in materia di sistema di governo societario"),
    ("IVASS", 36, 2017, "28 febbraio 2017", "Regolamento concernente le raccolte di dati e informazioni da trasmettere all'IVASS"),
    ("IVASS", 7, 2014, "2 dicembre 2014", "Regolamento concernente i termini e le unità organizzative responsabili dei procedimenti amministrativi"),
    ("ISVAP", 11, 2008, "3 gennaio 2008", "Regolamento concernente la disciplina dell'attività peritale"),
    ("ISVAP", 10, 2008, "2 gennaio 2008", "Regolamento concernente le procedure di accesso all'attività assicurativa e l'albo delle imprese di assicurazione"),
    ("ISVAP", 7, 2007, "13 luglio 2007", "Regolamento concernente gli schemi per il bilancio delle imprese di assicurazione che sono tenute all'adozione dei principi contabili internazionali"),
    ("ISVAP", 5, 2006, "16 ottobre 2006", "Regolamento concernente la disciplina dell'attività di intermediazione assicurativa e riassicurativa"),
    ("ISVAP", 3, 2006, "23 maggio 2006", "Regolamento concernente il funzionamento del Centro di informazione italiano"),
]
PROVVS = [  # (number, year, date text, description)
    (179, 2026, "11 dicembre 2026", "Fissazione dell'aliquota per il calcolo degli oneri di gestione da dedursi dai premi assicurativi incassati nell'esercizio 2027"),
    (176, 2026, "24 novembre 2026", "Modifiche al Regolamento IVASS n. 7/2014 concernente i procedimenti amministrativi dell'IVASS"),
    (175, 2026, "29 settembre 2026", "Modifiche e integrazioni al Regolamento IVASS n. 36 del 28 febbraio 2017, già modificato dai Provvedimenti n. 135/2023 e n. 150/2024, sui flussi di dati delle polizze catastrofali e della responsabilità sanitaria"),
    (142, 2024, "17 aprile 2024", "Modifiche al Regolamento IVASS n. 38 del 3 luglio 2018 in materia di sistema di governo societario"),
    (1111, 1999, "5 febbraio 1999", "Individuazione dei soggetti tenuti alla redazione del bilancio consolidato, a fini di vigilanza, "
                                    "ai sensi del decreto legislativo 26 maggio 1997, n. 173 (abrogato dal Regolamento n. 7/2007)"),
]


def reg_path(auth, number, year):
    return f"/normativa/nazionale/secondaria-ivass/regolamenti/{year}/n{number}/index.html"


def provv_path(number, year):
    return f"/normativa/nazionale/secondaria-ivass/normativi-provv/{year}/provv-{number}/index.html"


def _page(items, page, per_page, last_page):
    rows = "".join(items[(page - 1) * per_page: page * per_page])
    pager = "".join(f'<a href="?page={p}">{p}</a>' for p in range(1, last_page + 1))
    side = '<aside><a href="/normativa/ricerca/?anno=2018">2018</a></aside>'
    return f"<html><body><header><a href='/'>IVASS</a></header><main><ol>{rows}</ol><nav>{pager}</nav></main>{side}</body></html>"


def reg_items(regs=REGS):
    return [f'<li><h3><a href="{reg_path(a, n, y)}">Regolamento n. {n} {"ISVAP" if a == "ISVAP" else "IVASS"} del {d}</a></h3>'
            f'<p>{title}</p><p>data: {d}</p></li>' for a, n, y, d, title in regs]


def provv_items(provvs=PROVVS):
    return [f'<li><a href="{provv_path(n, y)}">Provvedimento {"IVASS" if y >= 2013 else "ISVAP"} n. {n} del {d}</a>'
            f'<p>{desc}</p><p>data: {d}</p></li>' for n, y, d, desc in provvs]


def reg_detail(auth, number, year, d, title, consolidated=None):
    folder = reg_path(auth, number, year).rsplit("/", 1)[0]
    cons = (f'<li><a href="{folder}/consolidato.pdf">Regolamento n. {number} - Testo consolidato '
            f'(modificato e integrato dai Provvedimenti IVASS n. {consolidated})</a></li>') if consolidated else ""
    return (f"<html><body><main><h1>Regolamento n. {number} {auth} del {d}</h1><p>{title}</p>"
            f"<p>Pubblicato nella G.U. n. 168 del 21 luglio {year}</p><p>Ultimo aggiornamento: 22 novembre 2024</p>"
            f'<ul><li><a href="{folder}/regolamento.pdf">Regolamento n. {number} {auth}</a></li>{cons}'
            f'<li><a href="{folder}/relazione.pdf">Relazione al Regolamento</a></li>'
            f'<li><a href="{folder}/allegato1.xlsx">Allegato 1</a></li></ul>'
            f'<a href="/footer/note-legali.pdf">Note legali</a></main></body></html>')


def provv_detail(number, year, d, desc):
    folder = provv_path(number, year).rsplit("/", 1)[0]
    return (f"<html><body><main><h1>Provvedimento IVASS n. {number} del {d}</h1><p>{desc}</p>"
            f'<ul><li><a href="{folder}/provvedimento.pdf">Provvedimento n. {number}</a></li></ul>'
            f'<a href="/footer/Social_media_policy_IVASS_it.pdf">Social media policy</a></main></body></html>')


def build_site(regs=REGS, provvs=PROVVS, per_page=6):
    pages = {}
    ri, pi = reg_items(regs), provv_items(provvs)
    rl = max(1, -(-len(ri) // per_page))
    pl = max(1, -(-len(pi) // per_page))
    for p in range(1, rl + 1):
        pages[REG_LIST if p == 1 else f"{REG_LIST}?page={p}"] = _page(ri, p, per_page, rl)
    for p in range(1, pl + 1):
        pages[PROVV_LIST if p == 1 else f"{PROVV_LIST}?page={p}"] = _page(pi, p, per_page, pl)
    for a, n, y, d, title in regs:
        pages[reg_path(a, n, y)] = reg_detail(a, n, y, d, title, "n. 97/2020, n. 131/2023 e n. 142/2024" if (a, n) == ("IVASS", 38) else None)
    for n, y, d, desc in provvs:
        pages[provv_path(n, y)] = provv_detail(n, y, d, desc)
    pages.update(notice_pages())
    return pages


class FakeFetcher:
    """Serves the synthetic pages; counts requests like the real Fetcher."""

    def __init__(self, pages):
        self.pages = pages
        self.requests = 0
        self.base_url = BASE

    def url(self, path_or_url):
        return path_or_url if path_or_url.startswith("http") else BASE + path_or_url

    def get(self, path_or_url, use_cache=True):
        path = path_or_url.replace(BASE, "")
        self.requests += 1
        if path not in self.pages:
            raise KeyError(f"no synthetic page for {path}")
        return self.pages[path]


class PdfFakeFetcher(FakeFetcher):
    """Also serves the PDFs: every document is the real Provvedimento ISVAP n. 844/1998 (tests/fixtures/pdf)."""

    def __init__(self, pages, pdf_bytes, fail=(), cache=None):
        super().__init__(pages)
        self.pdf_bytes = pdf_bytes
        self.fail = set(fail)
        self.cache = cache if cache is not None else {}
        self.pdf_requests = []

    def get_bytes(self, path_or_url, use_cache=True, cache_only=False):
        url = self.url(path_or_url)
        if use_cache and url in self.cache:
            return self.cache[url]
        if cache_only:
            raise FileNotFoundError(url)
        self.requests += 1
        self.pdf_requests.append(url)
        if url in self.fail:
            raise OSError(f"simulated failure for {url}")
        self.cache[url] = self.pdf_bytes
        return self.pdf_bytes
