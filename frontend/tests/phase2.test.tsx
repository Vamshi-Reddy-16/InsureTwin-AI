import {render,screen,waitFor} from '@testing-library/react';
import {describe,it,expect,vi,afterEach} from 'vitest';
import {Phase2Simulator} from '../src/features/Phase2Simulator';

const result={simulation_id:'sim-test',estimated_insurer_contribution_paise:7200000,estimated_patient_expense_paise:9800000,total_hospital_expenses_paise:17000000,eligible_room_expenses_paise:2000000,eligible_treatment_expenses_paise:6000000,eligible_expenses_before_copay_paise:8000000,exclusion_deductions_paise:1000000,room_rent_deductions_paise:2000000,proportionate_deductions_paise:6000000,treatment_sublimit_deductions_paise:0,deductible_amount_paise:0,copayment_amount_paise:800000,coverage_ceiling_deductions_paise:0,coverage_percentage_bps:4235,remaining_coverage_after_hypothetical_claim_paise:50000000,calculation_trace:[],policy_clause_references:[],warnings:[],assumptions:[],result_status:'complete',disclaimer:'test'};

afterEach(()=>vi.restoreAllMocks());

describe('Phase 2 simulator UI',()=>{
  it('renders backend-computed results and sensitivity state',async()=>{
    const fetchMock=vi.fn().mockResolvedValueOnce({ok:true,json:async()=>result}).mockResolvedValueOnce({ok:true,json:async()=>({points:[{value:400000,estimated_patient_expense_paise:2400000,estimated_insurer_contribution_paise:12600000,coverage_percentage_bps:8400}]})});
    vi.stubGlobal('fetch',fetchMock);
    render(<Phase2Simulator/>);
    await waitFor(()=>expect(screen.getByText('₹98,000')).toBeInTheDocument());
    expect(screen.getByText('1 backend points')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});

