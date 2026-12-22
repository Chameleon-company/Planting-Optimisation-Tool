import { beforeEach, describe, expect, it, vi } from "vitest";
import toast from "react-hot-toast";
import { notify } from "@/utils/notification";

vi.mock("react-hot-toast", () => ({
  default: Object.assign(vi.fn(), {
    success: vi.fn(),
    error: vi.fn(),
  }),
}));

describe("notification utility", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows a success notification", () => {
    notify.success("Saved successfully.");

    expect(toast.success).toHaveBeenCalledWith(
      "Saved successfully.",
      expect.objectContaining({
        duration: 4000,
        ariaProps: {
          role: "status",
          "aria-live": "polite",
        },
      })
    );
  });

  it("shows a warning notification", () => {
    notify.warning("Please check your input.");

    expect(toast).toHaveBeenCalledWith(
      "Please check your input.",
      expect.objectContaining({
        duration: 4000,
        icon: "⚠️",
        ariaProps: {
          role: "status",
          "aria-live": "polite",
        },
      })
    );
  });

  it("shows an error notification", () => {
    notify.error("Something went wrong.");

    expect(toast.error).toHaveBeenCalledWith(
      "Something went wrong.",
      expect.objectContaining({
        duration: 4000,
        ariaProps: {
          role: "alert",
          "aria-live": "assertive",
        },
      })
    );
  });
});
