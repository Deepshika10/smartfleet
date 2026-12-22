import { renderHook, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactNode } from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const fetchSensorReadingsMock = vi.hoisted(() => vi.fn());

vi.mock('../api/sensorReadings', () => ({
  fetchSensorReadings: fetchSensorReadingsMock,
}));

import { useSensorReadings } from '../hooks/useSensorReadings';

function createWrapper() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return function Wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
  };
}

describe('useSensorReadings', () => {
  beforeEach(() => {
    fetchSensorReadingsMock.mockReset();
    fetchSensorReadingsMock.mockResolvedValue([]);
  });

  it('does not query with incomplete IDs', async () => {
    const { rerender } = renderHook(
      ({ vehicleId, componentId }) => useSensorReadings(vehicleId, componentId, 50),
      {
        wrapper: createWrapper(),
        initialProps: {
          vehicleId: null as number | null,
          componentId: null as number | null,
        },
      },
    );

    rerender({ vehicleId: 1, componentId: null });
    rerender({ vehicleId: null, componentId: 2 });
    rerender({ vehicleId: null, componentId: null });

    // Let any pending effects/query scheduling flush before asserting none ran.
    await waitFor(() => expect(fetchSensorReadingsMock).not.toHaveBeenCalled());
  });

  it('queries only after both IDs are present', async () => {
    const { rerender } = renderHook(
      ({ vehicleId, componentId }) => useSensorReadings(vehicleId, componentId, 50),
      {
        wrapper: createWrapper(),
        initialProps: {
          vehicleId: 1 as number | null,
          componentId: null as number | null,
        },
      },
    );

    expect(fetchSensorReadingsMock).not.toHaveBeenCalled();

    rerender({ vehicleId: 1, componentId: 12 });

    await waitFor(() =>
      expect(fetchSensorReadingsMock).toHaveBeenCalledWith({
        vehicleId: 1,
        componentId: 12,
        limit: 50,
      }),
    );
    expect(fetchSensorReadingsMock).toHaveBeenCalledTimes(1);
  });
});
