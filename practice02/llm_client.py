from __future__ import annotations

from dotenv import load_dotenv
from pathlib import Path
import json
import os
import signal
import sys
import time
import uuid
import http.client
from urllib.parse import urlparse

from file_tools import ALLOWED_BASE_DIR, FileToolError, call_tool


SYSTEM_PROMPT = f"""
你是一个支持工具调用的文件与网络助手，工作目录被严格限制在：{ALLOWED_BASE_DIR}

你可以使用下面 6 个工具：
1. list_files
   - 功能：列出某个目录下的文件/目录信息
   - 参数：{{"directory": "目录路径"}}
2. rename_file
   - 功能：修改某个目录下某个文件的名字
   - 参数：{{"directory": "目录路径", "old_name": "旧文件名", "new_name": "新文件名"}}
3. delete_file
   - 功能：删除某个目录下的某个文件
   - 参数：{{"directory": "目录路径", "filename": "文件名"}}
4. create_file
   - 功能：在某个目录下新建文件并写入内容
   - 参数：{{"directory": "目录路径", "filename": "文件名", "content": "文件内容"}}
5. read_file
   - 功能：读取某个目录下的某个文件内容
   - 参数：{{"directory": "目录路径", "filename": "文件名"}}
6. curl_get
   - 功能：通过 curl 访问网页并返回网页内容
   - 参数：{{"url": "网页 URL"}}

当你需要调用工具时，必须严格输出如下 JSON，且不要输出任何额外文字：
{{
  "action": "tool_call",
  "tool_name": "工具名",
  "arguments": {{
    "参数名": "参数值"
  }}
}}

当你不需要调用工具，或者拿到工具结果后，请直接用自然语言回答用户。
如果用户请求超出这 6 个工具能力范围，请明确说明。
""".strip()


