// Right panel: conversation history + composer.

import type { ConversationTurn } from '../../types/module';
import { MessageList } from './MessageList';
import { Composer } from './Composer';
import { TutorIcon } from './TutorIcon';

interface ChatPanelProps {
  messages: ConversationTurn[];
  isThinking: boolean;
  onSend: (content: string) => void;
}

function ChatHeader() {
  return (
    <div className="flex h-14 shrink-0 items-center gap-2.5 border-b border-gray-200 bg-white px-5 shadow-sm">
      <span className="flex h-7 w-7 items-center justify-center rounded-full bg-indigo-100 text-indigo-600">
        <TutorIcon size={14} />
      </span>
      <div>
        <h2 className="text-sm font-semibold leading-none text-gray-800">AI Tutor</h2>
        <p className="mt-0.5 text-xs text-gray-400">Ask anything about this module</p>
      </div>
    </div>
  );
}

export function ChatPanel({ messages, isThinking, onSend }: ChatPanelProps) {
  return (
    <div className="flex h-full flex-col">
      <ChatHeader />
      <MessageList messages={messages} isThinking={isThinking} />
      <Composer onSend={onSend} isDisabled={isThinking} />
    </div>
  );
}
