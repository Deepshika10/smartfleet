import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { Component, Vehicle } from '../types/api';
import type { SimulatorTickResult } from '../types/simulator';

const mocks = vi.hoisted(() => ({
  useSensorReadings: vi.fn(),
  useDigitalTwin: vi.fn(),
  useRefreshDigitalTwin: vi.fn(),
  useSimulator: vi.fn(),
  fetchSimulatorConfig: vi.fn(),
}));

vi.mock('../hooks/useSensorReadings', () => ({
  useSensorReadings: mocks.useSensorReadings,
}));
vi.mock('../hooks/useDigitalTwin', () => ({
  useDigitalTwin: mocks.useDigitalTwin,
  useRefreshDigitalTwin: mocks.useRefreshDigitalTwin,
}));
vi.mock('../hooks/useSimulator', () => ({
  useSimulator: mocks.useSimulator,
}));
vi.mock('../api/simulator', () => ({
  fetchSimulatorConfig: mocks.fetchSimulatorConfig,
}));
vi.mock('../hooks/useVehicles', () => ({
  useVehicles: () => ({
    data: VEHICLES,
    isLoading: false,
    isError: false,
  }),
}));
vi.mock('../hooks/useComponents', () => ({
  useComponents: () => ({
    data: COMPONENTS,
    isLoading: false,
    isError: false,
  }),
}));

import SimulatorPage from '../pages/SimulatorPage';

const VEHICLES: Vehicle[] = [
  { id: 1, vehicle_id: 'VF-1', vehicle_model: 'Model A', manufacture_year: 2022, mileage: 1000, created_at: '', updated_at: '' },
  { id: 2, vehicle_id: 'VF-2', vehicle_model: 'Model B', manufacture_year: 2023, mileage: 2000, created_at: '', updated_at: '' },
];

function component(id: number, vehicleId: number, componentType: string): Component {
  return {
    id,
    vehicle_id: vehicleId,
    component_type: componentType,
    component_serial_number: `SN-${id}`,
    current_status: 'active',
    installation_date: '2026-01-01',
    created_at: '2026-01-01T00:00:00Z',
  };
}

// Deliberately non-brake first to prove Brake Pad-first selection.
const COMPONENTS: Component[] = [
  component(11, 1, 'Tire'),
  component(12, 1, 'Brake Pad'),
  component(13, 1, 'Engine Oil'),
  component(14, 1, 'Battery'),
  component(21, 2, 'Battery'),
  component(22, 2, 'Tire'),
  component(23, 2, 'Engine Oil'),
  component(24, 2, 'Brake Pad'),
];

const LAST_TICK: SimulatorTickResult = {
  reading_id: 901,
  vehicle_id: 1,
  component_id: 12,
  temperature: 90.1,
  thickness: 3.21,
  braking_frequency: 4,
  mileage: 1234,
  timestamp: '2026-12-15T10:00:00Z',
  reading_count: 10,
  has_enough_for_lstm: false,
  profile: 'moderate',
  scenario: 'normal',
};

const CONFIG = {
  vehicles: [
    { vehicle_id: 'VF-1', profile: 'moderate', start_thickness_mm: 10, start_mileage_km: 0, component_type: null, component_id: null },
    { vehicle_id: 'VF-2', profile: 'heavy', start_thickness_mm: 10, start_mileage_km: 0, component_type: null, component_id: null },
  ],
  components: [],
  profiles: ['moderate', 'heavy'],
  scenarios: ['normal', 'accelerated'],
};

function renderPage() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <SimulatorPage />
    </QueryClientProvider>,
  );
}

