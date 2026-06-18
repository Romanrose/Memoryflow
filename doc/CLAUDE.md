# CLAUDE.md - Claude AI 协作指南

## 项目概述

**项目名称**: MemFlow - Task-Adaptive Memory Management via Workflow Optimization

**目标**: 在AFlow框架基础上，将工作记忆管理建模为可自动优化的workflow组件，通过MCTS搜索发现任务自适应的记忆策略，无需训练模型。

**核心假设**: 长时程任务的记忆管理需要任务自适应，固定策略（如AgentFold的80%阈值）不是最优的。

---

## 技术栈与依赖

### 现有基础设施
- **AFlow框架**: MCTS-based workflow优化框架
  - 核心文件: `scripts/optimizer.py`, `scripts/workflow.py`, `scripts/operators.py`
  - 评估器: `scripts/evaluator.py`, `benchmarks/benchmark.py`
  - 工具: `scripts/async_llm.py`, `scripts/formatter.py`

- **支持的基准**: GSM8K, MATH, HumanEval, MBPP, HotpotQA, DROP

### 新增组件（需要实现）
- **MemoryState**: `scripts/memory_state.py` - 工作记忆状态数据结构
- **ToolRuntime**: `scripts/tool_runtime.py` - 安全的工具执行环境
- **Memory Operators**: `workspace/GAIA/workflows/template/operator.py` - 记忆管理操作符
- **GAIA Benchmark**: `benchmarks/gaia.py` - 长时程任务评估器

### 外部依赖
- Python 3.8+
- OpenAI API / Anthropic API (LLM调用)
- 标准库: asyncio, dataclasses, json, subprocess

---

## 项目结构

```
AFlow/
├── scripts/
│   ├── optimizer.py              # MCTS优化器 [现有]
│   ├── workflow.py               # Workflow基类 [现有]
│   ├── operators.py              # 通用Operator基类 [现有]
│   ├── evaluator.py              # 评估器 [需修改]
│   ├── memory_state.py           # MemoryState定义 [NEW]
│   └── tool_runtime.py           # 工具执行环境 [NEW]
│
├── benchmarks/
│   ├── benchmark.py              # BaseBenchmark [现有]
│   └── gaia.py                   # GAIA评估器 [NEW]
│
├── workspace/
│   └── GAIA/
│       └── workflows/
│           ├── template/
│           │   ├── operator.json     # Operator接口定义 [NEW]
│           │   ├── operator.py       # Memory operators实现 [NEW]
│           │   └── operator_an.py    # 输出schema [NEW]
│           └── round_1/
│               ├── graph.py          # 生成的workflow [AFlow生成]
│               └── prompt.py         # 自定义prompts [AFlow生成]
│
├── data/
│   └── datasets/
│       └── gaia/
│           ├── validation.jsonl  # 验证集 (50题) [NEW]
│           ├── test.jsonl        # 测试集 (100题) [NEW]
│           └── files/            # 任务相关文件 [NEW]
│
└── doc/
    ├── 规划.md                   # 项目规划
    ├── CLAUDE.md                 # 本文档
    └── AGENT.md                  # Agent工作指南
```

---

## 当前状态与下一步

### 已完成
- ✅ 项目可行性分析
- ✅ 技术方案设计
- ✅ 实验设计规划
- ✅ 文档编写 (规划.md)

### 正在进行
- 🔄 Phase 1: 基础设施实现 (Week 1-2)
  - MemoryState数据类
  - ToolRuntime工具执行环境
  - 6个MVP operators
  - GAIA数据准备
  - GAIABenchmark评估器

### 下一步 (按优先级)

#### 1️⃣ 实现 MemoryState (scripts/memory_state.py)
```python
@dataclass
class MemoryState:
    task: str
    active_window: list[dict]
    compressed_history: str
    evidence_store: dict[str, Any]
    current_step: int
    total_tokens: int
    compression_events: list[dict]
```

#### 2️⃣ 实现 ToolRuntime (scripts/tool_runtime.py)
- `read_file(path: str) -> str`: 读取文件（白名单检查）
- `python_exec(code: str, timeout: int) -> str`: 沙箱执行Python
- `finish(answer: str) -> str`: 结束任务

#### 3️⃣ 实现 Memory Operators (workspace/GAIA/workflows/template/operator.py)
- `InitMemory`: 初始化记忆状态
- `UpdateMemory`: 添加新步骤到active_window
- `FoldMemory`: 压缩旧步骤到compressed_history
- `ComposeContext`: 组装上下文
- `Actor`: 决策下一步行动
- `ExecuteTool`: 执行工具调用

