// localStorage-only hook for managing book groups (no backend calls).
// Groups are stored under the key "book_groups" as:
// { groups: [{ id: string, name: string, bookIds: string[] }] }

import { useState, useCallback } from 'react';

export interface BookGroup {
  id: string;
  name: string;
  bookIds: string[];
}

const STORAGE_KEY = 'book_groups';

function loadGroups(): BookGroup[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as { groups: BookGroup[] };
    return Array.isArray(parsed.groups) ? parsed.groups : [];
  } catch {
    return [];
  }
}

function persistGroups(groups: BookGroup[]): void {
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ groups }));
}

export function useBookGroups() {
  const [groups, setGroups] = useState<BookGroup[]>(() => loadGroups());

  const updateGroups = useCallback((updater: (prev: BookGroup[]) => BookGroup[]) => {
    setGroups((prev) => {
      const next = updater(prev);
      persistGroups(next);
      return next;
    });
  }, []);

  const createGroup = useCallback(
    (name: string): void => {
      const trimmed = name.trim();
      if (!trimmed) return;
      const newGroup: BookGroup = {
        id: crypto.randomUUID(),
        name: trimmed,
        bookIds: [],
      };
      updateGroups((prev) => [...prev, newGroup]);
    },
    [updateGroups],
  );

  const deleteGroup = useCallback(
    (id: string): void => {
      updateGroups((prev) => prev.filter((g) => g.id !== id));
    },
    [updateGroups],
  );

  const renameGroup = useCallback(
    (id: string, name: string): void => {
      const trimmed = name.trim();
      if (!trimmed) return;
      updateGroups((prev) =>
        prev.map((g) => (g.id === id ? { ...g, name: trimmed } : g)),
      );
    },
    [updateGroups],
  );

  const addBookToGroup = useCallback(
    (groupId: string, bookId: string): void => {
      updateGroups((prev) =>
        prev.map((g) => {
          if (g.id !== groupId) return g;
          if (g.bookIds.includes(bookId)) return g;
          return { ...g, bookIds: [...g.bookIds, bookId] };
        }),
      );
    },
    [updateGroups],
  );

  const removeBookFromGroup = useCallback(
    (groupId: string, bookId: string): void => {
      updateGroups((prev) =>
        prev.map((g) =>
          g.id === groupId
            ? { ...g, bookIds: g.bookIds.filter((id) => id !== bookId) }
            : g,
        ),
      );
    },
    [updateGroups],
  );

  return {
    groups,
    createGroup,
    deleteGroup,
    renameGroup,
    addBookToGroup,
    removeBookFromGroup,
  };
}
