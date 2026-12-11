"""PDF-рендер протоколов — порт RoketBot/pdf_render.py (issue #15).

A4 portrait, margins 10/10/10/15 мм (форма «Протокол» из DashBoard_New
Temperature_Measure/Report.py create_protocol в редакции RoketBot):
- шрифты с кириллицей (DejaVu из backend/fonts, фолбэк — системные каталоги);
- QR-код замера через qrcode (аналог generate_qr_code);
- таблица: заголовок + Макс/Мин (нормы) + 6 строк статистики + данные,
  подсветка брака #FFFACD / #FF9933;
- график ТЧХ через matplotlib (Agg) вставляется после таблицы;
- футер «Страница N» / «Исполнитель ...».
"""

from __future__ import annotations

import logging
import os
import tempfile
import time
from pathlib import Path

import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

log = logging.getLogger("dashboard.pdf_render")

# Цвета DashBoard_New/RoketBot
_HDR_BG = colors.HexColor("#DDDDDD")
_NORM_BG = colors.HexColor("#E8E8E8")
_STAT_BG = colors.HexColor("#F5F5F5")
_ROW_BAD = colors.HexColor("#FFFACD")
_BAD_ORANGE = colors.HexColor("#FF9933")

FONT: str | None = None
FONT_BOLD: str | None = None

_FONT_CANDIDATES = (
    ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
    ("DejaVuSans.ttf", "DejaVuSans.ttf"),
    ("LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf"),
    ("arial.ttf", "arialbd.ttf"),
)

_REPO_FONTS_DIR = Path(__file__).resolve().parents[2] / "fonts"  # backend/fonts
_SYSTEM_FONT_DIRS = (
    "/usr/share/fonts/truetype/dejavu",
    "/usr/share/fonts/dejavu",
    "/Library/Fonts",
    "C:/Windows/Fonts",
)


def _font_dirs() -> list[str]:
    return [_REPO_FONTS_DIR.as_posix(), * _SYSTEM_FONT_DIRS]


def register_fonts() -> tuple[str, str]:
    """Найти и зарегистрировать шрифт с кириллицей → (regular, bold)."""
    global FONT, FONT_BOLD
    if FONT is not None:
        return FONT, FONT_BOLD
    for regular, bold in _FONT_CANDIDATES:
        reg_path = bold_path = None
        for d in _font_dirs():
            r, b = os.path.join(d, regular), os.path.join(d, bold)
            if os.path.isfile(r) and reg_path is None:
                reg_path = r
            if os.path.isfile(b) and bold_path is None:
                bold_path = b
        if reg_path:
            pdfmetrics.registerFont(TTFont("DWSans", reg_path))
            FONT = "DWSans"
            if bold_path:
                pdfmetrics.registerFont(TTFont("DWSans-Bold", bold_path))
                FONT_BOLD = "DWSans-Bold"
            else:
                FONT_BOLD = FONT
            return FONT, FONT_BOLD
    FONT, FONT_BOLD = "Helvetica", "Helvetica-Bold"
    return FONT, FONT_BOLD


def _styles(font: str, bold: str) -> dict[str, ParagraphStyle]:
    return {
        "title": ParagraphStyle(
            "DWTitle", fontName=bold, fontSize=12, leading=14, alignment=1, spaceAfter=5 * mm
        ),
        "head": ParagraphStyle("DWHead", fontName=bold, fontSize=6, leading=7, alignment=1, wordWrap="CJK"),
        "cell": ParagraphStyle("DWCell", fontName=font, fontSize=8, leading=9),
        "cell_b": ParagraphStyle("DWCellB", fontName=bold, fontSize=8, leading=9),
        "prop": ParagraphStyle("DWProp", fontName=font, fontSize=9.5, leading=11.5),
    }


def qr_image(value: int | str):
    """QR-код значения как PNG-буфер (аналог generate_qr_code / _qr_image RoketBot)."""
    qr = qrcode.make(str(value))
    buf = _io_buffer()
    qr.save(buf, format="PNG")
    buf.seek(0)
    return buf


def _io_buffer():
    import io

    return io.BytesIO()


