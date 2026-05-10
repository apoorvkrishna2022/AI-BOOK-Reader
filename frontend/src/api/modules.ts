// Modules API — GET /modules/{id}, POST /modules/{id}/messages
import apiClient from './client';
import type { Module, AssistantResponse } from '../types/module';

export async function getModule(moduleId: string): Promise<Module> {
  const response = await apiClient.get<Module>(`/modules/${moduleId}`);
  return response.data as Module;
}

export async function postMessage(moduleId: string, message: string): Promise<AssistantResponse> {
  const response = await apiClient.post<AssistantResponse>(`/modules/${moduleId}/messages`, {
    message,
  });
  return response.data as AssistantResponse;
}