#### 4️⃣ 准备 GAIA 数据集
- 下载/准备10条smoke test样本
- 格式化为 jsonl 格式
- 准备相关文件到 data/gaia/files/

#### 5️⃣ 实现 GAIABenchmark (benchmarks/gaia.py)
- 继承 `BaseBenchmark`
- 实现 `evaluate_problem()`: 执行agent loop
- 实现 `calculate_score()`: 评估答案
- 实现 `get_result_columns()`: 定义输出列

---

## 核心技术挑战

### 挑战1: 将单轮workflow扩展为多步agent loop

**现状**: AFlow的workflow是单轮执行
```python
async def __call__(self, problem: str):
    result = await self.operator(input=problem)
    return result, cost
```

**目标**: 支持多步迭代
```python
async def __call__(self, problem: dict):
    state = init_memory(problem["question"])
    while not done and state.step < max_steps:
        # 记忆管理逻辑 (MCTS搜索的对象)
        if len(state.active_window) > k:
            state = fold_memory(state)

        context = compose_context(state)
        action = actor(context)
        obs = execute_tool(action)
        state = update_memory(state, obs)

    return answer, cost
```

**解决方案**:
- GAIABenchmark负责调用workflow并管理agent loop外层逻辑
- Workflow内部实现记忆管理的具体策略（MCTS搜索这部分）

### 挑战2: 搜索空间控制

**问题**: 记忆operators组合众多，搜索空间容易爆炸

**解决方案**:
1. **限制operator数量**: MVP只用6个核心operators
2. **约束workflow结构**: 必须包含agent loop + 终止条件
3. **参数范围限制**: fold阈值 ∈ [3, 10], fold_size ∈ [1, 5]
4. **经验引导**: 使用成功案例的patterns引导搜索

### 挑战3: 评估成本控制

**问题**: 每个workflow评估需要多步LLM调用，成本高

**解决方案**:
1. **小验证集**: 每轮只用10样本验证（而非50）
2. **早停机制**: 设置max_steps=15
3. **并行评估**: 同时评估多个候选workflow
4. **模型选择**: 初期用GPT-3.5-turbo快速迭代

---

## 开发规范

### 代码风格
- 遵循现有AFlow代码风格（参考 `scripts/operators.py`）
- 使用类型注解 (Type Hints)
- 异步函数使用 `async/await`
- 文档字符串使用Google风格

### 命名约定
- 类名: PascalCase (e.g., `MemoryState`, `ToolRuntime`)
- 函数名: snake_case (e.g., `fold_memory`, `execute_tool`)
- 常量: UPPER_SNAKE_CASE (e.g., `MAX_STEPS`, `DEFAULT_WINDOW_SIZE`)

### 测试策略
- 单元测试: 每个operator独立测试
- 集成测试: 10条smoke test样本端到端测试
- 验收标准: 见 doc/规划.md Phase 1-4

### Git工作流
- 主分支: `main`
- 开发分支: `dev-memflow`
- 功能分支: `feature/memory-state`, `feature/tool-runtime`, etc.
- Commit格式: `[Phase1] Implement MemoryState with serialization`

---

## 常见问题 (FAQ)

### Q1: 为什么不直接训练一个记忆管理模型？
**A**: 项目目标是零训练成本。通过workflow搜索，我们可以在不微调模型的情况下实现任务自适应，更适合资源受限场景。

### Q2: MCTS搜索如何避免局部最优？
**A**: AFlow的MCTS使用UCB1平衡exploration/exploitation，同时通过经验池避免重复尝试失败的修改。

### Q3: 如果GAIA数据集难以获取怎么办？
**A**: 可以先用合成数据或简化任务验证技术可行性，后续再替换为真实GAIA数据。关键是任务必须是多步、长时程的。

### Q4: MemoryState如何在workflow执行过程中持久化？
**A**: MemoryState作为参数在operators间传递，每个operator返回更新后的state。最终state保存在evaluation结果中供分析。

### Q5: 如何保证ToolRuntime的安全性？
**A**:
- 文件访问白名单
- Python执行使用subprocess with timeout
- 禁止危险操作 (eval, exec, import os/sys/subprocess)
- 资源限制 (内存、时间)

---

## 性能指标与监控

### 核心指标
1. **Success Rate**: 答案正确的比例
2. **Token Efficiency**: `success_rate / (avg_tokens / 1000)`
3. **Compression Ratio**: `1 - (compressed_tokens / raw_tokens)`

### 辅助指标
- Steps to Success: 成功任务的平均步数
- Invalid Action Rate: 失败工具调用比例
- Fold Events: 平均触发fold次数

### 分组分析
- 按任务长度: Short (3-5步), Medium (6-10步), Long (11+步)
- 按任务类型: Simple File QA, Multi-hop Reasoning, Exploration

