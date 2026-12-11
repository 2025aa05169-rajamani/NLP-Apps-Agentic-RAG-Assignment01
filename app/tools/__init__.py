from app.tools.base import Tool


def build_tools(llm=None, store=None) -> dict[str, Tool]:
    from app.tools.calculator import Calculator
    from app.tools.decomposer import QueryDecomposer
    from app.tools.vector_search import VectorSearch
    from app.tools.web_search import WebSearch
    tools = [VectorSearch(store), QueryDecomposer(llm), Calculator(), WebSearch()]
    return {t.name: t for t in tools}
