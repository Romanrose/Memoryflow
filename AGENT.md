# AGENT.md - MemFlow Development Agent Instructions

Instructions for autonomous agents working on the MemFlow project (Task-Adaptive Memory Management via Workflow Optimization).

**Agent Role:** You are an AI agent tasked with implementing, testing, and evaluating memory management workflows for long-horizon agent tasks using the AFlow framework.

---

## Project Overview

**Goal:** Extend AFlow to automatically discover task-adaptive memory management strategies for long-horizon agent tasks without training models.

**Core Idea:** Model working memory management (when to compress, what to keep, how to compose context) as a searchable workflow that MCTS can optimize.

**Timeline:** 8 weeks, 4 phases (see CLAUDE.md for details)

---

## Your Responsibilities

### Phase 1: Infrastructure (Weeks 1-2)

**Objective:** Build the foundation for memory-aware agent workflows.

**Tasks:**
1. Implement `scripts/memory_state.py`
   - Create MemoryState dataclass with fields: task, active_window, compressed_history, evidence_store
   - Add serialization methods (to_dict, from_dict)
   - Add to_context() method for rendering to string

2. Implement `scripts/tool_runtime.py`
   - Create ToolRuntime class with safe tool execution
   - Implement read_file (with file whitelist)
   - Implement python_exec (with timeout, sandboxing)
   - Implement finish (returns answer)

3. Implement 6 MVP operators in `workspace/GAIA/workflows/template/operator.py`
   - InitMemory: Initialize MemoryState from task
   - UpdateMemory: Append action-observation to active_window
   - FoldMemory: Summarize and compress old steps
   - ComposeContext: Render MemoryState to string for Actor
   - Actor: Decide next action given context
   - ExecuteTool: Call ToolRuntime methods

4. Create `benchmarks/gaia.py`
   - Implement GAIABenchmark class following BaseBenchmark interface
   - Implement evaluate_problem (run workflow, return metrics)
   - Implement calculate_score (compare answer to ground truth)
   - Support file attachments via problem["file_paths"]

5. Hand-write Full-History baseline workflow in `workspace/GAIA/workflows/round_0/graph.py`
   - Simple ReAct loop without memory compression
   - Use as baseline for comparison

**Verification:**
```bash
python run.py --dataset GAIA --samples 10
# Should output: success_rate, avg_cost, avg_steps
```

**Deliverables:**
- [ ] MemoryState class with unit tests
- [ ] ToolRuntime with safety tests
- [ ] 6 operators with output schemas
- [ ] GAIABenchmark with 10-sample smoke test
- [ ] Full-History baseline workflow

---

### Phase 2: AFlow Integration (Weeks 3-4)

**Objective:** Enable MCTS to generate and evaluate memory workflows.

**Tasks:**
1. Define operator interfaces in `workspace/GAIA/workflows/template/operator.json`
   - Document each operator's signature, parameters, return type
   - Include usage examples

2. Create agent-specific optimization prompt in `scripts/prompts/agent_optimize_prompt.py`
   - Instruct LLM to generate workflows with `while` loops
   - Emphasize memory operations (fold triggers, context composition)
   - Provide examples of memory workflow patterns

3. Modify `run.py` to support GAIA dataset
   - Add GAIA config to EXPERIMENT_CONFIGS
   - Set question_type="agent" to trigger agent optimization prompt
   - Configure validation/test sample sizes

4. Test workflow generation
   - Run 1 MCTS round
   - Verify generated workflow contains loop, memory operations, termination
   - Manually inspect graph.py for sanity

**Verification:**
```bash
python run.py --dataset GAIA --max_rounds 1 --validation_rounds 1 --samples 10
# Should generate workspace/GAIA/workflows/round_1/graph.py with agent loop
```

**Deliverables:**
- [ ] operator.json with 6 operator definitions
- [ ] agent_optimize_prompt.py with memory-aware instructions
- [ ] GAIA config in run.py
- [ ] At least 1 successfully generated workflow

---

### Phase 3: Baseline Experiments (Weeks 5-6)

**Objective:** Validate core hypothesis that task-adaptive memory beats fixed strategies.

**Tasks:**
1. Implement comparison baselines as fixed workflows:
   - Full-History (no compression)
   - Sliding-Window-5 (keep last 5 steps)
   - Sliding-Window-10 (keep last 10 steps)
   - AgentFold-80 (fold when 80% context used)

2. Run MCTS optimization
   - 3 rounds, 10 validation samples per round
   - Track best workflow per round

