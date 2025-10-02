import pandas as pd
import json
from pathlib import Path


def load_xlsx_and_save_to_json(input_file: str, output_file: str):
    xlsx = pd.ExcelFile(Path(input_file))
    df_address_book = pd.read_excel(xlsx, "QueryResultInAccess")
    headers = df_address_book.columns.to_numpy()
    values = df_address_book.to_numpy()
    values_status_1 = values[values[:, 3] == 1]
    values_dicts = [dict(zip(headers, row)) for row in values_status_1]

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(values_dicts, f, ensure_ascii=False, indent=2)


def load_addresses_json(input_file: str) -> dict:
    with open(input_file, "r", encoding="utf-8") as f:
        return json.load(f)
