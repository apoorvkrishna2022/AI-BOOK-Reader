// Module view — split panel (source left, chat right).
// Critical behaviours:
//   1. On mount: GET /modules/:id, populate both panels (including prior conversation history).
//   2. On message send: optimistic UI → POST /modules/:id/messages → append response.
//   3. On unmount (US-08): POST /modules/:id/notes/generate (fire-and-forget).
//   4. On beforeunload: also fire notes generation so tab-close is covered.

import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { useModule } from '../hooks/useModule';
import { useChat } from '../hooks/useChat';
import { useNotes } from '../hooks/useNotes';
import { generateNotes } from '../api/notes';
import { SourcePanel } from '../components/module/SourcePanel';
import { ModuleHeader } from '../components/module/ModuleHeader';
import { ChatPanel } from '../components/chat/ChatPanel';
import { NotesView } from '../components/notes/NotesView';
import { NotesEditor } from '../components/notes/NotesEditor';
import { LoadingSpinner } from '../components/common/LoadingSpinner';
import { useToast } from '../components/common/Toast';

type ActiveTab = 'source' | 'notes';

export function ModulePage() {
  const { moduleId } = useParams<{ moduleId: string }>();
  const { showToast } = useToast();
  const [activeTab, setActiveTab] = useState<ActiveTab>('source');

  const { data: module, isLoading, error } = useModule(moduleId ?? '');

  const { messages, isThinking, sendMessage } = useChat({
    moduleId: moduleId ?? '',
    initialHistory: module?.conversation_history ?? [],
    onError: (msg) => showToast(msg, 'error'),
  });

  const { notes, isLoading: notesLoading, isGenerating, triggerGenerate, saveNotes, isSaving } = useNotes(moduleId ?? '');

  // US-08: Fire notes generation on unmount (fire-and-forget — do not await)
  useEffect(() => {
    const id = moduleId;
    return () => {
      if (id) {
        // Not awaited intentionally — fire and forget per spec
        generateNotes(id).catch(() => {
          // Silently ignore errors; generation is best-effort on exit
        });
      }
    };
  }, [moduleId]);

  // US-08: Also handle tab close / page refresh
  useEffect(() => {
    const id = moduleId;
    if (!id) return;

    const handler = () => {
      generateNotes(id).catch(() => {
        // Silently ignore errors on beforeunload
      });
    };

    window.addEventListener('beforeunload', handler);
    return () => window.removeEventListener('beforeunload', handler);
  }, [moduleId]);

  if (!moduleId) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <p className="text-red-600">Invalid module URL.</p>
      </div>
    );
  }

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <LoadingSpinner size="lg" label="Loading module..." />
      </div>
    );
  }

  if (error || !module) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="rounded-lg bg-red-50 border border-red-200 p-8 text-center max-w-sm">
          <p className="font-medium text-red-700">Failed to load module</p>
          <p className="mt-1 text-sm text-red-500">
            {error?.message ?? 'Module not found.'}
          </p>
        </div>
      </div>
    );
  }

  const handleSaveNotes = async (summary: string | null, annotations: string[]) => {
    await saveNotes({ summary, annotations });
  };

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-gray-50">
      <ModuleHeader module={module} />

      <div className="flex flex-1 overflow-hidden">
        {/* Left panel: source content */}
        <div className="flex w-1/2 flex-col border-r border-gray-200 bg-white overflow-hidden">
          {/* Tab bar */}
          <div className="flex border-b border-gray-200">
            <button
              onClick={() => setActiveTab('source')}
              className={[
                'px-4 py-2.5 text-sm font-medium border-b-2 transition-colors',
                activeTab === 'source'
                  ? 'border-blue-600 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700',
              ].join(' ')}
            >
              Content
            </button>
            <button
              onClick={() => setActiveTab('notes')}
              className={[
                'px-4 py-2.5 text-sm font-medium border-b-2 transition-colors',
                activeTab === 'notes'
                  ? 'border-blue-600 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700',
              ].join(' ')}
            >
              Notes
            </button>
          </div>

          <div className="flex-1 overflow-hidden">
            {activeTab === 'source' && <SourcePanel module={module} />}
            {activeTab === 'notes' && (
              <div className="flex h-full flex-col overflow-y-auto p-6">
                <NotesView
                  notes={notes ?? null}
                  isLoading={notesLoading}
                  isGenerating={isGenerating}
                  onGenerate={triggerGenerate}
                />
              </div>
            )}
          </div>
        </div>

        {/* Right panel: chat (Content tab) or notes editor (Notes tab) */}
        <div className="flex w-1/2 flex-col overflow-hidden">
          {activeTab === 'source' ? (
            <ChatPanel
              messages={messages}
              isThinking={isThinking}
              onSend={sendMessage}
            />
          ) : (
            <NotesEditor
              notes={notes ?? null}
              onSave={handleSaveNotes}
              isSaving={isSaving}
            />
          )}
        </div>
      </div>
    </div>
  );
}
