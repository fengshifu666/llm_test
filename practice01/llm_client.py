from dotenv import load_dotenv
from pathlib import Path
import os
import json

import time
import http.client
from urllib.parse import urlparse


def call_llm(base_url, model_name, api_token, user_input, show_label=True):
    parsed = urlparse(base_url)

    if parsed.scheme == "https":
        conn = http.client.HTTPSConnection(parsed.netloc)
    else:
        conn = http.client.HTTPConnection(parsed.netloc)

    path = parsed.path.rstrip("/") + "/chat/completions"

    payload = {
        "model": model_name,
        "messages": [
            {"role": "user", "content": user_input}
        ],
        "temperature": 0.7
    }

    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "Authorization": f"Bearer {api_token}"
    }

    start_time = time.time()

    try:
        conn.request("POST", path, body=body, headers=headers)
        resp = conn.getresponse()
        raw_data = resp.read().decode("utf-8")
        end_time = time.time()

        elapsed = end_time - start_time

        if resp.status != 200:
            print(f"请求失败：{resp.status} {resp.reason}")
            print(raw_data)
            return

        data = json.loads(raw_data)
        content = data["choices"][0]["message"]["content"]

        usage = data.get("usage", {})
        prompt_tokens = usage.get("prompt_tokens", 0)
        completion_tokens = usage.get("completion_tokens", 0)
        total_tokens = usage.get("total_tokens", prompt_tokens + completion_tokens)

        speed = completion_tokens / elapsed if elapsed > 0 else 0

        if show_label:
            print("\n模型回答：")
        print(content)

        print("\n------ 统计信息 ------")
        print(f"输入 token 数：{prompt_tokens}")
        print(f"输出 token 数：{completion_tokens}")
        print(f"总 token 数：{total_tokens}")
        print(f"耗时：{elapsed:.2f} 秒")
        print(f"生成速度：{speed:.2f} token/s")

    except Exception as e:
        print(f"调用失败：{e}")
    finally:
        conn.close()


def main():
    env_path = Path(__file__).resolve().parent.parent / ".env"
    load_dotenv(dotenv_path=env_path)

    base_url = os.getenv("BASE_URL")
    model_name = os.getenv("MODEL_NAME")
    api_token = os.getenv("API_TOKEN")

    if not base_url or not model_name or not api_token:
        print("错误：.env 中缺少必要配置。")
        return

    print("正在调用 LLM，请稍候...")
    print("\n模型自我介绍：")
    call_llm(
        base_url,
        model_name,
        api_token,
        "请你先用简短的话介绍一下你自己，然后再等待我提问。",
        show_label=False
    )

    print("\n输入 quit 退出聊天。")

    while True:
        user_input = input("\n你：").strip()

        if user_input.lower() in ["quit", "exit", "q"]:
            print("聊天结束。")
            break

        if not user_input:
            continue

        print("正在调用 LLM，请稍候...")
        call_llm(base_url, model_name, api_token, user_input)


if __name__ == "__main__":
    main()