// Animated "AI is thinking" indicator — three pulsing dots inside an assistant bubble.

const DOT_DELAYS = ['0ms', '200ms', '400ms'];

export function ThinkingIndicator() {
  return (
    <div className="flex justify-start">
      <div className="rounded-2xl rounded-tl-sm bg-gray-100 px-4 py-3">
        <div className="flex items-center gap-1.5" aria-label="AI is thinking" role="status">
          {DOT_DELAYS.map((delay) => (
            <span
              key={delay}
              className="thinking-dot h-2 w-2 rounded-full bg-gray-400"
              style={{ animationDelay: delay }}
            />
          ))}
        </div>
      </div>
    </div>
  );
}
