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


SUMMARY_SYSTEM_PROMPT = """
你是一个对话压缩助手。你的任务是压缩旧聊天记录，保留事实、用户需求、约束条件、已完成操作、未完成事项和关键结论。

要求：
1. 只压缩较早的历史内容，不改写近期原文。
2. 输出必须是简洁、结构化的中文摘要。
3. 不要编造不存在的信息。
4. 重点保留：用户目标、代码修改点、文件路径、测试结果、约束、后续待办。
""".strip()


class ToolCallingLLMClient:
    MAX_TOOL_ROUNDS = 5
    MAX_CONTEXT_CHARS = 3000
    MAX_USER_ROUNDS = 5
    SUMMARY_KEEP_RECENT_RATIO = 0.30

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

    def _post_chat(self, messages, temperature: float = 0.2):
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
            "temperature": temperature,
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

    def _count_user_rounds(self) -> int:
        return sum(1 for msg in self.chat_history if msg.get("role") == "user")

    def _context_chars(self) -> int:
        total = 0
        for msg in self.chat_history:
            content = msg.get("content", "")
            if isinstance(content, str):
                total += len(content)
            else:
                total += len(json.dumps(content, ensure_ascii=False))
        return total

    def _should_summarize(self) -> bool:
        return (
            self._count_user_rounds() > self.MAX_USER_ROUNDS
            or self._context_chars() > self.MAX_CONTEXT_CHARS
        )

    def _build_summary_request(self):
        non_system_messages = self.chat_history[1:]
        total = len(non_system_messages)
        if total <= 2:
            return None

        keep_count = max(2, int(total * self.SUMMARY_KEEP_RECENT_RATIO))
        if keep_count >= total:
            keep_count = max(1, total - 1)

        older_messages = non_system_messages[:-keep_count]
        recent_messages = non_system_messages[-keep_count:]
        if not older_messages:
            return None

        older_text = []
        for idx, msg in enumerate(older_messages, start=1):
            role = msg.get("role", "unknown")
            content = msg.get("content", "")
            if not isinstance(content, str):
                content = json.dumps(content, ensure_ascii=False)
            older_text.append(f"[{idx}] {role}: {content}")

        prompt = (
            "请压缩下面这部分较早的聊天记录。\n"
            "输出要求：\n"
            "- 使用中文\n"
            "- 保留用户目标、约束、关键文件、关键改动、工具调用结果、未完成事项\n"
            "- 尽量控制在 300~600 字\n"
            "- 不要包含最近保留的原文内容\n\n"
            "需要压缩的历史记录：\n"
            + "\n".join(older_text)
        )
        return recent_messages, prompt, len(older_messages), len(recent_messages)

    def _summarize_history_if_needed(self):
        if not self._should_summarize():
            return False

        summary_request = self._build_summary_request()
        if summary_request is None:
            return False

        recent_messages, prompt, compressed_count, kept_count = summary_request
        summary_messages = [
            {"role": "system", "content": SUMMARY_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]

        response_json, _ = self._post_chat(summary_messages, temperature=0.1)
        summary_text = self._extract_assistant_content(response_json)
        summary_content = (
            "以下是较早聊天记录的压缩摘要，请优先参考：\n"
            f"{summary_text}"
        )

        self.chat_history = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "system", "content": summary_content},
            *recent_messages,
        ]

        print(
            f"\n[上下文压缩] 已压缩较早的 {compressed_count} 条消息，保留最近 {kept_count} 条原文。"
        )
        return True

    def _execute_tool_loop(self, user_input: str, max_rounds: int | None = None):
        max_rounds = max_rounds or self.MAX_TOOL_ROUNDS
        self.chat_history.append({"role": "user", "content": user_input})
        self._summarize_history_if_needed()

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

            self._summarize_history_if_needed()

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
