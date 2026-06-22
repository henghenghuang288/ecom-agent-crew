# E-commerce Operations Multi-Agent

> 🇨🇳 [中文版见下方](#中文说明)

A multi-agent orchestration system for cross-border e-commerce operations. Given a product, three AI agents work in sequence — each passing its output as input to the next.

**Live flow:** Product info → [Analyst] → [Copywriter] → [Support]

## Agent Pipeline

```
Input: product name + description + target market
        │
        ▼
  ┌─────────────┐
  │   Analyst   │  → selling points, target audience, price range, risks
  └──────┬──────┘
         │ (output becomes next agent's input)
         ▼
  ┌─────────────────┐
  │   Copywriter    │  → title, bullet points, search tags, tone notes
  └────────┬────────┘
           │
           ▼
  ┌───────────────┐
  │    Support    │  → FAQ pairs, escalation-to-human rules
  └───────────────┘
```

## Why Sequential, Not Concurrent?

These three agents have real data dependencies — copywriter needs analyst's output, support needs copywriter's output. Sequential execution here is a deliberate design choice, not a technical limitation.

Contrast with [resume-screener](../resume-screener): resumes are independent of each other, so that project uses `asyncio.gather` for genuine parallelism.

Knowing *when* to use concurrency vs. sequential is the actual engineering judgment.

## Offline Simulation

No API key required for demo. Rule-based templates generate structured placeholder output so the full pipeline flow (data passing between agents) is visible without spending tokens.

## Stack

Python · FastAPI · asyncio · DeepSeek/OpenAI-compatible · Docker

## Quick Start

```bash
pip install -r requirements.txt
export DEEPSEEK_API_KEY=sk-xxxx   # optional
uvicorn backend.main:app --reload
```

---

## 中文说明

跨境电商运营多 Agent 系统。输入一个产品，三个 AI 角色依次接力：选品分析 → 营销文案 → 客服预案。每个角色的产出是下一个角色的输入。

核心设计：三个角色存在真实的数据依赖，所以是顺序执行。这和另一个项目（简历筛选）的并发设计形成对照——并发要在任务真正独立时才用。