def make_filename(prefix: str, key: str) -> str:
    """protocols/<prefix>_<key>_<YYYYmmdd_HHMMSS>.pdf в backend/data/protocols."""
    safe = "".join(c for c in str(key) if c.isalnum() or c in "-._")[:60] or "x"
    directory = Path(__file__).resolve().parents[2] / "data" / "protocols"
    directory.mkdir(parents=True, exist_ok=True)
    return str(directory / f"{prefix}_{safe}_{time.strftime('%Y%m%d_%H%M%S')}.pdf")


def _fmt(value, rnd: int | None = None) -> str:
    if value is None or value == "":
        return "-"
    try:
        f = float(value)
    except (TypeError, ValueError):
        return str(value)
    if f != f:  # NaN
        return "-"
    if rnd is not None:
        return f"{f:.{rnd}f}"
    return f"{f:g}"


def _spec(label: str, value) -> str:
    if value is None or value == "":
        return ""
    try:
        return f"<b>{label}:</b> {float(value):.2f}"
    except (TypeError, ValueError):
        return ""


def _header_content_table(view: dict, font: str) -> Table:
    """Шапка-реквизиты (порт _header_content_table RoketBot / format_header_content DashBoard_New)."""
    rows: list[tuple[str, str]] = [
        ("Протокол измерений резонаторов", _spc_text(view)),
        ("Дата выполнения", view.get("DateStr") or ""),
        ("MCK", view.get("MSK") or ""),
        ("Номинал", f"{view.get('Nominal', '')} МГц" if view.get("Nominal") else ""),
        ("Позиции", view.get("Position_str") or ""),
        ("Температурный профиль", _profile_string(view)),
        ("Тип ТЧХ", view.get("TCH_Type") or ""),
        ("Коррекция", _correction_string(view)),
        ("Файл", view.get("FileName") or ""),
        ("Режим измерений", _load_type_string(view)),
        ("Установка", view.get("Machine_Type") or "-"),
        ("Серийный номер", f"N{view.get('Machine_Serial')}" if view.get("Machine_Serial") else "-"),
        ("", _poverka_string(view)),
    ]
    data = [[Paragraph(label, ParagraphStyle("l", fontName=font, fontSize=10, leading=12)), value]
            for label, value in rows]
    t = Table(data, colWidths=[250, None])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), font),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("LEADING", (0, 0), (-1, -1), 12),
                ("ALIGN", (0, 0), (0, -1), "LEFT"),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("SPAN", (0, len(rows) - 1), (1, len(rows) - 1)),
                ("LINEBELOW", (0, len(rows) - 1), (-1, len(rows) - 1), 0.5, colors.lightgrey),
            ]
        )
    )
    return t


def _spc_text(view: dict) -> str:
    prefix = ""
    if view.get("PMI") == 1:
        prefix = "ПМИ "
    elif view.get("PMI") == 2:
        prefix = "SMD "
    return f"{prefix}{view.get('Spc_Text') or ''}"


def _profile_string(view: dict) -> str:
    profile = view.get("Profile") or ""
    temp = view.get("Temp") or ""
    if not profile and not temp:
        return ""
    return f"{profile} ({temp})"


def _correction_string(view: dict) -> str:
    parts = []
    if view.get("F_correction"):
        parts.append("Точность настройки")
    if view.get("TCH_correction"):
        parts.append("ТЧХ")
    return ", ".join(parts) if parts else "Нет"


def _load_type_string(view: dict) -> str:
    load_type = (view.get("LoadType") or "SERIES").strip()
    virtual = view.get("Virtual")
    if virtual == 1:
        return "EQREACT(по формуле)"
    if load_type != "SERIES":
        extra = f", Нагрузочная емкость {view.get('LoadValue')} пФ" if view.get("LoadValue") else ""
        return f"{load_type}{extra}"
    return "SERIES"


def _poverka_string(view: dict) -> str:
    date = view.get("Poverka_Date") or ""
    if not date:
        return ""
    kind = "поверки" if view.get("Poverka") == 1 else "калибровка"
    return f"Дата {kind}: {date}".rjust(40)


