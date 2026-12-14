import io
import csv
import json
import subprocess
import sys
import unittest
from pathlib import Path
from catalog_check import validate


class CatalogTests(unittest.TestCase):
    def check(self, rows):
        return validate(io.StringIO("sku,name,price,stock\n" + rows))

    def test_valid_quoted_names_zero_and_decimal(self):
        self.assertEqual(self.check('P1,"Brush, small",12.99,4\nP2,Oil,0,0\n'), [])

    def test_missing_header(self):
        self.assertIn("header:", validate(io.StringIO("sku,name\n"))[0])

    def test_duplicate_header(self):
        self.assertEqual(validate(io.StringIO("sku,name,price,stock,price\n")),
                         ["header: duplicate column names"])

    def test_header_names_are_trimmed_without_hiding_duplicates(self):
        valid = " sku ,name,price,stock, notes \nA,Brush,1,0,\n"
        duplicate = "sku,name,price,stock,notes, notes \nA,Brush,1,0,,\n"
        self.assertEqual(validate(io.StringIO(valid)), [])
        self.assertEqual(validate(io.StringIO(duplicate)), ["header: duplicate column names"])

    def test_duplicate_trimmed_sku(self):
        self.assertIn("duplicate sku", self.check("P1,A,1,0\n P1 ,B,2,1\n")[0])

    def test_empty_extra_column_name(self):
        for name in ("", " ", "\t"):
            with self.subTest(name=name):
                data = f"sku,name,price,stock,{name}\nA,Brush,1,0,extra\n"
                self.assertEqual(validate(io.StringIO(data)),
                                 ["header: column names must not be empty"])

    def test_named_optional_column_can_be_empty(self):
        data = "sku,name,price,stock,notes\nA,Brush,1,0,\n"
        self.assertEqual(validate(io.StringIO(data)), [])

    def test_missing_values_and_extra_cells(self):
        for row in ("P1,A,1\n", "P1,A,1,0,extra\n"):
            with self.subTest(row=row):
                self.assertIn("column count", self.check(row)[0])

    def test_missing_optional_cell_is_not_an_empty_cell(self):
        data = "sku,name,price,stock,notes\nA,Brush,1,0\nB,Oil,2,1,\n"
        self.assertEqual(validate(io.StringIO(data)),
                         ["row 2: column count does not match header"])

    def test_row_numbers_follow_file_lines(self):
        errors = self.check('\nA,"Multi\nline",-1,0\n\nB,Oil,1,-1\n')
        self.assertEqual(errors, [
            "row 4: price must be a finite non-negative decimal",
            "row 6: stock must be a non-negative integer",
        ])

    def test_invalid_price_formats(self):
        for price in ("-1", "NaN", "Infinity", "", "abc"):
            with self.subTest(price=price):
                self.assertIn("price must", self.check(f"P1,A,{price},0\n")[0])

    def test_price_uses_plain_ascii_notation(self):
        for price in ("1_000", "1e2", "١٢.٥"):
            with self.subTest(price=price):
                self.assertEqual(self.check(f"P1,A,{price},0\n"),
                                 ["row 2: price must be a finite non-negative decimal"])
        self.assertEqual(self.check("P1,A,.50,0\nP2,B,+12.00,1\n"), [])

    def test_bad_stock(self):
        for stock in ("-1", "1.5", "1e2", "", "²"):
            with self.subTest(stock=stock):
                self.assertIn("stock must", self.check(f"P1,A,1,{stock}\n")[0])

    def test_empty_identifiers(self):
        errors = self.check(" , ,1,0\n")
        self.assertEqual(len(errors), 2)

    def test_reports_multiple_rows(self):
        errors = self.check("P1,A,-1,0\nP2,B,1,-2\n")
        self.assertTrue(errors[0].startswith("row 2:"))
        self.assertTrue(errors[1].startswith("row 3:"))

    def test_semicolon_with_quoted_separator(self):
        data = 'sku;name;price;stock\nA;"Brush; small";12.99;4\n'
        self.assertEqual(validate(io.StringIO(data), delimiter=";"), [])

    def test_tab_separated_catalog(self):
        data = "sku\tname\tprice\tstock\nA\tBrush\t12.99\t4\n"
        self.assertEqual(validate(io.StringIO(data), delimiter="\t"), [])

    def test_wrong_separator_does_not_silently_pass(self):
        self.assertIn("header:", validate(io.StringIO("sku;name;price;stock\n"))[0])

    def test_unclosed_quoted_field(self):
        with self.assertRaises(csv.Error):
            self.check('A,"Unclosed,1,0\n')

    def test_cli_reads_utf8_stdin_and_preserves_exit_codes(self):
        command = [sys.executable, str(Path(__file__).with_name("catalog_check.py")),
                   "-", "--delimiter", ";"]
        header = b"\xef\xbb\xbfsku;name;price;stock\r\n"
        for row, code, message in (
            ("A;Café;1;0\r\n".encode("utf-8"), 0, b"Catalog valid"),
            (b"A;Brush;1;-1\r\n", 1, b"stock must be"),
            (b"A;\xff;1;0\r\n", 2, b"Cannot read CSV"),
        ):
            with self.subTest(code=code):
                result = subprocess.run(command, input=header + row, capture_output=True)
                self.assertEqual(result.returncode, code)
                self.assertIn(message, result.stderr if code == 2 else result.stdout)

    def test_cli_json_reports_status_and_preserves_exit_codes(self):
        command = [sys.executable, str(Path(__file__).with_name("catalog_check.py")),
                   "-", "--json"]
        header = b"sku,name,price,stock\n"
        for row, code, status, message in (
            (b"A,Brush,1,0\n", 0, "valid", None),
            (b"A,Brush,1,-1\n", 1, "invalid", "row 2: stock must be"),
            (b'A,"Unclosed,1,0\n', 2, "error", "Cannot read CSV:"),
        ):
            with self.subTest(status=status):
                result = subprocess.run(command, input=header + row, capture_output=True)
                self.assertEqual(result.returncode, code)
                self.assertEqual(result.stderr, b"")
                report = json.loads(result.stdout)
                self.assertEqual(report["status"], status)
                if message is None:
                    self.assertEqual(report["errors"], [])
                else:
                    self.assertEqual(len(report["errors"]), 1)
                    self.assertTrue(report["errors"][0].startswith(message))


if __name__ == "__main__":
    unittest.main()
