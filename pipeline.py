"""Clean retail CSV files, build the SQLite warehouse, and export it for Power BI."""

import argparse
import csv
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parent
SALES_COLUMNS = (
    "line_id", "order_id", "sale_date", "store_id", "product_id", "quantity",
    "unit_price", "discount_percent",
)
WAREHOUSE_TABLES = {"dim_date": "date_key", "dim_product": "product_id",
                    "dim_store": "store_id", "fact_sales": "line_id"}


def read_csv(path, required_columns):
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        header = reader.fieldnames or ()
        if len(header) != len(required_columns) or set(header) != set(required_columns):
            raise ValueError(f"Unexpected columns in {path.name}. Expected {', '.join(required_columns)}.")
        for row_number, row in enumerate(reader, start=2):
            if None in row or None in row.values():
                raise ValueError(f"Wrong number of fields in {path.name}, row {row_number}.")
            yield row_number, row


def read_lookup(path, columns):
    lookup = {}
    for row_number, row in read_csv(path, columns):
        key = row[columns[0]].strip().upper()
        labels = tuple(row[column].strip() for column in columns[1:])
        if not key or key in lookup or not all(labels):
            raise ValueError(f"Missing fields or duplicate ID in {path.name}, row {row_number}.")
        lookup[key] = labels
    return lookup


def parse_sale(row, stores, products):
    line_id, order_id, store_id, product_id = (
        row[column].strip().upper() for column in ("line_id", "order_id", "store_id", "product_id")
    )
    if not line_id or not order_id:
        raise ValueError("missing line or order ID")
    if store_id not in stores:
        raise ValueError("unknown store ID")
    if product_id not in products:
        raise ValueError("unknown product ID")

    date_text = row["sale_date"].strip()
    try:
        sale_date = date.fromisoformat(date_text)
    except ValueError:
        raise ValueError("invalid sale date") from None
    if date_text != sale_date.isoformat():
        raise ValueError("sale date must use YYYY-MM-DD")

    try:
        quantity = int(row["quantity"])
        discount_percent = int(row["discount_percent"])
    except ValueError:
        raise ValueError("quantity and discount must be integers") from None
    if not 1 <= quantity <= 10_000:
        raise ValueError("quantity must be between 1 and 10000")
    if not 0 <= discount_percent <= 100:
        raise ValueError("discount must be between 0 and 100 percent")

    try:
        price = Decimal(row["unit_price"].strip())
    except InvalidOperation:
        raise ValueError("invalid unit price") from None
    if not price.is_finite() or not 0 < price <= 1_000_000 or price != price.quantize(Decimal("0.01")):
        raise ValueError("unit price must be positive, at most EGP 1000000, and use up to two decimals")

    unit_price_cents = int(price * 100)
    gross_cents = quantity * unit_price_cents
    discount_cents = (gross_cents * discount_percent + 50) // 100
    date_key = sale_date.year * 10_000 + sale_date.month * 100 + sale_date.day
    return (line_id, order_id, date_key, product_id, store_id, quantity,
            unit_price_cents, discount_cents, gross_cents - discount_cents), sale_date, discount_percent


def clean_sales(path, stores, products):
    sales = {}
    original_discounts = {}
    order_details = {}
    dates = set()
    skipped = []
    for row_number, row in read_csv(path, SALES_COLUMNS):
        status = "rejected"
        try:
            sale, sale_date, discount_percent = parse_sale(row, stores, products)
            line_id, order_id, date_key, _, store_id, *_ = sale
            if line_id in sales:
                if sale == sales[line_id] and discount_percent == original_discounts[line_id]:
                    status = "duplicate"
                    raise ValueError("duplicate sale line")
                raise ValueError("conflicting sale line ID")
            if order_id in order_details and order_details[order_id] != (date_key, store_id):
                raise ValueError("inconsistent date or store for order ID")

            sales[line_id] = sale
            original_discounts[line_id] = discount_percent
            order_details[order_id] = (date_key, store_id)
            dates.add(sale_date)
        except ValueError as error:
            skipped.append({**row, "source_row": row_number, "status": status, "reason": str(error)})

    if not sales:
        raise ValueError("No valid sales to load.")
    return sales, dates, skipped


def date_rows(dates):
    start = date(min(dates).year, 1, 1)
    end = date(max(dates).year, 12, 31)
    for offset in range((end - start).days + 1):
        day = start + timedelta(days=offset)
        iso_date = day.isoformat()
        yield day.year * 10_000 + day.month * 100 + day.day, iso_date, iso_date[:7], day.year


def build_warehouse(database, stores, products, sales, dates):
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript((ROOT / "sql/schema.sql").read_text(encoding="utf-8"))
        connection.executemany("INSERT INTO dim_date VALUES (?, ?, ?, ?)", date_rows(dates))
        connection.executemany("INSERT INTO dim_product VALUES (?, ?, ?)",
                               [(key, *labels) for key, labels in products.items()])
        connection.executemany("INSERT INTO dim_store VALUES (?, ?, ?)",
                               [(key, *labels) for key, labels in stores.items()])
        connection.executemany("INSERT INTO fact_sales VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                               sales.values())
        if connection.execute("PRAGMA foreign_key_check").fetchone():
            raise RuntimeError("Foreign key check failed.")


def export_warehouse(database, export_dir):
    export_dir.mkdir()
    with closing(sqlite3.connect(database)) as connection:
        for table, key in WAREHOUSE_TABLES.items():
            rows = connection.execute(f"SELECT * FROM {table} ORDER BY {key}")
            with (export_dir / f"{table}.csv").open("w", encoding="utf-8", newline="") as file:
                writer = csv.writer(file, lineterminator="\n")
                writer.writerow(column[0] for column in rows.description)
                writer.writerows(rows)


def run(raw_dir, output_dir):
    stores = read_lookup(raw_dir / "stores.csv", ("store_id", "store_name", "city"))
    products = read_lookup(raw_dir / "products.csv", ("product_id", "product_name", "category"))
    sales, dates, skipped = clean_sales(raw_dir / "sales.csv", stores, products)

    output_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output_dir) as staging:
        folder = Path(staging)
        database = folder / "retail.db"
        build_warehouse(database, stores, products, sales, dates)
        export_warehouse(database, folder / "powerbi")
        with (folder / "skipped_sales.csv").open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=("source_row", "status", "reason", *SALES_COLUMNS),
                                    lineterminator="\n")
            writer.writeheader()
            writer.writerows(skipped)

        (output_dir / "powerbi").mkdir(exist_ok=True)
        for csv_path in (folder / "powerbi").glob("*.csv"):
            csv_path.replace(output_dir / "powerbi" / csv_path.name)
        (folder / "skipped_sales.csv").replace(output_dir / "skipped_sales.csv")
        database.replace(output_dir / database.name)

    statuses = Counter(row["status"] for row in skipped)
    print(f"Input lines: {len(sales) + len(skipped):,}")
    print(f"Loaded lines: {len(sales):,}")
    print(f"Duplicate lines: {statuses['duplicate']:,}")
    print(f"Rejected lines: {statuses['rejected']:,}")
    print(f"Warehouse: {output_dir / 'retail.db'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=ROOT / "data/raw")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "warehouse")
    args = parser.parse_args()
    try:
        run(args.raw_dir, args.output_dir)
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.exit(1, f"ETL failed: {error}\n")


if __name__ == "__main__":
    main()
