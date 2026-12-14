# catalog-data-tools

Checks product CSV files before import. Errors report the line where the record ends, including records with quoted newlines. Standard library only, Python 3.10+.

```sh
python -m unittest -v
python catalog_check.py products.csv
python catalog_check.py products.csv --delimiter ";"
python catalog_check.py products.tsv --delimiter tab
python catalog_check.py - < products.csv
```

```csv
sku,name,price,stock
BRUSH-01,"Brush, small",12.99,4
OIL-02,Oil,29.50,0
```

Use UTF-8. Pass `-` to read from standard input. Commas are the default separator; select semicolon or tab explicitly. Prices use ASCII digits, an optional leading plus, and a decimal point. Exponents, thousands separators and negative signs are not accepted. SKUs are trimmed and case-sensitive. Stock is a non-negative integer. Column names must not be empty or whitespace. Extra named columns can have empty cells, but each record must have the same number of fields as the header. Exit codes: 0 valid, 1 invalid data, 2 unreadable or malformed CSV. A header-only catalog is valid.

Pass `--json` to make the check part of an import script. For example, run `python catalog_check.py products.csv --json`. Standard output contains one JSON object with a `status` of `valid`, `invalid`, or `error` and an `errors` array. The exit codes are the same in either output mode.

Heading names are trimmed; names that collide after trimming are rejected. This validates file contents, not whether products exist in a store. It does not import data, change stock or connect to WooCommerce.
