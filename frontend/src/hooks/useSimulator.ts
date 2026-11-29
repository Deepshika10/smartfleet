import { useCallback, useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';

import { runSimulatorTick } from '../api/simulator';
import type { SimulatorEvent, SimulatorState, SimulatorTickResult } from '../types/simulator';

export interface UseSimulatorOptions {
  vehicleId: number | null;
  componentId: number | null;
  profile: string;
  scenario: string;
  intervalMs: number;
  maxTicks: number;
  seed: number;
}

export function useSimulator(options: UseSimulatorOptions) {
  const queryClient = useQueryClient();

  const [state, setState] = useState<SimulatorState>('IDLE');
  const [sessionTicks, setSessionTicks] = useState(0);
  const [lastTick, setLastTick] = useState<SimulatorTickResult | null>(null);
  const [sessionReadings, setSessionReadings] = useState<SimulatorTickResult[]>([]);
  const [sessionEvents, setSessionEvents] = useState<SimulatorEvent[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [startedAt, setStartedAt] = useState<number | null>(null);

  const runningRef = useRef(false);
  const pausedRef = useRef(false);
  const inFlightRef = useRef(false);
  const timeoutRef = useRef<number | null>(null);
  const sessionIdRef = useRef(0);
  const ticksRef = useRef(0);
  const optionsRef = useRef(options);

  useEffect(() => {
    optionsRef.current = options;
  }, [options]);

  const clearTimer = useCallback(() => {
    if (timeoutRef.current !== null) {
      window.clearTimeout(timeoutRef.current);
      timeoutRef.current = null;
    }
  }, []);

  const tick = useCallback(async (sessionId: number) => {
    const opts = optionsRef.current;
    if (sessionId !== sessionIdRef.current) return;
    if (!runningRef.current || pausedRef.current) return;
    if (inFlightRef.current) return;
    if (opts.vehicleId === null || opts.componentId === null) {
      setError('Select a vehicle and component before starting.');
      setState('ERROR');
      runningRef.current = false;
      return;
    }

    inFlightRef.current = true;
    try {
      const result = await runSimulatorTick({
        vehicleId: opts.vehicleId,
        componentId: opts.componentId,
        profile: opts.profile,
        scenario: opts.scenario,
        seed: opts.seed,
      });

      if (sessionId !== sessionIdRef.current) return;

      setLastTick(result);
      setSessionReadings((prev) => [result, ...prev].slice(0, 50));
      ticksRef.current += 1;
      setSessionTicks(ticksRef.current);
      setStartedAt((prev) => prev ?? Date.now());
      setError(null);
      setSessionEvents((prev) => [{
        id: `${Date.now()}-${ticksRef.current}`,
        timestamp: new Date().toISOString(),
        type: 'tick_success' as const,
        message: `Reading ${result.reading_id}: thickness ${result.thickness.toFixed(2)} mm, temp ${result.temperature.toFixed(1)} °C`,
      }, ...prev].slice(0, 50));

      queryClient.invalidateQueries({
        queryKey: ['sensorReadings', opts.vehicleId, opts.componentId],
      });

      if (runningRef.current && !pausedRef.current) {
        if (opts.maxTicks > 0 && ticksRef.current >= opts.maxTicks) {
          runningRef.current = false;
          pausedRef.current = false;
          setState('STOPPED');
        } else {
          timeoutRef.current = window.setTimeout(() => {
            void tick(sessionId);
          }, Math.max(250, opts.intervalMs));
        }
      }
    } catch (err) {
      if (sessionId !== sessionIdRef.current) return;
      setError(err instanceof Error ? err.message : 'Simulation tick failed');
      setSessionEvents((prev) => [{
        id: `${Date.now()}-error`,
        timestamp: new Date().toISOString(),
        type: 'tick_error' as const,
        message: err instanceof Error ? err.message : 'Simulation tick failed',
      }, ...prev].slice(0, 50));
      setState('ERROR');
      runningRef.current = false;
      pausedRef.current = false;
      clearTimer();
    } finally {
      inFlightRef.current = false;
    }
  }, [clearTimer, queryClient]);

  const start = useCallback(() => {
    const opts = optionsRef.current;
    if (runningRef.current || pausedRef.current) return;
    if (opts.vehicleId === null || opts.componentId === null) {
      setError('Select a vehicle and component before starting.');
      setState('ERROR');
      return;
    }
    if (!opts.profile) {
      setError('Selected vehicle does not have a simulator profile.');
      setState('ERROR');
      return;
    }

    sessionIdRef.current += 1;
    const sessionId = sessionIdRef.current;
    clearTimer();
    inFlightRef.current = false;
    runningRef.current = true;
    pausedRef.current = false;
    ticksRef.current = 0;
    setSessionTicks(0);
    setSessionReadings([]);
    setSessionEvents([]);
    setLastTick(null);
    setError(null);
    setStartedAt(Date.now());
    setState('RUNNING');
    setSessionEvents((prev) => [{
      id: `${Date.now()}-started`,
      timestamp: new Date().toISOString(),
      type: 'started' as const,
      message: 'Simulation started',
    }, ...prev].slice(0, 50));

    void tick(sessionId);
  }, [clearTimer, tick]);

  const pause = useCallback(() => {
    if (!runningRef.current) return;
    runningRef.current = false;
    pausedRef.current = true;
    clearTimer();
    setSessionEvents((prev) => [{
      id: `${Date.now()}-paused`,
      timestamp: new Date().toISOString(),
      type: 'paused' as const,
      message: 'Simulation paused',
    }, ...prev].slice(0, 50));
    setState('PAUSED');
  }, [clearTimer]);

  const resume = useCallback(() => {
    if (!pausedRef.current) return;
    const sessionId = sessionIdRef.current;
    pausedRef.current = false;
    runningRef.current = true;
    setState('RUNNING');
    setError(null);
    setSessionEvents((prev) => [{
      id: `${Date.now()}-resumed`,
      timestamp: new Date().toISOString(),
      type: 'resumed' as const,
      message: 'Simulation resumed',
    }, ...prev].slice(0, 50));
    void tick(sessionId);
  }, [tick]);

  const stop = useCallback(() => {
    runningRef.current = false;
    pausedRef.current = false;
    clearTimer();
    setSessionEvents((prev) => [{
      id: `${Date.now()}-stopped`,
      timestamp: new Date().toISOString(),
      type: 'stopped' as const,
      message: 'Simulation stopped',
    }, ...prev].slice(0, 50));
    setState('STOPPED');
  }, [clearTimer]);

  const reset = useCallback(() => {
    clearTimer();
    runningRef.current = false;
    pausedRef.current = false;
    inFlightRef.current = false;
    sessionIdRef.current += 1;
    ticksRef.current = 0;
    setSessionTicks(0);
    setSessionReadings([]);
    setSessionEvents([]);
    setLastTick(null);
    setError(null);
    setStartedAt(null);
    setState('IDLE');
    const opts = optionsRef.current;
    if (opts.vehicleId !== null && opts.componentId !== null) {
      queryClient.invalidateQueries({
        queryKey: ['sensorReadings', opts.vehicleId, opts.componentId],
      });
    }
  }, [clearTimer, queryClient]);

  useEffect(() => {
    return () => {
      clearTimer();
      runningRef.current = false;
      pausedRef.current = false;
      inFlightRef.current = false;
    };
  }, [clearTimer]);

  const isBusy = state === 'RUNNING' || state === 'PAUSED';

  return {
    state,
    error,
    sessionTicks,
    lastTick,
    sessionReadings,
    sessionEvents,
    startedAt,
    isBusy,
    start,
    pause,
    resume,
    stop,
    reset,
  };
}