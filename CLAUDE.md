# CLAUDE.md - MemFlow Project Guidelines

Behavioral guidelines for Claude Code when working on the MemFlow project (Task-Adaptive Memory Management via Workflow Optimization).

**Project Context:** We're extending AFlow to support long-horizon agent tasks with automatic memory workflow optimization. No training required - pure workflow search.

---

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain about AFlow internals, ask.
- If multiple memory management strategies exist, present them - don't pick silently.
- If a simpler approach exists (e.g., fixed workflow vs MCTS search), say so.
- If something about the existing codebase is unclear, stop. Name what's confusing. Ask.

**Project-specific:**
- When modifying AFlow core components (optimizer, evaluator), explicitly state what breaks if we change X.
- When designing operators, present tradeoffs: LLM-based vs rule-based, stateful vs stateless.
- When unsure about GAIA benchmark format, check existing benchmarks first (HotpotQA, GSM8K).

---

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

**Project-specific:**
- **MVP operators only**: Start with 6 operators (InitMemory, UpdateMemory, FoldMemory, ComposeContext, Actor, ExecuteTool). Don't add SalienceJudge, DependencyLink, etc. unless explicitly requested.
- **No premature abstractions**: Don't create a `BaseMemoryOperator` class until we have 3+ concrete operators.
- **Reuse AFlow patterns**: Follow existing operator implementation patterns in `scripts/operators.py`. Don't reinvent formatting, LLM calls, or async handling.
- **Defer complexity**: Start with simple FoldMemory (just summarize last N steps). Don't implement evidence_store, dependency_graph in Phase 1.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

---

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style (AFlow uses AsyncLLM, operator._fill_node patterns).
- If you notice unrelated dead code in AFlow, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

**Project-specific:**
- **Don't touch existing benchmarks**: When adding GAIABenchmark, don't modify GSM8K, HotpotQA, etc.
- **Don't refactor optimizer.py**: Only add what's needed for memory workflows. Don't "clean up" MCTS logic.
- **Match AFlow conventions**: Use `workspace/GAIA/workflows/` structure, `operator.json` format, `graph.py` + `prompt.py` split.
- **Preserve evaluation interface**: New memory metrics should extend, not replace, existing score/cost tracking.

The test: Every changed line should trace directly to the user's request.

---

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add MemoryState" → "Create dataclass, serialize to JSON, write unit test"
- "Implement FoldMemory" → "Write operator, test with 5-step window, verify summary is shorter than raw"
- "Integrate GAIA" → "Run 1 sample end-to-end, return answer + cost + memory metrics"

For multi-step tasks, state a brief plan:
```
1. Create MemoryState dataclass → verify: can serialize/deserialize
2. Implement InitMemory operator → verify: returns valid MemoryState
3. Add to operator.json → verify: AFlow can import it
```

**Project-specific verification:**
- **Phase 1 success**: `python run.py --dataset GAIA --samples 1` completes without error
- **Phase 2 success**: MCTS generates a new workflow with `while` loop and memory operators
- **Phase 3 success**: MemFlow-MCTS outperforms Sliding-Window-5 on at least one metric
- **Operator verification**: Each operator's output matches schema in `operator_an.py`

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

## Project-Specific Guidelines

### Code Organization

```
scripts/
├── memory_state.py          # MemoryState dataclass
├── tool_runtime.py          # Safe tool execution (read_file, python_exec, finish)
├── operators.py             # Add memory operators here (FoldMemory, etc.)
└── prompts/
    └── agent_optimize_prompt.py  # Agent-specific MCTS optimization prompt

benchmarks/
└── gaia.py                  # GAIABenchmark class

workspace/GAIA/
└── workflows/
    ├── template/
    │   ├── operator.json    # Operator definitions
    │   ├── operator.py      # Operator implementations
    │   └── operator_an.py   # Output schemas
    └── round_1/
        ├── graph.py         # Generated workflow
        └── prompt.py        # Custom prompts
```

