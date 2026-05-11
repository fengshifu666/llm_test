from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List
from urllib.parse import urlparse
import json
import os
import re
import shutil
import subprocess


class FileToolError(Exception):
    pass


ALLOWED_BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = ALLOWED_BASE_DIR.parent
SKILLS_DIR = PROJECT_ROOT / ".agents" / "skills"
WINDOWS_LOG_PATH = r"D:\\chat-log\\log.txt"
FALLBACK_LOG_PATH = ALLOWED_BASE_DIR / "chat-log" / "log.txt"
MAX_CURL_OUTPUT_CHARS = 12000
MAX_LOG_SEARCH_CHARS = 12000


def _safe_resolve(path_str: str) -> Path:
    if not path_str:
        raise FileToolError("路径不能为空")

    candidate = Path(path_str)
    if not candidate.is_absolute():
        candidate = (ALLOWED_BASE_DIR / candidate).resolve()
    else:
        candidate = candidate.resolve()

    try:
        candidate.relative_to(ALLOWED_BASE_DIR)
    except ValueError as exc:
        raise FileToolError(
            f"禁止访问 practice06 目录之外的路径：{candidate}"
        ) from exc

    return candidate


def get_chat_log_path() -> Path:
    if os.name == "nt":
        return Path(WINDOWS_LOG_PATH)
    return FALLBACK_LOG_PATH


def ensure_chat_log_file() -> Path:
    log_path = get_chat_log_path()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    if not log_path.exists():
        log_path.write_text("", encoding="utf-8")
    return log_path


def list_files(directory: str) -> Dict[str, Any]:
    dir_path = _safe_resolve(directory)
    if not dir_path.exists():
        raise FileToolError(f"目录不存在：{dir_path}")
    if not dir_path.is_dir():
        raise FileToolError(f"目标不是目录：{dir_path}")

    items: List[Dict[str, Any]] = []
    for item in sorted(dir_path.iterdir(), key=lambda p: (p.is_file(), p.name.lower())):
        stat = item.stat()
        items.append(
            {
                "name": item.name,
                "type": "directory" if item.is_dir() else "file",
                "size_bytes": stat.st_size,
                "suffix": item.suffix,
                "modified_time": stat.st_mtime,
                "absolute_path": str(item),
            }
        )

    return {
        "directory": str(dir_path),
        "count": len(items),
        "items": items,
    }


def rename_file(directory: str, old_name: str, new_name: str) -> Dict[str, Any]:
    dir_path = _safe_resolve(directory)
    if not dir_path.exists() or not dir_path.is_dir():
        raise FileToolError(f"目录不存在：{dir_path}")

    old_path = _safe_resolve(str(dir_path / old_name))
    new_path = _safe_resolve(str(dir_path / new_name))

    if not old_path.exists():
        raise FileToolError(f"文件不存在：{old_path}")
    if old_path.is_dir():
        raise FileToolError(f"目标不是文件：{old_path}")
    if new_path.exists():
        raise FileToolError(f"目标文件已存在：{new_path}")

    old_path.rename(new_path)
    return {
        "message": "文件重命名成功",
        "old_path": str(old_path),
        "new_path": str(new_path),
    }


def delete_file(directory: str, filename: str) -> Dict[str, Any]:
    dir_path = _safe_resolve(directory)
    if not dir_path.exists() or not dir_path.is_dir():
        raise FileToolError(f"目录不存在：{dir_path}")

    file_path = _safe_resolve(str(dir_path / filename))
    if not file_path.exists():
        raise FileToolError(f"文件不存在：{file_path}")
    if file_path.is_dir():
        raise FileToolError(f"目标不是文件：{file_path}")

    file_path.unlink()
    return {
        "message": "文件删除成功",
        "deleted_path": str(file_path),
    }


def create_file(directory: str, filename: str, content: str) -> Dict[str, Any]:
    dir_path = _safe_resolve(directory)
    dir_path.mkdir(parents=True, exist_ok=True)

    file_path = _safe_resolve(str(dir_path / filename))
    if file_path.exists() and file_path.is_dir():
        raise FileToolError(f"目标路径是目录，不能写入文件：{file_path}")

    file_path.write_text(content, encoding="utf-8")
    return {
        "message": "文件创建并写入成功",
        "file_path": str(file_path),
        "size_bytes": file_path.stat().st_size,
    }


