"""Deterministic retail fixture; identifiers and commercial activity are fictional."""
import csv
from random import Random


def generate_orders(path):
    rng = Random(48171)
    catalog = [
        ("Networking", "Ethernet Switch", 85), ("Networking", "Wi-Fi Access Point", 145),
        ("Storage", "External SSD", 102), ("Storage", "Backup Drive", 65),
        ("Cloud Compute", "Compute Hour", 3.5), ("AI Services", "Vector Index Node", 48),
    ]
    fields = ("order_id", "customer_id", "order_timestamp", "region", "category", "product_name",
              "quantity", "unit_price_usd", "discount_pct", "order_status")
    with path.open("w", encoding="utf-8", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(fields)
        n = 0
        for month, volume in enumerate((660, 630, 710, 750, 770, 780, 790, 810, 870, 930, 1130, 1170), 1):
            for _ in range(volume):
                n += 1
                cat, product, price = rng.choice(catalog)
                region = rng.choices(("NA", "EMEA", "APAC"), (43-month//2, 32, 25+month//2))[0]
                day, hour = rng.randint(1, 28), rng.randint(7, 22)
                row = [f"SYN-{n:05}", f"DEMO-C{rng.randint(1, 1300):04}", f"2025-{month:02}-{day:02}T{hour:02}:00:00Z",
                       region, cat, product, rng.choices((1, 2, 3, 4, 8), (48, 23, 15, 10, 4))[0],
                       f"{price:.2f}", rng.choice((0, 0, 0, .05, .10, .15)), "completed"]
                writer.writerow(row)
                if n % 40 == 0:
                    writer.writerow(row)
                if n % 25 == 0:
                    writer.writerow([f"CANCEL-{n:05}", *row[1:-1], "cancelled"])
