// Inline SVG sparkle icon for the AI Tutor header and synthetic message labels.

interface TutorIconProps {
  size?: number;
  className?: string;
}

export function TutorIcon({ size = 14, className = '' }: TutorIconProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 16 16"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      <path
        d="M8 1L9.5 6.5L15 8L9.5 9.5L8 15L6.5 9.5L1 8L6.5 6.5L8 1Z"
        fill="currentColor"
      />
    </svg>
  );
}
