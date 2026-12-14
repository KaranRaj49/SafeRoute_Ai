import axios, { AxiosError } from "axios";

const baseURL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";

export const apiClient = axios.create({
  baseURL: baseURL.replace(/\/$/, ""),
  timeout: 12_000,
  headers: { Accept: "application/json" },
});

export function getApiErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const apiError = error as AxiosError<{ error?: { message?: string } }>;
    return (
      apiError.response?.data?.error?.message ??
      (apiError.code === "ECONNABORTED"
        ? "The backend took too long to respond. Please try again."
        : "The SafeRoute API could not be reached. Check that the backend is running.")
    );
  }
  return "An unexpected error occurred while loading operations data.";
}
