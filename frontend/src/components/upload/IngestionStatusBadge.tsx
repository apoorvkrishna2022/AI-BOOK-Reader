// Status chip for book ingestion progress. Shown while status !== 'ready'.
import type { BookStatus } from '../../types/book';

interface IngestionStatusBadgeProps {
  status: BookStatus;
  errorMessage?: string | null;
}

const STATUS_CONFIG: Record<BookStatus, { label: string; classes: string }> = {
  pending: {
    label: 'Pending',
    classes: 'bg-gray-100 text-gray-700',
  },
  processing: {
    label: 'Processing...',
    classes: 'bg-yellow-100 text-yellow-800 animate-pulse',
  },
  extracted: {
    label: 'Awaiting Review',
    classes: 'bg-amber-100 text-amber-800',
  },
  ready: {
    label: 'Ready',
    classes: 'bg-green-100 text-green-800',
  },
  failed: {
    label: 'Failed',
    classes: 'bg-red-100 text-red-800',
  },
};

export function IngestionStatusBadge({ status, errorMessage }: IngestionStatusBadgeProps) {
  const { label, classes } = STATUS_CONFIG[status];

  return (
    <div className="flex flex-col items-start gap-1">
      <span
        className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-sm font-medium ${classes}`}
      >
        {status === 'processing' && (
          <span className="inline-block h-2 w-2 rounded-full bg-yellow-500 animate-pulse" aria-hidden="true" />
        )}
        {label}
      </span>
      {status === 'failed' && errorMessage && (
        <p className="text-sm text-red-600 mt-1">{errorMessage}</p>
      )}
    </div>
  );
}
