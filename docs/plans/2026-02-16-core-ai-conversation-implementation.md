# ClawChat 核心 AI 对话能力实现计划

## 文档信息

| 项目 | 内容 |
|------|------|
| 版本 | v1.0 |
| 创建日期 | 2026-02-16 |
| 关联设计文档 | 2026-02-16-core-ai-conversation-design.md |

---

## 1. 实现概览

### 1.1 总体目标

完成四个核心模块的开发和集成：
1. 多LLM支持模块（LLM Gateway）
2. 工具调用模块（Tool Registry + Executor）
3. 上下文记忆模块（Memory Manager）
4. Skills 系统（Skill Manager）

### 1.2 实现原则

- **渐进式开发**：按模块顺序实现，每个模块完成后进行测试
- **保持兼容**：重构过程中确保现有功能正常工作
- **测试驱动**：每个模块编写对应的单元测试
- **文档同步**：代码变更同步更新文档

---

## 2. 任务分解

### 阶段一：基础设施准备（Day 1）

#### 任务 1.1：创建目录结构
- 创建 `llm/providers/` 目录
- 创建 `skills/` 目录及其子目录
- 创建 `memory/` 新模块文件

#### 任务 1.2：安装依赖
- 添加 `chromadb` 到 requirements.txt
- 添加 `pyyaml` 到 requirements.txt
- 执行依赖安装

#### 任务 1.3：创建类型定义文件
- 创建 `llm/types.py`
- 创建 `tools/schema.py`
- 创建 `skills/types.py`
- 创建 `memory/types.py`

---

### 阶段二：多LLM支持模块（Day 2-3）

#### 任务 2.1：Provider 基类与接口
**文件**: `llm/providers/base.py`

```python
# 实现内容
- BaseProvider 抽象类
- chat() 抽象方法
- chat_stream() 抽象方法
- supports_tools() 方法
- supports_streaming() 方法
```

**验收标准**:
- [ ] 基类定义完整
- [ ] 抽象方法正确声明
- [ ] 类型注解完整

#### 任务 2.2：OpenAI Provider
**文件**: `llm/providers/openai.py`

```python
# 实现内容
- OpenAIProvider 类
- chat() 方法实现
- chat_stream() 方法实现
- 工具调用支持
- 响应解析
```

**验收标准**:
- [ ] 正常对话功能正常
- [ ] 工具调用格式正确
- [ ] 流式响应正常
- [ ] 错误处理完善

#### 任务 2.3：其他 Provider 实现
**文件**: `llm/providers/deepseek.py`, `llm/providers/anthropic.py` 等

```python
# 实现内容
- DeepSeekProvider
- AnthropicProvider
- ZhipuProvider
- KimiProvider
- QwenProvider
- GoogleProvider
- OpenRouterProvider
```

**验收标准**:
- [ ] 各 Provider 独立可用
- [ ] API 调用正常
- [ ] 响应格式统一

#### 任务 2.4：LLM Gateway
**文件**: `llm/gateway.py`

```python
# 实现内容
- LLMGateway 类
- 工具注册管理
- chat() 方法
- chat_stream() 方法
- chat_with_tool_execution() 方法
```

**验收标准**:
- [ ] 工具注册功能正常
- [ ] 对话功能正常
- [ ] 自动工具执行正常

#### 任务 2.5：Provider 工厂
**文件**: `llm/providers/__init__.py`

```python
# 实现内容
- PROVIDERS 字典
- create_provider() 函数
- get_available_providers() 函数
```

**验收标准**:
- [ ] 工厂函数正常工作
- [ ] 所有 Provider 可创建

#### 任务 2.6：模块导出
**文件**: `llm/__init__.py`

```python
# 实现内容
- 导出 LLMGateway
- 导出 create_gateway
- 导出所有类型
```

**验收标准**:
- [ ] 导出完整
- [ ] 可正常导入

---

### 阶段三：工具调用模块（Day 4-5）

#### 任务 3.1：工具 Schema 定义
**文件**: `tools/schema.py`

```python
# 实现内容
- ToolCategory 枚举
- ToolParameter 类
- ToolSchema 类
- ToolResult 类
```

**验收标准**:
- [ ] 类型定义完整
- [ ] JSON Schema 转换正确

#### 任务 3.2：Tool 基类
**文件**: `tools/base.py`

```python
# 实现内容
- BaseTool 抽象类
- schema 属性
- execute() 抽象方法
- validate_arguments() 方法
```

**验收标准**:
- [ ] 抽象类定义正确
- [ ] 参数验证功能正常

#### 任务 3.3：Tool Registry 重构
**文件**: `tools/registry.py`

```python
# 实现内容
- 重构现有 ToolRegistry
- 添加 register() 方法
- 添加 unregister() 方法
- 添加 get_tool_definitions() 方法
```

