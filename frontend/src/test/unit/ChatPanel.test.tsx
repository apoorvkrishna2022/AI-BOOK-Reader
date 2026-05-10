import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ChatPanel } from '../../components/chat/ChatPanel';
import type { ConversationTurn } from '../../types/module';

const mockMessages: ConversationTurn[] = [
  {
    role: 'assistant',
    content: 'Welcome to the module!',
    timestamp: '2026-01-01T10:00:00Z',
    is_synthetic_opening: true,
    is_recap: false,
  },
  {
    role: 'user',
    content: 'What is a reference frame?',
    timestamp: '2026-01-01T10:01:00Z',
    is_synthetic_opening: false,
    is_recap: false,
  },
  {
    role: 'assistant',
    content: 'A reference frame is a coordinate system.',
    timestamp: '2026-01-01T10:02:00Z',
    is_synthetic_opening: false,
    is_recap: false,
  },
];

describe('ChatPanel', () => {
  it('renders all messages in the conversation', () => {
    const onSend = vi.fn();
    render(<ChatPanel messages={mockMessages} isThinking={false} onSend={onSend} />);

    expect(screen.getByText('Welcome to the module!')).toBeTruthy();
    expect(screen.getByText('What is a reference frame?')).toBeTruthy();
    expect(screen.getByText('A reference frame is a coordinate system.')).toBeTruthy();
  });

  it('shows thinking indicator when isThinking is true', () => {
    const onSend = vi.fn();
    render(<ChatPanel messages={[]} isThinking={true} onSend={onSend} />);

    expect(screen.getByLabelText(/ai is thinking/i)).toBeTruthy();
  });

  it('calls onSend with message content when send button clicked', async () => {
    const onSend = vi.fn();
    const user = userEvent.setup();
    render(<ChatPanel messages={[]} isThinking={false} onSend={onSend} />);

    const input = screen.getByLabelText(/message input/i);
    await user.type(input, 'Hello AI');
    await user.click(screen.getByLabelText(/send message/i));

    expect(onSend).toHaveBeenCalledWith('Hello AI');
  });

  it('disables composer when isThinking is true', () => {
    const onSend = vi.fn();
    render(<ChatPanel messages={[]} isThinking={true} onSend={onSend} />);

    const sendButton = screen.getByLabelText(/send message/i);
    expect(sendButton).toBeDisabled();
  });

  it('renders empty state with no messages gracefully', () => {
    const onSend = vi.fn();
    render(<ChatPanel messages={[]} isThinking={false} onSend={onSend} />);

    expect(screen.getByLabelText(/conversation/i)).toBeTruthy();
  });
});
