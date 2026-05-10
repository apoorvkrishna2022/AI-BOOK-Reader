import { describe, it, expect } from 'vitest';
import { unwrapData, isApiError, extractErrorMessage } from '../../lib/envelope';
import type { ApiResponse } from '../../types/api';

describe('envelope utilities', () => {
  describe('unwrapData', () => {
    it('returns data when success is true', () => {
      const response: ApiResponse<string> = { success: true, data: 'hello', error: null };
      expect(unwrapData(response)).toBe('hello');
    });

    it('throws ApiError when success is false', () => {
      const response: ApiResponse<string> = {
        success: false,
        data: null,
        error: { code: 'NOT_FOUND', message: 'Not found', details: null },
      };
      expect(() => unwrapData(response)).toThrow();
    });

    it('throws when data is null on success', () => {
      const response: ApiResponse<string> = { success: true, data: null, error: null };
      expect(() => unwrapData(response)).toThrow();
    });
  });

  describe('isApiError', () => {
    it('returns true for valid ApiError shape', () => {
      expect(isApiError({ code: 'X', message: 'y', details: null })).toBe(true);
    });

    it('returns false for plain Error', () => {
      expect(isApiError(new Error('oops'))).toBe(false);
    });

    it('returns false for null', () => {
      expect(isApiError(null)).toBe(false);
    });

    it('returns false for primitive', () => {
      expect(isApiError('error string')).toBe(false);
    });
  });

  describe('extractErrorMessage', () => {
    it('extracts message from ApiError', () => {
      const err = { code: 'E', message: 'api error msg', details: null };
      expect(extractErrorMessage(err)).toBe('api error msg');
    });

    it('extracts message from Error', () => {
      expect(extractErrorMessage(new Error('native error'))).toBe('native error');
    });

    it('returns fallback for unknown error', () => {
      expect(extractErrorMessage(42, 'fallback')).toBe('fallback');
    });
  });
});
