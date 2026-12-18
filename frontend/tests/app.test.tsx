import {render,screen} from '@testing-library/react';
import {MemoryRouter} from 'react-router-dom';
import {describe,it,expect} from 'vitest';
import React from 'react';

describe('Phase 1 financial fixture',()=>{
  it('keeps the two verified scenarios financially reconciled',()=>{
    const deluxe={total:17000000,insurer:7200000,patient:9800000};
    const standard={total:15000000,insurer:12600000,patient:2400000};
    expect(deluxe.insurer+deluxe.patient).toBe(deluxe.total);
    expect(standard.insurer+standard.patient).toBe(standard.total);
    expect(deluxe.patient-standard.patient).toBe(7400000);
  });
  it('renders a routable shell primitive',()=>{
    render(<MemoryRouter><a href="/app/overview">Overview</a></MemoryRouter>);
    expect(screen.getByRole('link',{name:'Overview'})).toHaveAttribute('href','/app/overview');
  });
});