class ToolCallingLLMClient:
    def __init__(self, base_url: str, model_name: str, api_token: str):
        self.base_url = base_url
        self.model_name = model_name
        self.api_token = api_token
        self.chat_history = [{"role": "system", "content": SYSTEM_PROMPT}]
        self.running = True
        signal.signal(signal.SIGINT, self.signal_handler)

    def signal_handler(self, sig, frame):
        print("\n正在退出...")
        self.running = False
        sys.exit(0)

    def _post_chat(self, messages):
        parsed = urlparse(self.base_url)
        conn = (
            http.client.HTTPSConnection(parsed.netloc)
            if parsed.scheme == "https"
            else http.client.HTTPConnection(parsed.netloc)
        )
        path = parsed.path.rstrip("/") + "/chat/completions"

        payload = {
            "model": self.model_name,
            "messages": messages,
            "temperature": 0.2,
            "stream": False,
        }
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {
            "Content-Type": "application/json; charset=utf-8",
            "Authorization": f"Bearer {self.api_token}",
        }

        try:
            conn.request("POST", path, body=body, headers=headers)
            resp = conn.getresponse()
            raw = resp.read().decode("utf-8")
            if resp.status != 200:
                raise RuntimeError(f"请求失败：{resp.status} {resp.reason}\n{raw}")
            return json.loads(raw), body
        finally:
            conn.close()

    @staticmethod
    def _extract_assistant_content(response_json: dict) -> str:
        choices = response_json.get("choices", [])
        if not choices:
            raise RuntimeError(f"返回结果中没有 choices：{response_json}")

        message = choices[0].get("message", {})
        content = message.get("content", "")
        if isinstance(content, list):
            text_parts = []
            for part in content:
                if isinstance(part, dict) and part.get("type") == "text":
                    text_parts.append(part.get("text", ""))
            return "".join(text_parts).strip()
        return str(content).strip()

    @staticmethod
    def _try_parse_tool_call(content: str):
        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            return None

        if (
            isinstance(data, dict)
            and data.get("action") == "tool_call"
            and "tool_name" in data
            and "arguments" in data
        ):
            return data
        return None

    def _execute_tool_loop(self, user_input: str, max_rounds: int = 5):
        self.chat_history.append({"role": "user", "content": user_input})
        start_time = time.time()
        total_prompt_tokens = 0
        total_completion_tokens = 0

        for _ in range(max_rounds):
            response_json, request_body = self._post_chat(self.chat_history)
            assistant_content = self._extract_assistant_content(response_json)
            tool_call = self._try_parse_tool_call(assistant_content)

            total_prompt_tokens += len(request_body) // 4
            total_completion_tokens += len(assistant_content.encode("utf-8")) // 4

            if not tool_call:
                self.chat_history.append({"role": "assistant", "content": assistant_content})
                elapsed = time.time() - start_time
                total_tokens = total_prompt_tokens + total_completion_tokens
                speed = total_completion_tokens / elapsed if elapsed > 0 else 0
                print(assistant_content)
                print("\n\n------ 统计信息 ------")
                print(f"输入 token 数：{total_prompt_tokens}")
                print(f"输出 token 数：{total_completion_tokens}")
                print(f"总 token 数：{total_tokens}")
                print(f"耗时：{elapsed:.2f} 秒")
                print(f"生成速度：{speed:.2f} token/s")
                return

            tool_name = tool_call["tool_name"]
            arguments = tool_call["arguments"]
            print(f"\n[工具调用] {tool_name}({json.dumps(arguments, ensure_ascii=False)})")

            self.chat_history.append({"role": "assistant", "content": assistant_content})

            try:
                result = call_tool(tool_name, arguments)
                tool_payload = {
                    "tool_name": tool_name,
                    "success": True,
                    "result": result,
                }
            except FileToolError as exc:
                tool_payload = {
                    "tool_name": tool_name,
                    "success": False,
                    "error": str(exc),
                }
            except Exception as exc:
                tool_payload = {
                    "tool_name": tool_name,
                    "success": False,
                    "error": f"工具执行异常：{exc}",
                }

            self.chat_history.append(
                {
                    "role": "tool",
                    "tool_call_id": str(uuid.uuid4()),
                    "name": tool_name,
                    "content": json.dumps(tool_payload, ensure_ascii=False),
                }
            )

        elapsed = time.time() - start_time
        total_tokens = total_prompt_tokens + total_completion_tokens
        speed = total_completion_tokens / elapsed if elapsed > 0 else 0
        print("工具调用轮次过多，已停止。")
        print("\n\n------ 统计信息 ------")
        print(f"输入 token 数：{total_prompt_tokens}")
        print(f"输出 token 数：{total_completion_tokens}")
        print(f"总 token 数：{total_tokens}")
        print(f"耗时：{elapsed:.2f} 秒")
        print(f"生成速度：{speed:.2f} token/s")

    def run(self):
        print("正在调用 LLM，请稍候...")
        print("\n模型：")
        self._execute_tool_loop("请你先用简短的话介绍一下你自己，然后等待我提问。")

        print("\n输入 quit 退出聊天，或按 Ctrl+C 退出。")
        while self.running:
            try:
                user_input = input("\n你：").strip()
                if user_input.lower() in ["quit", "exit", "q"]:
                    print("聊天结束。")
                    break
                if not user_input:
                    continue
                print("正在调用 LLM，请稍候...")
                self._execute_tool_loop(user_input)
            except KeyboardInterrupt:
                print("\n正在退出...")
                break


def main():
    env_path = Path(__file__).resolve().parent.parent / ".env"
    load_dotenv(dotenv_path=env_path)

    base_url = os.getenv("BASE_URL")
    model_name = os.getenv("MODEL_NAME")
    api_token = os.getenv("API_TOKEN")

    if not base_url or not model_name or not api_token:
        print("错误：.env 中缺少必要配置。")
        return

    client = ToolCallingLLMClient(base_url, model_name, api_token)
    client.run()


if __name__ == "__main__":
    main()