### 实验记录
所有实验结果保存在:
```
workspace/GAIA/workflows/results.json
workspace/GAIA/workflows/processed_experience.json
workspace/GAIA/workflows/round_N/log.json
```

---

## 协作指南

### 与Claude协作时

#### 推荐提问方式
✅ **Good**:
- "实现MemoryState数据类，需要支持JSON序列化"
- "在GAIABenchmark中实现agent loop执行逻辑"
- "帮我调试FoldMemory operator，压缩后丢失关键信息"

❌ **Avoid**:
- "写所有代码" (太宽泛，无法有效协作)
- "这个bug怎么办" (需提供错误日志和上下文)

#### 提供上下文的最佳实践
1. **明确当前阶段**: "我在Phase 1，正在实现ToolRuntime"
2. **引用相关文件**: "参考 scripts/operators.py 的Operator基类实现"
3. **说明预期行为**: "ToolRuntime.read_file应该返回文件内容，如果文件不在白名单则抛出异常"
4. **提供错误信息**: 完整的traceback和日志

#### 代码审查检查清单
- [ ] 类型注解完整
- [ ] 文档字符串清晰
- [ ] 异常处理合理
- [ ] 日志记录充足
- [ ] 与现有代码风格一致
- [ ] 测试用例覆盖主要场景

### 进度追踪

#### 每周检查点
- **Week 1**: MemoryState + ToolRuntime实现完成
- **Week 2**: 6个operators实现完成，smoke test通过
- **Week 3**: AFlow集成完成，能生成memory workflow
- **Week 4**: MCTS搜索可运行，生成至少3个候选workflow
- **Week 5-6**: 基础实验完成，验证核心假设
- **Week 7-8**: 完整评估，产出论文级结果

#### 每日站会问题
1. 昨天完成了什么？
2. 今天计划做什么？
3. 遇到什么阻碍？

---

## 参考资源

### 论文
- **AgentFold**: "Long-horizon web agents with proactive context management" (Ye et al., 2025)
  - 位置: `doc/Ye 等 - 2025 - AgentFold Long-horizon web agents with proactive context management.pdf`
  - 关键概念: Proactive folding, 80% trigger threshold, working memory

- **AFlow**: "Automating agentic workflow generation" (Zhang et al., 2025)
  - 位置: `doc/Zhang 等 - 2025 - AFlow Automating agentic workflow generation.pdf`
  - 关键概念: MCTS workflow search, operator composition, experience accumulation

### 代码示例
- **GSM8K Workflow**: `workspace/GSM8K/workflows/round_1/graph.py`
  - 单轮推理workflow示例

- **HumanEval Workflow**: `workspace/HumanEval/workflows/round_1/graph.py`
  - 代码生成+测试workflow示例

- **Operator实现**: `scripts/operators.py`
  - Programmer, ScEnsemble, Review等operator参考

### 外部文档
- [AFlow GitHub](https://github.com/FoundationAgents/AFlow)
- [GAIA Benchmark](https://huggingface.co/datasets/gaia-benchmark/GAIA) (如果可用)

---

## 术语表

| 术语 | 定义 |
|------|------|
| **Workflow** | 由多个operators组成的执行流程，表示为Python代码 |
| **Operator** | 单个推理操作，如Generate, Review, FoldMemory等 |
| **MCTS** | Monte Carlo Tree Search，用于workflow搜索的优化算法 |
| **MemoryState** | 工作记忆状态，包含active_window, compressed_history等 |
| **ToolRuntime** | 安全的工具执行环境，提供read_file, python_exec等能力 |
| **Fold** | 记忆压缩操作，将多步历史总结为简洁摘要 |
| **Evidence Store** | 保存原始observation的字典，用于需要时恢复细节 |
| **Agent Loop** | 多步迭代执行：observe → decide → act → update memory |
| **Experience** | 历史搜索中的成功/失败案例，用于引导后续优化 |

---

## 联系方式

**项目负责人**: [Your Name]
**开发周期**: 8周 (预计 2025-XX-XX 至 2025-XX-XX)
**相关文档**:
- 项目规划: `doc/规划.md`
- Agent指南: `doc/AGENT.md`

---

## 版本历史

- **v0.1.0** (2026-06-18): 初始文档创建，定义项目范围和Phase 1任务
- **v0.2.0** (TBD): Phase 1完成后更新，记录实现细节和经验教训
- **v0.3.0** (TBD): Phase 2完成后更新，记录AFlow集成经验
- **v1.0.0** (TBD): 项目完成，最终文档和完整参考

---

**最后更新**: 2026-06-18
**文档维护者**: Claude AI Assistant
