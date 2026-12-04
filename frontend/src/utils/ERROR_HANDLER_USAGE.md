# API Error Handler Usage Guide
This utility is designed to work with the project's native fetch-based apiFetch.ts, no Axios dependency required.

## Import
import { parseApiError } from "./apiErrorHandler";

## Example Usage
This example shows how to catch API errors, parse them, and display feedback to users on the frontend.
async function submitData() {
  try {
    const res = await apiFetch('/api/data', { method: 'POST' });
    if (!res.ok) {
      const body = await res.json();
      const parsedError = parseApiError(res, body);

      // Show message to user
      alert(parsedError.message);
      // Print extra detail if available
      if (parsedError.detail) {
        console.log('Extra detail:', parsedError.detail);
      }
      // Show field validation errors
      if (parsedError.validationErrors.length > 0) {
        parsedError.validationErrors.forEach(item => {
          console.log(`Field ${item.field}: ${item.message}`);
        });
      }
      // Check rate limit
      if (parsedError.isRateLimit) {
        alert("You have hit the rate limit, please try again later.");
      }
    }
  } catch (err) {
    console.error(err);
  }
}

## Returned Error Structure
- status: HTTP status code
- message: Main error text
- detail: Optional extra description from backend
- validationErrors: Array of field-specific validation issues
- isRateLimit: True only when status code equals 429