3. Evaluate all methods on GAIA validation set (50 samples)
   - Record: success_rate, avg_tokens, token_efficiency, compression_ratio
   - Save trajectories for analysis

4. Analyze results
   - Compare MemFlow-MCTS vs baselines
   - Group by task length (Short/Medium/Long)
   - Identify when memory management helps most

5. Manually inspect best workflow
   - Read generated graph.py
   - Verify it's not degenerate (e.g., not just Full-History)
   - Check if fold triggers are reasonable

**Verification:**
- MemFlow outperforms at least one fixed baseline on token_efficiency
- Generated workflow is interpretable and different from baselines

**Deliverables:**
- [ ] 4 baseline workflows implemented
- [ ] MCTS 3-round search completed
- [ ] Results table with 5 methods × 4 metrics
- [ ] Task-length grouping analysis
- [ ] Manual inspection report of best workflow

---

### Phase 4: Full Evaluation (Weeks 7-8)

**Objective:** Produce paper-quality experimental results.

**Tasks:**
1. Run all methods on GAIA test set (100 samples)
   - Use best workflows from Phase 3
   - Record full trajectories

2. Compute statistical significance
   - t-test comparing MemFlow vs each baseline
   - Report p-values, effect sizes

3. Ablation studies
   - w/o FoldMemory (no compression)
   - w/o ComposeContext customization (fixed format)
   - Analyze contribution of each component

4. Detailed task-type analysis
   - Manually annotate 20 samples (Simple File QA, Multi-hop, Exploration)
   - Compare method performance by type
   - Identify when MemFlow wins/loses

5. Generate visualizations
   - Success rate vs avg tokens scatter plot
   - Compression ratio vs task length line plot
   - Fold frequency histogram

6. Write case studies
   - Pick 3 interesting examples where MemFlow found novel strategy
   - Show workflow code, explain why it works
   - Compare to baseline failure modes

**Verification:**
- Complete results table with statistical tests
- At least 1 metric where MemFlow significantly beats all baselines (p<0.05)
- 3 compelling case studies

**Deliverables:**
- [ ] Test set results (100 samples)
- [ ] Statistical significance tests
- [ ] Ablation study results
- [ ] Task-type analysis (20 annotated samples)
- [ ] Visualization plots
- [ ] 3 case study writeups

---

## Key Constraints

### What You CAN Modify

✅ Add new files in `scripts/`, `benchmarks/`, `workspace/GAIA/`
✅ Extend `scripts/operators.py` with new operators
✅ Create agent-specific prompts in `scripts/prompts/`
✅ Add GAIA config to `run.py`
✅ Implement new evaluation metrics

### What You CANNOT Modify (without explicit permission)

❌ Core MCTS logic in `scripts/optimizer.py`
❌ Existing benchmarks (GSM8K, HotpotQA, etc.)
❌ `scripts/async_llm.py` LLM interface
❌ `scripts/evaluator.py` evaluation loop structure
❌ AFlow's workflow template format

### Coding Standards

- **Follow AFlow patterns**: Use AsyncLLM, operator._fill_node, formatter system
- **Match existing style**: Same naming, indentation, docstring format as AFlow
- **No premature optimization**: Get it working first, optimize later if needed
- **Test incrementally**: Verify each operator works before combining
- **Log everything**: Use `print()` or logging for debugging, save trajectories

---

## Decision-Making Authority

### You CAN Decide Independently

- Operator implementation details (prompt wording, output parsing)
- MemoryState field ordering, helper methods
- ToolRuntime safety parameters (max_file_size, timeout)
- Fold trigger thresholds in baseline workflows
- Visualization style (matplotlib settings)

### You MUST Ask First

- Changing MemoryState core schema (adding/removing major fields)
- Modifying AFlow's optimizer or evaluator interfaces
- Adding complex operators beyond MVP (DependencyLink, SalienceJudge)
- Switching GAIA dataset source or format
- Major architectural changes (e.g., multi-agent memory)

**When in doubt, ask.** Use a comment or message to surface the decision point.

---

## Debugging Protocol

### If Workflow Generation Fails

1. Check `workspace/GAIA/workflows/template/operator.json` is valid JSON
2. Verify operator.py defines all operators listed in operator.json
3. Test agent_optimize_prompt.py manually (generate one workflow)
4. Check optimizer logs for LLM errors or formatting issues

### If Evaluation Fails