describe('SimulatorPage component selection', () => {
  beforeEach(() => {
    mocks.useSensorReadings.mockReset().mockReturnValue({
      data: [],
      isLoading: false,
      isError: false,
      refetch: vi.fn(),
    });
    mocks.useDigitalTwin.mockReset().mockReturnValue({
      data: { status: 'Healthy' },
      isLoading: false,
      isError: false,
      refetch: vi.fn(),
    });
    mocks.useRefreshDigitalTwin.mockReset().mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
      isError: false,
      isSuccess: false,
    });
    mocks.useSimulator.mockReset().mockReturnValue({
      state: 'STOPPED',
      error: null,
      sessionTicks: 1,
      lastTick: LAST_TICK,
      sessionReadings: [LAST_TICK],
      sessionEvents: [],
      startedAt: null,
      isBusy: false,
      start: vi.fn(),
      pause: vi.fn(),
      resume: vi.fn(),
      stop: vi.fn(),
      reset: vi.fn(),
    });
    mocks.fetchSimulatorConfig.mockReset().mockResolvedValue(CONFIG);
  });

  it('defaults to Brake Pad on initial load and never queries incomplete or mismatched IDs', async () => {
    const { container } = renderPage();

    await waitFor(() => {
      expect(mocks.useSensorReadings).toHaveBeenCalledWith(1, 12, 50);
    });

    const selects = container.querySelectorAll('select');
    expect((selects[1] as HTMLSelectElement).value).toBe('12');

    const vehicleById = new Map(VEHICLES.map((v) => [v.id, v]));
    for (const call of mocks.useSensorReadings.mock.calls) {
      const [vehicleId, componentId] = call;
      if (vehicleId === null || componentId === null) {
        expect(vehicleId).toBeNull();
        expect(componentId).toBeNull();
      } else {
        expect(vehicleById.has(vehicleId)).toBe(true);
        expect(
          COMPONENTS.some(
            (c) => c.id === componentId && c.vehicle_id === vehicleId,
          ),
        ).toBe(true);
      }
    }
  });

  it('selects Brake Pad first after switching vehicles and invalidates old component immediately', async () => {
    const { container } = renderPage();
    await waitFor(() =>
      expect(mocks.useSensorReadings).toHaveBeenCalledWith(1, 12, 50),
    );

    const selects = container.querySelectorAll('select');
    const [vehicleSelect, componentSelect] = [selects[0], selects[1]];

    fireEvent.change(vehicleSelect, { target: { value: '2' } });

    await waitFor(() => {
      expect(mocks.useSensorReadings).toHaveBeenCalledWith(2, 24, 50);
    });
    expect((componentSelect as HTMLSelectElement).value).toBe('24');

    // The old vehicle's component ID (12) must never be paired with vehicle 2.
    expect(mocks.useSensorReadings).not.toHaveBeenCalledWith(2, 12, 50);
    expect(mocks.useSensorReadings).not.toHaveBeenCalledWith(1, 24, 50);
    for (const call of mocks.useSensorReadings.mock.calls) {
      const [vehicleId, componentId] = call;
      if (vehicleId !== null || componentId !== null) {
        expect(
          COMPONENTS.some(
            (c) => c.id === componentId && c.vehicle_id === vehicleId,
          ),
        ).toBe(true);
      }
    }
  });

  it('does not show a stale lastTick after changing components or vehicles', async () => {
    const { container } = renderPage();

    // Initial selection is Brake Pad #12, which matches LAST_TICK.
    await waitFor(() => {
      expect(screen.getByText('3.21 mm')).toBeInTheDocument();
    });

    const selects = container.querySelectorAll('select');
    const [vehicleSelect, componentSelect] = [selects[0], selects[1]];

    // Switch to Engine Oil #13 on the same vehicle: tick belongs to #12.
    fireEvent.change(componentSelect, { target: { value: '13' } });
    await waitFor(() => {
      expect(mocks.useSensorReadings).toHaveBeenCalledWith(1, 13, 50);
    });
    expect(screen.queryByText('3.21 mm')).not.toBeInTheDocument();
    expect(screen.getByText('No telemetry yet')).toBeInTheDocument();

    // Switch back to Brake Pad #12, then to vehicle 2: old tick must not appear.
    fireEvent.change(componentSelect, { target: { value: '12' } });
    await waitFor(() => {
      expect(mocks.useSensorReadings).toHaveBeenCalledWith(1, 12, 50);
    });
    fireEvent.change(vehicleSelect, { target: { value: '2' } });
    await waitFor(() => {
      expect(mocks.useSensorReadings).toHaveBeenCalledWith(2, 24, 50);
    });
    expect(screen.queryByText('3.21 mm')).not.toBeInTheDocument();
    expect(screen.getByText('No telemetry yet')).toBeInTheDocument();
  });
});
