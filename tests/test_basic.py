from app.ingestion.chunking import split_text
from app.schemas import AgentRequest
from app.tools.calculator import Calculator
from tests.fakes import FakeLLM, FakeStore


def test_calculator():
    assert Calculator().run(expression="(120-100)/100*100").output == "20.0"
    assert not Calculator().run(expression="__import__('os')").ok


def test_chunking_overlap():
    chunks = split_text("\n\n".join(["word " * 200] * 5), "pdf_short")
    assert len(chunks) > 1


def test_agent_loop_with_fakes():
    from app.agent import AgentRunner
    from app.tools import build_tools
    llm = FakeLLM(['{"thought":"search","action":"vector_search","action_input":{"query":"revenue"}}',
                   '{"thought":"done","final_answer":"$120M [faq.txt:None]"}'])
    runner = AgentRunner(llm=llm, tools=build_tools(llm, FakeStore()))
    steps = list(runner.stream(AgentRequest(question="Q3 revenue?")))
    assert steps[-1].type == "final" and "120" in steps[-1].content
