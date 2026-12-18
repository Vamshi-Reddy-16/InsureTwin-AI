import {fireEvent,render,screen,waitFor} from '@testing-library/react';
import {describe,it,expect,vi,afterEach} from 'vitest';
import {Phase4Copilot} from '../src/features/Phase4Copilot';

const response={answer:'The deterministic engine returns ₹72,000 insurer and ₹98,000 patient.',detected_task:'financial_simulation',financial_facts:[{label:'Estimated insurer contribution',value_paise:7200000,source:'deterministic_engine'},{label:'Estimated patient expense',value_paise:9800000,source:'deterministic_engine'}],citations:[{citation_id:'c1',document_name:'Synthetic policy',clause_id:'P-04',page_number:2,excerpt:'The ratio applies to specified treatment charges.',verification_status:'verified',source_type:'synthetic_fixture'}],tool_executions:[{name:'calculate_expenses',status:'completed',summary:'Used the authoritative Phase 2 engine.'}],warnings:[],missing_information:[],unsupported_conditions:[],provider_status:'live',model:'gemini-3.5-flash-lite',disclaimer:'test'};

afterEach(()=>vi.restoreAllMocks());

describe('Phase 4 copilot UI',()=>{
 it('creates a conversation, submits a message and renders grounded facts',async()=>{
  const fetchMock=vi.fn().mockResolvedValueOnce({ok:true,json:async()=>({conversation_id:'conv-test'})}).mockResolvedValueOnce({ok:true,json:async()=>response});vi.stubGlobal('fetch',fetchMock);
  render(<Phase4Copilot/>);
  await waitFor(()=>expect(screen.getByText('Make the financial consequence legible.')).toBeInTheDocument());
  fireEvent.change(screen.getByLabelText('Ask Copilot'),{target:{value:'Calculate the benchmark'}});
  fireEvent.click(screen.getByRole('button',{name:/^Ask$/}));
  await waitFor(()=>expect(screen.getByText('The deterministic engine returns ₹72,000 insurer and ₹98,000 patient.')).toBeInTheDocument());
  expect(screen.getByText('₹72,000')).toBeInTheDocument();
  expect(screen.getByText('calculate expenses')).toBeInTheDocument();
 });

 it('shows citations for inspection and preserves language choices',async()=>{
  vi.stubGlobal('fetch',vi.fn().mockResolvedValueOnce({ok:true,json:async()=>({conversation_id:'conv-test'})}).mockResolvedValueOnce({ok:true,json:async()=>response}));
  render(<Phase4Copilot/>);
  await waitFor(()=>screen.getByText('Make the financial consequence legible.'));
  fireEvent.click(screen.getAllByText('What does P-04 mean for my room choice?')[0]);
  await waitFor(()=>expect(screen.getAllByText('The ratio applies to specified treatment charges.').length).toBeGreaterThan(0));
  expect(screen.getAllByText(/P-04/).length).toBeGreaterThan(0);
  fireEvent.change(screen.getByLabelText('Response language'),{target:{value:'te'}});
  expect((screen.getByLabelText('Response language') as HTMLSelectElement).value).toBe('te');
 });

 it('keeps provider failure visible without hiding the workspace',async()=>{
  vi.stubGlobal('fetch',vi.fn().mockRejectedValue(new Error('offline')));
  render(<Phase4Copilot/>);
  await waitFor(()=>expect(screen.getByText('The copilot is offline. Deterministic simulator pages remain available.')).toBeInTheDocument());
  expect(screen.getByText('Ask the policy. Inspect the answer.')).toBeInTheDocument();
 });
});
