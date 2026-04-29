from __future__ import annotations

from dotenv import load_dotenv
from pathlib import Path
from typing import List, Dict, Any
import json
import os
import signal
import sys
import time
import uuid
import http.client
from urllib.parse import urlparse

from file_tools import (
    ALLOWED_BASE_DIR,
    FileToolError,
    append_chat_log,
    call_tool,
    ensure_chat_log_file,
    get_chat_log_path,
    list_available_skills,
    load_skill_content,
)


BASE_SYSTEM_PROMPT = f"""你是一个支持工具调用、对话压缩、记忆提取、聊天日志检索、文档仓库查询和技能调用的中文助手。
工作目录被限制在：{ALLOWED_BASE_DIR}
默认聊天日志路径：{get_chat_log_path()}

你可以使用下面 10 个工具：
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
7. search_chat_log
   - 功能：检索聊天日志中与用户问题相关的历史记录
   - 参数：{{"query": "用户要检索的问题"}}
8. anythingllm_query
   - 功能：查询文档仓库（AnythingLLM）中的知识库内容
   - 参数：{{"message": "要查询的问题或关键词"}}
9. list_available_skills
   - 功能：列出所有可用的技能名称和描述
   - 参数：{{}}（无需参数）
10. load_skill_content
    - 功能：加载指定技能的正文内容，加载后请严格遵照技能正文中的指令执行
    - 参数：{{"skill_name": "技能名称"}}

你必须遵守下面的规则：
1. 当用户输入以 "/search" 开头时，你必须调用 search_chat_log。
2. 当用户明确表达"查找聊天记录""翻以前聊过的内容""回顾之前说过的话""从聊天日志里找"等意思时，只要聊天日志可能有帮助，你应该调用 search_chat_log。
3. 当用户提到"文档仓库"、"文件仓库"、"仓库"，或者明确要求查询已上传的文档、知识库内容时，你应该调用 anythingllm_query。
4. 当用户的需求与某个可用技能匹配时，你应该先调用 load_skill_content 加载该技能的正文内容，然后严格按照技能正文中的指令来执行。
5. 当你需要调用工具时，必须严格输出如下 JSON，且不要输出任何额外文字：
{{
  "action": "tool_call",
  "tool_name": "工具名",
  "arguments": {{
    "参数名": "参数值"
  }}
}}
6. 当不需要工具，或者拿到工具结果后，请直接用自然语言回答用户。
7. 如果用户请求超出这 10 个工具能力范围，请明确说明。""".strip()


SUMMARY_SYSTEM_PROMPT = """
你是一个对话压缩助手。你的任务是压缩旧聊天记录，保留事实、用户需求、约束条件、已完成操作、未完成事项和关键结论。

要求：
1. 只压缩较早的历史内容，不改写近期原文。
2. 输出必须是简洁、结构化的中文摘要。
3. 不要编造不存在的信息。
4. 重点保留：用户目标、代码修改点、文件路径、测试结果、约束、后续待办。
""".strip()


MEMORY_EXTRACTION_PROMPT = """
你是一个聊天关键信息提取助手。请从给定的最近对话中提取多条关键信息，使用 5W 规则记录：
- who：谁
- what：做了什么事
- when：什么时候（可选，若没有就写"未提及"）
- where：在何处（可选，若没有就写"未提及"）
- why：为什么要做（可选，若没有就写"未提及"）

要求：
1. 一次尽量提取多条，不少于 1 条。
2. 只保留明确、值得长期检索的信息，不要记录寒暄。
3. 必须输出纯文本，不要输出 JSON，不要加解释。
4. 每条信息按下面格式输出，条目之间空一行：
[记录时间] {timestamp}
who: ...
what: ...
when: ...
where: ...
why: ...
""".strip()


