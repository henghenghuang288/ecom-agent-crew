"""
跨境电商运营 多 Agent 编排

场景:跨境潮玩电商。运营给一个产品(名称+简单描述+目标市场),系统跑一条多 Agent 流水线:

  1. 选品分析 Agent (analyst):分析这个产品的卖点、目标人群、定价区间、潜在风险
  2. 营销文案 Agent (copywriter):基于分析结果,产出适配目标市场的标题/卖点文案/标签
  3. 客服预案 Agent (support):基于产品和文案,预生成客户最可能问的 FAQ 和应答话术

这三个 Agent 不是各干各的——后面的 Agent 会拿到前面 Agent 的产出作为输入,
这就是"多 Agent 编排 / 工作流"的核心:角色分工 + 信息在角色间传递。
其中 copywriter 和 support 都依赖 analyst 的结果,所以 analyst 先跑;
copywriter 和 support 之间相对独立,可以并发跑,缩短总耗时(用 asyncio.gather)。

与第一个项目(doc-qa-agent)的区别:
  - 那个是"单 Agent + 工具调用",这个是"多 Agent 角色协同"
  - 那个解决"基于文档精确问答",这个解决"把一条运营链路自动化"
两者互补,展示对不同 Agent 架构的驾驭。

无 API Key 时走离线模拟:每个 Agent 用规则模板产出结构化占位结果,
让招聘方在没有 key 的情况下也能完整看到整条流水线怎么跑、数据怎么在角色间流转。
"""

import json
import time
from typing import Any

from .llm_client import call_llm, is_live

# ---------------- 各 Agent 的系统提示词 ----------------

ANALYST_SYSTEM = (
    "你是跨境电商选品分析师,专长是潮玩/IP 周边在海外市场的选品判断。"
    "用户会给你一个产品。请你分析并只输出一个 JSON 对象(不要 markdown 代码块标记),字段:"
    "selling_points(数组,3-5 个核心卖点), target_audience(字符串,目标人群画像), "
    "price_range_usd(字符串,建议定价区间,美元), risks(数组,2-3 个潜在风险或注意点)。"
)

COPYWRITER_SYSTEM = (
    "你是跨境电商营销文案专家,擅长为海外市场写转化导向的产品文案。"
    "用户会给你产品信息和选品分析结果。请基于这些,产出适配目标市场的营销内容,"
    "只输出一个 JSON 对象(不要 markdown 代码块标记),字段:"
    "title(字符串,吸引人的产品标题), bullet_points(数组,3-5 条卖点文案,口语化有感染力), "
    "tags(数组,5-8 个利于搜索的标签/关键词), tone_note(字符串,这套文案的风格说明)。"
)

SUPPORT_SYSTEM = (
    "你是跨境电商客服预案设计师。用户会给你产品信息和营销文案。"
    "请预测海外客户最可能问的问题,并准备应答话术,降低真人客服的重复工作量。"
    "只输出一个 JSON 对象(不要 markdown 代码块标记),字段:"
    "faqs(数组,每项是 {question, answer} 对象,4-6 组), "
    "escalation_rules(数组,2-3 条说明什么情况下应转真人客服)。"
)


def _parse_json(text: str) -> Any:
    cleaned = text.replace("```json", "").replace("```", "").strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        return {"_raw": text, "_parse_error": True}


# ---------------- 离线模拟:无 key 时让流水线照样能演示 ----------------

def _offline_analyst(product: str, market: str) -> dict:
    return {
        "selling_points": [f"{product} 主打设计独特性", "适合收藏与日常摆放", "礼品场景适配度高"],
        "target_audience": f"{market} 市场 18-35 岁潮流文化爱好者、收藏向消费者",
        "price_range_usd": "$19 - $39",
        "risks": ["潮玩类目竞争激烈,需突出差异化", "海外物流时效与碎裂风险需在详情页说明"],
        "_offline": True,
    }


def _offline_copywriter(product: str, market: str) -> dict:
    return {
        "title": f"{product} — Collectible Designer Toy",
        "bullet_points": ["独家设计,限量质感", "桌面/书架装饰首选", "送礼自用两相宜", "环保材质,做工扎实"],
        "tags": ["designer toy", "collectible", "art toy", product.lower(), "gift", "home decor"],
        "tone_note": "潮流、收藏向、轻奢调性,贴合海外潮玩社区语感",
        "_offline": True,
    }


