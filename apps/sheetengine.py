# -*- coding: utf-8 -*-
"""
CaretSheet 엔진 — 엑셀 합치기 · 나누기 (화면과 분리 · 테스트 가능)

  - 읽기: XLSX · XLSM (openpyxl, 수식은 계산된 값), XLS (xlrd), CSV · TSV · TXT (UTF-8 / CP949 자동)
  - 합치기: 여러 파일·시트를 한 시트로 이어 붙이기(제목 줄은 한 번만, 제목이 같은 열끼리 맞춤, 원본 이름 열)
            또는 파일·시트마다 한 시트씩 한 파일로 모으기
  - 나누기: 열 값마다(지역·거래처 등) · N줄씩 · 시트마다 → 파일 여러 개 또는 한 파일 안 시트 여러 개
  - 원본은 바꾸지 않음. 값만 옮기고(서식은 기본), 날짜·숫자는 그대로
"""
import csv
import datetime
import io
import os
import re

READ_EXT = (".xlsx", ".xlsm", ".xls", ".csv", ".tsv", ".txt")
BAD = '<>:"/\\|?*'
SHEET_BAD = '[]:*?/\\'


class Sheet:
    def __init__(self, path, name, rows):
        self.path, self.name, self.rows = path, name, rows

    @property
    def label(self):
        base = os.path.basename(self.path)
        return base if self.name in ("", None) else f"{base} · {self.name}"


# ---------------------------------------------------------------------------
# 읽기
# ---------------------------------------------------------------------------
def _decode(raw):
    for enc in ("utf-8-sig", "cp949", "utf-16"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def _num(v):
    """CSV 글자 → 숫자 (앞자리 0·전화번호·긴 번호는 글자로 둠)"""
    if not isinstance(v, str):
        return v
    t = v.strip()
    m = re.fullmatch(r"(\d{4})[-./](\d{1,2})[-./](\d{1,2})", t)
    if m:
        try:
            return datetime.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return v
    if not t or len(t) > 15 or (len(t) > 1 and t[0] == "0" and t[1] != "."):
        return v
    t2 = t.replace(",", "") if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", t) else t
    if re.fullmatch(r"-?\d+", t2):
        return int(t2)
    if re.fullmatch(r"-?\d+\.\d+", t2):
        return float(t2)
    return v


def _trim(rows):
    while rows and all(v in (None, "") for v in rows[-1]):
        rows.pop()
    w = 0
    for r in rows:
        for i in range(len(r) - 1, -1, -1):
            if r[i] not in (None, ""):
                w = max(w, i + 1)
                break
    return [list(r[:w]) + [None] * (w - len(r[:w])) for r in rows]


def read_csv(path):
    with open(path, "rb") as f:
        text = _decode(f.read())
    sample = text[:4096]
    delim = "\t" if path.lower().endswith(".tsv") or sample.count("\t") > sample.count(",") else ","
    rows = [[_num(v) for v in r] for r in csv.reader(io.StringIO(text), delimiter=delim)]
    return [Sheet(path, "", _trim(rows))]


def read_book(path, only=None):
    """[Sheet]. only: 시트 이름 목록(없으면 모두)"""
    ext = os.path.splitext(path)[1].lower()
    if ext in (".csv", ".tsv", ".txt"):
        return read_csv(path)
    out = []
    if ext == ".xls":
        import xlrd
        bk = xlrd.open_workbook(path)
        for sh in bk.sheets():
            if only and sh.name not in only:
                continue
            rows = []
            for r in range(sh.nrows):
                row = []
                for c in range(sh.ncols):
                    cell = sh.cell(r, c)
                    v = cell.value
                    if cell.ctype == xlrd.XL_CELL_DATE:
                        try:
                            v = xlrd.xldate.xldate_as_datetime(v, bk.datemode)
                        except Exception:
                            pass
                    elif cell.ctype == xlrd.XL_CELL_NUMBER and float(v).is_integer():
                        v = int(v)
                    elif cell.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
                        v = None
                    elif cell.ctype == xlrd.XL_CELL_BOOLEAN:
                        v = bool(v)
                    row.append(v)
                rows.append(row)
            out.append(Sheet(path, sh.name, _trim(rows)))
        return out
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        for ws in wb.worksheets:
            if only and ws.title not in only:
                continue
            rows = [list(r) for r in ws.iter_rows(values_only=True)]
            out.append(Sheet(path, ws.title, _trim(rows)))
    finally:
        wb.close()
    return out


def sheet_names(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".csv", ".tsv", ".txt"):
        return [""]
    if ext == ".xls":
        import xlrd
        return xlrd.open_workbook(path, on_demand=True).sheet_names()
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True)
    try:
        return list(wb.sheetnames)
    finally:
        wb.close()


