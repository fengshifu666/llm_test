from dotenv import load_dotenv
from pathlib import Path
import os
import json
import time
import http.client
from urllib.parse import urlparse
import signal
import sys
import datetime


class StreamingLLMToolClient:
    def __init__(self, base_url, model_name, api_token):
        self.base_url = base_url
        self.model_name = model_name
        self.api_token = api_token
        self.chat_history = []
        self.running = True
        
        # 注册信号处理
        signal.signal(signal.SIGINT, self.signal_handler)
    
    def signal_handler(self, sig, frame):
        print("\n正在退出...")
        self.running = False
        sys.exit(0)
    
    # 工具函数1：列出目录下的文件
    def list_directory(self, directory):
        """列出某个目录下有哪些文件（包括文件的基本属性、大小等信息）"""
        try:
            directory = Path(directory)
            if not directory.exists() or not directory.is_dir():
                return f"错误：目录 '{directory}' 不存在或不是一个目录"
            
            files_info = []
            for item in directory.iterdir():
                item_info = {
                    "name": item.name,
                    "type": "file" if item.is_file() else "directory",
                    "size": item.stat().st_size if item.is_file() else "N/A",
                    "mtime": datetime.datetime.fromtimestamp(item.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
                }
                files_info.append(item_info)
            
            return json.dumps(files_info, ensure_ascii=False, indent=2)
        except Exception as e:
            return f"错误：{str(e)}"
    
    # 工具函数2：修改文件名字
    def rename_file(self, directory, old_name, new_name):
        """修改某个目录下某个文件的名字"""
        try:
            directory = Path(directory)
            old_path = directory / old_name
            new_path = directory / new_name
            
            if not old_path.exists():
                return f"错误：文件 '{old_path}' 不存在"
            
            old_path.rename(new_path)
            return f"成功：文件已从 '{old_name}' 重命名为 '{new_name}'"
        except Exception as e:
            return f"错误：{str(e)}"
    
    # 工具函数3：删除文件
    def delete_file(self, directory, file_name):
        """删除某个目录下的某个文件"""
        try:
            directory = Path(directory)
            file_path = directory / file_name
            
            if not file_path.exists():
                return f"错误：文件 '{file_path}' 不存在"
            
            if not file_path.is_file():
                return f"错误：'{file_path}' 不是一个文件"
            
            file_path.unlink()
            return f"成功：文件 '{file_name}' 已删除"
        except Exception as e:
            return f"错误：{str(e)}"
    
    # 工具函数4：新建文件并写入内容
    def create_file(self, directory, file_name, content):
        """在某个目录下新建1个文件，并且写入内容"""
        try:
            directory = Path(directory)
            if not directory.exists() or not directory.is_dir():
                return f"错误：目录 '{directory}' 不存在或不是一个目录"
            
            file_path = directory / file_name
            if file_path.exists():
                return f"错误：文件 '{file_name}' 已存在"
            
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            return f"成功：文件 '{file_name}' 已创建并写入内容"
        except Exception as e:
            return f"错误：{str(e)}"
    
    # 工具函数5：读取文件内容
    def read_file(self, directory, file_name):
        """读取某个目录下的某个文件内容"""
        try:
            directory = Path(directory)
            file_path = directory / file_name
            
            if not file_path.exists():
                return f"错误：文件 '{file_path}' 不存在"
            
            if not file_path.is_file():
                return f"错误：'{file_path}' 不是一个文件"
            
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            return content
        except Exception as e:
            return f"错误：{str(e)}"
    
    def call_llm_streaming(self, user_input):
        parsed = urlparse(self.base_url)
        
        if parsed.scheme == "https":
            conn = http.client.HTTPSConnection(parsed.netloc)
        else:
            conn = http.client.HTTPConnection(parsed.netloc)
        
        path = parsed.path.rstrip("/") + "/chat/completions"
        
        # 添加用户输入到聊天历史
        self.chat_history.append({"role": "user", "content": user_input})
        
        # 系统提示词，包含工具调用能力
        system_prompt = """你是一个具备工具调用能力的助手，我需要你帮助我完成一些文件操作任务。

可用工具：
1. list_directory - 列出某个目录下有哪些文件（包括文件的基本属性、大小等信息）
   参数：
   - directory: str - 目录路径

2. rename_file - 修改某个目录下某个文件的名字
   参数：
   - directory: str - 目录路径
   - old_name: str - 旧文件名
   - new_name: str - 新文件名

3. delete_file - 删除某个目录下的某个文件
   参数：
   - directory: str - 目录路径
   - file_name: str - 要删除的文件名

4. create_file - 在某个目录下新建1个文件，并且写入内容
   参数：
   - directory: str - 目录路径
   - file_name: str - 新文件名
   - content: str - 要写入的内容

5. read_file - 读取某个目录下的某个文件内容
   参数：
   - directory: str - 目录路径
   - file_name: str - 要读取的文件名

当用户请求需要使用工具时，你应该以JSON格式返回工具调用请求，格式如下：
{
  "toolcall": {
    "name": "工具名称",
    "params": {
      "参数1": "值1",
      "参数2": "值2"
    }
  }
}

当我返回工具执行结果时，你应该根据结果给用户一个友好的回复。"""
        
        # 确保聊天历史以系统提示词开头
        if not self.chat_history or self.chat_history[0]["role"] != "system":
            self.chat_history.insert(0, {"role": "system", "content": system_prompt})
        
        payload = {
            "model": self.model_name,
            "messages": self.chat_history,
            "temperature": 0.5,
            "stream": True  # 启用流式输出
        }
        
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        
        headers = {
            "Content-Type": "application/json; charset=utf-8",
            "Authorization": f"Bearer {self.api_token}"
        }
        
        start_time = time.time()
        content = ""
        
        try:
            conn.request("POST", path, body=body, headers=headers)
            resp = conn.getresponse()
            
            if resp.status != 200:
                print(f"请求失败：{resp.status} {resp.reason}")
                print(resp.read().decode("utf-8"))
                return
            
            for chunk in resp:
                if not chunk:
                    continue
                
                chunk_str = chunk.decode("utf-8")
                lines = chunk_str.split("\n")
                
                for line in lines:
                    line = line.strip()
                    if not line:
                        continue
                    if line.startswith("data:"):
                        data_part = line[5:].strip()
                        if data_part == "[DONE]":
                            break
                        try:
                            data = json.loads(data_part)
                            if "choices" in data and data["choices"]:
                                choice = data["choices"][0]
                                if "delta" in choice and "content" in choice["delta"]:
                                    delta_content = choice["delta"]["content"]
                                    print(delta_content, end="", flush=True)
                                    content += delta_content
                        except json.JSONDecodeError:
                            pass
            
            end_time = time.time()
            elapsed = end_time - start_time
            
            self.chat_history.append({"role": "assistant", "content": content})
            
            if len(self.chat_history) > 10:
                self.chat_history = self.chat_history[-10:]
            
            # 检查是否需要调用工具
            try:
                if "toolcall" in content:
                    toolcall_data = json.loads(content)
                    tool_name = toolcall_data["toolcall"]["name"]
                    tool_params = toolcall_data["toolcall"]["params"]
                    
                    print("\n正在执行工具调用...")
                    
                    # 执行工具
                    if tool_name == "list_directory":
                        result = self.list_directory(tool_params["directory"])
                    elif tool_name == "rename_file":
                        result = self.rename_file(tool_params["directory"], tool_params["old_name"], tool_params["new_name"])
                    elif tool_name == "delete_file":
                        result = self.delete_file(tool_params["directory"], tool_params["file_name"])
                    elif tool_name == "create_file":
                        result = self.create_file(tool_params["directory"], tool_params["file_name"], tool_params["content"])
                    elif tool_name == "read_file":
                        result = self.read_file(tool_params["directory"], tool_params["file_name"])
                    else:
                        result = f"错误：未知工具 '{tool_name}'"
                    
                    print(f"工具执行结果：{result}")
                    
                    # 将工具执行结果添加到聊天历史
                    self.chat_history.append({"role": "user", "content": f"工具执行结果：{result}"})
                    
                    # 再次调用LLM获取最终回复
                    self.call_llm_streaming(f"工具执行结果：{result}")
            except Exception as e:
                print(f"工具调用解析失败：{e}")
            
            prompt_tokens = len(body) // 4
            completion_tokens = len(content.encode("utf-8")) // 4
            total_tokens = prompt_tokens + completion_tokens
            
            speed = completion_tokens / elapsed if elapsed > 0 else 0
            
            print("\n\n------ 统计信息 ------")
            print(f"输入 token 数：{prompt_tokens}")
            print(f"输出 token 数：{completion_tokens}")
            print(f"总 token 数：{total_tokens}")
            print(f"耗时：{elapsed:.2f} 秒")
            print(f"生成速度：{speed:.2f} token/s")
            
        except Exception as e:
            print(f"调用失败：{e}")
        finally:
            conn.close()
    
    def run(self):
        print("正在调用 LLM，请稍候...")
        print("\n模型：")
        
        # 初始模型介绍
        self.call_llm_streaming("请你先用简短的话介绍一下你自己，然后再等待我提问。")
        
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
                self.call_llm_streaming(user_input)
            except KeyboardInterrupt:
                # 捕获 Ctrl+C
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
    
    client = StreamingLLMToolClient(base_url, model_name, api_token)
    client.run()


if __name__ == "__main__":
    main()