def _offline_support(product: str) -> dict:
    return {
        "faqs": [
            {"question": "How long is shipping?", "answer": "Typically 7-15 business days depending on destination; tracking provided."},
            {"question": "Is the packaging gift-ready?", "answer": "Yes, it ships in a protective collector box suitable for gifting."},
            {"question": "What material is it made of?", "answer": "High-quality PVC/resin, eco-friendly and durable."},
            {"question": "Do you accept returns?", "answer": "Returns accepted within 30 days if unopened; see policy for details."},
        ],
        "escalation_rules": [
            "客户涉及定制化批量采购时,转真人销售",
            "客户投诉破损/物流纠纷且情绪激烈时,转真人客服处理",
        ],
        "_offline": True,
    }


# ---------------- 单个 Agent 的执行 ----------------

async def _run_agent(name: str, system: str, user: str) -> dict[str, Any]:
    t0 = time.perf_counter()
    result = await call_llm(system, user)
    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    return {
        "agent": name,
        "output": _parse_json(result["text"]),
        "usage": result["usage"],
        "latency_ms": latency_ms,
        "provider": result["provider"],
    }


# ---------------- 多 Agent 流水线总编排 ----------------

async def run_pipeline(product: str, description: str, market: str) -> dict[str, Any]:
    """跑完整的三 Agent 流水线,返回每个 Agent 的产出 + 整体 trace + 总耗时/token。"""
    request_t0 = time.perf_counter()
    trace: list[dict] = []

    # ---- 离线模拟模式 ----
    if not is_live():
        analyst = _offline_analyst(product, market)
        trace.append({"step": 1, "agent": "analyst", "mode": "offline"})
        copy = _offline_copywriter(product, market)
        support = _offline_support(product)
        trace.append({"step": 2, "agent": "copywriter", "mode": "offline", "depends_on": "analyst"})
        trace.append({"step": 3, "agent": "support", "mode": "offline", "depends_on": "copywriter"})
        return {
            "mode": "offline_simulation",
            "product": product, "market": market,
            "results": {"analyst": analyst, "copywriter": copy, "support": support},
            "trace": trace,
            "total_latency_ms": round((time.perf_counter() - request_t0) * 1000, 1),
            "total_tokens": None,
        }

    # ---- 在线模式:真实多 Agent 编排 ----
    # 这三个 Agent 是一条真实的依赖链:analyst 的分析结果喂给 copywriter,
    # copywriter 的文案再喂给 support。每一步的输入都来自上一步的输出,
    # 所以是顺序执行,而不是并发——这是由业务依赖决定的,不是技术限制。
    # (如果未来加入"竞品分析""定价 Agent"这类彼此独立的角色,才适合用 asyncio.gather 并发)

    # 第一步:选品分析
    analyst_input = f"产品名称:{product}\n产品描述:{description}\n目标市场:{market}"
    analyst_res = await _run_agent("analyst", ANALYST_SYSTEM, analyst_input)
    trace.append({"step": 1, "agent": "analyst", "latency_ms": analyst_res["latency_ms"], "depends_on": None})
    analyst_json = json.dumps(analyst_res["output"], ensure_ascii=False)

    # 第二步:营销文案(依赖选品分析结果)
    copy_input = f"产品:{product}\n目标市场:{market}\n选品分析结果:{analyst_json}"
    copy_res = await _run_agent("copywriter", COPYWRITER_SYSTEM, copy_input)
    trace.append({"step": 2, "agent": "copywriter", "latency_ms": copy_res["latency_ms"], "depends_on": "analyst"})
    copy_json = json.dumps(copy_res["output"], ensure_ascii=False)

    # 第三步:客服预案(依赖产品 + 文案结果)
    support_input = f"产品:{product}\n营销文案:{copy_json}"
    support_res = await _run_agent("support", SUPPORT_SYSTEM, support_input)
    trace.append({"step": 3, "agent": "support", "latency_ms": support_res["latency_ms"], "depends_on": "copywriter"})

    # 汇总 token 消耗
    total_tokens = 0
    for r in (analyst_res, copy_res, support_res):
        if r["usage"] and r["usage"].get("total_tokens"):
            total_tokens += r["usage"]["total_tokens"]

    return {
        "mode": f"live_{analyst_res['provider']}",
        "product": product, "market": market,
        "results": {
            "analyst": analyst_res["output"],
            "copywriter": copy_res["output"],
            "support": support_res["output"],
        },
        "trace": trace,
        "total_latency_ms": round((time.perf_counter() - request_t0) * 1000, 1),
        "total_tokens": total_tokens or None,
    }
