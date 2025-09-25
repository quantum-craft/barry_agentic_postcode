import pandas as pd
from pathlib import Path
from openai import OpenAI
from tqdm import tqdm
import json
import asyncio


async def main():
    xlsx = pd.ExcelFile(Path("docs/New Address Book with Account Status.xlsx"))
    df_address_book = pd.read_excel(xlsx, "QueryResultInAccess")
    headers = df_address_book.columns.to_numpy()
    values = df_address_book.to_numpy()
    values_status_1 = values[values[:, 3] == 1]
    values_dicts = [dict(zip(headers, row)) for row in values_status_1]

    batch_size = 50

    def batch_address_strings(values_dicts, batch_size):
        batches = []
        for i in range(0, len(values_dicts), batch_size):
            batch = values_dicts[i : i + batch_size]
            batch_str = "".join(
                f"{d['Address_Line1']} {d['Address_Line2']} {d['Address_Line3']} {d['Street_NUM']} {d['Floor_NUM']} {d['City']} ### ".replace(
                    " nan", ""
                )
                for d in batch
            )
            batches.append(batch_str)

        return batches

    address_batches = batch_address_strings(values_dicts, batch_size)

    client = OpenAI(api_key="你的openai api key")

    try:
        output_idx = 0
        for address_batch in tqdm(address_batches):

            response = client.responses.create(
                model="gpt-5-mini",
                input=f"""你是一個把台灣英文地址翻譯成繁體中文的的高手, 以下的英文地址以###分隔開來, 
請依序翻譯並且也以###分隔開翻譯的結果. 翻譯的格式是: 縣 市 鄉 鎮 區 路 段 巷 弄 號 樓, 
依照格式順序判斷以及翻譯, 格式中無法判斷或翻譯的就忽略, 格式中重複得到結果的也不用重複輸出. 
需要你翻譯的地址如下列: {address_batch}""",
            )

            translated_addresses = response.output_text.split("###")

            print(
                f"又翻譯了{len(translated_addresses)}個地址... 開始輸出至index: {output_idx}"
            )

            for translated_address in translated_addresses:
                values_dicts[output_idx]["翻譯的地址"] = translated_address
                output_idx += 1

            await asyncio.sleep(2)

    except Exception as e:
        print(e)

    finally:
        with open("translated_addresses.json", "w", encoding="utf-8") as f:
            json.dump(values_dicts, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    asyncio.run(main())
