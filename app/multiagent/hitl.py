"""Human-in-the-loop guardrail placeholder. See design.md section 10.2."""
from app.config import settings


class HITLGate:
    def needs_confirmation(self, *, top_score: float | None = None, tool: str | None = None,
                           conflict: bool = False, advice: bool = False) -> str | None:
        if top_score is not None and top_score < settings.sim_threshold:
            return "Low-confidence retrieval"
        if tool == "web_search":
            return "External web search"
        if conflict:
            return "Fact-checker conflict"
        if advice:
            return "Trading/tax recommendation"
        return None

    def request(self, reason: str) -> bool:
        # TODO: LangGraph interrupt + UI Approve/Edit/Reject; placeholder auto-approves.
        return True
