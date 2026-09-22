"""
Explainable Rule-Based Risk Engine
==================================
Loads rule weights and thresholds from config/risk_rules.yaml (business logic
is never hard-coded) and scores returns/customer behaviour.

Design contract (per project spec, sections 13-14):
  * The engine NEVER declares fraud. It produces a 0-100 risk score, a
    LOW/MEDIUM/HIGH level, and a human-readable list of reasons explaining
    WHY the case was flagged.
  * Behavioural evidence rules are capped so a single attribute cannot alone
    push a case to HIGH.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache

import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
DEFAULT_CONFIG = os.environ.get(
    "RISK_CONFIG_PATH", os.path.join(ROOT, "config", "risk_rules.yaml"))


# --------------------------------------------------------------------------
# Config
# --------------------------------------------------------------------------
@dataclass
class RuleDef:
    id: str
    description: str
    points: int
    reason: str
    params: dict = field(default_factory=dict)


@dataclass
class RiskConfig:
    engine_name: str
    engine_version: str
    max_score: int
    risk_levels: dict[str, dict]
    rules: list[RuleDef]
    customer_rules: list[RuleDef]
    behavioral_cap: int
    messages: dict[str, str]


def _parse_rules(raw: list[dict]) -> list[RuleDef]:
    return [RuleDef(id=r["id"], description=r["description"], points=int(r["points"]),
                    reason=r["reason"], params={k: v for k, v in r.items()
                                                if k not in ("id", "description", "points", "reason")})
            for r in raw]


@lru_cache(maxsize=8)
def load_config(path: str = DEFAULT_CONFIG) -> RiskConfig:
    with open(path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    engine = cfg["engine"]
    return RiskConfig(
        engine_name=engine["name"],
        engine_version=engine["version"],
        max_score=int(engine["max_score"]),
        risk_levels=cfg["risk_levels"],
        rules=_parse_rules(cfg["rules"]),
        customer_rules=_parse_rules(cfg.get("customer_rules", [])),
        behavioral_cap=int(cfg.get("behavioral_cap", 100)),
        messages=cfg.get("messages", {}),
    )


# --------------------------------------------------------------------------
# Engine
# --------------------------------------------------------------------------
@dataclass
class RiskResult:
    score: int
    level: str
    reasons: list[str]
    triggered: dict[str, int]          # rule_id -> points awarded
    message: str
    engine_name: str
    engine_version: str

    @property
    def summary(self) -> str:
        return f"Risk score {self.score} ({self.level}): {self.message}"


def level_for_score(score: int, cfg: RiskConfig | None = None) -> str:
    cfg = cfg or load_config()
    for level, bounds in cfg.risk_levels.items():
        if bounds["min"] <= score <= bounds["max"]:
            return level
    return "HIGH"


def evaluate_return(f: dict, cfg: RiskConfig | None = None) -> RiskResult:
    """Score one return from its point-in-time feature dict.

    Expected keys: product_mismatch, price_difference_pct, price_difference,
    customer_return_rate, prev_suspicious_count, days_to_return, refund_amount,
    ordered_product_price, customer_account_age_days.
    Missing keys are treated as neutral (0/False) - the engine is defensive.
    """
    cfg = cfg or load_config()
    g = lambda k, d=0: f.get(k, d)  # noqa: E731
    reasons: list[str] = []
    triggered: dict[str, int] = {}
    behavioral_points = 0

    for rule in cfg.rules:
        hit, detail = False, None
        p = rule.params
        if rule.id == "product_mismatch":
            hit = int(g("product_mismatch")) == 1
        elif rule.id == "large_price_difference":
            pct = float(g("price_difference_pct"))
            hit = pct >= float(p.get("threshold_pct", 40))
            detail = pct
        elif rule.id == "high_return_rate":
            rate = float(g("customer_return_rate"))
            hit = rate >= float(p.get("threshold", 0.5))
            detail = rate
        elif rule.id == "previous_suspicious_returns":
            hit = int(g("prev_suspicious_count")) >= int(p.get("threshold", 2))
            detail = int(g("prev_suspicious_count"))
        elif rule.id == "short_return_interval":
            hit = 0 <= int(g("days_to_return")) <= int(p.get("threshold_days", 2))
            detail = int(g("days_to_return"))
        elif rule.id == "high_value_return":
            hit = float(g("refund_amount")) >= float(p.get("threshold_amount", 20000))
            detail = float(g("refund_amount"))
        elif rule.id == "refund_exceeds_paid":
            hit = (float(g("refund_amount")) > float(g("ordered_product_price"))
                   and float(g("refund_amount")) > 0)
        elif rule.id == "new_account_high_value":
            hit = (int(g("customer_account_age_days")) <= int(p.get("account_age_days", 90))
                   and float(g("refund_amount")) >= float(p.get("threshold_amount", 10000)))
            detail = int(g("customer_account_age_days"))

        if not hit:
            continue
        points = rule.points
        # behavioural rules are capped as a group (see config comment)
        if rule.id in ("high_return_rate", "previous_suspicious_returns",
                       "short_return_interval", "high_value_return",
                       "new_account_high_value"):
            behavioral_points += points
            points = 0 if behavioral_points > cfg.behavioral_cap else points
            if points == 0:
                continue
        triggered[rule.id] = points
        reasons.append(rule.reason.format(
            price_difference_pct=detail if rule.id == "large_price_difference" else 0,
            return_rate_pct=(detail * 100 if rule.id == "high_return_rate" else 0),
            previous_suspicious_returns=detail if rule.id == "previous_suspicious_returns" else 0,
            days_to_return=detail if rule.id == "short_return_interval" else 0,
            refund_amount=detail if detail is not None and rule.id in
            ("high_value_return", "new_account_high_value") else g("refund_amount"),
            account_age_days=detail if rule.id == "new_account_high_value" else 0,
        ))

    score = min(sum(triggered.values()), cfg.max_score)
    level = level_for_score(score, cfg)
    return RiskResult(score=score, level=level, reasons=reasons,
                      triggered=triggered,
                      message=cfg.messages.get(level.lower(),
                                               "Review recommended."),
                      engine_name=cfg.engine_name, engine_version=cfg.engine_version)


def evaluate_customer(cf: dict, cfg: RiskConfig | None = None) -> RiskResult:
    """Score cumulative customer behaviour (customer-level risk rollup)."""
    cfg = cfg or load_config()
    g = lambda k, d=0: cf.get(k, d)  # noqa: E731
    reasons, triggered = [], {}

    for rule in cfg.customer_rules:
        hit, detail = False, None
        p = rule.params
        if rule.id == "customer_high_return_rate":
            rate = float(g("return_rate"))
            hit = rate >= float(p.get("threshold", 0.5))
            detail = rate
        elif rule.id == "customer_suspicious_history":
            hit = int(g("suspicious_return_count")) >= int(p.get("threshold", 2))
            detail = int(g("suspicious_return_count"))
        elif rule.id == "customer_mismatch_history":
            hit = int(g("product_mismatch_count")) >= int(p.get("threshold", 3))
            detail = int(g("product_mismatch_count"))
        elif rule.id == "customer_high_value_returns":
            hit = int(g("high_value_return_count")) >= int(p.get("threshold", 3))
            detail = int(g("high_value_return_count"))
        elif rule.id == "customer_new_account_active":
            hit = (int(g("account_age_days")) <= int(p.get("account_age_days", 90))
                   and float(g("return_rate")) >= float(p.get("return_rate_threshold", 0.3)))
            detail = int(g("account_age_days"))
        if not hit:
            continue
        triggered[rule.id] = rule.points
        reasons.append(rule.reason.format(
            return_rate_pct=(detail * 100 if rule.id == "customer_high_return_rate" else 0),
            delivered_orders=int(g("delivered_orders")),
            suspicious_return_count=detail if rule.id == "customer_suspicious_history" else 0,
            product_mismatch_count=detail if rule.id == "customer_mismatch_history" else 0,
            high_value_return_count=detail if rule.id == "customer_high_value_returns" else 0,
            account_age_days=detail if rule.id == "customer_new_account_active" else 0,
        ))

    score = min(sum(triggered.values()), cfg.max_score)
    level = level_for_score(score, cfg)
    return RiskResult(score=score, level=level, reasons=reasons, triggered=triggered,
                      message=cfg.messages.get(level.lower(), "Review recommended."),
                      engine_name=cfg.engine_name, engine_version=cfg.engine_version)
