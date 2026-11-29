import { describe, expect, it } from 'vitest';

import { normalizeApiError } from '../api/client';

describe('normalizeApiError', () => {
  it('formats FastAPI validation arrays', () => {
    const err = {
      isAxiosError: true,
      response: { status: 422, data: { detail: [{ loc: ['body', 'reason'], msg: 'field required', type: 'missing' }] } },
    };
    expect(normalizeApiError(err).message).toContain('body.reason: field required');
  });

  it('uses string detail', () => {
    const err = { isAxiosError: true, response: { status: 404, data: { detail: 'not found' } } };
    expect(normalizeApiError(err).message).toBe('not found');
  });

  it('handles network errors', () => {
    const err = { isAxiosError: true, code: 'ERR_NETWORK', message: 'Network Error' };
    expect(normalizeApiError(err).message).toBe('Unable to reach the SmartFleet backend. Check that it is running.');
  });

  it('handles timeouts', () => {
    const err = { isAxiosError: true, code: 'ECONNABORTED', message: 'timeout' };
    expect(normalizeApiError(err).message).toBe('Request timed out. Please try again.');
  });

  it('falls back for unknown errors', () => {
    expect(normalizeApiError(new Error('boom')).message).toBe('boom');
    expect(normalizeApiError('x').message).toBe('Unexpected error');
  });
});