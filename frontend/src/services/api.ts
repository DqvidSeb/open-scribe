const BASE_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000/api/v1";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, options);
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail ?? "Request failed");
  }
  return res.json() as Promise<T>;
}

export const api = {
  uploadArticle: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<{ id: string; status: string }>("/articles", {
      method: "POST",
      body: form,
    });
  },

  getArticle: (id: string) =>
    request<{ id: string; status: string; markdown_content: string | null }>(
      `/articles/${id}`
    ),

  convertArticle: (id: string) =>
    request<{ id: string; status: string }>(`/articles/${id}/convert`, {
      method: "POST",
    }),

  analyzeArticle: (
    id: string,
    body: { apply_changes?: boolean; instructions?: string }
  ) =>
    request<{ id: string; status: string }>(`/articles/${id}/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),

  getJob: (jobId: string) =>
    request<{ id: string; status: string; result: string | null }>(
      `/jobs/${jobId}`
    ),
};
