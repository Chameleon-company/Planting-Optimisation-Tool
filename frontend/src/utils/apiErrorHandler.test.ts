import { parseApiError } from './apiErrorHandler';
import { AxiosError } from 'axios';

describe('parseApiError utility', () => {
  it('can correctly identify 429 rate limit error', () => {
    const mockError = {
      isAxiosError: true,
      response: {
        status: 429,
        data: { message: 'Rate limit reached' }
      }
    } as AxiosError;

    const result = parseApiError(mockError);
    expect(result.isRateLimit).toBe(true);
    expect(result.statusCode).toBe(429);
    expect(result.message).toBe('Rate limit reached');
  });

  it('reads custom message returned from backend', () => {
    const mockError = {
      isAxiosError: true,
      response: {
        status: 400,
        data: { message: 'Invalid input value' }
      }
    } as AxiosError;
    const result = parseApiError(mockError);
    expect(result.message).toBe('Invalid input value');
  });

  it('returns default text for 404 error', () => {
    const mockError = {
      isAxiosError: true,
      response: { status: 404, data: {} }
    } as AxiosError;
    const result = parseApiError(mockError);
    expect(result.message).toBe('The requested resource cannot be found');
  });

  it('handles non-axios / network error', () => {
    const mockError = new Error('Network down') as unknown as AxiosError;
    const result = parseApiError(mockError);
    expect(result.message).toBe('Network error, please check your internet connection');
  });
});
