# API Error Handler Usage Guide
## Import
import { handleApiError } from './apiErrorHandler';

## Example usage
try {
  const response = await someApiFunction();
  return response;
} catch (err) {
  handleApiError(err);
  throw err;
}

Notes:
- This utility will be used for page migration after the blocking backend bug is resolved.
