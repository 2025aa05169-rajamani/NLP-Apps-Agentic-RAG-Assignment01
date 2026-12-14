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


def test_compact_scratch_truncates_old():
    from app.agent.graph import compact_scratch
    sc = []
    for _ in range(4):
        sc += [{"role": "assistant", "content": "{}"}, {"role": "user", "content": "Observation: " + "x" * 2000}]
    out = compact_scratch(sc, 3000)
    assert len(out[1]["content"]) < 400 and sum(len(m["content"]) for m in out) < 4000


def test_heuristic_fallback_on_bad_json():
    from app.agent import AgentRunner
    from app.tools import build_tools
    llm = FakeLLM(["garbage", "garbage", '{"thought":"done","final_answer":"$120M"}'])
    runner = AgentRunner(llm=llm, tools=build_tools(llm, FakeStore()))
    steps = list(runner.stream(AgentRequest(question="Q3 revenue?")))
    assert any(s.type == "observation" and s.tool == "vector_search" for s in steps)
    assert "faq.txt" in steps[-1].content  # citation appended by verification pass