### Operator Implementation Pattern

Follow AFlow's existing pattern:
```python
class FoldMemory(Operator):
    def __init__(self, llm: AsyncLLM):
        super().__init__(llm, "FoldMemory")

    async def __call__(self, state: MemoryState, fold_size: int):
        steps_to_fold = state.active_window[:fold_size]
        prompt = f"Summarize these steps concisely:\n{steps_to_fold}"
        summary = await self._fill_node(
            op_class=FoldMemoryOutput,
            prompt=prompt,
            mode="json"
        )
        # Update state...
        return state
```

### Testing Strategy

**Unit tests** (when requested):
- `test_memory_state.py`: Serialization, to_context()
- `test_operators.py`: Each operator's input/output
- `test_tool_runtime.py`: Safety constraints (file whitelist, timeout)

**Integration tests** (smoke tests):
- 1 simple GAIA sample with Full-History baseline
- 1 sample with FoldMemory triggered
- 1 sample end-to-end with MCTS (Phase 2)

**Don't write tests proactively** - only when explicitly requested or when implementing a new operator.

### Memory Workflow Constraints

When generating workflows, enforce:
- Must include `while not done:` loop
- Must initialize MemoryState at start
- Must update memory after each tool call
- Must have termination condition (`max_steps` or `action == "finish"`)
- Max 6 operator calls per loop iteration

### AFlow Integration Points

**Don't modify:**
- `scripts/optimizer.py` core MCTS logic
- `scripts/evaluator.py` evaluation loop
- Existing benchmark implementations
- `scripts/async_llm.py` LLM abstraction

**Do extend:**
- `scripts/operators.py` - add new operators
- `scripts/prompts/` - add agent_optimize_prompt.py
- `benchmarks/` - add gaia.py
- `workspace/` - add GAIA directory

### Common Pitfalls

1. **Don't assume workflow is stateless**: Unlike GSM8K (single prompt → answer), GAIA needs multi-step loop with persistent MemoryState.

2. **Don't make FoldMemory too complex initially**: Start with "summarize last N steps". Defer evidence_store, dependency_graph, saliency filtering.

3. **Don't break existing datasets**: When adding GAIA, ensure GSM8K/HotpotQA still work. Use separate config keys in `run.py`.

4. **Don't hardcode file paths**: Use `problem.get("file_paths", [])` to get GAIA attachments. Make ToolRuntime configurable.

5. **Don't skip evaluation metrics**: Return (answer, cost, compression_ratio, steps, selected_workflow) for proper comparison.

---

## How to Know It's Working

These guidelines are working if:

- **Fewer unnecessary changes in diffs** — Only memory-related files change, not unrelated benchmarks
- **Fewer rewrites due to overcomplication** — Phase 1 operators are <50 lines each
- **Clarifying questions come before implementation** — "Should FoldMemory preserve evidence IDs?" asked upfront
- **Clean, minimal PRs** — No refactoring of optimizer.py MCTS logic
- **Verifiable progress** — Each phase has clear success criteria that can be checked

---

## Tradeoff Note

These guidelines bias toward **caution over speed**. For trivial tasks (typo fixes, adding comments), use judgment.

The goal is reducing costly mistakes on architectural decisions (operator design, AFlow integration) while maintaining velocity on straightforward implementation.

---

## Quick Reference

**Phase 1 (Weeks 1-2):** MemoryState + 6 operators + GAIA baseline
- Success: `python run.py --dataset GAIA --samples 10` returns results

**Phase 2 (Weeks 3-4):** AFlow integration + MCTS search
- Success: `python run.py --dataset GAIA --max_rounds 1` generates new workflow

**Phase 3 (Weeks 5-6):** Baseline comparison experiments
- Success: MemFlow beats fixed strategy on ≥1 metric

**Phase 4 (Weeks 7-8):** Full evaluation + paper results
- Success: Complete comparison table with statistical tests

---

## License

MIT (following AFlow's license)
