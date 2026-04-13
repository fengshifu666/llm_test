# LLM 客户端项目

## 项目结构

```
llm_test/
├── practice01/
│   └── llm_client.py    # LLM 客户端主程序
├── .env.example         # 环境变量示例文件
├── .gitignore           # Git 忽略文件
├── requirements.txt     # 项目依赖
└── README.md            # 项目说明文档
```

## 代码功能用途

### practice01/llm_client.py

这是一个 LLM (大型语言模型) API 客户端程序，主要功能包括：

1. **API 调用**：通过 HTTP/HTTPS 连接调用 LLM API，支持标准的 OpenAI 兼容接口
2. **配置管理**：从 .env 文件加载 API 配置（BASE_URL、MODEL_NAME、API_TOKEN）
3. **聊天交互**：提供命令行聊天界面，支持用户与 LLM 进行对话
4. **统计信息**：显示每次 API 调用的 token 数、耗时和生成速度
5. **错误处理**：处理 API 调用过程中可能出现的异常
6. **退出机制**：支持通过输入 "quit"、"exit" 或 "q" 退出聊天

## 实现的教学目标

1. **HTTP/HTTPS 编程**：学习如何使用 Python 的 http.client 模块发送 HTTP 请求
2. **JSON 处理**：学习如何构建和解析 JSON 数据
3. **环境变量管理**：学习如何使用 dotenv 库从 .env 文件加载配置
4. **命令行交互**：学习如何构建交互式命令行程序
5. **异常处理**：学习如何使用 try-except-finally 处理异常
6. **URL 解析**：学习如何使用 urllib.parse 解析 URL
7. **性能统计**：学习如何计算和显示程序执行的性能指标
8. **模块化设计**：学习如何将功能封装到函数中，提高代码可维护性

## 如何使用

1. 复制 `.env.example` 文件为 `.env` 并填写相应的配置信息
2. 安装依赖：`pip install -r requirements.txt`
3. 运行程序：`python practice01/llm_client.py`
4. 在命令行中输入问题与 LLM 进行对话
5. 输入 "quit" 退出程序

## 依赖说明

- `python-dotenv`：用于加载 .env 文件中的环境变量

## 注意事项

- 请确保 .env 文件中的 API 配置正确无误
- 不同的 LLM API 可能有不同的接口格式，可能需要根据实际情况调整代码
- 程序会显示详细的统计信息，有助于了解 API 调用的性能