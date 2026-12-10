def test_end_to_end_hackathon_workflow_api(client):
    # 1. Health & baseline stats
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    # 2. Start Flood Emergency Simulation
    start_res = client.post("/api/simulation/start", json={"auto_approve": False})
    assert start_res.status_code == 200
    start_data = start_res.json()
    assert start_data["status"] == "STARTED"
    assert len(start_data["details"]["created_deliveries"]) == 4

    # 3. Verify dashboard stats reflect real DB state
    stats = client.get("/api/dashboard/stats").json()
    assert stats["active_emergencies"] == 1
    assert stats["affected_locations"] == 3
    assert stats["pending_approval_deliveries"] == 4

    # 4. Approve all dispatches (Human Approval Gate)
    approve_res = client.post(
        "/api/deliveries/approve-all",
        json={"decision": "APPROVE", "approved_by": "Hackathon Lead"},
    )
    assert approve_res.status_code == 200
    assert len(approve_res.json()) == 4

    # 5. Step GPS movement
    step1 = client.post("/api/simulation/step")
    assert step1.status_code == 200
    assert step1.json()["details"]["moved"] == 4

    # 6. Simulate Road Disruption -> Dynamic Replanning
    dis_res = client.post("/api/simulation/disruption", json={})
    assert dis_res.status_code == 200
    dis_data = dis_res.json()
    assert dis_data["status"] == "DISRUPTION_REPLANNED"
    rerouted = dis_data["details"]["replan_workflow"]["rerouted_deliveries"]
    assert len(rerouted) >= 1

    # 7. Step simulation until all deliveries complete
    for _ in range(25):
        client.post("/api/simulation/step")

    final_stats = client.get("/api/dashboard/stats").json()
    assert final_stats["completed_deliveries"] == 4
    assert final_stats["active_deliveries"] == 0

    # 8. Verify agent executions persisted (6 in INITIAL_RESPONSE + 5 in DYNAMIC_REPLANNING)
    executions = client.get("/api/agents/executions").json()
    assert len(executions) >= 11
    replan_agents = {e["agent_name"] for e in executions if e["workflow_type"] == "DYNAMIC_REPLANNING"}
    assert replan_agents == {
        "disaster_intelligence",
        "route_optimisation",
        "supply_chain",
        "fleet_intelligence",
        "emergency_orchestrator",
    }

    # 9. Reset simulation cleanly
    reset_res = client.post("/api/simulation/reset")
    assert reset_res.status_code == 200
    post_reset = client.get("/api/dashboard/stats").json()
    assert post_reset["active_emergencies"] == 0
    assert post_reset["completed_deliveries"] == 0
