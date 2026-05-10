// Helpers for working with the ApiResponse envelope.
// The axios interceptor in client.ts already unwraps the envelope,
// so these utilities are for edge cases (e.g., raw fetch calls in tests).

import type { ApiResponse, ApiError } from '../types/api';

export function unwrapData<T>(response: ApiResponse<T>): T {
  if (!response.success || response.data === null) {
    const err: ApiError = response.error ?? {
      code: 'UNKNOWN_ERROR',
      message: 'Unexpected empty data in a successful API response.',
      details: null,
    };
    throw err;
  }
  return response.data;
}

export function isApiError(value: unknown): value is ApiError {
  return (
    typeof value === 'object' &&
    value !== null &&
    'code' in value &&
    'message' in value
  );
}

export function extractErrorMessage(error: unknown, fallback = 'An unexpected error occurred.'): string {
  if (isApiError(error)) {
    return error.message;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return fallback;
}
