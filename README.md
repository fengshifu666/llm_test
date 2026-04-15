# LLM 客户端项目

## 项目结构

```
llm_test/
├── practice01/
│   └── llm_client.py            # 基础 LLM 客户端程序
├── practice02/
│   └── streaming_llm_client.py  # 支持流式输出的 LLM 客户端程序
├── .env.example                 # 环境变量示例文件
├── .gitignore                   # Git 忽略文件
├── requirements.txt             # 项目依赖
└── README.md                    # 项目说明文档
```

## 代码功能用途

### practice01/llm_client.py

这是一个基础的 LLM (大型语言模型) API 客户端程序，主要功能包括：

1. **API 调用**：通过 HTTP/HTTPS 连接调用 LLM API，支持标准的 OpenAI 兼容接口
2. **配置管理**：从 .env 文件加载 API 配置（BASE_URL、MODEL_NAME、API_TOKEN）
3. **聊天交互**：提供命令行聊天界面，支持用户与 LLM 进行对话
4. **统计信息**：显示每次 API 调用的 token 数、耗时和生成速度
5. **错误处理**：处理 API 调用过程中可能出现的异常
6. **退出机制**：支持通过输入 "quit"、"exit" 或 "q" 退出聊天

### practice02/llm_tool_client.py

这是一个增强版的 LLM API 客户端程序，在基础功能上增加了以下特性：

1. **流式输出**：支持模型回复的实时流式显示，提供更好的用户体验
2. **历史聊天记录**：自动将聊天历史添加到上下文，使模型能够理解对话的连续性
3. **聊天历史管理**：限制聊天历史长度，避免 token 数过大
4. **信号处理**：支持通过 Ctrl+C 优雅退出终端
5. **异常捕获**：增强的异常处理，确保程序稳定运行
6. **面向对象设计**：使用类封装功能，提高代码可维护性
7. **工具调用能力**：支持以下工具：
   - list_directory：列出目录下的文件信息
   - rename_file：修改文件名字
   - delete_file：删除文件
   - create_file：新建文件并写入内容
   - read_file：读取文件内容
   - curl：通过网络访问网页并返回内容
   - get_current_date：获取当前日期

## 实现的教学目标

### practice01/llm_client.py

1. **HTTP/HTTPS 编程**：学习如何使用 Python 的 http.client 模块发送 HTTP 请求
2. **JSON 处理**：学习如何构建和解析 JSON 数据
3. **环境变量管理**：学习如何使用 dotenv 库从 .env 文件加载配置
4. **命令行交互**：学习如何构建交互式命令行程序
5. **异常处理**：学习如何使用 try-except-finally 处理异常
6. **URL 解析**：学习如何使用 urllib.parse 解析 URL
7. **性能统计**：学习如何计算和显示程序执行的性能指标
8. **模块化设计**：学习如何将功能封装到函数中，提高代码可维护性

### practice02/llm_tool_client.py

1. **流式 API 调用**：学习如何处理 SSE (Server-Sent Events) 格式的流式响应
2. **面向对象编程**：学习如何使用类封装相关功能和状态
3. **信号处理**：学习如何处理系统信号（如 Ctrl+C）
4. **聊天上下文管理**：学习如何维护和管理聊天历史记录
5. **异常处理增强**：学习如何捕获和处理不同类型的异常
6. **用户体验优化**：学习如何通过流式输出提升用户体验
7. **资源管理**：学习如何合理管理和限制聊天历史长度
8. **工具调用能力**：学习如何实现和集成外部工具调用
9. **网络编程**：学习如何使用 http.client 模块进行网络请求
10. **URL 解析**：学习如何解析和处理 URL

## 如何使用

### 基础客户端（practice01）

1. 复制 `.env.example` 文件为 `.env` 并填写相应的配置信息
2. 安装依赖：`pip install -r requirements.txt`
3. 运行程序：`python practice01/llm_client.py`
4. 在命令行中输入问题与 LLM 进行对话
5. 输入 "quit" 退出程序

### 流式客户端（practice02）

1. 确保 `.env` 文件配置正确
2. 安装依赖：`pip install -r requirements.txt`
3. 运行程序：`python practice02/streaming_llm_client.py`
4. 在命令行中输入问题与 LLM 进行对话
5. 输入 "quit" 或按 Ctrl+C 退出程序

## 依赖说明

- `python-dotenv`：用于加载 .env 文件中的环境变量

## 注意事项

- 请确保 .env 文件中的 API 配置正确无误
- 不同的 LLM API 可能有不同的接口格式，可能需要根据实际情况调整代码
- 流式客户端需要 API 支持流式输出功能
- 程序会显示详细的统计信息，有助于了解 API 调用的性能