def read_file(directory: str, filename: str) -> Dict[str, Any]:
    dir_path = _safe_resolve(directory)
    if not dir_path.exists() or not dir_path.is_dir():
        raise FileToolError(f"目录不存在：{dir_path}")

    file_path = _safe_resolve(str(dir_path / filename))
    if not file_path.exists():
        raise FileToolError(f"文件不存在：{file_path}")
    if file_path.is_dir():
        raise FileToolError(f"目标不是文件：{file_path}")

    content = file_path.read_text(encoding="utf-8")
    return {
        "file_path": str(file_path),
        "content": content,
        "size_bytes": file_path.stat().st_size,
    }


def curl_get(url: str) -> Dict[str, Any]:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise FileToolError("curl_get 仅支持 http:// 或 https:// URL")

    curl_bin = shutil.which("curl")
    if not curl_bin:
        raise FileToolError("当前环境未安装 curl，无法执行网络访问")

    cmd = [curl_bin, "-L", "--max-time", "15", "--silent", "--show-error", url]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except Exception as exc:
        raise FileToolError(f"curl 执行失败：{exc}") from exc

    if result.returncode != 0:
        raise FileToolError(f"curl 请求失败：{result.stderr.strip() or '未知错误'}")

    content = result.stdout
    truncated = False
    if len(content) > MAX_CURL_OUTPUT_CHARS:
        content = content[:MAX_CURL_OUTPUT_CHARS]
        truncated = True

    return {
        "url": url,
        "content": content,
        "content_length": len(result.stdout),
        "truncated": truncated,
    }


def append_chat_log(records_text: str) -> Dict[str, Any]:
    if not records_text.strip():
        raise FileToolError("写入日志内容不能为空")

    log_path = ensure_chat_log_file()
    with log_path.open("a", encoding="utf-8") as f:
        if log_path.stat().st_size > 0:
            f.write("\n")
        f.write(records_text.strip())
        f.write("\n")

    return {
        "message": "聊天关键信息已追加到日志文件",
        "log_path": str(log_path),
        "appended_chars": len(records_text),
        "size_bytes": log_path.stat().st_size,
    }


def _tokenize_query(query: str) -> List[str]:
    terms = re.findall(r"[A-Za-z0-9_\-\u4e00-\u9fff]+", query.lower())
    return [t for t in terms if len(t) >= 2]


def search_chat_log(query: str) -> Dict[str, Any]:
    log_path = ensure_chat_log_file()
    content = log_path.read_text(encoding="utf-8")
    if not content.strip():
        return {
            "query": query,
            "log_path": str(log_path),
            "matched": False,
            "snippets": [],
            "content": "",
            "message": "聊天日志为空，暂无可检索内容。",
        }

    terms = _tokenize_query(query)
    blocks = [b.strip() for b in re.split(r"\n\s*\n", content) if b.strip()]

    scored = []
    for block in blocks:
        lower_block = block.lower()
        score = sum(1 for t in terms if t in lower_block)
        if score > 0:
            scored.append((score, block))

    scored.sort(key=lambda x: x[0], reverse=True)
    selected_blocks = [block for _, block in scored[:8]]

    if not selected_blocks:
        selected_blocks = blocks[-5:]

    merged = "\n\n---\n\n".join(selected_blocks)
    truncated = False
    if len(merged) > MAX_LOG_SEARCH_CHARS:
        merged = merged[:MAX_LOG_SEARCH_CHARS]
        truncated = True

    return {
        "query": query,
        "log_path": str(log_path),
        "matched": bool(scored),
        "snippets": selected_blocks,
        "content": merged,
        "truncated": truncated,
        "message": "已根据查询返回聊天日志片段，请结合这些历史记录回答用户。",
    }


