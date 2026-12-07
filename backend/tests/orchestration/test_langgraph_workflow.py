import pytest
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from app.agents.demo_agent import DemoAgent
from app.agents.registry import AgentRegistry, build_default_registry
from app.agents.schemas import AgentCapability
from app.communication.event_bus import WorkflowEventBus
from app.communication.messages import WorkflowEventType
from app.orchestration.graph import build_orchestration_graph
from app.orchestration.planner import BaseResearchPlanner, DeterministicBaselinePlanner
from app.orchestration.state import PlannedTask, RetryPolicy


class TwoStepNoReviewPlanner(BaseResearchPlanner):
    planner_type = "test_two_step"

    async def create_plan(
        self,
        *,
        research_id,
        research_question,
        domain,
        objectives,
        workflow_id=None,
        parameters=None,
    ):
        params = parameters or {}
        return [
            PlannedTask(
                task_id="t1",
                name="Lit",
                description="Retrieve",
                required_capability=AgentCapability.LITERATURE_RETRIEVAL,
                dependencies=[],
                input_data=params,
                retry_policy=RetryPolicy(max_retries=1, initial_backoff_seconds=0.01),
            ),
            PlannedTask(
                task_id="t2",
                name="Doc",
                description="Parse",
                required_capability=AgentCapability.DOCUMENT_INTELLIGENCE,
                dependencies=[],
                input_data=params,
            ),
            PlannedTask(
                task_id="t3",
                name="KG",
                description="Graph",
                required_capability=AgentCapability.KNOWLEDGE_GRAPH_CONSTRUCTION,
                dependencies=["t1", "t2"],
                input_data=params,
            ),
        ]


@pytest.mark.asyncio
async def test_langgraph_parallel_and_sequential_execution():
    registry = build_default_registry(mock_agent_mode=True)
    event_bus = WorkflowEventBus()
    graph = build_orchestration_graph(
        registry=registry,
        planner=TwoStepNoReviewPlanner(),
        event_bus=event_bus,
        checkpointer=MemorySaver(),
    )

    result = await graph.ainvoke(
        {
            "workflow_id": "wf-test-1",
            "research_id": "res-test-1",
            "research_title": "Solar Storage",
            "research_question": "How to improve solar energy storage efficiency?",
            "domain": "Materials Science",
            "objectives": ["Screen materials"],
            "parameters": {},
            "tasks": {},
            "results": {},
        },
        config={"configurable": {"thread_id": "thread-test-1"}},
    )

    assert result["status"] == "completed"
    assert set(result["results"].keys()) == {"t1", "t2", "t3"}
    events = [e.event_type for e in event_bus.get_history("wf-test-1")]
    assert WorkflowEventType.WORKFLOW_STARTED in events
    assert WorkflowEventType.WORKFLOW_COMPLETED in events


@pytest.mark.asyncio
async def test_langgraph_human_approval_interrupt_and_resume():
    registry = build_default_registry(mock_agent_mode=True)
    event_bus = WorkflowEventBus()
    graph = build_orchestration_graph(
        registry=registry,
        planner=DeterministicBaselinePlanner(),
        event_bus=event_bus,
        checkpointer=MemorySaver(),
    )
    config = {"configurable": {"thread_id": "thread-approval-1"}}

    # Runs until Critic Agent triggers human review interrupt
    await graph.ainvoke(
        {
            "workflow_id": "wf-app-1",
            "research_id": "res-app-1",
            "research_title": "Battery Study",
            "research_question": "Which garnet compositions maximize conductivity?",
            "domain": "Materials Science",
            "objectives": ["Review literature"],
            "parameters": {},
            "tasks": {},
            "results": {},
        },
        config=config,
    )

    snapshot = await graph.aget_state(config)
    assert snapshot.next and "human_approval" in snapshot.next

    # Resume with approval
    resumed = await graph.ainvoke(Command(resume={"decision": "approve"}), config=config)
    assert resumed["status"] == "completed"
    assert any(k.endswith("task-rep-07") for k in resumed["results"])


@pytest.mark.asyncio
async def test_langgraph_permanent_failure_blocks_downstream():
    registry = AgentRegistry()
    registry.register_agent(
        DemoAgent(
            agent_id="agt-lit",
            name="Lit",
            description="Lit",
            agent_type="lit",
            capabilities=[AgentCapability.LITERATURE_RETRIEVAL],
        )
    )
    registry.register_agent(
        DemoAgent(
            agent_id="agt-doc",
            name="Doc",
            description="Doc",
            agent_type="doc",
            capabilities=[AgentCapability.DOCUMENT_INTELLIGENCE],
        )
    )
    registry.register_agent(
        DemoAgent(
            agent_id="agt-kg",
            name="KG",
            description="KG",
            agent_type="kg",
            capabilities=[AgentCapability.KNOWLEDGE_GRAPH_CONSTRUCTION],
        )
    )

    graph = build_orchestration_graph(
        registry=registry,
        planner=TwoStepNoReviewPlanner(),
        event_bus=WorkflowEventBus(),
        checkpointer=MemorySaver(),
    )

    result = await graph.ainvoke(
        {
            "workflow_id": "wf-fail-1",
            "research_id": "res-fail-1",
            "research_title": "Failure Test",
            "research_question": "Test permanent failure propagation",
            "domain": "Physics",
            "objectives": ["Verify failure"],
            "parameters": {"simulate_permanent_error": True},
            "tasks": {},
            "results": {},
        },
        config={"configurable": {"thread_id": "thread-fail-1"}},
    )

    assert result["status"] == "failed"
    assert result["tasks"]["t1"]["status"] == "failed"
    assert result["tasks"]["t3"]["status"] == "blocked"
