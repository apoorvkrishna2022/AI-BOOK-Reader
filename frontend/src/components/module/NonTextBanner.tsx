// US-11: Static banner shown when has_non_text_content === true.
// Exact message text per US-11 acceptance criteria.

interface NonTextBannerProps {
  show: boolean;
}

export function NonTextBanner({ show }: NonTextBannerProps) {
  if (!show) return null;

  return (
    <div
      role="note"
      className="flex items-start gap-2 rounded-lg bg-amber-50 border border-amber-200 px-4 py-3 text-sm text-amber-800"
    >
      <span aria-hidden="true">⚠</span>
      <span>
        This module contains figures, tables, or equations that are not shown in the text view.
      </span>
    </div>
  );
}
