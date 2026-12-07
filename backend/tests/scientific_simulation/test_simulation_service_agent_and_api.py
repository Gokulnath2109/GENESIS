from __future__ import annotations

import math
import uuid

import pytest
from httpx import AsyncClient

from app.agents.registry import build_default_registry
from app.agents.schemas import AgentCapability, AgentTaskInput
from app.db.session import AsyncSessionLocal
from app.scientific_reasoning.repositories.analysis_repository import AnalysisRepository
from app.scientific_reasoning.schemas.analysis import AnalysisStatus, ScientificAnalysisRecord
from app.scientific_reasoning.schemas.equation import ScientificEquation
from app.scientific_reasoning.schemas.variable import ScientificVariable
from app.scientific_simulation.exceptions import UnsupportedModelCategoryError
from app.scientific_simulation.schemas.model import (
    InitialCondition,
    ModelCategory,
    ModelEquationSpec,
    SimulationModelSpec,
    SimulationParameter,
    SolverConfig,
)
from app.scientific_simulation.schemas.simulation_request import (
    CreateSimulationRequest,
)
from app.scientific_simulation.schemas.simulation_result import (
    SimulationStatus,
    ValidationStatus,
)
from app.scientific_simulation.services.simulation_service import SimulationService


async def test_service_module08_integration_convergence_and_pde_rejection() -> None:
    svc = SimulationService()

    # PDE explicitly unsupported
    with pytest.raises(UnsupportedModelCategoryError):
        await svc.execute_simulation(
            CreateSimulationRequest(
                model_spec=SimulationModelSpec(
                    name="HeatPDE",
                    category=ModelCategory.PARTIAL_DIFFERENTIAL_EQUATION,
                    equations=[ModelEquationSpec(target="u", expression="k * u")],
                )
            )
        )

    # ODE with convergence check & experimental comparison
    ode_model = SimulationModelSpec(
        name="DecayODE",
        category=ModelCategory.ORDINARY_DIFFERENTIAL_EQUATION,
        state_variables=["y"],
        equations=[ModelEquationSpec(target="y", expression="-k * y")],
        parameters=[SimulationParameter(symbol="k", name="DecayRate", value=0.5, unit="1/s")],
        initial_conditions=[InitialCondition(state_variable="y", initial_value=10.0)],
    )
    job = await svc.execute_simulation(
        CreateSimulationRequest(
            model_spec=ode_model,
            solver_config=SolverConfig(method="rk4", t_start=0.0, t_end=1.0, dt=0.2),
            run_convergence_check=True,
            experimental_observations={"y": [10.0, 9.05, 8.19, 7.41, 6.70, 6.07]},
        )
    )
    assert job.is_simulated is True
    assert job.status == SimulationStatus.COMPLETED
    assert job.validation_report.validation_status == ValidationStatus.EXPERIMENTALLY_COMPARED
    assert job.runs[0].diagnostics.step_sensitivity_diff is not None
    assert "critique_context" in job.downstream.model_dump()

    # Module 08 AnalysisRepository integration
    analysis_id = f"sci-{uuid.uuid4().hex[:8]}"
    async with AsyncSessionLocal() as db:
        await AnalysisRepository().save_analysis(
            db,
            ScientificAnalysisRecord(
                analysis_id=analysis_id,
                status=AnalysisStatus.ANALYSIS_COMPLETED,
                equations=[ScientificEquation(name="Ohms", expression="V = I * R")],
                variables=[
                    ScientificVariable(symbol="I", name="Current", unit="A", value=3.0),
                    ScientificVariable(symbol="R", name="Resistance", unit="ohm", value=4.0),
                ],
                explanation="Ohms law",
            ),
        )
        m8_job = await svc.execute_simulation(
            CreateSimulationRequest(
                mathematical_analysis_id=analysis_id,
                solver_config=SolverConfig(method="direct_algebraic"),
            ),
            db=db,
        )
        assert math.isclose(m8_job.runs[0].scalar_outputs["V"], 12.0)


async def test_scientific_simulation_agent_registration_and_execution() -> None:
    registry = build_default_registry(mock_agent_mode=False)
    reg = registry.get("agt-sim-real-08")
    assert reg is not None and reg.instance is not None
    agent = reg.instance
    assert AgentCapability.COMPUTATIONAL_SIMULATION in agent.capabilities

    health = await agent.health_check()
    assert health.healthy is True and health.is_demo is False

    output = await agent.execute(
        AgentTaskInput(
            task_id=f"task-{uuid.uuid4().hex[:8]}",
            workflow_id=f"wf-{uuid.uuid4().hex[:8]}",
            research_id=f"res-{uuid.uuid4().hex[:8]}",
            task_name="Simulate linear kinetics",
            description="Run algebraic kinetics simulation.",
            research_question="Compute reaction rate",
            domain="chemistry",
            parameters={
                "research_id": None,
                "model_spec": {
                    "name": "FirstOrderRate",
                    "category": "ALGEBRAIC_MODEL",
                    "equations": [{"target": "rate", "expression": "k * C"}],
                    "parameters": [
                        {"symbol": "k", "name": "RateConst", "value": 0.2},
                        {"symbol": "C", "name": "Conc", "value": 5.0},
                    ],
                },
                "solver_config": {"method": "direct_algebraic"},
                "persist": True,
            },
        )
    )
    assert output.status == "completed"
    assert output.is_demo_output is False
    assert math.isclose(output.structured_data["runs"][0]["scalar_outputs"]["rate"], 1.0)


