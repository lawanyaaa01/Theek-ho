"use client";

import useSWR, { type SWRConfiguration } from "swr";
import { api } from "./api";

/** Read data with caching. Pass null to wait until you know what to ask for. */
export function useApi<T>(path: string | null, options?: SWRConfiguration<T>) {
  return useSWR<T>(path, (key: string) => api.get<T>(key), {
    shouldRetryOnError: false,
    ...options,
  });
}