**验收标准**:
- [ ] 工具注册/注销正常
- [ ] Schema 获取正常

#### 任务 3.4：Tool Executor
**文件**: `tools/executor.py`

```python
# 实现内容
- ToolExecutor 类
- execute() 方法
- execute_batch() 方法
- execute_tool_calls() 方法
- 超时控制
- 并发限制
```

**验收标准**:
- [ ] 单工具执行正常
- [ ] 批量执行正常
- [ ] 超时控制有效

#### 任务 3.5：内置工具重构
**文件**: `tools/file.py`, `tools/bash.py`

```python
# 实现内容
- FileReadTool 类
- FileWriteTool 类
- FileListTool 类
- BashTool 类（重构）
```

**验收标准**:
- [ ] 所有工具继承 BaseTool
- [ ] Schema 定义正确
- [ ] 执行功能正常

---

### 阶段四：上下文记忆模块（Day 6-7）

#### 任务 4.1：记忆类型定义
**文件**: `memory/types.py`

```python
# 实现内容
- Message 类
- Memory 类
- WorkingMemory 类
- MemoryContext 类
- MemoryImportance 枚举
```

**验收标准**:
- [ ] 类型定义完整
- [ ] 序列化/反序列化正确

#### 任务 4.2：对话记忆
**文件**: `memory/conversation.py`

```python
# 实现内容
- ConversationMemory 类
- add_message() 方法
- get_history() 方法
- clear_history() 方法
- JSONL 存储
```

**验收标准**:
- [ ] 消息存储正常
- [ ] 历史读取正常
- [ ] 会话隔离有效

#### 任务 4.3：语义记忆
**文件**: `memory/semantic.py`

```python
# 实现内容
- SemanticMemory 类
- ChromaDB 集成
- add_memory() 方法
- search() 方法
- delete_memory() 方法
```

**验收标准**:
- [ ] ChromaDB 初始化正常
- [ ] 向量存储正常
- [ ] 语义搜索正常

#### 任务 4.4：嵌入向量生成
**文件**: `memory/embeddings.py`

```python
# 实现内容
- get_embedding_function() 函数
- OpenAI 嵌入支持
- 默认嵌入支持
```

**验收标准**:
- [ ] 嵌入生成正常
- [ ] 多种后端支持

#### 任务 4.5：工作记忆
**文件**: `memory/working.py`

```python
# 实现内容
- WorkingMemoryStore 类
- set() / get() 方法
- TTL 过期机制
- 用户偏好管理
```

**验收标准**:
- [ ] 存取功能正常
- [ ] TTL 过期有效
- [ ] 偏好管理正常

#### 任务 4.6：记忆管理器
**文件**: `memory/manager.py`

```python
# 实现内容
- MemoryManager 类
- get_context() 方法
- save_message() 方法
- save_memory() 方法
- search_memories() 方法
```

**验收标准**:
- [ ] 上下文构建正常
- [ ] 三层记忆整合正常

---

### 阶段五：Skills 系统（Day 8-9）

#### 任务 5.1：Skill 类型定义
**文件**: `skills/types.py`

```python
# 实现内容
- SkillTriggerType 枚举
- SkillPriority 枚举
- SkillTrigger 类
- SkillMetadata 类
- Skill 类
- SkillExecutionContext 类
- SkillResult 类
```

**验收标准**:
- [ ] 类型定义完整
- [ ] 触发匹配逻辑正确

#### 任务 5.2：Skill 解析器
**文件**: `skills/parser.py`

```python
# 实现内容
- SkillParser 类
- YAML frontmatter 解析
- 元数据提取
- 触发器解析
```

**验收标准**:
- [ ] SKILL.md 解析正确
- [ ] 元数据提取完整

#### 任务 5.3：Skill 加载器
**文件**: `skills/loader.py`

```python
# 实现内容
- SkillLoader 类
- 目录扫描
- 文件加载
- 缓存管理
- 热更新检测
```

**验收标准**:
- [ ] 文件扫描正常
- [ ] 缓存功能正常
- [ ] 热更新检测有效

#### 任务 5.4：Skill 执行器
**文件**: `skills/executor.py`

```python
# 实现内容
- SkillExecutor 类
- execute() 方法
- 消息构建
- 工具集成
```

**验收标准**:
- [ ] Skill 执行正常
- [ ] 工具调用正常

#### 任务 5.5：Skill 管理器
**文件**: `skills/manager.py`

```python
# 实现内容
- SkillManager 类
- load_skills() 方法
- match_skill() 方法
- execute_skill() 方法
- 自动重载
```

**验收标准**:
- [ ] 加载功能正常
- [ ] 匹配逻辑正确
- [ ] 自动重载有效

