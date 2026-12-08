/**
 * ChurnSense AI — REST API Client (REBUILT)
 *
 * Reconstructed from frontend page calls and FastAPI `/api/v1` endpoint schemas
 * because the original frontend/lib/ was excluded by `.gitignore` (`lib/`).
 */

import axios from "axios";
import type {
  ChurnTrendPoint,
  Customer,
  Dataset,
  MLModel,
  OverviewAnalytics,
  Prediction,
  PredictionExplanation,
  Recommendation,
  Report,
  SegmentAnalytics,
  User,
  ValidationReport,
} from "@/types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

apiClient.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("access_token");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (typeof window !== "undefined" && error?.response?.status === 401) {
      const requestUrl: string = error?.config?.url || "";
      const isAuthAction =
        requestUrl.includes("/auth/login") || requestUrl.includes("/auth/register");
      if (!isAuthAction) {
        localStorage.removeItem("access_token");
        if (window.location.pathname !== "/login") {
          window.location.href = "/login";
        }
      }
    }
    return Promise.reject(error);
  }
);

export const authApi = {
  register: (data: {
    email: string;
    password: string;
    full_name?: string;
    organization_name?: string;
  }) => apiClient.post<User>("/auth/register", data),

  login: (email: string, password: string) =>
    apiClient.post<{
      access_token: string;
      refresh_token: string;
      token_type: string;
      expires_in: number;
    }>("/auth/login", { email, password }),

  getMe: () => apiClient.get<User>("/auth/me"),

  updateMe: (data: {
    full_name?: string;
    current_password?: string;
    new_password?: string;
  }) => apiClient.put<User>("/auth/me", data),
};

export const datasetApi = {
  list: () => apiClient.get<Dataset[]>("/datasets"),

  get: (id: string) => apiClient.get<Dataset>(`/datasets/${id}`),

  upload: (file: File, name: string, description?: string) => {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("name", name);
    if (description) {
      formData.append("description", description);
    }
    return apiClient.post<Dataset>("/datasets/upload", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
  },

  validate: (id: string) =>
    apiClient.post<ValidationReport>(`/datasets/${id}/validate`),

  preprocess: (id: string, config: Record<string, any>) =>
    apiClient.post<{ message: string }>(`/datasets/${id}/preprocess`, config),

  delete: (id: string) =>
    apiClient.delete<{ message: string }>(`/datasets/${id}`),
};

export const modelApi = {
  list: () => apiClient.get<MLModel[]>("/models"),

  get: (id: string) => apiClient.get<MLModel>(`/models/${id}`),

  train: (data: {
    dataset_id: string;
    target_column: string;
    algorithms: string[];
    test_split?: number;
    cv_folds?: number;
    random_state?: number;
    notes?: string;
  }) => apiClient.post<{ message: string }>("/models/train", data),

  activate: (id: string) =>
    apiClient.post<{ message: string }>(`/models/${id}/activate`),

  delete: (id: string) =>
    apiClient.delete<{ message: string }>(`/models/${id}`),
};

export const predictionApi = {
  predictIndividual: (data: {
    features: Record<string, any>;
    threshold?: number;
    customer_id?: string;
    model_id?: string;
  }) => apiClient.post<Prediction>("/predictions/customer", data),

  predictBulk: (file: File, modelId?: string, threshold = 0.5) => {
    const formData = new FormData();
    formData.append("file", file);
    return apiClient.post<Prediction[]>("/predictions/bulk", formData, {
      params: {
        ...(modelId ? { model_id: modelId } : {}),
        threshold,
      },
      headers: { "Content-Type": "multipart/form-data" },
    });
  },

  list: (page = 1, pageSize = 20) =>
    apiClient.get<Prediction[]>("/predictions", {
      params: { page, page_size: pageSize },
    }),

  get: (id: string) => apiClient.get<Prediction>(`/predictions/${id}`),
};

export const customerApi = {
  list: (page = 1, pageSize = 20, search?: string, riskLevel?: string) =>
    apiClient.get<Customer[]>("/customers", {
      params: {
        page,
        page_size: pageSize,
        ...(search ? { search } : {}),
        ...(riskLevel ? { risk_level: riskLevel } : {}),
      },
    }),

  get: (id: string) => apiClient.get<Customer>(`/customers/${id}`),

  explanation: (id: string) =>
    apiClient.get<PredictionExplanation>(`/customers/${id}/explanation`),

  recommendations: (id: string) =>
    apiClient.get<Recommendation[]>(`/customers/${id}/recommendations`),
};

export const analyticsApi = {
  overview: () => apiClient.get<OverviewAnalytics>("/analytics/overview"),

  churnTrend: () => apiClient.get<ChurnTrendPoint[]>("/analytics/churn"),

  segments: () => apiClient.get<SegmentAnalytics>("/analytics/segments"),
};

export const reportApi = {
  list: () => apiClient.get<Report[]>("/reports"),

  get: (id: string) => apiClient.get<Report>(`/reports/${id}`),

  generate: (data: {
    title: string;
    report_type: string;
    model_id?: string;
    dataset_id?: string;
  }) => apiClient.post<Report>("/reports/generate", data),
};