def anythingllm_query(message: str) -> Dict[str, Any]:
    api_key = os.getenv("ANYTHINGLLM_API_KEY")
    workspace_slug = os.getenv("ANYTHINGLLM_WORKSPACE_SLUG")

    if not api_key:
        raise FileToolError("未配置 ANYTHINGLLM_API_KEY 环境变量")
    if not workspace_slug:
        raise FileToolError("未配置 ANYTHINGLLM_WORKSPACE_SLUG 环境变量")

    curl_bin = shutil.which("curl")
    if not curl_bin:
        raise FileToolError("当前环境未安装 curl，无法调用 AnythingLLM API")

    url = f"http://localhost:3001/api/v1/workspace/{workspace_slug}/chat"
    payload = json.dumps({"message": message}, ensure_ascii=False)

    cmd = [
        curl_bin,
        "-X", "POST",
        url,
        "-H", f"Authorization: Bearer {api_key}",
        "-H", "Content-Type: application/json",
        "-d", payload,
        "--max-time", "30",
        "--silent",
        "--show-error",
    ]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except Exception as exc:
        raise FileToolError(f"curl 执行失败：{exc}") from exc

    if result.returncode != 0:
        raise FileToolError(f"AnythingLLM API 请求失败：{result.stderr.strip() or '未知错误'}")

    try:
        response_data = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise FileToolError(f"AnythingLLM 返回了无效的 JSON 响应：{result.stdout[:500]}") from exc

    return {
        "status": "success",
        "data": response_data,
        "workspace": workspace_slug,
        "query": message,
        "message": "成功从文档仓库获取查询结果",
    }


def _parse_yaml_front_matter(text: str) -> Dict[str, str]:
    match = re.match(r"^---\s*\n(.*?)\n---", text, re.DOTALL)
    if not match:
        return {}

    yaml_text = match.group(1).strip()
    result: Dict[str, str] = {}
    for line in yaml_text.splitlines():
        line = line.strip()
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            result[key] = value
    return result


def _extract_body_after_front_matter(text: str) -> str:
    match = re.match(r"^---\s*\n.*?\n---\s*\n", text, re.DOTALL)
    if match:
        return text[match.end():].strip()
    return text.strip()


def list_available_skills() -> Dict[str, Any]:
    if not SKILLS_DIR.exists() or not SKILLS_DIR.is_dir():
        return {
            "skills": [],
            "message": f"技能目录不存在：{SKILLS_DIR}",
        }

    skills: List[Dict[str, str]] = []
    for sub_dir in sorted(SKILLS_DIR.iterdir()):
        if not sub_dir.is_dir():
            continue
        skill_md = sub_dir / "SKILL.md"
        if not skill_md.exists():
            continue
        try:
            content = skill_md.read_text(encoding="utf-8")
            front_matter = _parse_yaml_front_matter(content)
            name = front_matter.get("name", sub_dir.name)
            description = front_matter.get("description", "")
            skills.append({"name": name, "description": description})
        except Exception:
            continue

    return {
        "skills": skills,
        "count": len(skills),
        "message": f"共找到 {len(skills)} 个可用技能",
    }


def load_skill_content(skill_name: str) -> Dict[str, Any]:
    if not SKILLS_DIR.exists():
        raise FileToolError(f"技能目录不存在：{SKILLS_DIR}")

    skill_dir = SKILLS_DIR / skill_name
    if not skill_dir.exists() or not skill_dir.is_dir():
        available = [
            d.name for d in SKILLS_DIR.iterdir() if d.is_dir() and (d / "SKILL.md").exists()
        ]
        raise FileToolError(
            f"技能不存在：{skill_name}，可用技能：{', '.join(available) if available else '无'}"
        )

    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        raise FileToolError(f"技能文件不存在：{skill_md}")

    content = skill_md.read_text(encoding="utf-8")
    front_matter = _parse_yaml_front_matter(content)
    body = _extract_body_after_front_matter(content)

    if not body.strip():
        raise FileToolError(f"技能 {skill_name} 的正文内容为空")

    return {
        "skill_name": skill_name,
        "name": front_matter.get("name", skill_name),
        "description": front_matter.get("description", ""),
        "content": body,
        "message": f"已加载技能：{skill_name}",
    }


TOOLS = {
    "list_files": list_files,
    "rename_file": rename_file,
    "delete_file": delete_file,
    "create_file": create_file,
    "read_file": read_file,
    "curl_get": curl_get,
    "search_chat_log": search_chat_log,
    "anythingllm_query": anythingllm_query,
    "list_available_skills": list_available_skills,
    "load_skill_content": load_skill_content,
}


def call_tool(tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    func = TOOLS.get(tool_name)
    if func is None:
        raise FileToolError(f"未知工具：{tool_name}")

    return func(**arguments)
