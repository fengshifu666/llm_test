# Agent 开发教学项目

## 项目简介

这是一个循序渐进的 Agent 开发教学项目，通过 6 个 practice 模块，从基础的 LLM 流式调用开始，逐步构建一个功能完整的 AI Agent 系统，包含工具调用、对话压缩、记忆提取、文档仓库查询、技能系统和链式工具调用等高级功能。

## 项目结构

```
llm_test/
├── .env.example          # 环境变量配置示例
├── .env                  # 环境变量配置（需自行创建）
├── .gitignore
├── requirements.txt      # Python 依赖
├── .agents/
│   └── skills/           # 技能目录
│       ├── code_review/
│       ├── summarize/
│       └── translation/
├── practice01/           # 基础流式 LLM 客户端
├── practice02/           # 工具调用（文件操作 + 网络访问）
├── practice03/           # 高级功能（对话压缩 + 记忆提取 + 日志检索）
├── practice04/           # AnythingLLM 文档仓库查询集成
├── practice05/           # 技能系统集成
└── practice06/           # 链式工具调用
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
- `ANYTHINGLLM_API_KEY`: AnythingLLM 实例的 API 密钥（仅在 practice04-06 中使用）
- `ANYTHINGLLM_WORKSPACE_SLUG`: AnythingLLM 工作区标识符（仅在 practice04-06 中使用）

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
# .env 文件中需要配置以下变量（仅 practice04-06 需要）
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

**学习要点：**
- 第三方 API 集成模式
- subprocess 与 curl 命令调用
- API 认证与安全管理
- 工具触发规则设计（关键词匹配）
- 多工具协同工作机制

---

### Practice05 - 技能系统集成

**功能：**
- 继承 practice04 的所有功能（8个工具）
- **技能系统**:
  - `list_available_skills`: 列出所有可用的技能名称和描述
  - `load_skill_content`: 加载指定技能的正文内容，加载后严格遵照技能指令执行
- **技能目录结构**:
  - 技能存储在 `.agents/skills/` 目录下
  - 每个技能包含 `SKILL.md` 文件，定义技能名称、描述和执行指令
- **智能技能匹配**:
  - 当用户的需求与某个可用技能匹配时，自动调用 `load_skill_content` 加载技能
  - 加载后将技能内容作为系统消息注入对话历史

**新增工具说明：**
```
9. list_available_skills
   - 功能：列出所有可用的技能名称和描述
   - 参数：{}（无需参数）
   - 返回：包含 skills 列表的字典

10. load_skill_content
   - 功能：加载指定技能的正文内容，加载后严格遵照技能正文中的指令执行
   - 参数：{"skill_name": "技能名称"}
   - 返回：包含技能内容、名称、描述的字典
```

**内置技能：**
- `code_review`: 代码审查技能，对代码进行规范性、安全性和性能方面的审查
- `summarize`: 文本摘要技能，对长文本进行提炼和总结
- `translation`: 翻译技能，支持中英文互译

**文件：**
- `llm_client.py`: 更新系统提示词（10个工具），新增技能注入机制
- `file_tools.py`: 新增 `list_available_skills` 和 `load_skill_content` 函数

**运行：**
```bash
cd practice05
python llm_client.py
```

**使用示例：**
```
你：请帮我审查一下这段代码
AI: [调用 list_available_skills 获取可用技能]
   [匹配到 code_review 技能，调用 load_skill_content 加载]
   [按照技能指令执行代码审查]