class AgentMemoryLLMClient:
    MAX_TOOL_ROUNDS = 5
    MAX_CONTEXT_CHARS = 3000
    MAX_USER_ROUNDS = 5
    SUMMARY_KEEP_RECENT_RATIO = 0.30
    MEMORY_EXTRACT_EVERY_USER_MESSAGES = 5

    def __init__(self, base_url: str, model_name: str, api_token: str):
        self.base_url = base_url
        self.model_name = model_name
        self.api_token = api_token
        self.chat_history: List[Dict[str, Any]] = [
            {"role": "system", "content": BASE_SYSTEM_PROMPT}
        ]
        self.running = True
        self.last_memory_extract_user_count = 0
        self.last_summarize_user_count = 0
        self.loaded_skills: Dict[str, str] = {}
        ensure_chat_log_file()
        signal.signal(signal.SIGINT, self.signal_handler)

    def signal_handler(self, sig, frame):
        print("\n正在退出...")
        self.running = False
        sys.exit(0)

    def _build_skills_system_message(self) -> str:
        result = list_available_skills()
        skills = result.get("skills", [])
        skills_json = json.dumps({"skills": skills}, ensure_ascii=False, indent=2)
        message = f"当前可用的技能列表如下：\n{skills_json}\n\n当用户的需求与某个技能匹配时，请调用 load_skill_content 加载该技能的正文内容，然后严格遵照执行。"
        if self.loaded_skills:
            loaded_names = list(self.loaded_skills.keys())
            message += f"\n\n已加载的技能：{', '.join(loaded_names)}"
        return message

    def _build_skill_content_system_message(self, skill_name: str, content: str) -> str:
        return f"你已加载技能【{skill_name}】，请严格遵照以下技能正文执行：\n\n{content}"

    def _validate_messages(self, messages: List[Dict[str, Any]]) -> bool:
        non_system = [msg for msg in messages if msg.get("role") != "system"]
        if not non_system:
            print("\n[警告] 消息列表为空，已跳过本次请求。")
            return False
        has_user = any(msg.get("role") == "user" for msg in non_system)
        if not has_user:
            print(f"\n[警告] 消息列表中缺少 user 消息（当前有 {len(non_system)} 条非 system 消息），已跳过本次请求。")
            return False
        return True

    def _post_chat(self, messages, temperature: float = 0.2):
        if not self._validate_messages(messages):
            raise RuntimeError("消息验证失败：缺少 user 消息或消息列表为空")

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
        if self._count_user_rounds() - self.last_summarize_user_count < 3:
            return False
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

        has_user_message = any(msg.get("role") == "user" for msg in recent_messages)
        if not has_user_message:
            for i in range(len(non_system_messages) - 1, -1, -1):
                if non_system_messages[i].get("role") == "user":
                    recent_messages = non_system_messages[i:]
                    older_messages = non_system_messages[:i]
                    break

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
        summary_content = "以下是较早聊天记录的压缩摘要，请优先参考：\n" + summary_text

        cleaned_recent = []
        skip_tool_at_start = True
        for msg in recent_messages:
            if skip_tool_at_start and msg.get("role") == "tool":
                continue
            skip_tool_at_start = False
            cleaned_recent.append(msg)

        if cleaned_recent and cleaned_recent[0].get("role") != "user":
            for i, msg in enumerate(cleaned_recent):
                if msg.get("role") == "user":
                    cleaned_recent = cleaned_recent[i:]
                    break

        if not cleaned_recent:
            return False

        self.chat_history = [
            {"role": "system", "content": BASE_SYSTEM_PROMPT},
            {"role": "system", "content": summary_content},
            *cleaned_recent,
        ]

        self.last_summarize_user_count = self._count_user_rounds()
        print(f"\n[上下文压缩] 已压缩较早的 {compressed_count} 条消息，保留最近 {len(cleaned_recent)} 条原文。")
        return True

    def _collect_messages_since_last_memory_extract(self) -> List[Dict[str, Any]]:
        seen_user_count = 0
        collected: List[Dict[str, Any]] = []
        for msg in self.chat_history:
            role = msg.get("role")
            if role == "user":
                seen_user_count += 1
            if seen_user_count > self.last_memory_extract_user_count:
                collected.append(msg)
        return collected

    def _format_messages_for_memory(self, messages: List[Dict[str, Any]]) -> str:
        lines = []
        for idx, msg in enumerate(messages, start=1):
            role = msg.get("role", "unknown")
            content = msg.get("content", "")
            if not isinstance(content, str):
                content = json.dumps(content, ensure_ascii=False)
            lines.append(f"[{idx}] {role}: {content}")
        return "\n".join(lines)

    def _extract_key_info_if_needed(self):
        user_rounds = self._count_user_rounds()
        pending = user_rounds - self.last_memory_extract_user_count
        if pending < self.MEMORY_EXTRACT_EVERY_USER_MESSAGES:
            return False

        candidate_messages = self._collect_messages_since_last_memory_extract()
        if not candidate_messages:
            return False

        prompt = (
            MEMORY_EXTRACTION_PROMPT.replace("{timestamp}", time.strftime("%Y-%m-%d %H:%M:%S"))
            + "\n\n最近新增的对话如下：\n"
            + self._format_messages_for_memory(candidate_messages)
        )
        memory_messages = [
            {"role": "system", "content": MEMORY_EXTRACTION_PROMPT.replace("{timestamp}", time.strftime("%Y-%m-%d %H:%M:%S"))},
            {"role": "user", "content": prompt},
        ]

        response_json, _ = self._post_chat(memory_messages, temperature=0.1)
        memory_text = self._extract_assistant_content(response_json).strip()
        if not memory_text:
            return False

        write_result = append_chat_log(memory_text)
        self.last_memory_extract_user_count = user_rounds
        print(f"\n[关键信息提取] 已提取最近 {pending} 条用户消息对应的关键信息。")
        print(f"[日志写入] {write_result['log_path']}")
        return True

    def _inject_skills_into_history(self):
        skills_msg = self._build_skills_system_message()
        skills_key = "__skills_list__"

        existing_idx = None
        for i, msg in enumerate(self.chat_history):
            if msg.get("role") == "system" and msg.get("_key") == skills_key:
                existing_idx = i
                break

        new_msg = {"role": "system", "content": skills_msg, "_key": skills_key}

        if existing_idx is not None:
            self.chat_history[existing_idx] = new_msg
        else:
            insert_pos = 1
            self.chat_history.insert(insert_pos, new_msg)

    def _execute_tool_loop(self, user_input: str, max_rounds: int | None = None):
        max_rounds = max_rounds or self.MAX_TOOL_ROUNDS
        self.chat_history.append({"role": "user", "content": user_input})

        self._inject_skills_into_history()
        self._summarize_history_if_needed()

        start_time = time.time()
        total_prompt_tokens = 0
        total_completion_tokens = 0

        for _ in range(max_rounds):
            send_messages = []
            for msg in self.chat_history:
                clean_msg = {"role": msg["role"], "content": msg["content"]}
                send_messages.append(clean_msg)

            response_json, request_body = self._post_chat(send_messages)
            assistant_content = self._extract_assistant_content(response_json)
            tool_call = self._try_parse_tool_call(assistant_content)

            total_prompt_tokens += len(request_body) // 4
            total_completion_tokens += len(assistant_content.encode("utf-8")) // 4

            if not tool_call:
                self.chat_history.append({"role": "assistant", "content": assistant_content})
                self._extract_key_info_if_needed()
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
                if tool_name == "load_skill_content":
                    skill_name = arguments.get("skill_name", "")
                    result = load_skill_content(skill_name)
                    skill_content = result.get("content", "")
                    self.loaded_skills[skill_name] = skill_content
                    skill_system_msg = self._build_skill_content_system_message(
                        skill_name, skill_content
                    )
                    self.chat_history.append(
                        {"role": "system", "content": skill_system_msg}
                    )
                    tool_payload = {
                        "tool_name": tool_name,
                        "success": True,
                        "result": {
                            "message": result.get("message", ""),
                            "skill_name": skill_name,
                            "name": result.get("name", skill_name),
                            "description": result.get("description", ""),
                        },
                    }
                    print(f"[技能加载] 已加载技能：{skill_name}")
                else:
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
        print(f"聊天日志文件：{ensure_chat_log_file()}")
        print(f"技能目录：{list_available_skills()['message']}")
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

    client = AgentMemoryLLMClient(base_url, model_name, api_token)
    client.run()


if __name__ == "__main__":
    main()
