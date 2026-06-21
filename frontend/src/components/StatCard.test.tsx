import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { StatCard } from './StatCard';

describe('StatCard', () => {
  it('renders label, value and sub-line', () => {
    render(
      <StatCard label="Estimated FTP" value="252 W" sub="CP model, r²=0.99" accent="orange" />,
    );
    expect(screen.getByText('Estimated FTP')).toBeInTheDocument();
    expect(screen.getByText('252 W')).toBeInTheDocument();
    expect(screen.getByText('CP model, r²=0.99')).toBeInTheDocument();
  });

  it('omits sub-line when not given', () => {
    const { container } = render(<StatCard label="Form" value="-12" />);
    expect(container.querySelector('.stat-sub')).toBeNull();
  });
});
