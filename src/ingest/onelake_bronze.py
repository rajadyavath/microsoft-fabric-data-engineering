from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
import pyarrow as pa
from deltalake import DeltaTable, write_deltalake


def ingest_csv_to_onelake_bronze(
    csv_path: Path,
    onelake_root: Path,
    table_name: str = "bronze_orders",
) -> dict:
    """
    Ingest a raw dataset into a OneLake-structured Bronze Delta Lake table
    with ingestion lineage metadata (_ingested_at_utc, _source_file).
    """
    # Preserve literal 'NA' (North America) instead of treating it as missing NaN
    df = pd.read_csv(csv_path, keep_default_na=False, na_values=[""])
    df["_ingested_at_utc"] = datetime.now(timezone.utc).isoformat()
    df["_source_file"] = csv_path.name

    bronze_table_path = onelake_root / "Tables" / "bronze" / table_name
    bronze_table_path.mkdir(parents=True, exist_ok=True)

    arrow_table = pa.Table.from_pandas(df, preserve_index=False)
    write_deltalake(str(bronze_table_path), arrow_table, mode="overwrite")

    dt = DeltaTable(str(bronze_table_path))
    return {
        "layer": "bronze",
        "table_path": str(bronze_table_path),
        "rows_ingested": len(df),
        "delta_version": dt.version(),
        "files_count": len(dt.file_uris()),
    }
