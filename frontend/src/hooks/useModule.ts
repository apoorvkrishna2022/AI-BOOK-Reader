// TanStack Query hook for fetching a single module.

import { useQuery } from '@tanstack/react-query';
import { getModule } from '../api/modules';
import type { Module } from '../types/module';

export function useModule(moduleId: string) {
  return useQuery<Module, Error>({
    queryKey: ['module', moduleId],
    queryFn: () => getModule(moduleId),
    staleTime: 30_000,
    enabled: Boolean(moduleId),
  });
}
