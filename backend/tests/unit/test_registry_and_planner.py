import pytest

from app.agents.demo_agent import DemoAgent
from app.agents.registry import AgentRegistry, build_default_registry
from app.agents.schemas import AgentCapability
from app.core.exceptions import AgentUnavailableError
from app.orchestration.dependency_resolver import (
    get_ready_task_ids,
    mark_blocked_tasks,
    validate_no_cycles,
)
from app.orchestration.planner import DeterministicBaselinePlanner
from app.orchestration.state import PlannedTask, TaskStatus


def test_registry_capability_matching_and_availability():
    registry = build_default_registry(mock_agent_mode=True)
    all_agents = registry.list_all()
    assert len(all_agents) == 12

    reg = registry.select_agent_for_capability(
        AgentCapability.LITERATURE_RETRIEVAL, allow_demo=True
    )
    assert reg.metadata.agent_id == "agt-lit-01"

    # Unavailable agent raises AgentUnavailableError
    registry.set_availability("agt-lit-01", False)
    with pytest.raises(AgentUnavailableError):
        registry.select_agent_for_capability(
            AgentCapability.LITERATURE_RETRIEVAL, allow_demo=True
        )


def test_registry_prefers_non_demo_agent_when_registered():
    registry = AgentRegistry()
    demo = DemoAgent(
        agent_id="agt-demo",
        name="Demo Lit",
        description="Demo",
        agent_type="literature",
        capabilities=[AgentCapability.LITERATURE_RETRIEVAL],
    )
    registry.register_agent(demo)
    assert (
        registry.select_agent_for_capability(
            AgentCapability.LITERATURE_RETRIEVAL, allow_demo=True
        ).metadata.agent_id
        == "agt-demo"
    )
    with pytest.raises(AgentUnavailableError):
        registry.select_agent_for_capability(
            AgentCapability.LITERATURE_RETRIEVAL, allow_demo=False
        )


@pytest.mark.asyncio
async def test_deterministic_planner_and_dependency_resolver():
    planner = DeterministicBaselinePlanner()
    tasks_list = await planner.create_plan(
        research_id="res-1",
        research_question="Investigate approaches to improve solar energy storage efficiency.",
        domain="Materials Science",
        objectives=["Survey literature", "Generate hypotheses"],
    )
    task_map = {t.task_id: t for t in tasks_list}
    validate_no_cycles(task_map)

    # First ready tasks should be parallelizable root tasks (lit + doc)
    ready = get_ready_task_ids(task_map)
    assert set(ready) == {"task-lit-01", "task-doc-02"}

    # If task-lit-01 fails, downstream tasks become blocked
    task_map["task-lit-01"].status = TaskStatus.FAILED
    blocked = mark_blocked_tasks(task_map)
    assert "task-kg-03" in blocked
    assert "task-rep-07" in blocked


def test_dependency_cycle_detection():
    t1 = PlannedTask(
        task_id="t1",
        name="T1",
        description="d",
        required_capability=AgentCapability.LITERATURE_RETRIEVAL,
        dependencies=["t2"],
    )
    t2 = PlannedTask(
        task_id="t2",
        name="T2",
        description="d",
        required_capability=AgentCapability.DOCUMENT_INTELLIGENCE,
        dependencies=["t1"],
    )
    with pytest.raises(ValueError, match="cycle"):
        validate_no_cycles({"t1": t1, "t2": t2})
