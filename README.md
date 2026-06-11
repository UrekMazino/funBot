# Funding Arbitrage Research — Quick Start

You have two files:

```
CONTEXT.md   →  Persistent project rules and architecture
PROMPTS.md   →  Step-by-step prompts for the agent
```

This README explains how they work together and how to use them.

---

## Why Use a Context File?

A context file gives your agent (Claude Code, Codex, Cursor) **persistent
memory** across prompts. Without it, you'd have to repeat the same rules,
file paths, and architectural decisions in every single prompt — and the
agent would inevitably drift.

With CONTEXT.md, every prompt starts with:

> *"Read CONTEXT.md before doing anything else."*

This means the agent always knows:
- The hard safety rules (no real trading, no auth APIs)
- The directory structure
- The technology stack
- The cost assumptions
- The decision thresholds
- How to handle errors and resume failed steps

Each prompt then becomes **minimal and focused** — just the specific task,
not a re-explanation of the entire project.

---

## How to Set Up

### Step 1: Place the files

```
your_project_root/
└── research/
    └── funding_arb/
        ├── CONTEXT.md     ← place here
        └── PROMPTS.md     ← keep accessible (can be outside the project)
```

### Step 2: Configure your agent

**For Claude Code:**
```bash
cd /path/to/your_project_root
claude
```
Then start your first message with:
```
Read research/funding_arb/CONTEXT.md before doing anything.
[paste Prompt 0 from PROMPTS.md]
```

**For Cursor / VS Code with Continue:**
Open `CONTEXT.md` in a tab so the agent has it in context. Then paste
each prompt as a new chat message.

**For Codex:**
Paste CONTEXT.md content as a system message or pin it to the
conversation, then paste each prompt sequentially.

### Step 3: Work through the prompts in order

```
Prompt 0  →  Project setup (10 min)
   ↓
   Verify output before continuing
   ↓
Prompt 1  →  Data collection (30-90 min)
   ↓
   Verify output before continuing
   ↓
Prompt 2  →  Funding statistics (5-10 min)
   ↓
... and so on
```

**Important:** Verify each step's output before moving to the next.
Don't paste the next prompt while the previous step is still running.

---

## What to Watch For Between Prompts

After each step, check:

```
✅ Did the agent follow the directory structure from CONTEXT.md?
✅ Are the expected output files present?
✅ Does the agent's summary report match what was actually produced?
✅ Are there any silent failures or skipped contracts?
✅ Did the agent attempt anything outside the project boundary?
```

If anything looks off, **stop and ask the agent to explain** before
moving on. Better to catch drift early.

---

## Common Mistakes to Avoid

```
❌ Skipping Prompt 0 (setup) and going straight to data collection
❌ Pasting Prompt 2 while Prompt 1 is still running
❌ Modifying CONTEXT.md mid-project (breaks reproducibility)
❌ Letting the agent invent assumptions instead of stopping to ask
❌ Combining multiple prompts into one mega-prompt
❌ Running this on your live OKXStatBot directory
```

---

## What Success Looks Like

After all 5 prompts run successfully, you should have:

```
research/funding_arb/
├── CONTEXT.md
├── README.md
├── config.py
├── okx_client.py
├── step_1_1_data_collection.py
├── step_1_2_funding_stats.py
├── step_1_3_cost_model.py
├── step_1_4_backtest.py
├── step_1_5_decision_report.py
│
├── data/
│   ├── funding_rates/      (15-25 CSV files)
│   ├── perp_prices/        (15-25 CSV files)
│   └── metadata/
│
├── analysis/
│   ├── funding_statistics.csv
│   ├── cost_model.json
│   ├── backtest_results.csv
│   ├── best_parameters.csv
│   ├── stress_tests.csv
│   ├── decision_report.md   ← the final answer
│   └── charts/              (PNG files)
│
└── logs/
```

The single most important output is `analysis/decision_report.md`. It
tells you whether to proceed with Phase 2 or stop.

---

## If You Want to Customize

You can modify CONTEXT.md to change:

```
- MIN_VOLUME_24H_USD       (higher = fewer, more liquid contracts)
- DAYS_HISTORY             (longer history = more robust, slower collection)
- MAX_CONTRACTS            (more contracts = wider analysis)
- Cost model assumptions   (if you have lower fees or different slippage)
- Decision thresholds      (e.g. require higher Sharpe to proceed)
```

But once you start running the prompts, **don't change CONTEXT.md
mid-project.** Finish Phase 1 with the current settings, review the
results, then decide whether different settings would change the answer.

---

## Estimated Total Time

```
Active work: 2-4 hours (agent execution + your review)
Elapsed time: half a day to one day (with breaks between steps)
Capital at risk: $0
Outcome: Clear go/no-go decision for Phase 2
```

---

## What Phase 1 Won't Tell You

```
- How the bot will perform in live markets (only paper trading reveals this)
- Whether OKX will change their fee structure tomorrow
- Whether funding rates will continue to be as profitable in the future
- How your specific execution speed will affect fills
```

Phase 1 tells you whether the strategy has historical edge after costs.
It does not guarantee future performance. Treat the decision report as
a screening filter, not a profit forecast.

---

## After Phase 1 Completes

If the decision is **PROCEED**:
- Write a Phase 2 plan (bot architecture)
- Build the minimum viable funding arb bot
- Paper trade for 2 weeks minimum
- Deploy with small capital ($500-$1000)

If the decision is **CONDITIONAL**:
- Address the failed threshold first
- Decide if the strategy is still worth building with stricter controls
- Consider extending the analysis before committing

If the decision is **HALT**:
- Document what was learned for future reference
- Consider alternative strategies (cross-exchange arb, market making)
- The infrastructure built (data collection, cost model) is reusable

---

## Final Tip

The CONTEXT.md is the agent's memory. The PROMPTS.md is your workflow.
Together they replace what would otherwise be 50+ pages of repeated
instructions across every chat session.

Use them as a template for future research projects too — the pattern
of context-file + step-prompts works for any multi-step technical
investigation.
