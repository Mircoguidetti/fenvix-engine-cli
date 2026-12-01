"""Paid-offer signals for the company_product rule (founder 2026-12-01). Shared by rules.py (README, session) and
reader.py mode H (homepage and /pricing, workflow), so both apply the same text."""
import re

PAID = re.compile(r"(?i)(\bpricing\b|/pricing\b|\bpaid (plan|tier|version|edition|subscription)s?\b|"
                  r"\bsubscriptions? (plan|tier)s?\b|\bfree trial\b|\bstart (a |your )?(free )?trial\b|"
                  r"\benterprise (plan|edition|license|tier|version)s?\b|\bcommercial licen[cs]e\b|"
                  r"\b(book|request|schedule) a demo\b|\bcontact (our )?sales\b|\bper (user|seat)\b|"
                  r"\b(cloud|hosted|managed|saas) (version|plan|offering|edition|service)s?\b)")
# a /pricing page counts only with a price in it (sites that answer 200 for any path are no evidence)
PRICE = re.compile(r"(?i)([$€£]\s?\d[\d.,]*(\s*/\s*(month|mo|year|yr|user|seat))?|\d[\d.,]*\s?(€|eur|usd|gbp)\b"
                   r"(\s*/\s*(month|mo|year|yr))?|\bper (month|user|seat|year)\b|/\s?(month|mo)\b)")