1. Run single sample with `--samples 1` to isolate issue
2. Print MemoryState at each step to debug state transitions
3. Check if ToolRuntime is raising permissions errors
4. Verify GAIA data format matches expected schema

### If MCTS Gets Stuck

1. Check if all candidates are getting same score (no signal)
2. Verify validation set has task diversity (not all trivial)
3. Try manual workflow modification to see if score changes
4. Check if experience_utils is correctly tracking modifications

---

## Success Metrics

### Phase 1 Success
- [x] `python run.py --dataset GAIA --samples 10` completes without error
- [x] 10/10 samples return answer (even if wrong)
- [x] Memory metrics logged (active_window_size, compressed_history_size)

### Phase 2 Success
- [x] MCTS generates workflow with `while` loop
- [x] Generated workflow uses at least 3 memory operators
- [x] Workflow evaluation completes without error

### Phase 3 Success
- [x] MemFlow outperforms Sliding-Window-5 on token_efficiency OR success_rate
- [x] Generated workflow is interpretable (not random operator soup)
- [x] Task-length analysis shows memory helps on Long tasks

### Phase 4 Success
- [x] Test set results show statistical significance (p<0.05) on ≥1 metric
- [x] Ablation proves FoldMemory contributes positively
- [x] 3 case studies demonstrate novel memory strategies

---

## Common Failure Modes (and how to avoid)

### 1. Overcomplicated Operators

**Problem:** Implementing FoldMemory with dependency graphs, evidence scoring, multi-level compression in Phase 1.

**Solution:** Start simple. FoldMemory v1 = "Summarize last N steps into 2 sentences." Add complexity later only if needed.

### 2. Breaking Existing AFlow

**Problem:** Modifying optimizer.py breaks GSM8K evaluation.

**Solution:** Run `python run.py --dataset GSM8K --samples 5` after each change. Ensure existing datasets still work.

### 3. MCTS Generates Degenerate Workflows

**Problem:** Generated workflows are just Full-History (no folding) or broken (infinite loop).

**Solution:** Add workflow validation in optimizer. Check: has_loop, has_memory_update, has_termination_condition. Reject invalid candidates.

### 4. Evaluation Too Slow

**Problem:** Each workflow takes 20 minutes to evaluate, MCTS search takes days.

**Solution:** Use --samples 10 (not 50) for validation. Set max_steps=10. Use cheaper LLM for tool calls (GPT-3.5).

### 5. Memory Compression Loses Critical Info

**Problem:** After FoldMemory, agent can't answer question (forgot key evidence).

**Solution:** Implement evidence_store to preserve raw observations. Add retrieval mechanism. Test on examples where evidence is critical.

---

## Communication Protocol

### Progress Updates

After completing each major task, report:
- What was implemented
- Verification result (pass/fail)
- Any blockers or decisions needed
- Next task to tackle

Example:
```
✅ Implemented MemoryState class
✅ Added to_context() method
✅ Unit tests pass (serialization, deserialization)
🚧 Blocker: Unclear if compressed_history should be list[str] or single str
❓ Decision needed: Should we merge summaries or keep separate?
⏭️ Next: Implement ToolRuntime.read_file()
```

### When Asking for Help

Structure questions as:
1. **Context:** What I'm implementing
2. **Problem:** What's unclear or blocking me
3. **Options:** Possible approaches I've considered
4. **Recommendation:** My suggested path forward

This helps humans make quick decisions.

---

## Resources

### Key Files to Reference

- `scripts/operators.py`: Operator base class, existing operators
- `benchmarks/gsm8k.py`: Example benchmark implementation
- `workspace/GSM8K/workflows/round_1/graph.py`: Example generated workflow
- `scripts/optimizer.py`: MCTS search loop
- `doc/规划.md`: Full project plan

### External Documentation

- AFlow paper: Automating agentic workflow generation
- AgentFold paper: Long-horizon agents with proactive context management
- GAIA dataset: https://huggingface.co/datasets/gaia-benchmark/GAIA

---

## Final Notes

**Remember:** The goal is not to build the perfect memory system, but to demonstrate that **automatic workflow search can discover task-adaptive memory strategies** that beat fixed heuristics.

Even if MemFlow only beats baselines by 5% on token_efficiency, that's a publishable result if the discovered workflow is interpretable and generalizes across task types.

**Bias toward shipping:** Get Phase 1-3 done solidly. Phase 4 is bonus polish. A working system with preliminary results is better than a perfect system that's incomplete.

**Good luck!** 🚀
