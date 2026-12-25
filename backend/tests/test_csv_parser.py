from datetime import date
from decimal import Decimal

import pytest

from app.services.csv_import import ImportFormatError, parse_amount, parse_csv

TODAY = date(2026, 12, 20)


def parse(text, encoding="utf-8"):
    return parse_csv(text.encode(encoding), today=TODAY)


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("1 234,500", "1234.500"),
        ("1.234,50", "1234.500"),
        ("1,234.50", "1234.500"),
        ("-12.5", "-12.500"),
        ("12,5", "12.500"),
        ("+7", "7.000"),
    ],
)
def test_parse_amount_formats(raw, expected):
    assert parse_amount(raw) == Decimal(expected)


@pytest.mark.parametrize("raw", ["", "abc", "NaN", "Infinity", "1e999", "999999999999"])
def test_parse_amount_invalid(raw):
    with pytest.raises(ValueError):
        parse_amount(raw)


def test_semicolon_delimiter_and_decimal_comma():
    rows, meta = parse("date_operation;libelle;montant_tnd\n03/11/2026;LOYER;-1 200,500\n")
    assert meta["delimiter"] == ";"
    assert rows[0].errors == []
    assert rows[0].data["date_operation"] == date(2026, 11, 3)
    assert rows[0].data["montant"] == Decimal("-1200.500")


def test_missing_required_column():
    with pytest.raises(ImportFormatError) as exc:
        parse("date_operation,libelle\n2026-01-01,X\n")
    assert "montant_tnd" in str(exc.value)


def test_empty_file():
    with pytest.raises(ImportFormatError):
        parse_csv(b"", today=TODAY)


def test_utf8_bom_and_header_normalisation():
    rows, _ = parse("Date Operation,Libelle, Montant_TND \n2026-01-01,Frais,-5\n", "utf-8-sig")
    assert rows[0].errors == []
    assert rows[0].data["montant"] == Decimal("-5.000")


def test_cp1252_accents():
    rows, _ = parse("date_operation,libelle,montant_tnd\n2026-01-01,Frais généraux,-5\n", "cp1252")
    assert rows[0].data["libelle"] == "Frais généraux"


def test_row_validation_errors():
    rows, _ = parse(
        "date_operation,libelle,montant_tnd\n"
        "2026-01-01,OK,10\n"  # valid
        "nope,Bad date,10\n"
        "2026-01-01,,10\n"  # empty label
        "2026-01-01,Zero,0\n"
        "2027-06-01,Future,10\n"
        "2026-01-01,Bad amount,abc\n"
    )
    assert [bool(r.errors) for r in rows] == [False, True, True, True, True, True]
    assert "future" in rows[4].errors[0]


def test_duplicate_rows_inside_the_file():
    rows, _ = parse(
        "date_operation,libelle,montant_tnd\n2026-01-01,LOYER,-100\n2026-01-01,LOYER,-100\n"
    )
    assert rows[0].errors == []
    assert rows[1].errors == ["duplicate of line 2"]


def test_unknown_columns_are_reported():
    _, meta = parse("date_operation,libelle,montant_tnd,foo\n2026-01-01,X,5,bar\n")
    assert meta["ignored_columns"] == ["foo"]