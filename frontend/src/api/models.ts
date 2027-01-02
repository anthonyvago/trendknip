import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { request } from "./client";

export interface Model {
  id: string;
  kind: "speech" | "face" | "voice";
  size_bytes: number;
  installed: boolean;
  recommended: boolean;
  download: {
    progress: number;
    error_code: string | null;
    /** With `disk_full`. */
    needed_bytes: number | null;
    free_bytes: number | null;
  } | null;
  /** How the trial of a Mac's graphics chip ended. Null before it, and on other computers. */
  chip: {
    outcome: "chip" | "slower" | "different" | "failed";
    gain: number | null;
  } | null;
}

const KEY = ["models"];

export const isDownloading = (model: Model) =>
  model.download !== null && model.download.error_code === null;

export const useModels = () =>
  useQuery({
    queryKey: KEY,
    queryFn: () => request<Model[]>("GET", "/api/models"),
    refetchInterval: (query) =>
      query.state.data?.some(isDownloading) ? 1000 : false,
  });

function useModelAction(action: (id: string) => Promise<void>) {
  const queries = useQueryClient();
  return useMutation({
    mutationFn: action,
    onSettled: () =>
      Promise.all(
        [KEY, ["voice-sets"]].map((queryKey) =>
          queries.invalidateQueries({ queryKey }),
        ),
      ),
  });
}

const path = (id: string) => `/api/models/${encodeURIComponent(id)}`;

export const useDownloadModel = () =>
  useModelAction((id) => request<void>("POST", `${path(id)}/download`));

export const useDeleteModel = () =>
  useModelAction((id) => request<void>("DELETE", path(id)));