def collect(paths):
    out = []
    for p in paths:
        if os.path.isdir(p):
            for root, _d, files in os.walk(p):
                for f in sorted(files):
                    if f.lower().endswith(READ_EXT) and not f.startswith("~$"):
                        out.append(os.path.join(root, f))
        elif p.lower().endswith(READ_EXT) and not os.path.basename(p).startswith("~$"):
            out.append(p)
    seen, res = set(), []
    for p in out:
        k = os.path.normcase(os.path.abspath(p))
        if k not in seen:
            seen.add(k)
            res.append(p)
    return res


# ---------------------------------------------------------------------------
# 쓰기
# ---------------------------------------------------------------------------
def safe_sheet(name, taken):
    n = "".join("_" if c in SHEET_BAD else c for c in str(name or "시트")).strip("'") or "시트"
    n = n[:31]
    base, i = n, 2
    while n.lower() in taken:
        suf = f" ({i})"
        n = base[:31 - len(suf)] + suf
        i += 1
    taken.add(n.lower())
    return n


def safe_file(name):
    return "".join("_" if c in BAD else c for c in str(name)).strip(" .")[:80] or "빈칸"


def _width(v):
    if v is None:
        return 0
    if isinstance(v, (datetime.date, datetime.datetime)):
        return 10
    s = str(v)
    return sum(2 if ord(ch) > 0x2E80 else 1 for ch in s[:60])


def write_sheet(wb, title, rows, header_rows=1):
    """write_only 통합 문서에 시트 하나 (제목 줄 굵게, 틀 고정, 필터, 열 너비)"""
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    ws = wb.create_sheet(title)
    ncol = max((len(r) for r in rows), default=0)
    widths = [0] * ncol
    for r in rows[:500]:
        for i, v in enumerate(r):
            widths[i] = max(widths[i], _width(v))
    for i, w in enumerate(widths):
        ws.column_dimensions[get_column_letter(i + 1)].width = max(6, min(50, w + 2))
    if header_rows and rows:
        ws.freeze_panes = f"A{header_rows + 1}"
        if ncol:
            ws.auto_filter.ref = f"A{header_rows}:{get_column_letter(ncol)}{max(header_rows, len(rows))}"
    bold, fill = Font(bold=True), PatternFill("solid", fgColor="EAF4EE")
    for ri, r in enumerate(rows):
        if ri < header_rows:
            cells = []
            for v in r:
                c = WriteOnlyCell(ws, value=v)
                c.font, c.fill = bold, fill
                cells.append(c)
            ws.append(cells)
        else:
            out = []
            for v in r:
                if isinstance(v, (datetime.datetime, datetime.date)):
                    c = WriteOnlyCell(ws, value=v)
                    c.number_format = "yyyy-mm-dd hh:mm" if isinstance(v, datetime.datetime) and (v.hour or v.minute) else "yyyy-mm-dd"
                    out.append(c)
                elif isinstance(v, str) and v.startswith("="):
                    out.append("'" + v)  # 원본 글자를 수식으로 바꾸지 않게
                else:
                    out.append(v)
            ws.append(out)
    return ws


