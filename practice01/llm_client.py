from dotenv import load_dotenv
from pathlib import Path
import os
import json
import time
import http.client
from urllib.parse import urlparse
import signal
import sys


class StreamingLLMClient:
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
    
    def call_llm_streaming(self, user_input):
        parsed = urlparse(self.base_url)
        
        if parsed.scheme == "https":
            conn = http.client.HTTPSConnection(parsed.netloc)
        else:
            conn = http.client.HTTPConnection(parsed.netloc)
        
        path = parsed.path.rstrip("/") + "/chat/completions"
        
        # 添加用户输入到聊天历史
        self.chat_history.append({"role": "user", "content": user_input})
        
        payload = {
            "model": self.model_name,
            "messages": self.chat_history,
            "temperature": 0.7,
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
        print("\n模型自我介绍：")
        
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
    
    client = StreamingLLMClient(base_url, model_name, api_token)
    client.run()


if __name__ == "__main__":
    main()