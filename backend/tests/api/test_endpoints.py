import asyncio
import uuid

import pytest


@pytest.mark.asyncio
async def test_full_api_lifecycle_and_module01_contract(client):
    # 1. Health endpoint
    health = await client.get("/api/v1/health")
    assert health.status_code == 200
    body = health.json()
    assert body["databaseConnected"] is True
    assert body["orchestrationReady"] is True

    # 2. Register & obtain Bearer token
    unique_email = f"test.{uuid.uuid4().hex[:8]}@genesis.edu"
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "fullName": "Dr. Test Researcher",
            "email": unique_email,
            "institution": "GENESIS COE",
            "password": "StrongPassword1",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["accessToken"]
    headers = {"Authorization": f"Bearer {token}"}

    # 3. List registered agents
    agents_res = await client.get("/api/v1/agents", headers=headers)
    assert agents_res.status_code == 200
    assert len(agents_res.json()) == 12

    # 4. Create research project
    proj_res = await client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "title": "Solid-State Electrolyte Screening",
            "researchQuestion": "Which doped garnet oxides maximize Li-ion conductivity?",
            "domain": "Materials Science",
            "objectives": ["Survey LLZO literature", "Identify doping gaps"],
            "description": "End-to-end API orchestration verification project.",
            "startImmediately": False,
        },
    )
    assert proj_res.status_code == 201
    project_id = proj_res.json()["id"]

    # 5. Start workflow (returns 202 Accepted)
    start_res = await client.post(
        f"/api/v1/projects/{project_id}/workflow/start",
        headers=headers,
        json={"idempotencyKey": f"idem-{project_id}"},
    )
    assert start_res.status_code == 202
    workflow_id = start_res.json()["workflowId"]

    # Duplicate submission with same idempotencyKey returns same workflowId
    dup_res = await client.post(
        f"/api/v1/projects/{project_id}/workflow/start",
        headers=headers,
        json={"idempotencyKey": f"idem-{project_id}"},
    )
    assert dup_res.status_code == 202
    assert dup_res.json()["workflowId"] == workflow_id

    # Allow background graph execution to reach human review checkpoint
    await asyncio.sleep(0.8)

    wf_res = await client.get(f"/api/v1/workflows/{workflow_id}", headers=headers)
    assert wf_res.status_code == 200
    assert wf_res.json()["status"] == "paused"

    # 6. Module 01-compatible agent workflow graph endpoint
    ag_wf = await client.get(
        f"/api/v1/projects/{project_id}/agents/workflow", headers=headers
    )
    assert ag_wf.status_code == 200
    assert len(ag_wf.json()["nodes"]) == 7

    # 7. Submit human approval & verify completion
    approval_res = await client.post(
        f"/api/v1/approvals/{workflow_id}/decision",
        headers=headers,
        json={"decision": "approve", "notes": "Proceed with report synthesis"},
    )
    assert approval_res.status_code == 200
    assert approval_res.json()["status"] == "completed"
