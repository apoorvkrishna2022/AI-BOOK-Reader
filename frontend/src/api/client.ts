// Single Axios instance with JWT interceptor and envelope unwrapper.
// All API calls in the app go through this instance — never create axios instances elsewhere.

import axios, { type AxiosInstance, type AxiosResponse, type InternalAxiosRequestConfig } from 'axios';
import type { ApiResponse, ApiError } from '../types/api';

const BASE_URL = import.meta.env.VITE_API_BASE_URL as string;

if (!BASE_URL) {
  throw new Error('VITE_API_BASE_URL is not set. Check your .env file.');
}

export const apiClient: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor: inject JWT from localStorage into every request
apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = localStorage.getItem('auth_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Response interceptor: unwrap ApiResponse<T> envelope
// On success: true => return data
// On success: false => throw ApiError
// On 401 => clear token and redirect to /login
apiClient.interceptors.response.use(
  (response: AxiosResponse<ApiResponse<unknown>>) => {
    const body = response.data;

    if (body && typeof body === 'object' && 'success' in body) {
      if (body.success) {
        // Return unwrapped data so callers receive T directly
        return { ...response, data: body.data };
      } else {
        const err: ApiError = body.error ?? {
          code: 'UNKNOWN_ERROR',
          message: 'An unexpected error occurred.',
          details: null,
        };
        return Promise.reject(err);
      }
    }

    // Non-envelope response (e.g., file upload multipart) — pass through as-is
    return response;
  },
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('auth_token');
      // Navigate to login without causing a React rendering cycle
      window.location.href = '/login';
      return Promise.reject(error);
    }

    // Attempt to unwrap error envelope from backend if present
    const serverError = error.response?.data?.error;
    if (serverError) {
      return Promise.reject(serverError as ApiError);
    }

    const fallback: ApiError = {
      code: 'NETWORK_ERROR',
      message: error.message ?? 'Network error. Please check your connection.',
      details: null,
    };
    return Promise.reject(fallback);
  },
);

export default apiClient;