def save_book(sheets, out, header_rows=1):
    """sheets: [(제목, rows)] → xlsx"""
    import openpyxl
    wb = openpyxl.Workbook(write_only=True)
    taken = set()
    for title, rows in sheets:
        write_sheet(wb, safe_sheet(title, taken), rows, header_rows)
    if not sheets:
        wb.create_sheet("시트1")
    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    wb.save(out)
    return out


def save_csv(rows, out):
    with open(out, "w", newline="", encoding="utf-8-sig") as f:  # BOM: 엑셀에서 한글이 안 깨지게
        w = csv.writer(f)
        for r in rows:
            w.writerow(["" if v is None else (v.strftime("%Y-%m-%d") if isinstance(v, datetime.date) and not isinstance(v, datetime.datetime) or
                                             (isinstance(v, datetime.datetime) and not (v.hour or v.minute)) else v) for v in r])
    return out


def unique(path):
    base, ext = os.path.splitext(path)
    cand, i = path, 2
    while os.path.exists(cand):
        cand = f"{base} ({i}){ext}"
        i += 1
    return cand


# ---------------------------------------------------------------------------
# 합치기
# ---------------------------------------------------------------------------
def _key(v):
    return re.sub(r"\s+", "", str(v)).lower() if v not in (None, "") else ""


def merge_rows(sheets, header_rows=1, add_source=True, match_headers=True):
    """여러 Sheet → 한 표. 반환 (rows, 정보 dict)"""
    if not sheets:
        return [], {"rows": 0, "cols": 0, "sources": 0, "new_cols": []}
    h = max(0, int(header_rows))
    info = {"sources": len(sheets), "new_cols": [], "skipped": 0}
    if h == 0 or not match_headers:
        width = max((len(s.rows[0]) if s.rows else 0) for s in sheets)
        head = [list(sheets[0].rows[i]) + [None] * (width - len(sheets[0].rows[i])) for i in range(min(h, len(sheets[0].rows)))]
        body = []
        for s in sheets:
            for r in s.rows[h:]:
                body.append(([s.label] if add_source else []) + list(r) + [None] * (width - len(r)))
        if add_source:
            head = [(["원본"] if i == h - 1 else [None]) + r for i, r in enumerate(head)]
        rows = head + body
        info.update(rows=len(body), cols=width + (1 if add_source else 0))
        return rows, info
    # 제목(마지막 제목 줄) 이름으로 열을 맞춘다
    cols, col_idx = [], {}
    first = sheets[0]
    top = [list(r) for r in first.rows[:h - 1]]
    for s in sheets:
        hdr = s.rows[h - 1] if len(s.rows) >= h else []
        for i, v in enumerate(hdr):
            k = _key(v) or f"#{i}"
            if k not in col_idx:
                col_idx[k] = len(cols)
                cols.append(v if v not in (None, "") else f"열{i + 1}")
                if s is not first:
                    info["new_cols"].append(str(cols[-1]))
    body = []
    for s in sheets:
        hdr = s.rows[h - 1] if len(s.rows) >= h else []
        mp = [col_idx[_key(v) or f"#{i}"] for i, v in enumerate(hdr)]
        for r in s.rows[h:]:
            if all(v in (None, "") for v in r):
                info["skipped"] += 1
                continue
            row = [None] * len(cols)
            for i, v in enumerate(r):
                if i < len(mp):
                    row[mp[i]] = v
                else:
                    cols.append(f"열{len(cols) + 1}")
                    for b in body:
                        b.append(None)
                    row.append(v)
                    mp.append(len(cols) - 1)
            body.append(([s.label] if add_source else []) + row)
    head = [(["원본"] if add_source else []) + cols]
    if top:
        head = [([None] if add_source else []) + t + [None] * (len(cols) - len(t)) for t in top] + head
    info.update(rows=len(body), cols=len(cols) + (1 if add_source else 0))
    return head + body, info