@pytest.mark.asyncio
async def test_scientific_simulation_api_endpoints(client: AsyncClient) -> None:
    email_a = f"sim.a.{uuid.uuid4().hex[:8]}@genesis.edu"
    reg_a = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email_a,
            "password": "StrongPassword123!",
            "fullName": "Dr. Runge",
            "institution": "GENESIS COE",
        },
    )
    assert reg_a.status_code == 201
    headers_a = {"Authorization": f"Bearer {reg_a.json()['accessToken']}"}

    email_b = f"sim.b.{uuid.uuid4().hex[:8]}@genesis.edu"
    reg_b = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email_b,
            "password": "StrongPassword123!",
            "fullName": "Dr. Kutta",
            "institution": "GENESIS COE",
        },
    )
    assert reg_b.status_code == 201
    headers_b = {"Authorization": f"Bearer {reg_b.json()['accessToken']}"}

    # 1. Register model
    mod_resp = await client.post(
        "/api/v1/simulations/models",
        headers=headers_a,
        json={
            "name": "CoolingLaw",
            "category": "ORDINARY_DIFFERENTIAL_EQUATION",
            "stateVariables": ["T"],
            "equations": [{"target": "T", "expression": "-k * (T - T_env)"}],
            "parameters": [
                {"symbol": "k", "name": "CoolingConst", "value": 0.1},
                {"symbol": "T_env", "name": "AmbientTemp", "value": 298.0},
            ],
            "initialConditions": [{"stateVariable": "T", "initialValue": 373.0}],
        },
    )
    assert mod_resp.status_code == 201
    model_id = mod_resp.json()["modelId"]

    # 2. Create two simulations
    sim1 = await client.post(
        "/api/v1/simulations",
        headers=headers_a,
        json={
            "modelId": model_id,
            "solverConfig": {"method": "rk4", "tStart": 0.0, "tEnd": 5.0, "dt": 0.5},
            "runConvergenceCheck": True,
        },
    )
    assert sim1.status_code == 201
    sim1_id = sim1.json()["simulationId"]
    assert sim1.json()["isSimulated"] is True

    sim2 = await client.post(
        "/api/v1/simulations",
        headers=headers_a,
        json={
            "modelId": model_id,
            "parameterOverrides": {"k": 0.2},
            "solverConfig": {"method": "rk4", "tStart": 0.0, "tEnd": 5.0, "dt": 0.5},
        },
    )
    assert sim2.status_code == 201
    sim2_id = sim2.json()["simulationId"]

    # 3. Authorization isolation: user B cannot read user A's simulation
    unauth = await client.get(f"/api/v1/simulations/{sim1_id}", headers=headers_b)
    assert unauth.status_code == 404

    # 4. List, Get, Status, Results, Reproducibility
    list_resp = await client.get("/api/v1/simulations", headers=headers_a)
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] >= 2

    status_resp = await client.get(f"/api/v1/simulations/{sim1_id}/status", headers=headers_a)
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] == "COMPLETED"

    res_page = await client.get(
        f"/api/v1/simulations/{sim1_id}/results?offset=0&limit=5",
        headers=headers_a,
    )
    assert res_page.status_code == 200
    assert len(res_page.json()["coordinates"]) == 5

    repro_resp = await client.get(f"/api/v1/simulations/{sim1_id}/reproducibility", headers=headers_a)
    assert repro_resp.status_code == 200
    assert repro_resp.json()["solverMethod"] == "rk4"

    # 5. Cancel terminal job -> 409
    cancel_resp = await client.post(f"/api/v1/simulations/{sim1_id}/cancel", headers=headers_a)
    assert cancel_resp.status_code == 409

    # 6. Compare & Parameter Sweep
    cmp_resp = await client.post(
        "/api/v1/simulations/compare",
        headers=headers_a,
        json={"simulationIds": [sim1_id, sim2_id]},
    )
    assert cmp_resp.status_code == 200
    assert cmp_resp.json()["comparable"] is True

    sweep_resp = await client.post(
        "/api/v1/simulations/parameter-sweep",
        headers=headers_a,
        json={
            "modelId": model_id,
            "solverConfig": {"method": "rk4", "tStart": 0.0, "tEnd": 2.0, "dt": 0.5},
            "axes": [{"symbol": "k", "scale": "linear", "start": 0.1, "stop": 0.3, "numPoints": 3}],
        },
    )
    assert sweep_resp.status_code == 201
    assert sweep_resp.json()["totalPlannedRuns"] == 3
