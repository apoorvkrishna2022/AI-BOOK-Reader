export interface ApiError {
  code: string;
  message: string;
  details: unknown | null;
}

export interface ApiResponse<T> {
  success: boolean;
  data: T | null;
  error: ApiError | null;
}
