"""Validate a CSV before importing a product catalog. No writes to the source."""
import argparse
import csv
import json
import re
import sys

PRICE = re.compile(r"\+?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")


def validate(stream, delimiter=","):
    reader = csv.DictReader(stream, delimiter=delimiter, strict=True)
    required = {"sku", "name", "price", "stock"}
    if reader.fieldnames:
        reader.fieldnames = [name.strip() for name in reader.fieldnames]
    if not required.issubset(reader.fieldnames or []):
        return ["header: required columns are sku, name, price, stock"]
    if len(reader.fieldnames) != len(set(reader.fieldnames)):
        return ["header: duplicate column names"]
    if any(not name.strip() for name in reader.fieldnames):
        return ["header: column names must not be empty"]
    errors, seen = [], set()
    for row in reader:
        def fail(message):
            errors.append(f"row {reader.line_num}: {message}")

        if None in row or None in row.values():
            fail("column count does not match header")
            continue
        sku = row["sku"].strip()
        if not sku:
            fail("sku is empty")
        elif sku in seen:
            fail(f"duplicate sku {sku!r}")
        seen.add(sku)
        if not row["name"].strip():
            fail("name is empty")
        if not PRICE.fullmatch(row["price"].strip()):
            fail("price must be a finite non-negative decimal")
        stock = row["stock"].strip()
        if not stock.isascii() or not stock.isdecimal():
            fail("stock must be a non-negative integer")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", help="CSV path, or - to read UTF-8 from stdin")
    parser.add_argument("--delimiter", choices=(",", ";", "tab"), default=",",
                        help="column separator: comma (default), semicolon or tab")
    parser.add_argument("--json", action="store_true", help="write a JSON result to stdout")
    args = parser.parse_args()
    try:
        delimiter = "\t" if args.delimiter == "tab" else args.delimiter
        if args.csv_file == "-":
            sys.stdin.reconfigure(encoding="utf-8-sig", newline="")
            errors = validate(sys.stdin, delimiter=delimiter)
        else:
            with open(args.csv_file, encoding="utf-8-sig", newline="") as stream:
                errors = validate(stream, delimiter=delimiter)
    except (OSError, UnicodeError, csv.Error) as exc:
        message = f"Cannot read CSV: {exc}"
        if args.json:
            print(json.dumps({"status": "error", "errors": [message]}))
        else:
            print(message, file=sys.stderr)
        return 2

    if args.json:
        status = "invalid" if errors else "valid"
        print(json.dumps({"status": status, "errors": errors}))
    else:
        print("\n".join(errors) if errors else "Catalog valid")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
