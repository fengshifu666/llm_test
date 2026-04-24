# Agent 开发教学项目

## 项目简介

这是一个循序渐进的 Agent 开发教学项目，通过 4 个 practice 模块，从基础的 LLM 流式调用开始，逐步构建一个功能完整的 AI Agent 系统。

## 项目结构

```
llm_test/
├── .env.example          # 环境变量配置示例
├── .env                  # 环境变量配置（需自行创建）
├── .gitignore
├── requirements.txt      # Python 依赖
├── practice01/           # 基础流式 LLM 客户端
├── practice02/           # 工具调用（文件操作 + 网络访问）
├── practice03/           # 高级功能（对话压缩 + 记忆提取 + 日志检索）
└── practice04/           # AnythingLLM 文档仓库查询集成
```

## 环境配置

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env` 并填写配置：

```bash
cp .env.example .env
```

编辑 `.env` 文件：

```env
BASE_URL=http://127.0.0.1:1234/v1
MODEL_NAME=qwen/qwen3.5-4b
API_TOKEN=your_api_token
ANYTHINGLLM_API_KEY=your_anythingllm_api_key
ANYTHINGLLM_WORKSPACE_SLUG=your_workspace_slug
```

**配置说明：**
- `BASE_URL`: LLM API 的基础 URL（兼容 OpenAI API 格式）
- `MODEL_NAME`: 使用的模型名称
- `API_TOKEN`: LLM API 的认证令牌
- `ANYTHINGLLM_API_KEY`: AnythingLLM 实例的 API 密钥（仅在 practice04 中使用）
- `ANYTHINGLLM_WORKSPACE_SLUG`: AnythingLLM 工作区标识符（仅在 practice04 中使用）

## Practice 模块说明

### Practice01 - 基础流式 LLM 客户端

**功能：**
- 使用标准库 `http.client` 调用 OpenAI 兼容的 LLM API
- 实现流式输出（streaming），实时显示生成的文本
- 维护聊天历史（最多保留 10 条消息）
- 显示 token 统计信息（输入/输出/总计）和生成速度
- 支持 Ctrl+C 优雅退出

**文件：**
- `llm_client.py`: 流式 LLM 客户端实现

**运行：**
```bash
cd practice01
python llm_client.py
```

**学习要点：**
- HTTP 请求与流式响应处理
- JSON 解析与错误处理
- 信号处理（SIGINT）
- Token 估算与性能统计

---

### Practice02 - 工具调用（Function Calling）

**功能：**
- 实现工具调用机制（Function Calling）
- 6 个内置工具：
  1. `list_files`: 列出目录内容
  2. `rename_file`: 重命名文件
  3. `delete_file`: 删除文件
  4. `create_file`: 创建文件
  5. `read_file`: 读取文件内容
  6. `curl_get`: 通过 curl 访问网页
- 工作目录安全限制（仅允许访问 practice02 目录）
- 工具调用结果反馈给 LLM
- 最多 5 轮工具调用限制

**文件：**
- `llm_client.py`: 工具调用客户端
- `file_tools.py`: 工具实现
- `llm.txt`: 系统提示词配置

**运行：**
```bash
cd practice02
python llm_client.py
```

**学习要点：**
- Function Calling 协议设计
- 工具注册与调用机制
- 文件系统安全访问控制
- 多轮工具调用循环
- JSON 格式的工具调用解析

---

### Practice03 - 高级 Agent 功能

**功能：**
- 继承 practice02 的所有功能
- **对话压缩（Context Summarization）**:
  - 自动检测上下文长度（超过 3000 字符或 5 轮用户消息）
  - 压缩较早的聊天记录，保留关键信息
  - 避免频繁压缩（至少 3 轮用户消息间隔）
- **记忆提取（Memory Extraction）**:
  - 每 5 轮用户消息自动提取关键信息
  - 使用 5W 规则（who, what, when, where, why）
  - 持久化到聊天日志文件
- **聊天日志检索**:
  - `search_chat_log` 工具：检索历史聊天中的关键信息
  - `/search` 命令触发检索
  - 基于关键词匹配的相关性评分
- 完善的统计信息（token 数、耗时、生成速度）

**文件：**
- `llm_client.py`: 高级 Agent 客户端
- `file_tools.py`: 工具实现（新增 `search_chat_log` 和 `append_chat_log`）

**运行：**
```bash
cd practice03
python llm_client.py
```

**学习要点：**
- 上下文窗口管理
- 对话压缩算法
- 关键信息提取
- 聊天日志持久化与检索
- Agent 记忆系统设计

---

### Practice04 - AnythingLLM 文档仓库查询

**功能：**
- 继承 practice03 的所有功能（8个工具）
- **AnythingLLM 集成**:
  - `anythingllm_query` 工具：查询 AnythingLLM 文档仓库中的知识库内容
  - 使用 subprocess 调用 curl 命令访问 AnythingLLM API
  - Bearer Token 认证机制
  - 自动解析 JSON 响应并提取查询结果
  - 支持中文查询和响应
- **智能触发规则**:
  - 当用户提到"文档仓库"、"文件仓库"、"仓库"时自动触发
  - 当用户要求查询已上传的文档、知识库内容时自动触发
  - 与 `search_chat_log` 工具协同工作，提供完整的记忆和文档检索能力

**新增工具说明：**
```
8. anythingllm_query
   - 功能：查询文档仓库（AnythingLLM）中的知识库内容
   - 触发条件：用户提到"文档仓库"、"文件仓库"、"仓库"或要求查询知识库
   - 参数：{"message": "要查询的问题或关键词"}
   - 返回：包含 workspace、query、response、success 等字段的字典