def _highlight_styles(columns: list[str], rows: list[list], bad_params: list[set], data_offset: int) -> list:
    """Подсветка брака: строка #FFFACD, бракованные ячейки #FF9933 (порт RoketBot)."""
    style: list = []
    idx = {c: i for i, c in enumerate(columns)}
    pos_i, num_i, stat_i = idx.get("Positions", 0), idx.get("Numbers", 1), idx.get("Status")
    for r_i, bad in enumerate(bad_params):
        row_idx = data_offset + r_i
        if "Брак" in rows[r_i] or bad:
            style.append(("BACKGROUND", (0, row_idx), (-1, row_idx), _ROW_BAD))
        for param in bad or ():
            col = idx.get(param)
            if col is not None:
                style.append(("BACKGROUND", (col, row_idx), (col, row_idx), _BAD_ORANGE))
        if stat_i is not None and rows[r_i][stat_i] == "Брак":
            for col in (pos_i, num_i, stat_i):
                style.append(("BACKGROUND", (col, row_idx), (col, row_idx), _BAD_ORANGE))
    return style


def tchx_chart_png(series: list[dict], title: str = "", x_label: str = "T, °C", y_label: str = "F, ppm") -> str:
    """График ТЧХ → PNG (порт tchx_chart_png RoketBot; matplotlib Agg)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(11, 7), dpi=150)
    for s in series:
        xs = [p[0] for p in s.get("points", [])]
        ys = [p[1] for p in s.get("points", [])]
        if not xs:
            continue
        ax.plot(xs, ys, linewidth=1.2, label=s.get("label") or "")
    ax.grid(True, alpha=0.3)
    ax.set_xlabel(x_label)
    ax.set_ylabel(y_label)
    if title:
        ax.set_title(title)
    if 1 < len(series) <= 12:
        ax.legend(fontsize=8)
    fd, path = tempfile.mkstemp(prefix="dw_tchx_", suffix=".png")
    plt.savefig(path, format="png")
    plt.close(fig)
    os.close(fd)
    return path


def protocol_pdf(data: dict, out_path: str, chart_path: str | None = None) -> str:
    """Полная форма «Протокол» (порт protocol_pdf RoketBot 1:1).

    data: {view, table: {columns, rows, headers, round_map, bad_params, stats}, protokol_id}
    """
    font, bold = register_fonts()
    styles = _styles(font, bold)
    view = data.get("view", {})
    table = data.get("table", {})
    columns: list[str] = table.get("columns", [])
    rows: list[list] = table.get("rows", [])
    headers: dict = table.get("headers", {})
    round_map: dict = table.get("round_map", {})
    bad_params: list[set] = table.get("bad_params", [])
    stats: dict = table.get("stats", {})

    doc = SimpleDocTemplate(
        out_path,
        pagesize=A4,
        leftMargin=10 * mm,
        rightMargin=10 * mm,
        topMargin=10 * mm,
        bottomMargin=15 * mm,
        title=view.get("Spc_Text") or "Протокол",
    )
    elements: list = []

    # Шапка + QR (справа)
    qr_pid = data.get("protokol_id") or view.get("Measure_ID")
    qr_buf = qr_image(qr_pid) if qr_pid is not None else None
    header_table = _header_content_table(view, font)
    if qr_buf is not None:
        qr_img = Image(qr_buf, width=16 * mm, height=16 * mm)
        top = Table(
            [[header_table, qr_img], [Paragraph(f"ID замера: {qr_pid}", styles["prop"]), ""]],
            colWidths=[doc.width * 0.93, doc.width * 0.07],
        )
        top.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (1, 0), (1, -1), "RIGHT")]))
        elements.append(top)
    else:
        elements.append(header_table)
    elements.append(Spacer(1, 5 * mm))
    elements.append(
        Paragraph(
            f"Протокол измерений {view.get('Protokol_Type') or ''} № {data.get('protokol_n') or qr_pid or ''}".strip(),
            styles["title"],
        )
    )

    if columns and rows:
        head_style, stat_label_style, stat_data_style = (
            styles["head"],
            styles["cell_b"],
            styles["cell"],
        )
        header_row = [Paragraph(str(headers.get(c, c)), head_style) for c in columns]
        max_row = [Paragraph(_spec("Макс", _norm_of(table, c, "max")), head_style) for c in columns]
        min_row = [Paragraph(_spec("Мин", _norm_of(table, c, "min")), head_style) for c in columns]
        table_data: list = [header_row, max_row, min_row]
        for metric in ("Брак", "Годные", "Макс", "Мин", "Среднее", "СтОткл"):
            stat = [Paragraph(metric, stat_label_style)]
            for c in columns:
                if c in ("Positions", "Numbers"):
                    stat.append(Paragraph("-" if c == "Numbers" else "", stat_data_style))
                    continue
                if c == "Status":
                    v = stats.get("total", {}).get(metric)
                    stat.append(Paragraph(f"{int(v)}" if v is not None else "-", stat_data_style))
                    continue
                cell = stats.get("by_param", {}).get(c, {}).get(metric)
                if cell is None:
                    stat.append(Paragraph("-", stat_data_style))
                elif isinstance(cell, float) and metric in ("Макс", "Мин", "Среднее", "СтОткл"):
                    stat.append(Paragraph(_fmt(cell, round_map.get(c, 2)), stat_data_style))
                else:
                    stat.append(Paragraph(f"{int(cell)}", stat_data_style))
            table_data.append(stat)
        data_rows = [
            [
                Paragraph(str(v) if not isinstance(v, float) else _fmt(v, round_map.get(c)), styles["cell"])
                for c, v in zip(columns, r, strict=False)
            ]
            for r in rows
        ]
        table_data += data_rows

        num_cols = len(columns)
        main = Table(table_data, colWidths=[doc.width / num_cols] * num_cols, repeatRows=9)
        style: list = [
            ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
            ("FONTNAME", (0, 0), (-1, -1), font),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BACKGROUND", (0, 0), (-1, 0), _HDR_BG),
            ("BACKGROUND", (0, 1), (-1, 2), _NORM_BG),
            ("BACKGROUND", (0, 3), (-1, 8), _STAT_BG),
            ("FONTSIZE", (0, 0), (-1, 0), 6),
            ("FONTSIZE", (0, 1), (-1, 2), 6),
            ("FONTSIZE", (0, 3), (-1, 8), 6),
            ("FONTSIZE", (0, 9), (-1, -1), 9),
            ("LEADING", (0, 0), (-1, -1), 9),
            ("LEFTPADDING", (0, 0), (-1, -1), 2),
            ("RIGHTPADDING", (0, 0), (-1, -1), 2),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ]
        for col_idx, col in enumerate(columns):
            if col not in ("Positions", "Numbers", "Status") and _norm_of(table, col, "max") is None and _norm_of(table, col, "min") is None:
                style.append(("SPAN", (col_idx, 0), (col_idx, 2)))
        style += _highlight_styles(columns, rows, bad_params, data_offset=9)
        main.setStyle(TableStyle(style))
        elements.append(main)

    if chart_path:
        elements.append(Spacer(1, 6 * mm))
        try:
            img = Image(chart_path, width=doc.width, height=doc.width * 7 / 11)
            img.hAlign = "CENTER"
            elements.append(img)
        except Exception as exc:  # noqa: BLE001 — график не должен ронять протокол
            log.warning("Не удалось вставить график ТЧХ: %s", exc)

    def add_footer(canvas, doc_) -> None:
        canvas.saveState()
        canvas.setFont(font, 8)
        canvas.drawString(doc_.width - 20 * mm, 10 * mm, f"Страница {canvas.getPageNumber()}")
        canvas.drawString(doc_.width - 170 * mm, 10 * mm, f"Исполнитель   {view.get('Operator') or ''}")
        canvas.restoreState()

    doc.build(elements, onFirstPage=add_footer, onLaterPages=add_footer)
    return out_path


def _norm_of(table: dict, param: str, kind: str) -> float | None:
    spc_map = table.get("spc_map", {})
    item = spc_map.get(param)
    if not item:
        return None
    return item.get(kind)
