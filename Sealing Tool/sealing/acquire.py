"""Acquisition: read the responses from a file exported from the survey platform.

This is the only module that knows about file formats (3.4.4). It returns the
column names and the raw cell values; it changes nothing.
"""
import csv
from pathlib import Path

import openpyxl


class FileProblem(ValueError):
    """The file cannot be read as a table of responses."""


def read_table(path):
    """Return (columns, rows). Each row is (row_number_in_file, [raw values])."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".xlsx":
        table = _read_xlsx(path)
    elif suffix == ".csv":
        table = _read_csv(path)
    else:
        raise FileProblem("The file must be .xlsx or .csv")
    return _tidy(table)


def _read_xlsx(path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        ws = wb.worksheets[0]
        return [(i, list(r)) for i, r in enumerate(ws.iter_rows(values_only=True), start=1)]
    finally:
        wb.close()


def _read_csv(path):
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            sample = f.read(65536)
            f.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
            except csv.Error:
                dialect = csv.excel
            return [(i, row) for i, row in enumerate(csv.reader(f, dialect), start=1)]
    except UnicodeDecodeError:
        raise FileProblem("The file is not UTF-8. Save it from Excel as 'CSV UTF-8' and try again.")


def _empty(v):
    return v is None or (isinstance(v, str) and v.strip() == "")


def _tidy(table):
    """First row is the header; fully empty rows and unnamed empty trailing columns are dropped."""
    table = [(n, r) for n, r in table if not all(_empty(v) for v in r)]
    if not table:
        raise FileProblem("The file is empty")
    header_row, header = table[0]
    width = len(header)
    while width and _empty(header[width - 1]):
        width -= 1
    if width == 0:
        raise FileProblem("The first row of the file must hold the column names")
    rows = []
    for n, r in table[1:]:
        if any(not _empty(v) for v in r[width:]):
            raise FileProblem(f"Row {n} has values in a column with no name")
        r = list(r[:width]) + [None] * (width - len(r))
        rows.append((n, r))
    return list(header[:width]), rows
