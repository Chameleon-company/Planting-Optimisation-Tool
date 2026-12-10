import toast from "react-hot-toast";

const DEFAULT_DURATION = 4000;

export const notify = {
  success(message: string) {
    return toast.success(message, {
      duration: DEFAULT_DURATION,
      ariaProps: {
        role: "status",
        "aria-live": "polite",
      },
    });
  },

  warning(message: string) {
    return toast(message, {
      duration: DEFAULT_DURATION,
      icon: "⚠️",
      ariaProps: {
        role: "status",
        "aria-live": "polite",
      },
    });
  },

  error(message: string) {
    return toast.error(message, {
      duration: DEFAULT_DURATION,
      ariaProps: {
        role: "alert",
        "aria-live": "assertive",
      },
    });
  },
};
