import {render,screen,waitFor} from '@testing-library/react';
import {afterEach,describe,expect,it,vi} from 'vitest';
import {ResearchEvaluation} from '../src/features/ResearchEvaluation';

afterEach(()=>vi.restoreAllMocks());
describe('Phase 7 evaluation workspace',()=>{
  it('renders saved offline metrics with provenance',async()=>{
    vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:true,json:async()=>({evaluation_version:'phase7-offline-v1',evaluation_date:'2026-12-18',seed:20261218,deterministic:{financial:{sample_size:1000,invariant_pass_rate:1,latency_ms:{p95:.04},engine_version:'phase2-deterministic-v1',golden_cases:{deluxe:{insurer_paise:7200000},standard:{insurer_paise:12600000}}}},retrieval:{dataset_size:50,hybrid:{precision_at_5:.82}},mocked:{claim_audit:{f1:1,dataset_size:30},agent:{task_completion_rate:1,dataset_size:30},document_intelligence:{dataset_size:20}}})}));
    render(<ResearchEvaluation/>);
    await waitFor(()=>expect(screen.getByText('Measure what the system knows')).toBeInTheDocument());
    expect(screen.getByText('1,000 seeded scenarios')).toBeInTheDocument();
    expect(screen.getByText('50 labelled queries · lexical fallback')).toBeInTheDocument();
    expect(screen.getByText('0 in offline run')).toBeInTheDocument();
  });
});