#### 任务 5.6：内置 Skills
**文件**: `skills/builtin/`

```python
# 实现内容
- translator.md 翻译助手
- web_search.md 网页搜索
```

**验收标准**:
- [ ] 内置 Skill 可用
- [ ] 触发匹配正常

---

### 阶段六：集成与重构（Day 10-11）

#### 任务 6.1：Agent Runner 重构
**文件**: `agent/runner.py`

```python
# 实现内容
- 使用新的 LLMGateway
- 集成 ToolExecutor
- 集成 MemoryManager
- 集成 SkillManager
- 更新 run() 方法
```

**验收标准**:
- [ ] 所有模块集成正常
- [ ] 对话流程正常
- [ ] 现有功能不受影响

#### 任务 6.2：配置文件更新
**文件**: `config.py`

```python
# 实现内容
- 更新配置加载逻辑
- 支持新配置格式
- 环境变量兼容
```

**验收标准**:
- [ ] 配置加载正常
- [ ] 环境变量正常

#### 任务 6.3：提示词更新
**文件**: `agent/prompt.py`

```python
# 实现内容
- 更新系统提示词
- 集成 Skills 提示
- 集成记忆上下文
```

**验收标准**:
- [ ] 提示词构建正常
- [ ] 上下文整合正确

#### 任务 6.4：清理旧代码
**文件**: `llm/client.py`, `memory/store.py`

```python
# 实现内容
- 删除旧的 LLMClient
- 删除旧的 MemoryStore
- 更新所有引用
```

**验收标准**:
- [ ] 无残留引用
- [ ] 项目可正常运行

---

### 阶段七：测试与文档（Day 12）

#### 任务 7.1：单元测试
**文件**: `tests/`

```python
# 实现内容
- test_llm_gateway.py
- test_tool_executor.py
- test_memory_manager.py
- test_skill_manager.py
```

**验收标准**:
- [ ] 测试覆盖率 > 80%
- [ ] 所有测试通过

#### 任务 7.2：集成测试
**文件**: `tests/integration/`

```python
# 实现内容
- test_conversation_flow.py
- test_tool_chain.py
- test_skill_execution.py
```

**验收标准**:
- [ ] 端到端流程正常
- [ ] 集成测试通过

#### 任务 7.3：文档更新
**文件**: `README.md`, `docs/`

```markdown
# 实现内容
- 更新 README
- 更新 API 文档
- 添加使用示例
```

**验收标准**:
- [ ] 文档完整
- [ ] 示例可运行

---

## 3. 里程碑

| 里程碑 | 完成日期 | 交付物 |
|--------|---------|--------|
| M1: 基础设施 | Day 1 | 目录结构、依赖、类型定义 |
| M2: LLM 模块 | Day 3 | LLMGateway、所有 Provider |
| M3: 工具模块 | Day 5 | ToolExecutor、内置工具 |
| M4: 记忆模块 | Day 7 | MemoryManager、ChromaDB 集成 |
| M5: Skills 模块 | Day 9 | SkillManager、内置 Skills |
| M6: 集成完成 | Day 11 | Agent Runner 重构、旧代码清理 |
| M7: 测试发布 | Day 12 | 测试、文档、发布 |

---

## 4. 风险与应对

| 风险 | 概率 | 影响 | 应对措施 |
|------|------|------|---------|
| ChromaDB 兼容性问题 | 中 | 高 | 提前测试，准备备选方案 |
| API 变更 | 低 | 中 | 封装适配层，快速响应 |
| 性能问题 | 中 | 中 | 性能测试，优化关键路径 |
| 集成冲突 | 中 | 高 | 分模块测试，逐步集成 |

---

## 5. 验收标准

### 功能验收

- [ ] 所有 LLM Provider 可正常调用
- [ ] 工具注册和执行功能正常
- [ ] 对话历史存储和读取正常
- [ ] 语义记忆搜索功能正常
- [ ] Skill 加载和执行功能正常
- [ ] 现有 PC 控制功能不受影响
- [ ] 现有生活服务功能不受影响

### 质量验收

- [ ] 单元测试覆盖率 > 80%
- [ ] 无 P0/P1 级别 Bug
- [ ] 代码通过 Lint 检查
- [ ] 文档完整且准确

### 性能验收

- [ ] 单次对话响应时间 < 5s
- [ ] 语义搜索延迟 < 500ms
- [ ] 内存占用 < 500MB

---

## 6. 后续优化

完成核心功能后，可考虑以下优化：

1. **流式响应优化**：实现真正的流式输出
2. **记忆压缩**：自动总结和压缩长期记忆
3. **Skill 市场**：支持 Skill 分享和下载
4. **多模态支持**：图片、语音处理能力
5. **性能监控**：添加性能指标和告警

---

*文档结束*
