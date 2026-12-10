import csv
from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path


INPUT_FILE = Path(__file__).with_name("messy_sales.csv")
OUTPUT_FILE = Path(__file__).with_name("cleaned_sales.csv")
REQUIRED_FIELDS = (
    "Date",
    "Order_ID",
    "Region",
    "Salesperson",
    "Product",
    "Category",
    "Quantity",
    "Unit_Price",
)
OUTPUT_FIELDS = (*REQUIRED_FIELDS, "Revenue")
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y")


def parse_date(value: str | None) -> str:
    value = (value or "").strip()
    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(value, date_format).date().isoformat()
        except ValueError:
            pass
    return "Unknown"


def parse_non_negative_decimal(
    value: str | None, *, allow_currency: bool = False
) -> Decimal | None:
    value = (value or "").strip()
    if allow_currency:
        value = value.replace("£", "").replace(",", "")
    if not value:
        return None

    try:
        number = Decimal(value)
    except InvalidOperation:
        return None
    return number if number >= 0 else None


def parse_quantity(value: str | None) -> int | None:
    if (value or "").strip().casefold() == "three":
        return 3
    quantity = parse_non_negative_decimal(value)
    if quantity is None or quantity != quantity.to_integral_value():
        return None
    return int(quantity)


def parse_unit_price(value: str | None) -> Decimal | None:
    return parse_non_negative_decimal(value, allow_currency=True)


def clean_label(value: str | None, *, title_case: bool = False) -> str:
    label = " ".join((value or "").split())
    return (label.title() if title_case else label) or "Unknown"


def clean_sales_rows(rows):
    totals = defaultdict(lambda: {"quantity": 0, "sales": Decimal("0.00")})
    seen_rows = set()
    product_labels = {}
    cleaned_rows = []
    duplicate_count = skipped_count = 0

    for row in rows:
        region = clean_label(row["Region"], title_case=True)
        quantity = parse_quantity(row["Quantity"])
        unit_price = parse_unit_price(row["Unit_Price"])
        if region == "Unknown" or quantity is None or unit_price is None:
            skipped_count += 1
            continue

        product = clean_label(row["Product"])
        # Preserve the first spelling when product labels differ only by case.
        product = product_labels.setdefault(product.casefold(), product)
        cleaned_row = {
            "Date": parse_date(row["Date"]),
            "Order_ID": clean_label(row["Order_ID"]),
            "Region": region,
            "Salesperson": clean_label(row["Salesperson"]),
            "Product": product,
            "Category": clean_label(row["Category"], title_case=True),
            "Quantity": quantity,
            "Unit_Price": f"{unit_price:.2f}",
        }

        # Only source fields identify duplicates; revenue is calculated below.
        row_key = tuple(cleaned_row[field] for field in REQUIRED_FIELDS)
        if row_key in seen_rows:
            duplicate_count += 1
            continue
        seen_rows.add(row_key)

        revenue = quantity * unit_price
        cleaned_row["Revenue"] = f"{revenue:.2f}"
        cleaned_rows.append(cleaned_row)
        totals[region]["quantity"] += quantity
        totals[region]["sales"] += revenue

    return cleaned_rows, totals, duplicate_count, skipped_count


def write_cleaned_sales(rows) -> None:
    with OUTPUT_FILE.open("w", newline="", encoding="utf-8") as destination:
        writer = csv.DictWriter(destination, fieldnames=OUTPUT_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def print_sales_report(totals, duplicate_count, skipped_count) -> None:
    print("Sales totals by region")
    for region, summary in sorted(totals.items()):
        print(
            f"{region}: {summary['quantity']} units, "
            f"GBP {summary['sales']:.2f} sales"
        )
    print(f"\nCleaned data saved to: {OUTPUT_FILE}")
    print(f"Duplicate rows removed: {duplicate_count}")
    print(
        "Rows skipped due to missing/invalid region, quantity, or unit price: "
        f"{skipped_count}"
    )


def main() -> None:
    # utf-8-sig also handles CSV files exported with a byte-order mark.
    with INPUT_FILE.open("r", newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames is None or not set(REQUIRED_FIELDS).issubset(reader.fieldnames):
            raise ValueError(
                f"{INPUT_FILE.name} must contain these columns: "
                f"{', '.join(REQUIRED_FIELDS)}"
            )
        cleaned_rows, totals, duplicate_count, skipped_count = clean_sales_rows(reader)

    write_cleaned_sales(cleaned_rows)
    print_sales_report(totals, duplicate_count, skipped_count)


if __name__ == "__main__":
    main()
