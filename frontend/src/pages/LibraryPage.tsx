// Dashboard: sidebar layout with book groups, all-books view, and recently-opened view.
// Polls every 4 seconds while any book is pending or processing.
// Groups are stored in localStorage (no backend calls for group management).
import { useState, useEffect, useCallback, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { listBooks } from '../api/books';
import { useAuth } from '../auth/useAuth';
import { BookCard } from '../components/library/BookCard';
import { UploadModal } from '../components/library/UploadModal';
import { useBookGroups } from '../hooks/useBookGroups';
import type { BookListItem } from '../types/book';

const POLL_INTERVAL_MS = 4000;
const RECENTLY_OPENED_MAX = 8;

type ActiveView = 'all' | 'recent' | { groupId: string };
type ContentTab = 'ready' | 'setup';

function hasActiveIngestion(books: BookListItem[]) {
  return books.some((b) => b.status === 'pending' || b.status === 'processing');
}

function getRecentBooks(books: BookListItem[]): BookListItem[] {
  // Prefer books with modules started, fallback to recency by upload_timestamp
  const started = books.filter((b) => b.status === 'ready' && (b.modules_started ?? 0) > 0);
  if (started.length > 0) {
    return [...started]
      .sort((a, b) => {
        const ta = a.upload_timestamp ?? '';
        const tb = b.upload_timestamp ?? '';
        return tb.localeCompare(ta);
      })
      .slice(0, RECENTLY_OPENED_MAX);
  }
  return [...books]
    .sort((a, b) => {
      const ta = a.upload_timestamp ?? '';
      const tb = b.upload_timestamp ?? '';
      return tb.localeCompare(ta);
    })
    .slice(0, RECENTLY_OPENED_MAX);
}

// ── Sidebar nav item ──────────────────────────────────────────────────────────

interface NavItemProps {
  label: string;
  isActive: boolean;
  onClick: () => void;
}

function NavItem({ label, isActive, onClick }: NavItemProps) {
  return (
    <button
      onClick={onClick}
      className={[
        'w-full rounded-lg px-3 py-2 text-left text-sm font-medium transition-colors',
        isActive
          ? 'bg-blue-50 text-blue-700'
          : 'text-gray-600 hover:bg-gray-100 hover:text-gray-900',
      ].join(' ')}
    >
      {label}
    </button>
  );
}

// ── Group row with rename/delete controls ─────────────────────────────────────

interface GroupRowProps {
  id: string;
  name: string;
  isActive: boolean;
  onSelect: () => void;
  onRename: (id: string, name: string) => void;
  onDelete: (id: string) => void;
}

function GroupRow({ id, name, isActive, onSelect, onRename, onDelete }: GroupRowProps) {
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState(name);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (editing) {
      setValue(name);
      requestAnimationFrame(() => inputRef.current?.focus());
    }
  }, [editing, name]);

  const commitRename = () => {
    const trimmed = value.trim();
    if (trimmed && trimmed !== name) onRename(id, trimmed);
    setEditing(false);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') commitRename();
    if (e.key === 'Escape') setEditing(false);
  };

  if (editing) {
    return (
      <div className="flex items-center gap-1 px-1">
        <input
          ref={inputRef}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={handleKeyDown}
          onBlur={commitRename}
          className="flex-1 rounded-md border border-blue-300 px-2 py-1 text-xs outline-none ring-1 ring-blue-300"
          aria-label="Rename group"
        />
      </div>
    );
  }

  return (
    <div
      className={[
        'group flex items-center rounded-lg transition-colors',
        isActive ? 'bg-blue-50' : 'hover:bg-gray-100',
      ].join(' ')}
    >
      <button
        onClick={onSelect}
        className={[
          'flex-1 truncate px-3 py-2 text-left text-sm font-medium',
          isActive ? 'text-blue-700' : 'text-gray-600 group-hover:text-gray-900',
        ].join(' ')}
      >
        {name}
      </button>
      <div className="flex shrink-0 items-center gap-0.5 pr-1 opacity-0 transition-opacity group-hover:opacity-100">
        <button
          onClick={(e) => { e.stopPropagation(); setEditing(true); }}
          aria-label="Rename group"
          className="rounded p-1 text-gray-400 hover:bg-gray-200 hover:text-gray-700"
        >
          <svg className="h-3 w-3" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
            <path d="M11.5 2.5 13.5 4.5 5 13H3v-2L11.5 2.5Z" />
          </svg>
        </button>
        <button
          onClick={(e) => { e.stopPropagation(); onDelete(id); }}
          aria-label="Delete group"
          className="rounded p-1 text-gray-400 hover:bg-red-100 hover:text-red-600"
        >
          <svg className="h-3 w-3" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
            <path d="M2 4h12M5 4V2h6v2M6 7v5M10 7v5M3 4l1 9h8l1-9" />
          </svg>
        </button>
      </div>
    </div>
  );
}

