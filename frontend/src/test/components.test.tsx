import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MotionConfig } from "motion/react";
import { MetricCard } from "../components/MetricCard";
import { StatusBadge } from "../components/StatusBadge";
import { Layout } from "../components/Layout";
import { SupplyChain } from "../pages/SupplyChain";
import { EmergencyRequests } from "../pages/EmergencyRequests";
import type { EmergencyRequest, InventoryItem, Supplier, Warehouse } from "../types";

const MOCK_SUPPLIERS: Supplier[] = [
  {
    id: 1,
    code: "SUP-01",
    name: "Telangana Civil Supplies Corp",
    contact_name: "Raghavendra Rao",
    phone: "+91-40-2332-1100",
    location_name: "Balanagar, Hyderabad",
    latitude: 17.486,
    longitude: 78.44,
    supply_categories: ["drinking_water", "food_packets"],
    reliability_score: 0.97,
    status: "ACTIVE",
  },
];

const MOCK_INVENTORY: InventoryItem[] = [
  {
    id: 10,
    warehouse_id: 1,
    warehouse_code: "W-01",
    warehouse_name: "Balanagar Central Relief Depot",
    supply_category: "drinking_water",
    item_name: "Potable Water Jerrycans (20L)",
    unit: "cases",
    total_quantity: 2400,
    reserved_quantity: 450,
    available_quantity: 1950,
    min_threshold: 300,
    is_low_stock: false,
    updated_at: "2026-12-10T06:00:00Z",
  },
];

const MOCK_WAREHOUSES: Warehouse[] = [
  {
    id: 1,
    code: "W-01",
    supplier_id: 1,
    name: "Balanagar Central Relief Depot",
    location_name: "Balanagar, Hyderabad",
    latitude: 17.484,
    longitude: 78.442,
    status: "OPERATIONAL",
    inventory_items: MOCK_INVENTORY,
  },
];

const MOCK_REQUESTS: EmergencyRequest[] = [
  {
    id: 1,
    request_code: "REQ-001",
    incident_id: 1,
    zone_id: 1,
    location_name: "Chaderghat Musi Relief Camp",
    latitude: 17.3735,
    longitude: 78.4975,
    supply_category: "drinking_water",
    quantity_requested: 450,
    quantity_allocated: 0,
    population_affected: 4600,
    urgency: "CRITICAL",
    priority_score: 94.2,
    priority_reasoning: "Inside Chaderghat flood basin",
    status: "PENDING",
    is_simulated: true,
    created_at: "2026-12-10T06:00:00Z",
    updated_at: "2026-12-10T06:00:00Z",
    assigned_warehouse: "W-01",
    assigned_vehicle: "V-01",
  },
];

describe("RELIEFGRID UI Components", () => {
  it("renders MetricCard and StatusBadge cleanly", () => {
    render(
      <MotionConfig reducedMotion="user">
        <MetricCard label="Available Stock" value="19,720" sublabel="450 reserved" accent="sky" />
        <StatusBadge value="LLM_GEMINI" />
      </MotionConfig>
    );
    expect(screen.getByText("Available Stock")).toBeInTheDocument();
    expect(screen.getByText("19,720")).toBeInTheDocument();
    expect(screen.getByText("LLM GEMINI")).toBeInTheDocument();
  });

  it("supports inline exact stock editing in SupplyChain", () => {
    const onAdjust = vi.fn();
    const onSetTotal = vi.fn();

    render(
      <SupplyChain
        suppliers={MOCK_SUPPLIERS}
        warehouses={MOCK_WAREHOUSES}
        inventory={MOCK_INVENTORY}
        onAdjustInventory={onAdjust}
        onSetInventoryTotal={onSetTotal}
      />
    );

    fireEvent.click(screen.getByTitle("Edit exact total stock"));
    const input = screen.getByLabelText("Set total quantity for Potable Water Jerrycans (20L)");
    fireEvent.change(input, { target: { value: "3000" } });
    fireEvent.click(screen.getByLabelText("Save stock quantity for Potable Water Jerrycans (20L)"));

    expect(onSetTotal).toHaveBeenCalledWith(10, 3000);
  });

  it("supports inline editing in EmergencyRequests with accessible labels", async () => {
    const onCreate = vi.fn(async () => {});
    const onUpdate = vi.fn(async () => {});
    const onReprioritise = vi.fn();

    render(
      <MotionConfig reducedMotion="user">
        <EmergencyRequests
          requests={MOCK_REQUESTS}
          onCreateRequest={onCreate}
          onUpdateRequest={onUpdate}
          onReprioritise={onReprioritise}
          busyAction={null}
        />
      </MotionConfig>
    );

    fireEvent.click(screen.getByTitle("Edit request"));
    const qtyInput = screen.getByLabelText("Edit quantity for REQ-001");
    fireEvent.change(qtyInput, { target: { value: "600" } });
    fireEvent.click(screen.getByLabelText("Save changes for REQ-001"));

    await waitFor(() => {
      expect(onUpdate).toHaveBeenCalledWith(1, {
        urgency: "CRITICAL",
        quantity_requested: 600,
        population_affected: 4600,
      });
    });
  });

  it("renders Layout navigation with aria-current and live error alerts", () => {
    render(
      <MotionConfig reducedMotion="user">
        <Layout
          activeScreen="command"
          onSelectScreen={vi.fn()}
          stats={null}
          wsConnected={true}
          busyAction={null}
          bannerMessage={{ text: "Test alert message", tone: "error" }}
          onStartSim={vi.fn()}
          onPauseSim={vi.fn()}
          onResumeSim={vi.fn()}
          onStepSim={vi.fn()}
          onSimulateDisruption={vi.fn()}
          onResetSim={vi.fn()}
          onApproveAll={vi.fn()}
        >
          <div>Child Content</div>
        </Layout>
      </MotionConfig>
    );

    expect(screen.getByRole("button", { name: /Command Centre/i })).toHaveAttribute(
      "aria-current",
      "page"
    );
    expect(screen.getByRole("link", { name: /Skip to main content/i })).toHaveAttribute(
      "href",
      "#main-content"
    );
    expect(screen.getByRole("alert")).toHaveTextContent("Test alert message");
  });
});
