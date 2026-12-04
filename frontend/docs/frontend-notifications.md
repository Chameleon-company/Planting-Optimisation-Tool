# Frontend Notification Handling

## Overview

The frontend uses `react-hot-toast` as the standard notification library.

A shared notification utility (`src/utils/notification.ts`) provides a consistent interface for displaying success, warning, and error notifications across the application.

All new frontend notification implementations should use this shared utility instead of creating custom notification components or introducing another notification library.

## Notification Flow

```mermaid
sequenceDiagram
    participant User
    participant FE as Frontend Component
    participant NU as Notification Utility
    participant RT as react-hot-toast
    participant UI as Toaster UI

    User->>FE: Perform an action
    FE->>FE: Process action result
    alt Operation successful
        FE->>NU: notify.success(message)
    else Warning condition
        FE->>NU: notify.warning(message)
    else Operation failed
        FE->>NU: notify.error(message)
    end
    NU->>RT: Display notification with shared configuration
    RT->>UI: Render notification
    UI-->>User: Show notification
```

## Usage

Import the shared utility:

```tsx
import { notify } from "@/utils/notification";
```

Use the appropriate method:

```tsx
notify.success("Changes saved successfully.");
notify.warning("Please check your input.");
notify.error("Failed to save changes.");
```

## Notification Configuration

| Method | Purpose | Accessibility |
|---|---|---|
| `notify.success()` | Operation completed successfully | `role="status"`, polite |
| `notify.warning()` | Issue requires user attention | `role="status"`, polite |
| `notify.error()` | Operation failed | `role="alert"`, assertive |

- Default duration: 4000 milliseconds.
- The global `<Toaster />` is configured in `src/main.tsx`.
- Notification configuration is centralised in `src/utils/notification.ts`.

## Guidelines

- Use the shared `notify` utility for new notifications.
- Do not introduce custom toast components or another notification library.
- Keep notification messages concise and clear.
- Reuse the existing success, warning, and error methods.
- Preserve existing notification behaviour where practical.