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

// ── Facts API ──────────────────────────────────────────────────────────────

import type { Fact, FactUpdateRequest, SessionExclusionsRequest } from '../types';

export async function listFacts(): Promise<Fact[]> {
  const response = await api.get<Fact[]>('/chat/facts');
  return response.data;
}

export async function createOrUpdateFact(data: FactUpdateRequest): Promise<Fact> {
  const response = await api.put<Fact>('/chat/facts', data);
  return response.data;
}

export async function editFact(factId: string, data: FactUpdateRequest): Promise<Fact> {
  const response = await api.put<Fact>(`/chat/facts/${factId}`, data);
  return response.data;
}

export async function deleteFact(factId: string): Promise<void> {
  await api.delete(`/chat/facts/${factId}`);
}

export async function getSessionExclusions(sessionId: string): Promise<string[]> {
  const response = await api.get<string[]>(`/chat/sessions/${sessionId}/exclusions`);
  return response.data;
}

export async function setSessionExclusions(sessionId: string, factIds: string[]): Promise<string[]> {
  const response = await api.put<string[]>(`/chat/sessions/${sessionId}/exclusions`, { fact_ids: factIds } as SessionExclusionsRequest);
  return response.data;
}

export async function getResolvedSummary(sessionId: string): Promise<string> {
  const response = await api.get<{ summary: string }>(`/chat/sessions/${sessionId}/resolved-summary`);
  return response.data.summary;
}

// ── Privacy API ──────────────────────────────────────────────────────────

export async function clearChatMessages(sessionId: string): Promise<void> {
  await api.delete(`/chat/sessions/${sessionId}/messages`);
}

export async function toggleSessionPrivacy(sessionId: string, isPrivate: boolean): Promise<ChatSession> {
  const response = await api.put<ChatSession>(`/chat/sessions/${sessionId}/privacy`, { is_private: isPrivate });
  return response.data;
}

export async function getSessionFacts(sessionId: string): Promise<Fact[]> {
  const response = await api.get<Fact[]>(`/chat/sessions/${sessionId}/session-facts`);
  return response.data;
}

export async function deleteSessionFacts(sessionId: string): Promise<{ deleted: number }> {
  const response = await api.delete<{ deleted: number }>(`/chat/sessions/${sessionId}/session-facts`);
  return response.data;
}
