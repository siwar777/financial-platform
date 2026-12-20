"""CSV parsing and row-level quality checks for bank statement imports.

Pure functions with no database access. Everything that needs the database
(duplicates against existing data, chronological order) is done in the router.
"""
import csv
import io
from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

REQUIRED_COLUMNS = ("date_operation", "libelle", "montant_tnd")
OPTIONAL_COLUMNS = (
    "heure_operation",
    "date_valeur",
    "reference_bancaire",
    "contrepartie",
    "mode_paiement",
    "categorie",
)
KNOWN_COLUMNS = REQUIRED_COLUMNS + OPTIONAL_COLUMNS

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 20_000
MAX_ABS_AMOUNT = Decimal("100000000")
MAX_LENGTHS = {
    "libelle": 300,
    "reference_bancaire": 100,
    "contrepartie": 200,
    "mode_paiement": 100,
    "categorie": 100,
}
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y")
TIME_FORMATS = ("%H:%M:%S", "%H:%M")


class ImportFormatError(Exception):
    """The whole file is unusable (empty, too big, missing columns...)."""


@dataclass
class ParsedRow:
    line: int
    raw: dict
    data: dict = field(default_factory=dict)
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)


def decode_content(content: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return content.decode("latin-1")


def detect_delimiter(text: str) -> str:
    first_line = text.splitlines()[0] if text.strip() else ""
    counts = {d: first_line.count(d) for d in (",", ";", "\t")}
    best = max(counts, key=counts.get)
    return best if counts[best] > 0 else ","


def normalize_header(name: str) -> str:
    return name.strip().lower().replace(" ", "_")


def parse_amount(value: str) -> Decimal:
    """Accepts 1234.5, 1234,5, 1 234,500, 1.234,50 and 1,234.50."""
    s = value.strip().replace("\u00a0", "").replace(" ", "")
    if not s:
        raise ValueError("amount is missing")
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):  # 1.234,50
            s = s.replace(".", "").replace(",", ".")
        else:  # 1,234.50
            s = s.replace(",", "")
    elif "," in s:  # decimal comma (1234,500)
        s = s.replace(",", ".")
    try:
        amount = Decimal(s)
    except InvalidOperation:
        raise ValueError(f"'{value}' is not a valid amount")
    if not amount.is_finite() or abs(amount) > MAX_ABS_AMOUNT:
        raise ValueError(f"'{value}' is not an acceptable amount")
    return amount.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def parse_date(value: str) -> date:
    s = value.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"'{value}' is not a valid date (use YYYY-MM-DD or DD/MM/YYYY)")


def parse_time(value: str) -> time:
    s = value.strip()
    for fmt in TIME_FORMATS:
        try:
            return datetime.strptime(s, fmt).time()
        except ValueError:
            continue
    raise ValueError(f"'{value}' is not a valid time (use HH:MM or HH:MM:SS)")


def validate_row(row: ParsedRow, today: date) -> None:
    raw, data = row.raw, {}

    try:
        data["date_operation"] = parse_date(raw.get("date_operation", ""))
        if data["date_operation"] > today:
            row.errors.append("date is in the future")
    except ValueError as exc:
        row.errors.append(str(exc))

    for name, parser in (("heure_operation", parse_time), ("date_valeur", parse_date)):
        value = raw.get(name, "")
        if value:
            try:
                data[name] = parser(value)
            except ValueError as exc:
                row.errors.append(f"{name}: {exc}")

    try:
        amount = parse_amount(raw.get("montant_tnd", ""))
        if amount == 0:
            row.errors.append("amount is zero")
        data["montant"] = amount
    except ValueError as exc:
        row.errors.append(str(exc))

    if not raw.get("libelle", ""):
        row.errors.append("libelle is empty")

    for name, limit in MAX_LENGTHS.items():
        value = raw.get(name, "")
        if len(value) > limit:
            row.errors.append(f"{name} is longer than {limit} characters")
        data[name] = value or None

    row.data = data


def flag_file_duplicates(rows: list) -> None:
    first_seen: dict = {}
    for row in rows:
        if row.errors:
            continue
        d = row.data
        key = (
            d["date_operation"],
            d.get("heure_operation"),
            d["libelle"].strip().lower(),
            d["montant"],
            d.get("reference_bancaire") or "",
        )
        if key in first_seen:
            row.errors.append(f"duplicate of line {first_seen[key]}")
        else:
            first_seen[key] = row.line


def parse_csv(content: bytes, today: date | None = None):
    """Returns (rows, meta). Raises ImportFormatError if the file is unusable."""
    today = today or date.today()
    if len(content) > MAX_BYTES:
        raise ImportFormatError("The file is too large (5 MB maximum)")
    if not content.strip():
        raise ImportFormatError("The file is empty")

    text = decode_content(content)
    delimiter = detect_delimiter(text)
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)

    try:
        header = next(reader)
        columns = [normalize_header(h) for h in header]
        missing = [c for c in REQUIRED_COLUMNS if c not in columns]
        if missing:
            raise ImportFormatError("Missing required column(s): " + ", ".join(missing))
        index = {c: i for i, c in enumerate(columns) if c in KNOWN_COLUMNS}
        ignored = [c for c in columns if c and c not in KNOWN_COLUMNS]

        rows: list = []
        for cells in reader:
            if not any(c.strip() for c in cells):
                continue  # blank line
            if len(rows) >= MAX_ROWS:
                raise ImportFormatError(f"Too many rows ({MAX_ROWS} maximum)")
            raw = {
                name: (cells[i].strip() if i < len(cells) else "")
                for name, i in index.items()
            }
            row = ParsedRow(line=reader.line_num, raw=raw)
            validate_row(row, today)
            rows.append(row)
    except csv.Error as exc:
        raise ImportFormatError(f"The file is not a valid CSV: {exc}")

    flag_file_duplicates(rows)
    return rows, {"delimiter": delimiter, "ignored_columns": ignored}