import type {
  AnalyzeResponse,
  ApiErrorEnvelope,
  ChatMessage,
  ChatResponse,
  DashboardStats,
  HealthResponse,
  HistoryResponse,
  ImageInspectionResponse,
  Report,
  UploadResponse,
  User,
} from "../types/api";

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Record<string, unknown>;

  constructor(
    status: number,
    code: string,
    message: string,
    details: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

type UnauthorizedListener = () => void;

let onUnauthorized: UnauthorizedListener | null = null;

export function setUnauthorizedHandler(handler: UnauthorizedListener | null): void {
  onUnauthorized = handler;
}

interface RequestOptions extends RequestInit {
  skipUnauthorizedRedirect?: boolean;
}

async function request<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const { skipUnauthorizedRedirect = false, headers, body, ...rest } = options;

  const finalHeaders = new Headers(headers);
  if (body && !(body instanceof FormData) && !finalHeaders.has("Content-Type")) {
    finalHeaders.set("Content-Type", "application/json");
  }
  if (!finalHeaders.has("Accept")) {
    finalHeaders.set("Accept", "application/json");
  }

  const response = await fetch(`/api${path}`, {
    ...rest,
    headers: finalHeaders,
    body,
    credentials: "include",
  });

  if (response.status === 204) {
    return undefined as T;
  }

  const isJson = (response.headers.get("content-type") ?? "").includes(
    "application/json",
  );
  const payload: unknown = isJson ? await response.json() : null;

  if (!response.ok) {
    const errEnv = payload as Partial<ApiErrorEnvelope> | null;
    const code = errEnv?.error?.code ?? `HTTP_${response.status}`;
    const message =
      errEnv?.error?.message ?? "The request could not be completed.";
    const details = errEnv?.error?.details ?? {};

    if (response.status === 401 && !skipUnauthorizedRedirect && onUnauthorized) {
      onUnauthorized();
    }

    throw new ApiClientError(response.status, code, message, details);
  }

  return payload as T;
}

export const api = {
  health(): Promise<HealthResponse> {
    return request<HealthResponse>("/health", {
      skipUnauthorizedRedirect: true,
    });
  },

  register(input: {
    name: string;
    email: string;
    password: string;
  }): Promise<User> {
    return request<User>("/auth/register", {
      method: "POST",
      body: JSON.stringify(input),
      skipUnauthorizedRedirect: true,
    });
  },

  login(input: { email: string; password: string }): Promise<User> {
    return request<User>("/auth/login", {
      method: "POST",
      body: JSON.stringify(input),
      skipUnauthorizedRedirect: true,
    });
  },

  logout(): Promise<void> {
    return request<void>("/auth/logout", {
      method: "POST",
      skipUnauthorizedRedirect: true,
    });
  },

  me(options?: { skipUnauthorizedRedirect?: boolean }): Promise<User> {
    return request<User>("/auth/me", {
      skipUnauthorizedRedirect: options?.skipUnauthorizedRedirect ?? false,
    });
  },

  updateProfile(input: { name: string }): Promise<User> {
    return request<User>("/auth/me", {
      method: "PATCH",
      body: JSON.stringify(input),
    });
  },

  changePassword(input: {
    current_password: string;
    new_password: string;
  }): Promise<void> {
    return request<void>("/auth/password", {
      method: "POST",
      body: JSON.stringify(input),
    });
  },

  deleteAccount(input: { password: string }): Promise<void> {
    return request<void>("/auth/me", {
      method: "DELETE",
      body: JSON.stringify(input),
    });
  },

  uploadImage(file: File): Promise<UploadResponse> {
    const formData = new FormData();
    formData.append("file", file);
    return request<UploadResponse>("/verify/upload", {
      method: "POST",
      body: formData,
    });
  },

  getImageMetadata(imageId: string): Promise<ImageInspectionResponse> {
    return request<ImageInspectionResponse>(
      `/images/${encodeURIComponent(imageId)}/metadata`,
    );
  },

  runImageVision(imageId: string): Promise<ImageInspectionResponse> {
    return request<ImageInspectionResponse>(
      `/images/${encodeURIComponent(imageId)}/vision`,
      {
        method: "POST",
      },
    );
  },

  analyzeImage(input: {
    image_id: string;
    caption: string;
    source_url?: string | null;
    timezone: string;
  }): Promise<AnalyzeResponse> {
    return request<AnalyzeResponse>("/verify/analyze", {
      method: "POST",
      body: JSON.stringify(input),
    });
  },

  getReport(reportId: string): Promise<Report> {
    return request<Report>(`/verify/${encodeURIComponent(reportId)}`);
  },

  deleteReport(reportId: string): Promise<void> {
    return request<void>(`/verify/${encodeURIComponent(reportId)}`, {
      method: "DELETE",
    });
  },

  getHistory(params: {
    page?: number;
    page_size?: number;
    q?: string;
    verdict?: string;
  }): Promise<HistoryResponse> {
    const search = new URLSearchParams();
    if (params.page) search.set("page", String(params.page));
    if (params.page_size) search.set("page_size", String(params.page_size));
    if (params.q && params.q.trim()) search.set("q", params.q.trim());
    if (params.verdict && params.verdict !== "ALL") {
      search.set("verdict", params.verdict);
    }
    const qs = search.toString();
    return request<HistoryResponse>(`/verify/history${qs ? `?${qs}` : ""}`);
  },

  dashboardStats(): Promise<DashboardStats> {
    return request<DashboardStats>("/dashboard/stats");
  },

  sendChat(input: {
    message: string;
    history: ChatMessage[];
  }): Promise<ChatResponse> {
    return request<ChatResponse>("/chat", {
      method: "POST",
      body: JSON.stringify(input),
    });
  },
};