```

**环境配置要求：**
```env
# .env 文件中需要配置以下变量（仅 practice04 需要）
ANYTHINGLLM_API_KEY=your_anythingllm_api_key    # AnythingLLM API 密钥
ANYTHINGLLM_WORKSPACE_SLUG=your_workspace_slug  # 工作区标识符（如：ai）
```

**前置条件：**
1. AnythingLLM 服务正在运行（默认地址：http://localhost:3001）
2. 已在 AnythingLLM 中创建工作区并上传文档
3. 已获取 API 密钥（在 AnythingLLM 设置中生成）
4. `.env` 文件中正确配置了 `ANYTHINGLLM_API_KEY` 和 `ANYTHINGLLM_WORKSPACE_SLUG`

**文件：**
- `llm_client.py`: 更新系统提示词（8个工具）和触发规则
- `file_tools.py`: 新增 `anythingllm_query` 函数实现
- `test_anythingllm.py`: AnythingLLM 查询测试脚本

**运行：**
```bash
cd practice04
python llm_client.py
```

**测试 AnythingLLM 连接：**
```bash
cd practice04
python test_anythingllm.py
```
测试脚本会验证：
- 环境变量是否正确配置
- AnythingLLM 服务是否可访问
- API 调用是否正常返回结果

**使用示例：**

示例 1 - 查询文档仓库：
```
你：请帮我查一下文档仓库里关于机器学习的内容
AI: [调用 anythingllm_query 工具]
[工具调用] anythingllm_query({"message": "机器学习"})
根据文档仓库的查询结果，机器学习是...
```

示例 2 - 搜索特定信息：
```
你：在文件仓库中找找关于API配置的信息
AI: [自动识别"文件仓库"关键词并调用 anythingllm_query]
[工具调用] anythingllm_query({"message": "API配置"})
从文档仓库中找到以下关于API配置的信息...
```

示例 3 - 结合聊天记录：
```
你：/search 我们之前讨论过什么？然后再查一下文档仓库
AI: [先调用 search_chat_log 检索历史记录]
   [再调用 anythingllm_query 查询文档仓库]
根据聊天记录，我们之前讨论了...另外从文档仓库中...
```

**学习要点：**
- 第三方 API 集成模式
- subprocess 与 curl 命令调用
- API 认证与安全管理
- 工具触发规则设计（关键词匹配）
- 多工具协同工作机制
- 错误处理与异常捕获
- JSON 响应解析

**常见问题排查：**

1. **连接失败**：
   - 检查 AnythingLLM 服务是否运行：访问 http://localhost:3001
   - 确认 API 地址是否正确（默认 localhost:3001）

2. **认证错误**：
   - 检查 `.env` 文件中的 `ANYTHINGLLM_API_KEY` 是否正确
   - 在 AnythingLLM 设置中重新生成 API 密钥

3. **工作区不存在**：
   - 确认 `ANYTHINGLLM_WORKSPACE_SLUG` 配置正确
   - 在 AnythingLLM 中检查工作区是否存在

4. **curl 未安装**：
   - Windows: 通常已内置，如未安装请下载 curl
   - Linux/Mac: `sudo apt-get install curl` 或 `brew install curl`

## 技术栈

- **Python 3.7+**
- **标准库**: `http.client`, `json`, `subprocess`, `signal`, `pathlib`, `os`
- **第三方库**: `python-dotenv`（环境变量管理）
- **外部工具**: `curl`（网络请求）
- **LLM API**: OpenAI 兼容 API（如 LM Studio、Ollama 等）
- **AnythingLLM**: 文档仓库管理系统（可选，仅 practice04 需要）

## 核心特性

### 1. 流式输出
实时显示 LLM 生成的内容，提升用户体验

### 2. 工具调用
通过 Function Calling 机制扩展 LLM 能力，支持文件操作、网络访问等

### 3. 上下文管理
- 自动压缩长对话历史
- 提取和保存关键记忆
- 检索历史聊天信息

### 4. 安全限制
- 文件系统访问限制在特定目录
- API 密钥通过环境变量管理
- 工具调用轮次限制

### 5. 性能监控
- Token 统计（输入/输出/总计）
- 生成速度（token/s）
- 耗时统计

## 使用示例

### 基础对话（Practice01）
```
你：你好，请介绍一下自己
AI: [流式输出回答]
```

### 文件操作（Practice02）
```
你：列出当前目录的文件
AI: [调用 list_files 工具并展示结果]
```

### 记忆检索（Practice03）
```
你：/search 我们之前讨论过什么？
AI: [调用 search_chat_log 工具检索历史记录]
```

### 文档仓库查询（Practice04）
```
你：请查询文档仓库，什么是机器学习？
AI: [调用 anythingllm_query 工具查询 AnythingLLM 文档仓库]
```

## 注意事项

1. **环境要求**:
   - Python 3.7 或更高版本
   - 可用的 LLM API（兼容 OpenAI API 格式）
   - `curl` 命令已安装（用于网络请求）
   - AnythingLLM 实例运行（仅 practice04，可选）

2. **安全**:
   - 不要将 `.env` 文件提交到版本控制系统
   - API 密钥请妥善保管，不要泄露
   - 文件操作限制在 practice 目录内

3. **性能**:
   - 工具调用会增加响应时间
   - 对话压缩和记忆提取会额外调用 LLM API
   - 建议根据实际需求调整上下文限制参数

## 学习路径

```
Practice01 (基础) 
    ↓
Practice02 (工具调用)
    ↓
Practice03 (记忆管理)
    ↓
Practice04 (外部集成)
```

每个 practice 都是前一个的扩展和增强，建议按顺序学习。

## 扩展建议

- 添加更多工具（如代码执行、数据库查询等）
- 实现更智能的上下文压缩算法
- 支持多模态输入（图片、音频等）
- 添加 Web UI 界面
- 实现 Agent 规划和任务分解能力