```

**学习要点：**
- 技能系统设计模式
- 动态技能加载机制
- 技能指令遵循执行
- 技能与工具的协同工作

---

### Practice06 - 链式工具调用

**功能：**
- 继承 practice05 的所有功能（10个工具）
- **链式工具调用**:
  - 支持多步骤任务的自动化执行
  - 能够根据前一个工具的输出结果，自主决定下一步调用哪个工具
  - 最多支持 10 轮迭代调用
- **链式调用上下文管理**:
  - `ChainedCallContext`: 管理链式调用的状态和历史
  - 记录每一步的工具调用、参数和结果
  - 支持中间变量存储和引用
- **智能决策引擎**:
  - 根据用户请求和已执行历史决定下一步操作
  - 自动分析工具调用的依赖关系
  - 支持提前终止（任务完成时）

**链式调用规则：**
1. **工具调用顺序依赖**: 某些工具的输出是另一些工具的必要输入
2. **中间结果分析**: 每次工具调用后，从中提取下一步所需的关键信息
3. **上下文变量使用**: 前一步工具返回的结果可作为后续步骤的参数

**链式调用示例流程：**
```
用户请求：读取当前目录下第一个 .txt 文件的内容
  ├── 步骤1: list_files → 获取文件列表
  ├── 步骤2: read_file  → 读取第一个 .txt 文件
  └── 步骤3: 返回最终结果
```

**文件：**
- `llm_client.py`: 新增 `execute_chained_tool_call` 方法和决策引擎
- `file_tools.py`: 继承 practice05 的工具实现

**运行：**
```bash
cd practice06
python llm_client.py
```

**进入链式调用模式：**
```
你：chain 读取当前目录下第一个 .txt 文件的内容
AI: [链式调用模式启动]
   [步骤1] list_files({})
   [步骤2] read_file({"directory": ".", "filename": "xxx.txt"})
   [任务完成] 文件内容如下：...
```

**学习要点：**
- 链式调用模式设计
- 多步骤任务规划
- 中间结果传递与分析
- 决策引擎实现

## 技术栈

- **Python 3.7+**
- **标准库**: `http.client`, `json`, `subprocess`, `signal`, `pathlib`, `os`, `uuid`
- **第三方库**: `python-dotenv`（环境变量管理）
- **外部工具**: `curl`（网络请求）
- **LLM API**: OpenAI 兼容 API（如 LM Studio、Ollama 等）
- **AnythingLLM**: 文档仓库管理系统（可选，practice04-06）

## 核心特性

### 1. 流式输出
实时显示 LLM 生成的内容，提升用户体验

### 2. 工具调用
通过 Function Calling 机制扩展 LLM 能力，支持文件操作、网络访问等

### 3. 上下文管理
- 自动压缩长对话历史
- 提取和保存关键记忆
- 检索历史聊天信息

### 4. 文档仓库集成
支持 AnythingLLM 文档仓库查询，扩展知识库检索能力

### 5. 技能系统
支持动态加载和执行技能，扩展 Agent 的专业能力

### 6. 链式工具调用
支持多步骤任务的自动化执行，实现复杂任务的自动规划

### 7. 安全限制
- 文件系统访问限制在特定目录
- API 密钥通过环境变量管理
- 工具调用轮次限制

### 8. 性能监控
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

### 技能调用（Practice05）
```
你：请帮我写一段代码的摘要
AI: [调用 load_skill_content 加载 summarize 技能]
   [按照技能指令执行文本摘要]
```

### 链式调用（Practice06）
```
你：chain 列出当前目录，然后读取第一个 Python 文件
AI: [步骤1] list_files → 获取文件列表
   [步骤2] read_file → 读取文件内容
   [任务完成] 返回文件内容
```

## 学习路径

```
Practice01 (基础流式调用) 
    ↓
Practice02 (工具调用)
    ↓
Practice03 (记忆管理)
    ↓
Practice04 (文档仓库集成)
    ↓
Practice05 (技能系统)
    ↓
Practice06 (链式调用)
```

每个 practice 都是前一个的扩展和增强，建议按顺序学习。

## 扩展建议

- 添加更多工具（如代码执行、数据库查询等）
- 实现更智能的上下文压缩算法
- 支持多模态输入（图片、音频等）
- 添加 Web UI 界面
- 实现 Agent 规划和任务分解能力
- 支持更多技能类型（如数据分析、报告生成等）