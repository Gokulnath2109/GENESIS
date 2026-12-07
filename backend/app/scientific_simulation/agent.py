from app.agents.base import BaseAgent
from app.agents.registry import AgentRegistry
from app.agents.schemas import (
    AgentCapability,
    AgentHealthStatus,
    AgentTaskInput,
    AgentTaskOutput,
    ExecutionLimits,
)
from app.db.session import AsyncSessionLocal
from app.scientific_simulation.repositories.simulation_repository import (
    SimulationRepository,
)
from app.scientific_simulation.schemas import (
    CreateSimulationRequest,
    SimulationJobRecord,
    SimulationStatus,
)
from app.scientific_simulation.services.simulation_service import SimulationService


class ScientificSimulationAgent(BaseAgent):
    """Production Scientific Simulation Agent implementing Module 02 BaseAgent."""

    def __init__(
        self,
        service: SimulationService | None = None,
        repo: SimulationRepository | None = None,
    ) -> None:
        self.agent_id = "agt-sim-real-08"
        self.name = "Scientific Simulation & Numerical Solver Agent"
        self.description = (
            "Executes algebraic, ODE (Euler/RK4), discrete-time, parameter-sweep, and "
            "Monte Carlo stochastic simulations with dimensional, convergence, and safety checks."
        )
        self.agent_type = "simulation"
        self.capabilities = [AgentCapability.COMPUTATIONAL_SIMULATION]
        self.version = "0.10.0"
        self.is_demo = False
        self.allowed_tools = [
            "algebraic_solver",
            "ode_solver",
            "discrete_solver",
            "stochastic_solver",
            "parameter_sweep_engine",
            "numerical_verification",
        ]
        self.execution_limits = ExecutionLimits(timeout_seconds=60.0, max_retries=1)
        self.input_schema = CreateSimulationRequest.model_json_schema()
        self.output_schema = SimulationJobRecord.model_json_schema()
        self._service = service or SimulationService()
        self._repo = repo or SimulationRepository()

    async def execute(self, task_input: AgentTaskInput) -> AgentTaskOutput:
        params = dict(task_input.parameters)
        if "research_id" not in params or params["research_id"] is None:
            params["research_id"] = task_input.research_id

        req = CreateSimulationRequest.model_validate(params)
        persist = bool(params.get("persist", True))

        async with AsyncSessionLocal() as db:
            async def _loader(mid: str):
                return await self._repo.get_model(db, mid)

            job = await self._service.execute_simulation(req, db=db, model_loader=_loader)
            if persist:
                job = await self._repo.save_job(db, job)

        summary = (
            f"Simulated '{job.model_name}' ({job.category.value}) with status {job.status.value}: "
            f"{job.progress_completed_runs}/{job.total_planned_runs} run(s) completed."
        )
        return AgentTaskOutput(
            task_id=task_input.task_id,
            agent_id=self.agent_id,
            status="completed" if job.status != SimulationStatus.FAILED else "failed",
            is_demo_output=False,
            summary=summary,
            structured_data=job.model_dump(mode="json"),
            requires_human_review=(job.status != SimulationStatus.COMPLETED),
        )

    async def health_check(self) -> AgentHealthStatus:
        return AgentHealthStatus(
            agent_id=self.agent_id,
            healthy=True,
            is_demo=False,
            message="Scientific Simulation solvers ready.",
        )


def register_scientific_simulation_agent(
    registry: AgentRegistry,
    service: SimulationService | None = None,
    repo: SimulationRepository | None = None,
) -> ScientificSimulationAgent:
    agent = ScientificSimulationAgent(service=service, repo=repo)
    registry.register_agent(agent, is_available=True)
    return agent
