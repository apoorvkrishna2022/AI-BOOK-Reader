// Single module entry in the chapter tree — rich card with status dot, page range, read time.
import { Link } from 'react-router-dom';
import type { ModuleSummary } from '../../types/book';

interface ModuleListItemProps {
  module: ModuleSummary;
  isLast: boolean;
}

type ModuleStatus = 'not_started' | 'in_progress' | 'completed';

function getStatus(module: ModuleSummary): ModuleStatus {
  if (module.last_message_at === null) return 'not_started';
  if (module.current_page !== null && module.current_page >= module.page_end) return 'completed';
  return 'in_progress';
}

const STATUS_DOT: Record<ModuleStatus, string> = {
  not_started: 'border-gray-300 bg-white',
  in_progress:  'border-orange-400 bg-orange-400',
  completed:    'border-green-500 bg-green-500',
};

const STATUS_LINE: Record<ModuleStatus, string> = {
  not_started: 'bg-gray-200',
  in_progress:  'bg-orange-200',
  completed:    'bg-green-200',
};

const STATUS_LABEL: Record<ModuleStatus, string> = {
  not_started: 'Not started',
  in_progress:  'In progress',
  completed:    'Completed',
};

export function ModuleListItem({ module, isLast }: ModuleListItemProps) {
  const status = getStatus(module);
  const pageCount = module.page_end - module.page_start + 1;

  return (
    // Wrapper holds the vertical timeline line + the card itself side-by-side
    <div className="flex gap-3">
      {/* Timeline column: dot + connector line */}
      <div className="flex flex-col items-center">
        {/* Status dot */}
        <div
          className={`mt-3.5 h-3 w-3 flex-shrink-0 rounded-full border-2 ${STATUS_DOT[status]}`}
          title={STATUS_LABEL[status]}
        />
        {/* Connector line — hidden after the last item */}
        {!isLast && (
          <div className={`mt-1 w-0.5 flex-1 ${STATUS_LINE[status]}`} />
        )}
      </div>

      {/* Card */}
      <Link
        to={`/modules/${module.module_id}`}
        className="group mb-2 flex flex-1 items-center justify-between rounded-lg border border-gray-100 bg-white px-4 py-3 shadow-sm transition-colors hover:border-blue-200 hover:bg-blue-50 hover:shadow-md"
      >
        <div className="flex flex-col gap-0.5 min-w-0">
          <span className="truncate text-sm font-semibold text-gray-800 group-hover:text-blue-700">
            {module.title}
          </span>
          <span className="text-xs text-gray-400">
            Pages&nbsp;{module.page_start}–{module.page_end}
            <span className="mx-1.5 text-gray-300">·</span>
            {pageCount}&nbsp;{pageCount === 1 ? 'page' : 'pages'}
            <span className="mx-1.5 text-gray-300">·</span>
            {module.estimated_read_time}&nbsp;min&nbsp;read
            {module.has_non_text_content && (
              <span className="ml-2 text-amber-600" title="Contains figures or equations">
                visual content
              </span>
            )}
          </span>
        </div>

        {/* Chevron */}
        <svg
          className="ml-3 h-4 w-4 flex-shrink-0 text-gray-300 transition-colors group-hover:text-blue-400"
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          strokeWidth={2}
        >
          <path strokeLinecap="round" strokeLinejoin="round" d="M9 5l7 7-7 7" />
        </svg>
      </Link>
    </div>
  );
}
