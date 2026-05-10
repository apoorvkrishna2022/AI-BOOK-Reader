// Header bar for the module view — breadcrumb, progress bar, stats row, and status chip.
import { Link } from 'react-router-dom';
import type { Module } from '../../types/module';

interface ModuleHeaderProps {
  module: Module;
}

type ModuleStatus = 'not_started' | 'in_progress' | 'completed';

function getStatus(module: Module): ModuleStatus {
  if (module.last_message_at === null) return 'not_started';
  if (module.current_page !== null && module.current_page >= module.page_end) return 'completed';
  return 'in_progress';
}

/** Clamp a value to [0, 1]. */
function clamp(value: number): number {
  return Math.min(1, Math.max(0, value));
}

/**
 * Progress ratio within the module.
 * Formula: (current_page - page_start) / (page_end - page_start), clamped 0–1.
 * Returns 0 when current_page is null or range is degenerate.
 */
function getProgressRatio(module: Module): number {
  const { current_page, page_start, page_end } = module;
  const range = page_end - page_start;
  if (current_page === null || range <= 0) return 0;
  return clamp((current_page - page_start) / range);
}

const STATUS_CHIP: Record<ModuleStatus, { label: string; className: string }> = {
  not_started: {
    label: 'Not started',
    className: 'bg-gray-100 text-gray-500',
  },
  in_progress: {
    label: 'In progress',
    className: 'bg-orange-100 text-orange-700',
  },
  completed: {
    label: 'Completed',
    className: 'bg-green-100 text-green-700',
  },
};

export function ModuleHeader({ module }: ModuleHeaderProps) {
  const status = getStatus(module);
  const chip = STATUS_CHIP[status];
  const progressRatio = getProgressRatio(module);
  const progressPercent = `${Math.round(progressRatio * 100)}%`;
  const pageCount = module.page_end - module.page_start + 1;

  return (
    <div className="border-b border-gray-200 bg-white">
      {/* Main header content */}
      <div className="px-6 pt-4 pb-3">
        {/* Breadcrumb nav */}
        <nav className="mb-2 flex items-center gap-1.5 text-xs text-gray-400">
          <Link
            to="/library"
            className="hover:text-blue-600 transition-colors"
          >
            Library
          </Link>
          <span className="text-gray-300">›</span>
          <Link
            to={`/books/${module.book_id}`}
            className="hover:text-blue-600 transition-colors truncate max-w-[200px]"
            title={module.chapter}
          >
            {module.chapter}
          </Link>
          <span className="text-gray-300">›</span>
          <span className="text-gray-600 truncate max-w-[300px]" title={module.title}>
            {module.title}
          </span>
        </nav>

        {/* Title */}
        <h1 className="text-lg font-semibold text-gray-900 leading-tight mb-2">
          {module.title}
        </h1>

        {/* Stats row */}
        <div className="flex items-center justify-between gap-4">
          <p className="text-sm text-gray-500 flex items-center gap-1.5 flex-wrap">
            <span>{module.chapter}</span>
            <span className="text-gray-300">·</span>
            <span>
              {pageCount}&nbsp;{pageCount === 1 ? 'page' : 'pages'}
            </span>
            <span className="text-gray-300">·</span>
            <span>{module.estimated_read_time}&nbsp;min&nbsp;read</span>
          </p>

          {/* Status chip */}
          <span
            className={[
              'flex-shrink-0 rounded-full px-2.5 py-0.5 text-xs font-medium',
              chip.className,
            ].join(' ')}
          >
            {chip.label}
          </span>
        </div>
      </div>

      {/* Progress bar — full width, flush to the bottom of the header */}
      <div className="h-1 w-full bg-gray-200">
        <div
          className="h-full bg-blue-500 transition-all duration-500"
          style={{ width: progressPercent }}
          role="progressbar"
          aria-valuenow={Math.round(progressRatio * 100)}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label={`Module progress: ${progressPercent}`}
        />
      </div>
    </div>
  );
}