// ── "Add books to group" affordance ──────────────────────────────────────────

interface AddBooksToGroupProps {
  groupId: string;
  allBooks: BookListItem[];
  groupBookIds: string[];
  onAdd: (groupId: string, bookId: string) => void;
}

function AddBooksToGroup({ groupId, allBooks, groupBookIds, onAdd }: AddBooksToGroupProps) {
  const [open, setOpen] = useState(false);
  const available = allBooks.filter((b) => !groupBookIds.includes(b.book_id));

  if (available.length === 0) return null;

  return (
    <div className="relative">
      <button
        onClick={() => setOpen((p) => !p)}
        className="text-xs font-medium text-blue-600 hover:text-blue-800 hover:underline"
      >
        + Add books
      </button>
      {open && (
        <div className="absolute left-0 top-6 z-30 max-h-56 w-64 overflow-y-auto rounded-lg border border-gray-200 bg-white py-1 shadow-xl">
          {available.map((b) => (
            <button
              key={b.book_id}
              onClick={() => { onAdd(groupId, b.book_id); setOpen(false); }}
              className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm text-gray-700 hover:bg-blue-50"
            >
              <span className="line-clamp-1">{b.title}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

// ── Main page ─────────────────────────────────────────────────────────────────

export function LibraryPage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [books, setBooks] = useState<BookListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [activeView, setActiveView] = useState<ActiveView>('all');
  const [contentTab, setContentTab] = useState<ContentTab>('ready');
  const [newGroupInput, setNewGroupInput] = useState('');
  const [showNewGroupInput, setShowNewGroupInput] = useState(false);
  const newGroupInputRef = useRef<HTMLInputElement>(null);

  const {
    groups,
    createGroup,
    deleteGroup,
    renameGroup,
    addBookToGroup,
    removeBookFromGroup,
  } = useBookGroups();

  const fetchBooks = useCallback(async () => {
    try {
      const data = await listBooks();
      setBooks(data);
    } catch {
      // silently keep stale list on error
    } finally {
      setLoading(false);
    }
  }, []);

  // Initial load
  useEffect(() => {
    void fetchBooks();
  }, [fetchBooks]);

  // Poll while any book is still processing
  useEffect(() => {
    if (!hasActiveIngestion(books)) return;
    const id = setInterval(() => void fetchBooks(), POLL_INTERVAL_MS);
    return () => clearInterval(id);
  }, [books, fetchBooks]);

  // Focus the new group input when it appears
  useEffect(() => {
    if (showNewGroupInput) {
      requestAnimationFrame(() => newGroupInputRef.current?.focus());
    }
  }, [showNewGroupInput]);

  const handleUploaded = (bookId: string) => {
    void fetchBooks();
    navigate(`/books/${bookId}/review`);
  };

  const handleNewGroupKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') {
      createGroup(newGroupInput);
      setNewGroupInput('');
      setShowNewGroupInput(false);
    }
    if (e.key === 'Escape') {
      setNewGroupInput('');
      setShowNewGroupInput(false);
    }
  };

  // ── Derive visible books ────────────────────────────────────────────────
  const tabFilteredBooks = books.filter((b) =>
    contentTab === 'ready' ? b.status === 'ready' : b.status !== 'ready',
  );

  const visibleBooks: BookListItem[] = (() => {
    if (activeView === 'all') return tabFilteredBooks;
    if (activeView === 'recent') return getRecentBooks(tabFilteredBooks);
    const group = groups.find((g) => g.id === activeView.groupId);
    if (!group) return [];
    return tabFilteredBooks.filter((b) => group.bookIds.includes(b.book_id));
  })();

  const setupCount = books.filter((b) => b.status !== 'ready').length;

  const activeGroupId =
    typeof activeView === 'object' ? activeView.groupId : null;
  const activeGroup = activeGroupId
    ? groups.find((g) => g.id === activeGroupId) ?? null
    : null;

  return (
    <div className="flex min-h-screen bg-gray-50">
      {/* ── Left sidebar ─────────────────────────────────────────────────── */}
      <aside className="fixed inset-y-0 left-0 z-20 flex w-56 flex-col border-r border-gray-200 bg-white">
        {/* Header */}
        <div className="border-b border-gray-100 px-4 py-4">
          <p className="text-xs font-bold uppercase tracking-widest text-gray-400">
            My Library
          </p>
          {user?.email && (
            <p className="mt-0.5 truncate text-xs text-gray-500">{user.email}</p>
          )}
        </div>

        {/* Upload button */}
        <div className="px-3 pt-3">
          <button
            onClick={() => setShowModal(true)}
            className="flex w-full items-center justify-center gap-1.5 rounded-lg bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <svg className="h-4 w-4" viewBox="0 0 16 16" fill="currentColor">
              <path d="M8 1a.75.75 0 0 1 .75.75V7.25h5.5a.75.75 0 0 1 0 1.5h-5.5v5.5a.75.75 0 0 1-1.5 0v-5.5H1.75a.75.75 0 0 1 0-1.5h5.5V1.75A.75.75 0 0 1 8 1Z" />
            </svg>
            Upload PDF
          </button>
        </div>

        {/* Nav */}
        <div className="mt-3 border-b border-gray-100 pb-3 px-3">
          <NavItem
            label="All Books"
            isActive={activeView === 'all'}
            onClick={() => setActiveView('all')}
          />
          <NavItem
            label="Recently Opened"
            isActive={activeView === 'recent'}
            onClick={() => setActiveView('recent')}
          />
        </div>

        {/* Groups section */}
        <div className="flex-1 overflow-y-auto px-3 py-3">
          <div className="mb-2 flex items-center justify-between px-1">
            <span className="text-xs font-semibold uppercase tracking-wider text-gray-400">
              Groups
            </span>
            <button
              onClick={() => setShowNewGroupInput((p) => !p)}
              aria-label="New group"
              className="rounded p-0.5 text-gray-400 hover:bg-gray-100 hover:text-blue-600"
            >
              <svg className="h-3.5 w-3.5" viewBox="0 0 16 16" fill="currentColor">
                <path d="M8 1a.75.75 0 0 1 .75.75V7.25h5.5a.75.75 0 0 1 0 1.5h-5.5v5.5a.75.75 0 0 1-1.5 0v-5.5H1.75a.75.75 0 0 1 0-1.5h5.5V1.75A.75.75 0 0 1 8 1Z" />
              </svg>
            </button>
          </div>

          {showNewGroupInput && (
            <div className="mb-2 px-1">
              <input
                ref={newGroupInputRef}
                value={newGroupInput}
                onChange={(e) => setNewGroupInput(e.target.value)}
                onKeyDown={handleNewGroupKeyDown}
                placeholder="Group name…"
                className="w-full rounded-md border border-blue-300 px-2 py-1.5 text-xs outline-none ring-1 ring-blue-300 placeholder:text-gray-400"
                aria-label="New group name"
              />
              <p className="mt-1 px-0.5 text-xs text-gray-400">Enter to save</p>
            </div>
          )}

          <div className="flex flex-col gap-0.5">
            {groups.map((g) => (
              <GroupRow
                key={g.id}
                id={g.id}
                name={g.name}
                isActive={
                  typeof activeView === 'object' && activeView.groupId === g.id
                }
                onSelect={() => setActiveView({ groupId: g.id })}
                onRename={renameGroup}
                onDelete={deleteGroup}
              />
            ))}
          </div>

          {groups.length === 0 && !showNewGroupInput && (
            <p className="px-2 text-xs text-gray-400">
              No groups yet. Click + to create one.
            </p>
          )}
        </div>

        {/* Sign out */}
        <div className="border-t border-gray-100 px-4 py-3">
          <button
            onClick={logout}
            className="w-full rounded-lg px-3 py-2 text-left text-sm text-gray-400 hover:bg-gray-50 hover:text-gray-700"
          >
            Sign out
          </button>
        </div>
      </aside>

      {/* ── Main content area ────────────────────────────────────────────── */}
      <main className="ml-56 flex-1 px-8 py-8">
        {/* Tab bar */}
        <div className="mb-6 flex items-end justify-between border-b border-gray-200">
          <div className="flex gap-0">
            <button
              onClick={() => setContentTab('ready')}
              className={[
                'px-5 py-2.5 text-sm font-medium border-b-2 transition-colors',
                contentTab === 'ready'
                  ? 'border-blue-600 text-blue-700'
                  : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300',
              ].join(' ')}
            >
              My Library
            </button>
            <button
              onClick={() => setContentTab('setup')}
              className={[
                'flex items-center gap-1.5 px-5 py-2.5 text-sm font-medium border-b-2 transition-colors',
                contentTab === 'setup'
                  ? 'border-amber-500 text-amber-700'
                  : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300',
              ].join(' ')}
            >
              Needs Setup
              {setupCount > 0 && (
                <span className={[
                  'rounded-full px-1.5 py-0.5 text-xs font-semibold',
                  contentTab === 'setup'
                    ? 'bg-amber-100 text-amber-700'
                    : 'bg-gray-100 text-gray-500',
                ].join(' ')}>
                  {setupCount}
                </span>
              )}
            </button>
          </div>
          {activeGroupId && activeGroup && (
            <div className="pb-2">
              <AddBooksToGroup
                groupId={activeGroupId}
                allBooks={books}
                groupBookIds={activeGroup.bookIds}
                onAdd={addBookToGroup}
              />
            </div>
          )}
        </div>

        {/* Book grid */}
        {loading ? (
          <div className="flex items-center justify-center py-24 text-sm text-gray-400">
            Loading your library…
          </div>
        ) : visibleBooks.length === 0 ? (
          <EmptyState
            view={activeView}
            tab={contentTab}
            onUpload={() => setShowModal(true)}
          />
        ) : (
          <div className="grid gap-4 grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6">
            {visibleBooks.map((book) => (
              <BookCard
                key={book.book_id}
                book={book}
                onRefresh={() => void fetchBooks()}
              />
            ))}
          </div>
        )}

        {/* Remove-from-group affordance: rendered below the grid for group views */}
        {activeGroupId && visibleBooks.length > 0 && (
          <div className="mt-6">
            <p className="mb-2 text-xs font-medium text-gray-400 uppercase tracking-wider">
              In this group
            </p>
            <div className="flex flex-wrap gap-2">
              {visibleBooks.map((b) => (
                <span
                  key={b.book_id}
                  className="inline-flex items-center gap-1.5 rounded-full bg-gray-100 px-3 py-1 text-xs text-gray-600"
                >
                  <span className="max-w-[140px] truncate">{b.title}</span>
                  <button
                    onClick={() => removeBookFromGroup(activeGroupId, b.book_id)}
                    aria-label={`Remove ${b.title} from group`}
                    className="rounded-full text-gray-400 hover:text-red-600"
                  >
                    <svg className="h-3 w-3" viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth="1.5">
                      <path d="M2 2l8 8M10 2l-8 8" />
                    </svg>
                  </button>
                </span>
              ))}
            </div>
          </div>
        )}
      </main>

      {showModal && (
        <UploadModal
          onClose={() => setShowModal(false)}
          onUploaded={handleUploaded}
        />
      )}
    </div>
  );
}

// ── Empty state component ─────────────────────────────────────────────────────

interface EmptyStateProps {
  view: ActiveView;
  tab: ContentTab;
  onUpload: () => void;
}

function EmptyState({ view, tab, onUpload }: EmptyStateProps) {
  if (view === 'recent') {
    return (
      <div className="flex flex-col items-center justify-center gap-3 py-24 text-center">
        <p className="text-gray-500">No recently opened books yet.</p>
        <p className="text-sm text-gray-400">Start reading a book and it will appear here.</p>
      </div>
    );
  }

  if (typeof view === 'object') {
    return (
      <div className="flex flex-col items-center justify-center gap-3 py-24 text-center">
        <p className="text-gray-500">This group is empty.</p>
        <p className="text-sm text-gray-400">Use the "+ Add books" button above to add books to this group.</p>
      </div>
    );
  }

  if (tab === 'setup') {
    return (
      <div className="flex flex-col items-center justify-center gap-3 py-24 text-center">
        <p className="text-gray-500">No books awaiting setup.</p>
        <p className="text-sm text-gray-400">Newly uploaded PDFs will appear here until you review their structure.</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col items-center justify-center gap-4 py-24 text-center">
      <p className="text-gray-500">No books yet. Upload your first PDF to get started.</p>
      <button
        onClick={onUpload}
        className="rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-blue-700"
      >
        Upload PDF
      </button>
    </div>
  );
}
