import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { fetchLatestCostForecast, runCostForecast } from '../api/costForecast';

export function useLatestCostForecast(scenario?: string, horizon?: number) {
  return useQuery({
    queryKey: ['costForecast', 'latest', scenario ?? 'any', horizon ?? 'all'],
    queryFn: () => fetchLatestCostForecast(scenario, horizon),
    staleTime: 30_000,
  });
}

export function useRunCostForecast() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ scenario, horizons, staleSeconds, graceSeconds }: { scenario: string; horizons: number[]; staleSeconds?: number; graceSeconds?: number }) =>
      runCostForecast(scenario, horizons, staleSeconds, graceSeconds),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['costForecast'] });
    },
  });
}