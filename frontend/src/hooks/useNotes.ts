// Notes query + mutations: fetch, generate (with polling), and save student edits.

import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { getNotes, generateNotes, putNotes } from '../api/notes';
import type { Notes, NotesUpdatePayload } from '../types/notes';

export function useNotes(moduleId: string) {
  const queryClient = useQueryClient();
  const [isGenerating, setIsGenerating] = useState(false);

  const notesQuery = useQuery<Notes | null, Error>({
    queryKey: ['notes', moduleId],
    queryFn: () => getNotes(moduleId),
    staleTime: 60_000,
    enabled: Boolean(moduleId),
  });

  // Poll every 2s while isGenerating until notes.ai_generated appears
  useQuery<Notes | null, Error>({
    queryKey: ['notes-poll', moduleId],
    queryFn: async () => {
      const result = await getNotes(moduleId);
      if (result?.ai_generated) {
        // Notes arrived — update main cache and stop polling
        queryClient.setQueryData<Notes | null>(['notes', moduleId], result);
        setIsGenerating(false);
      }
      return result;
    },
    enabled: isGenerating && Boolean(moduleId),
    refetchInterval: 2000,
    staleTime: 0,
  });

  const triggerGenerate = async () => {
    if (!moduleId || isGenerating) return;
    setIsGenerating(true);
    try {
      await generateNotes(moduleId);
    } catch {
      setIsGenerating(false);
    }
  };

  const saveMutation = useMutation({
    mutationFn: (edits: NotesUpdatePayload) => putNotes(moduleId, edits),
    onSuccess: (updatedNotes) => {
      queryClient.setQueryData<Notes | null>(['notes', moduleId], updatedNotes);
    },
  });

  return {
    notes: notesQuery.data,
    isLoading: notesQuery.isLoading,
    error: notesQuery.error,
    isGenerating,
    triggerGenerate,
    saveNotes: saveMutation.mutateAsync,
    isSaving: saveMutation.isPending,
  };
}
