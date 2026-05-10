// Sticky panel showing a list of validation errors for the TOC editor.
// Only rendered when errors.length > 0.
interface Props {
  errors: string[];
}

export function StructureValidationPanel({ errors }: Props) {
  if (errors.length === 0) return null;

  return (
    <div
      role="alert"
      className="rounded-lg border border-red-300 bg-red-50 p-4"
    >
      <p className="mb-2 text-sm font-semibold text-red-700">
        Please fix the following errors before saving:
      </p>
      <ul className="list-inside list-disc space-y-1">
        {errors.map((err, i) => (
          <li key={i} className="text-xs text-red-600">
            {err}
          </li>
        ))}
      </ul>
    </div>
  );
}
