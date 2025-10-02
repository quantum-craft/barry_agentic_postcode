import json
import os
from openai import OpenAI
from dotenv import load_dotenv
from file_processing import load_xlsx_and_save_to_json
from file_processing import load_addresses_json
import time


load_dotenv(".env")


# key = os.getenv("OPENAI_API_KEY")
# print(key)


def form_openai_batch_requests(
    batch_size: int, endpoint: str = "/v1/chat/completions", save_to_file: bool = False
):
    addresses_dict = load_addresses_json(input_file="addresses_status_1.json")

    requests = []
    for i in range(0, len(addresses_dict), batch_size):
        batch = addresses_dict[i : i + batch_size]

        account_numbers = []
        addresses = []
        for d in batch:
            address_string = f"{d['Address_Line1']}  {d['Address_Line2']}  {d['Address_Line3']}  {d['Street_NUM']}  {d['Floor_NUM']}  {d['City']}  "
            address_string = address_string.replace("nan  ", "")
            addresses.append(address_string)
            account_numbers.append(d["AC_NUM"])

        user_messages = [{"role": "user", "content": f"{addr}"} for addr in addresses]
        messages = [
            {
                "role": "system",
                "content": "你是一個把有些凌亂的英文地址整理成標準的台灣拼音地址的高手. 輸入的地址會有重複的部分, 請把重複的部分去除. 以下每一個user information都是一個需要整理跟去除重複的地址, 請一個一個整理並且依序輸出. 不用說明不用解釋不要詢問其他問題, 就一個一個整理依序輸出及可",
            }
        ] + user_messages

        custom_id = f"req-{account_numbers[0]}-{account_numbers[-1]}"

        req_json = {
            "account_numbers": account_numbers,
            "custom_id": custom_id,
            "method": "POST",
            "url": endpoint,
            "body": {"model": "gpt-5-mini", "messages": messages},
        }

        requests.append(req_json)

    if save_to_file:
        if os.path.exists("openai_requests.jsonl"):
            os.remove("openai_requests.jsonl")

        with open("openai_requests.jsonl", "a", encoding="utf-8") as f:
            for req in requests:
                f.write(json.dumps(req) + "\n")

    return requests, addresses_dict


def upload_batch_to_openai(
    request_file_name: str, endpoint: str = "/v1/chat/completions"
):
    # "input": f"{address_str} 翻譯成台灣的繁體中文地址, 翻譯的格式是: 縣 市 鄉 鎮 區 路 段 巷 弄 號 樓, 依照格式順序判斷以及翻譯, 格式中無法判斷或翻譯的就忽略, 格式中重複得到結果的也不用重複輸出, 只輸出翻譯結果, 不用註解或說明.",

    client = OpenAI()

    # 上傳請求檔案
    file = client.files.create(file=open(request_file_name, "rb"), purpose="batch")

    batch = client.batches.create(
        input_file_id=file.id,
        endpoint=endpoint,
        completion_window="24h",  # 最多處理時間 (5m / 1h / 24h)
    )

    print("Batch created:", batch.id)

    return batch.id


def check_openai_batch_status(batch_id):
    client = OpenAI()
    id = batch_id

    while True:
        batch_status = client.batches.retrieve(id)
        print("Status:", batch_status.status)
        time.sleep(60)


def download_openai_batch_result(batch_id):
    client = OpenAI()
    id = batch_id

    batch_status = client.batches.retrieve(id)
    result_file_id = batch_status.output_file_id
    result_file = client.files.content(result_file_id)

    with open(f"openai_batch_raw_result.jsonl", "wb") as f:
        f.write(result_file.read())

    return result_file


def load_result_file(filename="openai_batch_raw_result.jsonl"):
    results = []
    with open(filename, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    data = json.loads(line)
                    results.append(data)
                except Exception as e:
                    print(f"Error parsing line: {line}\n{e}")

    return results


def load_request_file(filename="openai_requests.jsonl"):
    requests = []
    with open(filename, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    data = json.loads(line)
                    requests.append(data)
                except Exception as e:
                    print(f"Error parsing line: {line}\n{e}")

    return requests


if __name__ == "__main__":
    batch_id = "batch_68de4c88ce8881909d8709bacd12c2bd"
    batch_size = 50

    results = load_result_file()
    source_file_dict = load_addresses_json(input_file="addresses_status_1.json")

    # result = results[0]
    # print()

    for i, result in enumerate(results):
        ids = result["custom_id"].split("-")

        batch_dict = source_file_dict[i * batch_size : (i + 1) * batch_size]

        result_text = result["response"]["body"]["choices"][0]["message"]["content"]

        result_addresses = result_text.split("\n")

        if batch_dict[0]["AC_NUM"] != ids[1] or batch_dict[-1]["AC_NUM"] != ids[2]:
            raise Exception(
                f"account_numbers mismatch: {batch_dict[0]['AC_NUM']} != {ids[1]} or {batch_dict[-1]['AC_NUM']} != {ids[2]}"
            )

        if len(result_addresses) != len(batch_dict):
            print(
                f"batch {i} result_addresses length mismatch: {len(result_addresses)} != {len(batch_dict)}"
            )

            if len(result_addresses) == 99:
                new_result_addresses = []
                for k, result_address in enumerate(result_addresses):
                    if result_address != "":
                        new_result_addresses.append(result_address)

                result_addresses = new_result_addresses

            if len(result_addresses) == 52:
                skip = 2
                result_addresses_addresses = []
                for result_address in result_addresses:
                    if result_address == "No. 9, Ln. 253, Shijian Rd., Keelung City":
                        if skip > 0:
                            skip -= 1
                            continue

                    result_addresses_addresses.append(result_address)

                result_addresses = result_addresses_addresses

                # for k, d in enumerate(batch_dict):
                #     address_string = f"{d['Address_Line1']}  {d['Address_Line2']}  {d['Address_Line3']}  {d['Street_NUM']}  {d['Floor_NUM']}  {d['City']}  "
                #     address_string = address_string.replace("nan  ", "")
                #     print(address_string)
                #     print(result_addresses[k])
                #     print("--------------------------------")
                #     pass

            if len(result_addresses) == 51:
                skip = 1
                result_addresses_addresses = []
                for result_address in result_addresses:
                    if (
                        result_address
                        == "5F No.170, Minzu Rd, Tamsui Dist, New Taipei City"
                        or result_address
                        == "4 Jingfu Rd., Wanli District, New Taipei City"
                        or result_address
                        == "Rm. B, 10F, No.85, Sec.4, Ren'ai Rd., Taipei City"
                    ):
                        if skip > 0:
                            skip -= 1
                            continue

                    result_addresses_addresses.append(result_address)

                result_addresses = result_addresses_addresses

                # if len(result_addresses) == 51:
                #     for k, d in enumerate(batch_dict):
                #         address_string = f"{d['Address_Line1']}  {d['Address_Line2']}  {d['Address_Line3']}  {d['Street_NUM']}  {d['Floor_NUM']}  {d['City']}  "
                #         address_string = address_string.replace("nan  ", "")
                #         print(address_string)
                #         print(result_addresses[k])
                #         print("--------------------------------")
                #         pass

        for j, result_address in enumerate(result_addresses):
            batch_dict[j]["OPENAI_ENGLISH_ADDRESS"] = result_address

    with open(
        "addresses_status_1_openai_english_address.json", "w", encoding="utf-8"
    ) as f:
        json.dump(source_file_dict, f, ensure_ascii=False, indent=2)
