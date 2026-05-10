import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { IngestionStatusBadge } from '../../components/upload/IngestionStatusBadge';

describe('IngestionStatusBadge', () => {
  it('renders Pending for pending status', () => {
    render(<IngestionStatusBadge status="pending" />);
    expect(screen.getByText('Pending')).toBeTruthy();
  });

  it('renders Processing for processing status', () => {
    render(<IngestionStatusBadge status="processing" />);
    expect(screen.getByText('Processing...')).toBeTruthy();
  });

  it('renders Ready for ready status', () => {
    render(<IngestionStatusBadge status="ready" />);
    expect(screen.getByText('Ready')).toBeTruthy();
  });

  it('renders Failed for failed status', () => {
    render(<IngestionStatusBadge status="failed" />);
    expect(screen.getByText('Failed')).toBeTruthy();
  });

  it('shows error message for failed status when provided', () => {
    render(<IngestionStatusBadge status="failed" errorMessage="PDF has no TOC." />);
    expect(screen.getByText('PDF has no TOC.')).toBeTruthy();
  });

  it('does not show error message when not failed', () => {
    render(<IngestionStatusBadge status="ready" errorMessage="Some error" />);
    expect(screen.queryByText('Some error')).toBeNull();
  });
});