def merge(sheets, out, mode="one", header_rows=1, add_source=True, match_headers=True):
    """mode: one(한 시트로 이어 붙이기) | each(파일·시트마다 한 시트씩)"""
    if out.lower().endswith(".csv"):
        rows, info = merge_rows(sheets, header_rows, add_source, match_headers)
        save_csv(rows, out)
        return out, info
    if mode == "each":
        items = []
        for s in sheets:
            base = os.path.splitext(os.path.basename(s.path))[0]
            items.append((base if not s.name else (base if len(sheets) == len({x.path for x in sheets}) else f"{base}_{s.name}"), s.rows))
        save_book(items, out, header_rows)
        return out, {"sheets": len(items), "rows": sum(max(0, len(s.rows) - header_rows) for s in sheets)}
    rows, info = merge_rows(sheets, header_rows, add_source, match_headers)
    save_book([("합친 결과", rows)], out, header_rows)
    return out, info


# ---------------------------------------------------------------------------
# 나누기
# ---------------------------------------------------------------------------
def groups_by_column(sheet, col, header_rows=1):
    """{값: [행...]} (나온 순서대로)"""
    g = {}
    for r in sheet.rows[header_rows:]:
        if all(v in (None, "") for v in r):
            continue
        v = r[col] if col < len(r) else None
        if isinstance(v, datetime.datetime):
            k = v.strftime("%Y-%m-%d")
        elif isinstance(v, float) and v.is_integer():
            k = str(int(v))
        else:
            k = "(빈칸)" if v in (None, "") else str(v).strip()
        g.setdefault(k, []).append(r)
    return g


def groups_by_count(sheet, n, header_rows=1):
    body = [r for r in sheet.rows[header_rows:] if not all(v in (None, "") for v in r)]
    n = max(1, int(n))
    g = {}
    for i in range(0, len(body), n):
        g[f"{i + 1}-{min(i + n, len(body))}"] = body[i:i + n]
    return g


def split(sheet, groups, out_dir, base, target="files", fmt="xlsx", header_rows=1):
    """groups: {이름: rows} → target: files(파일 여러 개) | sheets(한 파일 안 시트). 반환 [만든 파일]"""
    head = sheet.rows[:header_rows]
    os.makedirs(out_dir, exist_ok=True)
    made = []
    if target == "sheets":
        out = unique(os.path.join(out_dir, safe_file(base) + "_나눔.xlsx"))
        save_book([(k, head + v) for k, v in groups.items()], out, header_rows)
        return [out]
    for k, v in groups.items():
        name = safe_file(f"{base}_{k}")
        if fmt == "csv":
            made.append(save_csv(head + v, unique(os.path.join(out_dir, name + ".csv"))))
        else:
            made.append(save_book([(k, head + v)], unique(os.path.join(out_dir, name + ".xlsx")), header_rows))
    return made


def split_sheets(path, out_dir, fmt="xlsx", header_rows=1):
    """시트마다 파일로"""
    base = os.path.splitext(os.path.basename(path))[0]
    os.makedirs(out_dir, exist_ok=True)
    made = []
    for s in read_book(path):
        name = safe_file(f"{base}_{s.name}")
        if fmt == "csv":
            made.append(save_csv(s.rows, unique(os.path.join(out_dir, name + ".csv"))))
        else:
            made.append(save_book([(s.name, s.rows)], unique(os.path.join(out_dir, name + ".xlsx")), header_rows))
    return made


def cell_text(v):
    if v is None:
        return ""
    if isinstance(v, datetime.datetime):
        return v.strftime("%Y-%m-%d %H:%M") if (v.hour or v.minute) else v.strftime("%Y-%m-%d")
    if isinstance(v, datetime.date):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, float):
        return f"{v:,.2f}".rstrip("0").rstrip(".") if not v.is_integer() else f"{int(v):,}"
    if isinstance(v, int) and not isinstance(v, bool):
        return f"{v:,}" if abs(v) >= 10000 else str(v)
    return str(v)
