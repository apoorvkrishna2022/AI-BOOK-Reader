import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { NonTextBanner } from '../../components/module/NonTextBanner';

describe('NonTextBanner', () => {
  it('renders the exact required message text when show is true', () => {
    render(<NonTextBanner show={true} />);
    expect(
      screen.getByText(
        'This module contains figures, tables, or equations that are not shown in the text view.',
      ),
    ).toBeTruthy();
  });

  it('renders nothing when show is false', () => {
    const { container } = render(<NonTextBanner show={false} />);
    expect(container.firstChild).toBeNull();
  });
});
