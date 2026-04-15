from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List
import subprocess


class FileToolError(Exception):
    pass


ALLOWED_BASE_DIR = Path(__file__).resolve().parent
CURL_TIMEOUT_SECONDS = 15
MAX_CURL_OUTPUT_CHARS = 20000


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
            f"禁止访问 practice02 目录之外的路径：{candidate}"
        ) from exc

    return candidate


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
    if not url:
        raise FileToolError("URL 不能为空")
    if not (url.startswith("http://") or url.startswith("https://")):
        raise FileToolError("URL 必须以 http:// 或 https:// 开头")

    command = [
        "curl",
        "-L",
        "--max-time",
        str(CURL_TIMEOUT_SECONDS),
        "-A",
        "practice02-curl-tool/1.0",
        url,
    ]

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except FileNotFoundError as exc:
        raise FileToolError("当前环境未安装 curl 命令") from exc
    except Exception as exc:
        raise FileToolError(f"执行 curl 失败：{exc}") from exc

    output = result.stdout or ""
    error_output = result.stderr or ""
    truncated = False
    if len(output) > MAX_CURL_OUTPUT_CHARS:
        output = output[:MAX_CURL_OUTPUT_CHARS]
        truncated = True

    if result.returncode != 0:
        raise FileToolError(
            f"curl 请求失败，退出码：{result.returncode}，错误信息：{error_output.strip()}"
        )

    return {
        "url": url,
        "command": " ".join(command),
        "content": output,
        "content_length": len(output),
        "truncated": truncated,
        "stderr": error_output.strip(),
    }


TOOLS = {
    "list_files": list_files,
    "rename_file": rename_file,
    "delete_file": delete_file,
    "create_file": create_file,
    "read_file": read_file,
    "curl_get": curl_get,
}


def call_tool(tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    func = TOOLS.get(tool_name)
    if func is None:
        raise FileToolError(f"未知工具：{tool_name}")

    return func(**arguments)
