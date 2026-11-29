import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import App from '../App';

describe('App smoke', () => {
  it('renders the shell without crashing', async () => {
    render(<App />);
    expect(screen.getByText('SmartFleet')).toBeInTheDocument();
  });
});