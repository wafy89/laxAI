import api from './client';
import type { ChatResponse, ChatHistory } from '../types';

export async function sendChatMessage(prompt: string, file?: File): Promise<ChatResponse> {
  const formData = new FormData();
  formData.append('prompt', prompt);
  if (file) {
    formData.append('file', file);
  }
  const response = await api.post<ChatResponse>('/chat/', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return response.data;
}

export async function sendAgenticChatMessage(prompt: string, file?: File): Promise<ChatResponse> {
  const formData = new FormData();
  formData.append('prompt', prompt);
  if (file) {
    formData.append('file', file);
  }
  const response = await api.post<ChatResponse>('/chat/agentic', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return response.data;
}

export async function getChatHistory(): Promise<ChatHistory> {
  const response = await api.get<ChatHistory>('/chat/history');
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
