// Custom hook managing draft state for the TOC editor.
// All state mutations are immutable — new objects/arrays are always returned.
import { useState, useEffect, useCallback, useMemo } from 'react';
import { getBookStructure, updateBookStructure } from '../api/books';
import type { BookStructure, StructureChapter, StructureSection } from '../types/book';

function deepEqual(a: StructureChapter[], b: StructureChapter[]): boolean {
  return JSON.stringify(a) === JSON.stringify(b);
}

function cloneChapters(chapters: StructureChapter[]): StructureChapter[] {
  return chapters.map((ch) => ({
    ...ch,
    sections: ch.sections.map((s) => ({ ...s })),
  }));
}

function validateDraft(chapters: StructureChapter[], totalPages: number): string[] {
  const errors: string[] = [];

  chapters.forEach((chapter, ci) => {
    if (!chapter.name.trim()) {
      errors.push(`Chapter ${ci + 1}: name cannot be empty.`);
    }

    // Sort sections by page_start for overlap check
    const sorted = [...chapter.sections].sort((a, b) => a.page_start - b.page_start);

    sorted.forEach((section, si) => {
      const label = `Chapter ${ci + 1}, section "${section.title || si + 1}"`;

      if (section.page_start < 1 || section.page_start > totalPages) {
        errors.push(`${label}: page_start (${section.page_start}) must be between 1 and ${totalPages}.`);
      }
      if (section.page_end < 1 || section.page_end > totalPages) {
        errors.push(`${label}: page_end (${section.page_end}) must be between 1 and ${totalPages}.`);
      }
      if (section.page_start > section.page_end) {
        errors.push(`${label}: page_start (${section.page_start}) must be <= page_end (${section.page_end}).`);
      }

      // Overlap check with the next section (after sorting)
      if (si < sorted.length - 1) {
        const next = sorted[si + 1];
        if (section.page_end >= next.page_start) {
          errors.push(
            `Chapter ${ci + 1}: section "${section.title || si + 1}" (ends p.${section.page_end}) overlaps with "${next.title || si + 2}" (starts p.${next.page_start}).`,
          );
        }
      }
    });
  });

  return errors;
}

function makeEmptySection(afterSection?: StructureSection): StructureSection {
  if (afterSection) {
    const nextStart = afterSection.page_end + 1;
    return { title: 'New section', page_start: nextStart, page_end: nextStart, start_heading: null };
  }
  return { title: 'New section', page_start: 1, page_end: 1, start_heading: null };
}

function makeEmptyChapter(): StructureChapter {
  return { name: 'New Chapter', sections: [makeEmptySection()] };
}

export interface UseBookStructureReturn {
  structure: BookStructure | null;
  isLoading: boolean;
  error: string | null;
  isDirty: boolean;
  validationErrors: string[];
  isSaving: boolean;
  addChapter: () => void;
  removeChapter: (chapterIdx: number) => void;
  renameChapter: (chapterIdx: number, name: string) => void;
  addSection: (chapterIdx: number) => void;
  removeSection: (chapterIdx: number, sectionIdx: number) => void;
  updateSection: (chapterIdx: number, sectionIdx: number, patch: Partial<StructureSection>) => void;
  save: () => Promise<string[]>;
  reset: () => void;
}

export function useBookStructure(bookId: string): UseBookStructureReturn {
  const [serverStructure, setServerStructure] = useState<BookStructure | null>(null);
  const [draft, setDraft] = useState<StructureChapter[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);

  useEffect(() => {
    if (!bookId) return;

    let cancelled = false;
    setIsLoading(true);
    setError(null);

    getBookStructure(bookId)
      .then((structure) => {
        if (cancelled) return;
        setServerStructure(structure);
        setDraft(cloneChapters(structure.chapters));
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        const msg = err instanceof Error ? err.message : 'Failed to load book structure.';
        setError(msg);
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [bookId]);

  const isDirty = serverStructure !== null && !deepEqual(draft, serverStructure.chapters);

  // Debounce validation so it doesn't run on every keystroke (400 ms idle)
  const [validationErrors, setValidationErrors] = useState<string[]>([]);
  useEffect(() => {
    if (!serverStructure) { setValidationErrors([]); return; }
    const timer = setTimeout(() => {
      setValidationErrors(validateDraft(draft, serverStructure.total_pages));
    }, 400);
    return () => clearTimeout(timer);
  }, [draft, serverStructure]);

  const addChapter = useCallback(() => {
    setDraft((prev) => [...prev, makeEmptyChapter()]);
  }, []);

  const removeChapter = useCallback((chapterIdx: number) => {
    setDraft((prev) => prev.filter((_, i) => i !== chapterIdx));
  }, []);

  const renameChapter = useCallback((chapterIdx: number, name: string) => {
    setDraft((prev) =>
      prev.map((ch, i) => (i === chapterIdx ? { ...ch, name } : ch)),
    );
  }, []);

  const addSection = useCallback((chapterIdx: number) => {
    setDraft((prev) =>
      prev.map((ch, i) => {
        if (i !== chapterIdx) return ch;
        const lastSection = ch.sections.length > 0
          ? ch.sections[ch.sections.length - 1]
          : undefined;
        return { ...ch, sections: [...ch.sections, makeEmptySection(lastSection)] };
      }),
    );
  }, []);

  const removeSection = useCallback((chapterIdx: number, sectionIdx: number) => {
    setDraft((prev) =>
      prev.map((ch, i) => {
        if (i !== chapterIdx) return ch;
        return {
          ...ch,
          sections: ch.sections.filter((_, si) => si !== sectionIdx),
        };
      }),
    );
  }, []);

  const updateSection = useCallback(
    (chapterIdx: number, sectionIdx: number, patch: Partial<StructureSection>) => {
      setDraft((prev) =>
        prev.map((ch, i) => {
          if (i !== chapterIdx) return ch;
          return {
            ...ch,
            sections: ch.sections.map((s, si) =>
              si === sectionIdx ? { ...s, ...patch } : s,
            ),
          };
        }),
      );
    },
    [],
  );

  const save = useCallback(async (): Promise<string[]> => {
    if (!serverStructure) return ['No structure loaded.'];

    const localErrors = validateDraft(draft, serverStructure.total_pages);
    if (localErrors.length > 0) return localErrors;

    setIsSaving(true);
    try {
      const result = await updateBookStructure(bookId, draft);
      if (result.error) return [result.error];

      // Persist the saved draft as the new server baseline
      setServerStructure((prev) =>
        prev ? { ...prev, chapters: cloneChapters(draft) } : prev,
      );
      return [];
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed to save structure.';
      return [msg];
    } finally {
      setIsSaving(false);
    }
  }, [bookId, draft, serverStructure]);

  const reset = useCallback(() => {
    if (serverStructure) {
      setDraft(cloneChapters(serverStructure.chapters));
    }
  }, [serverStructure]);

  // Memoized display structure: server metadata + current draft chapters.
  // Stable reference when serverStructure and draft haven't changed, preventing
  // unnecessary re-renders of memoized child components.
  const displayStructure = useMemo(
    () => (serverStructure ? { ...serverStructure, chapters: draft } : null),
    [serverStructure, draft],
  );

  return {
    structure: displayStructure,
    isLoading,
    error,
    isDirty,
    validationErrors,
    isSaving,
    addChapter,
    removeChapter,
    renameChapter,
    addSection,
    removeSection,
    updateSection,
    save,
    reset,
  };
}
