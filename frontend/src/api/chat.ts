import api from './client';
import type { ChatResponse, ChatHistory, ChatSession } from '../types';

export async function sendChatMessage(prompt: string, file?: File, sessionId?: string): Promise<ChatResponse> {
  const formData = new FormData();
  formData.append('prompt', prompt);
  if (file) {
    formData.append('file', file);
  }
  if (sessionId) {
    formData.append('session_id', sessionId);
  }
  const response = await api.post<ChatResponse>('/chat/', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return response.data;
}

export async function sendAgenticChatMessage(prompt: string, file?: File, sessionId?: string): Promise<ChatResponse> {
  const formData = new FormData();
  formData.append('prompt', prompt);
  if (file) {
    formData.append('file', file);
  }
  if (sessionId) {
    formData.append('session_id', sessionId);
  }
  const response = await api.post<ChatResponse>('/chat/agentic', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return response.data;
}

export async function getChatHistory(sessionId: string): Promise<ChatHistory> {
  const response = await api.get<ChatHistory>('/chat/history', {
    params: { session_id: sessionId },
  });
  return response.data;
}

export async function checkAiHealth(): Promise<boolean> {
  try {
    const response = await api.get('/chat/health');
    return response.data.status === 'healthy';
  } catch {
    return false;
  }
}

// ── Session API ────────────────────────────────────────────────────────────

export async function listSessions(): Promise<ChatSession[]> {
  const response = await api.get<ChatSession[]>('/chat/sessions');
  return response.data;
}

export async function createSession(title?: string): Promise<ChatSession> {
  const response = await api.post<ChatSession>('/chat/sessions', { title });
  return response.data;
}

export async function renameSession(sessionId: string, title: string): Promise<ChatSession> {
  const response = await api.put<ChatSession>(`/chat/sessions/${sessionId}`, { title });
  return response.data;
}

export async function deleteSession(sessionId: string): Promise<void> {
  await api.delete(`/chat/sessions/${sessionId}`);
}
