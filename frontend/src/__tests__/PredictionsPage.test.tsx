import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { Component, Vehicle } from '../types/api';
import type { ComponentPredictionResult } from '../types/componentPredictions';

const mocks = vi.hoisted(() => ({
  usePersistedRulUncertainty: vi.fn(),
  usePersistedFailureProbability: vi.fn(),
  usePredictLstm: vi.fn(),
  useFailureProbability: vi.fn(),
  useExplainLstm: vi.fn(),
  useComponentPrediction: vi.fn(),
}));

vi.mock('../hooks/usePredictions', () => ({
  usePersistedRulUncertainty: mocks.usePersistedRulUncertainty,
  usePersistedFailureProbability: mocks.usePersistedFailureProbability,
  usePredictLstm: mocks.usePredictLstm,
  useFailureProbability: mocks.useFailureProbability,
  useExplainLstm: mocks.useExplainLstm,
}));
vi.mock('../hooks/useComponentPredictions', () => ({
  useComponentPrediction: mocks.useComponentPrediction,
}));
vi.mock('../hooks/useVehicles', () => ({
  useVehicles: () => ({ data: VEHICLES, isLoading: false, isError: false }),
}));
vi.mock('../hooks/useComponents', () => ({
  useComponents: () => ({ data: COMPONENTS, isLoading: false, isError: false }),
}));

import PredictionsPage from '../pages/PredictionsPage';

interface MutationMock {
  mutateAsync: ReturnType<typeof vi.fn>;
  reset: ReturnType<typeof vi.fn>;
  isPending: boolean;
  isError: boolean;
  error: Error | null;
}

let mutationMock: MutationMock;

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

const COMPONENTS: Component[] = [
  component(11, 1, 'Tire'),
  component(12, 1, 'Brake Pad'),
  component(13, 1, 'Engine Oil'),
  component(14, 1, 'Battery'),
  component(21, 2, 'Battery'),
];

const PREDICTION_RESULT: ComponentPredictionResult = {
  vehicle_id: 1,
  component_id: 11,
  component_type: 'Tire',
  status: 'ok',
  prediction_available: true,
  prediction_value: 1170,
  unit: 'km',
  interval: { level: 0.95, lower: 1050, upper: 1290, method: 'moving_block_residual_bootstrap_rul' },
  data_sufficiency: {},
  quality_flags: [],
  reasons: [],
  model: { name: 'tire_theil_sen_projection', version: 'tire-prediction-v2' },
  explanation: { summary: 'RUL estimated from tread wear.' },
  abnormal_flags: [],
  details: {},
  assumptions: [],
  data_provenance: 'persisted_vehicle_telemetry',
  uses_generated_training_data: false,
  synthetic_data_caveat: 'Synthetic CSV datasets are for testing only.',
};

function renderPage(initialEntry = '/predictions') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[initialEntry]}>
        <PredictionsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('PredictionsPage component routing', () => {
  beforeEach(() => {
    mutationMock = {
      mutateAsync: vi.fn(),
      reset: vi.fn(),
      isPending: false,
      isError: false,
      error: null,
    };
    const mutation = mutationMock;
    mocks.usePersistedRulUncertainty.mockReset().mockReturnValue({ data: undefined });
    mocks.usePersistedFailureProbability.mockReset().mockReturnValue({ data: undefined });
    mocks.usePredictLstm.mockReturnValue(mutation);
    mocks.useFailureProbability.mockReturnValue(mutation);
    mocks.useExplainLstm.mockReturnValue(mutation);
    mocks.useComponentPrediction.mockReturnValue(mutation);
  });

  it('selects the first vehicle and loads its components without query parameters', () => {
    renderPage();
    expect(screen.getByText('SN-11')).toBeInTheDocument();
    expect(screen.queryByText('SN-21')).not.toBeInTheDocument();
    expect(screen.getByText('Tire prediction')).toBeInTheDocument();
    expect(mocks.usePersistedRulUncertainty).toHaveBeenCalledWith(1, 11, false);
    expect(mocks.usePersistedFailureProbability).toHaveBeenCalledWith(1, 11, false);
  });

  it('respects explicit vehicle and component query parameters', () => {
    renderPage('/predictions?vehicle=2&component=21');
    expect(screen.getByText('SN-21')).toBeInTheDocument();
    expect(screen.queryByText('SN-11')).not.toBeInTheDocument();
    expect(screen.getByText('Battery prediction')).toBeInTheDocument();
    expect(mocks.usePersistedRulUncertainty).toHaveBeenCalledWith(2, 21, false);
  });

  it('switching vehicles updates components and clears stale prediction results', async () => {
    renderPage();
    mutationMock.mutateAsync.mockResolvedValue(PREDICTION_RESULT);

    fireEvent.click(screen.getByRole('button', { name: 'Run prediction' }));
    await waitFor(() => expect(screen.getByText(/1,170 km/)).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: /VF-2/ }));
    await waitFor(() => expect(screen.getByText('SN-21')).toBeInTheDocument());
    expect(screen.queryByText('SN-11')).not.toBeInTheDocument();
    expect(screen.getByText('Battery prediction')).toBeInTheDocument();
    expect(screen.queryByText(/1,170 km/)).not.toBeInTheDocument();
    expect(mocks.usePersistedRulUncertainty).toHaveBeenLastCalledWith(2, 21, false);
  });

  it('uses generic prediction panel and disables Brake persisted hooks for Tire', () => {
    renderPage('/predictions?vehicle=1&component=11');
    expect(screen.getByText('Tire prediction')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Run prediction' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Run LSTM/ })).not.toBeInTheDocument();
    expect(mocks.usePersistedRulUncertainty).toHaveBeenCalledWith(1, 11, false);
    expect(mocks.usePersistedFailureProbability).toHaveBeenCalledWith(1, 11, false);
  });

  it('keeps Brake Pad controls and enables persisted Brake hooks for Brake Pad', () => {
    renderPage('/predictions?vehicle=1&component=12');
    expect(screen.getByText('Prediction controls')).toBeInTheDocument();
    expect(screen.queryByText('Brake Pad prediction')).not.toBeInTheDocument();
    expect(mocks.usePersistedRulUncertainty).toHaveBeenCalledWith(1, 12, true);
    expect(mocks.usePersistedFailureProbability).toHaveBeenCalledWith(1, 12, true);
  });

  it('routes Engine Oil and Battery to generic panel', () => {
    const { unmount } = renderPage('/predictions?vehicle=1&component=13');
    expect(screen.getByText('Engine Oil prediction')).toBeInTheDocument();
    unmount();
    renderPage('/predictions?vehicle=1&component=14');
    expect(screen.getByText('Battery prediction')).toBeInTheDocument();
  });
});
