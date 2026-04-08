from app.core.pangu import PanguPlanner
from app.graph.master_graph import MasterGraph
from app.graph.state import MasterState


def compile_workflow(definition: str):
    planner = PanguPlanner()
    plan = planner.validate_dsl(definition)
    return planner.compile_plan(plan)


def test_next_steps_progresses_sequentially():
    workflow = compile_workflow(
        """
name: content_pipeline
version: "1.0.0"
steps:
  - agent: oracle_validator
    id: validate
  - agent: scribe_writer
    id: write
  - agent: xihe_polisher
    id: polish
"""
    )
    graph = MasterGraph(workflow)
    state = MasterState()

    ready = graph.next_steps(state)
    assert [step.id for step in ready] == ["validate"]

    state.mark_completed("validate", module="oracle_validator", output={"approved": True})
    ready = graph.next_steps(state)
    assert [step.id for step in ready] == ["write"]

    state.mark_completed("write", module="scribe_writer")
    ready = graph.next_steps(state)
    assert [step.id for step in ready] == ["polish"]


def test_remaining_steps_empty_after_completion():
    workflow = compile_workflow(
        """
name: simple_plan
version: "1.0.0"
steps:
  - agent: oracle_validator
    id: validate
"""
    )
    graph = MasterGraph(workflow)
    state = MasterState()

    assert len(graph.remaining_steps(state)) == 1
    state.mark_completed("validate", module="oracle_validator")
    assert graph.remaining_steps(state) == []
    assert graph.next_steps(state) == []
