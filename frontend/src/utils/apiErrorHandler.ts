import { AxiosError } from 'axios';

/**
 * Standardised API error structure for all frontend API calls
 */
export interface ApiErrorInfo {
  statusCode: number;
  message: string;
  isRateLimit: boolean;
  rawError: AxiosError;
}

/**
 * Parse raw axios error into standardised error object
 * Supports backend custom message, 429 rate limit, common http status code
 * @param error raw error caught from axios request
 * @returns parsed standard ApiErrorInfo
 */
export function parseApiError(error: unknown): ApiErrorInfo {
  const err = error as AxiosError;

  let message = 'Unexpected error, please try again later';
  let isRateLimit = false;
  let statusCode = 500;

  if (err.isAxiosError) {
    statusCode = err.response?.status ?? 500;
    const backendMessage = (err.response?.data as { message?: string; error?: string })?.message
      || (err.response?.data as { message?: string; error?: string })?.error;

    if (backendMessage) {
      message = backendMessage;
    } else {
      switch (statusCode) {
        case 401:
          message = 'Authentication failed, please log in again';
          break;
        case 403:
          message = 'You do not have permission to perform this action';
          break;
        case 404:
          message = 'The requested resource cannot be found';
          break;
        case 429:
          message = 'Too many requests, please wait before retrying';
          isRateLimit = true;
          break;
        case 500:
          message = 'Server internal error';
          break;
        default:
          message = 'Unexpected API error';
      }
    }
  } else {
    message = 'Network error, please check your internet connection';
  }

  return {
    statusCode,
    message,
    isRateLimit,
    rawError: err,
  };
}

/**
 * Central handler: parse error + log error for debugging
 * Toast notification can be added after unblock
 * @param error raw axios error
 */
export function handleApiError(error: unknown): ApiErrorInfo {
  const parsedError = parseApiError(error);
  console.error('[API Central Error Handler]', parsedError);
  return parsedError;
}
