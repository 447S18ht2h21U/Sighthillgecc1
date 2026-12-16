import {useEffect,useState} from 'react';
import {
  RemainingExpenseReconciliation8080,
  type Reconciliation8080,
} from './RemainingExpenseReconciliation8080';
import {ApprovedProjectCompensation6182} from './ApprovedProjectCompensation6182';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type ExpenseRow={
  category:string;
  label:string;
  amount:string|null;
  editable:boolean;
};

type Calculation={
  retail_price:string;
  expenses:Record<string,string>;
  total_expenses:string;
  gross_profit:string;
  company_profit?:string;
  compensation_total?:string;
  remaining_cashflow?:string;
};

type Statement={
  evidence_id:string;
  evidence_digest:string;
  preparer_role:string;
  calculation:Calculation;
};

type State={
  project_id:string;
  msr_id:string;
  source_digest:string;
  retail_price:string;
  established_expenses:string;
  expense_rows:ExpenseRow[];
  preparation_available:boolean;
  actor_role?:string;
  receipt_source_type?:string;
  expense_reconciliation_available?:boolean;
  statement_preparation_available?:boolean;
  remaining_expense_reconciliation?:Reconciliation8080;
  compensation_prerequisite?:{
    approved_arrangement_available:boolean;
    compensation_categories:string[];
    review_reasons:string[];
    contract_signed_date:string|null;
  };
  approval_available:boolean;
  expense_statement_approved:boolean;
  statement:Statement|null;
  approval:{reviewer_role:string}|null;
};

const money=(value:string|number)=>
  Number(value).toLocaleString('en-US',{
    style:'currency',currency:'USD',
  });

const checkStyle={
  display:'flex',
  alignItems:'flex-start',
  justifyContent:'flex-start',
  gap:10,
  width:'100%',
  textAlign:'left' as const,
  margin:'10px 0',
};

const boxStyle={
  width:18,
  height:18,
  minWidth:18,
  flex:'0 0 18px',
  margin:'2px 0 0',
};

export function FictionalExpenseWorkspace6662({
  api,projectId,msrId,
}:{
  api:API;
  projectId:string;
  msrId:string;
}){
  const [state,setState]=useState<State|null>(null);
  const [amounts,setAmounts]=useState<Record<string,string>>({});
  const [complete,setComplete]=useState(false);
  const [overlap,setOverlap]=useState(false);
  const [fictional,setFictional]=useState(false);
  const [reviewed,setReviewed]=useState(false);
  const [busy,setBusy]=useState(true);
  const [error,setError]=useState('');

  const endpoint=`fictional-expense-workspace/${projectId}/`;

  function accept(value:State){

    if(
      value.project_id!==projectId ||
      value.msr_id!==msrId
    ){
      throw new Error('Project expense identity differs.');
    }

    setState(value);
    if(value.remaining_expense_reconciliation){
      setAmounts(value.remaining_expense_reconciliation.amounts);
    }
  }

  useEffect(()=>{
    let active=true;

    setBusy(true);
    setError('');
    setState(null);

    void api<State>(endpoint)
      .then(value=>{
        if(active)accept(value);
      })
      .catch(reason=>{
        if(active)setError((reason as Error).message);
      })
      .finally(()=>{
        if(active)setBusy(false);
      });

    return ()=>{active=false;};
  },[api,endpoint,msrId]);

  async function refresh(){
    if(busy)return;
    setBusy(true);
    setError('');
    try{
      accept(await api<State>(endpoint));
      setComplete(false);
      setOverlap(false);
      setFictional(false);
      setReviewed(false);
    }catch(reason){
      setError((reason as Error).message);
    }finally{
      setBusy(false);
    }
  }

  async function reconcileAction(
    payload:Record<string,unknown>
  ):Promise<boolean>{
    if(busy||!state)return false;
    setBusy(true);
    setError('');
    try{
      accept(await api<State>(endpoint,'POST',payload));
      setComplete(false);
      setOverlap(false);
      setFictional(false);
      return true;
    }catch(reason){
      setError((reason as Error).message);
      return false;
    }finally{
      setBusy(false);
    }
  }

  async function submit(action:'prepare'|'approve'){

    if(!state||busy)return;

    setBusy(true);
    setError('');

    try{

      const payload=action==='prepare'
        ?{
          action,
          source_digest:state.source_digest,
          amounts:state.remaining_expense_reconciliation
            ?.amounts??amounts,
          fictional_confirmed:fictional,
          all_expenses_confirmed:complete,
          no_overlap_confirmed:overlap,
        }
        :{
          action,
          statement_digest:state.statement?.evidence_digest,
          review_confirmed:reviewed,
          fictional_confirmed:fictional,
        };

      accept(
        await api<State>(endpoint,'POST',payload)
      );

      setComplete(false);
      setOverlap(false);
      setFictional(false);
      setReviewed(false);

    }catch(reason){

      setError((reason as Error).message);

    }finally{

      setBusy(false);
    }
  }

  if(!state){

    return <section>
      {busy&&<p role="status">Loading project expenses...</p>}
      {error&&<p role="alert" className="error">{error}</p>}
    </section>;
  }

  const editable=state.expense_rows.filter(row=>row.editable);

  const automatic=
    state.receipt_source_type==='AUTOMATIC_RECEIPT';

  const reconciliation=state.remaining_expense_reconciliation;

  const prerequisite=state.compensation_prerequisite;

  const covered=prerequisite?.compensation_categories??[];

  const amountsValid=automatic
    ?state.statement_preparation_available===true
    :editable.every(row=>
    typeof amounts[row.category]==='string' &&
    /^[0-9]{1,10}(\.[0-9]{1,2})?$/.test(amounts[row.category])
  );

  const statement=state.statement;

  const status=state.expense_statement_approved
    ?'Completed - Project expenses approved'
    :statement
      ?state.approval_available
        ?'Action Required - Approve project expenses'
        :'Awaiting Others - Independent expense approval'
      :!state.preparation_available
        ?state.actor_role==='CEO'
          ?'Awaiting Others - Comptroller expense preparation'
          :'Action Required - Complete compensation prerequisites'
        :'Action Required - Complete project expenses';


const responsibilityClass=
    status.startsWith('Completed -')
      ?'veridian-notification--completed'
      :status.startsWith('Awaiting Others -')
        ?'veridian-notification--awaiting-others'
        :'veridian-notification--action-required';

  return <section style={{
    border:'1px solid #829DAA',
    borderRadius:8,
    padding:16,
    marginTop:16,
  }}>

    <h2>Project expenses and profitability</h2>

    <p>Approved retail price: <strong>
      {money(state.retail_price)}
    </strong></p>

    <p>Verified distributor expenses: <strong>
      {money(state.established_expenses)}
    </strong></p>

    <div className={responsibilityClass} style={{
      padding:14,
      color:'#142B3B',
      borderRadius:6,
      marginBottom:14,
    }}>
      <strong>{status}</strong>
    </div>

    <button type="button" disabled={busy}
      onClick={()=>void refresh()}>
      Refresh project expenses
    </button>

    {!statement&&automatic&&prerequisite&&<div>

      <p>Contract signed date: <strong>
        {prerequisite.contract_signed_date||'Not verified'}
      </strong></p>

      <p>Compensation arrangement: <strong>
        {prerequisite.approved_arrangement_available
          ?'Independently approved'
          :'Approval required'}
      </strong></p>

      {prerequisite.review_reasons.map(reason=>
        <p key={reason} role="status">{reason}</p>
      )}

      {!prerequisite.approved_arrangement_available&&
        state.actor_role==='COMPTROLLER'&&
        <p>Prepare the arrangement in Compensation Plans.
          Return here after independent approval.</p>
      }

    </div>}

    {!statement&&!automatic&&state.preparation_available&&<p>
      Enter each remaining fictional project expense.
      Enter zero explicitly where no expense applies.
      Verified distributor amounts cannot be changed here.
    </p>}

    <table style={{width:'100%'}}>
      <thead>
        <tr>
          <th style={{textAlign:'left'}}>Expense</th>
          <th style={{textAlign:'right'}}>Amount</th>
          <th style={{textAlign:'left'}}>Source</th>
        </tr>
      </thead>
      <tbody>
        {state.expense_rows.map(row=><tr key={row.category}>
          <td style={{padding:'8px 4px'}}>{row.label}</td>
          <td style={{textAlign:'right'}}>
            {statement
              ?money(statement.calculation.expenses[row.category])
              :automatic
                ?row.amount!==null
                  ?money(row.amount)
                  :covered.includes(row.category)
                    ?'Calculated automatically'
                    :'See additional expenses'
              :row.editable&&state.preparation_available
                ?<input
                  aria-label={row.label+' expense amount'}
                  type="text"
                  inputMode="decimal"
                  value={amounts[row.category]??''}
                  placeholder="0.00"
                  disabled={busy}
                  style={{
                    maxWidth:150,
                    textAlign:'right',
                  }}
                  onChange={event=>setAmounts(previous=>({
                    ...previous,
                    [row.category]:event.target.value,
                  }))}
                />
                :money(row.amount??'0')}
          </td>
          <td>
            {!row.editable
              ?'Verified distributor invoice'
              :automatic&&covered.includes(row.category)
                ?'Approved compensation'
                :automatic
                  ?'Additional expense reconciliation'
                  :'Management confirmation'}
          </td>
        </tr>)}
      </tbody>
    </table>

    {!statement&&automatic&&
      state.expense_reconciliation_available===true&&
      reconciliation&&
      <RemainingExpenseReconciliation8080
        key={projectId+':'+msrId}
        reconciliation={reconciliation}
        labels={Object.fromEntries(
          state.expense_rows.map(row=>[row.category,row.label])
        )}
        busy={busy}
        onAction={reconcileAction}
      />
    }

    {!statement&&state.preparation_available&&
      (!automatic||state.statement_preparation_available===true)&&<>
      {!automatic&&amountsValid&&<div style={{
        marginTop:16,
        padding:12,
        background:'#F7F8F5',
      }}>
        <p>Provisional total expenses: <strong>
          {money(
            Number(state.established_expenses)+
            editable.reduce(
              (sum,row)=>sum+Number(amounts[row.category]),0
            )
          )}
        </strong></p>

        <p>Provisional gross profit: <strong>
          {money(
            Number(state.retail_price)-
            Number(state.established_expenses)-
            editable.reduce(
              (sum,row)=>sum+Number(amounts[row.category]),0
            )
          )}
        </strong></p>

        <p className="muted">
          Preview only. Independent approval is required.
        </p>
      </div>}

      <label style={checkStyle}>
        <input type="checkbox" style={boxStyle}
          checked={complete}
          disabled={busy}
          onChange={event=>setComplete(event.target.checked)}/>
        <span>I confirm all applicable project expense categories are accounted for.</span>
      </label>

      <label style={checkStyle}>
        <input type="checkbox" style={boxStyle}
          checked={overlap}
          disabled={busy}
          onChange={event=>setOverlap(event.target.checked)}/>
        <span>I confirm these expenses do not duplicate distributor or other project expenses.</span>
      </label>

      <label style={checkStyle}>
        <input type="checkbox" style={boxStyle}
          checked={fictional}
          disabled={busy}
          onChange={event=>setFictional(event.target.checked)}/>
        <span>I confirm these are fictional acceptance amounts.</span>
      </label>

      <button type="button"
        disabled={
          busy||!state.preparation_available||
          !amountsValid||!complete||!overlap||!fictional
        }
        onClick={()=>void submit('prepare')}>
        Submit expense statement for approval
      </button>

      {!amountsValid&&<p className="muted">
        Enter a valid amount for each remaining expense category.
      </p>}
    </>}

    {statement&&<div style={{
      marginTop:16,
      padding:14,
      background:'#F7F8F5',
      border:'1px solid #829DAA',
      borderRadius:6,
    }}>
      <p>Total project expenses: <strong>
        {money(statement.calculation.total_expenses)}
      </strong></p>

      <p>Gross profit: <strong>
        {money(statement.calculation.gross_profit)}
      </strong></p>

      {statement.calculation.compensation_total!==undefined&&
        <p>Total compensation: <strong>
          {money(statement.calculation.compensation_total)}
        </strong></p>}

      {statement.calculation.remaining_cashflow!==undefined&&
        <p>Remaining cashflow before sales commission: <strong>
          {money(statement.calculation.remaining_cashflow)}
        </strong></p>}

      {statement.calculation.company_profit!==undefined&&
        <p>Company profit: <strong>
          {money(statement.calculation.company_profit)}
        </strong></p>}

      <p>Prepared by: {statement.preparer_role}</p>

      {state.approval&&
        <p>Independently approved by: {state.approval.reviewer_role}</p>
      }
    </div>}

    {state.approval_available&&<>
      <label style={checkStyle}>
        <input type="checkbox" style={boxStyle}
          checked={reviewed}
          disabled={busy}
          onChange={event=>setReviewed(event.target.checked)}/>
        <span>I reviewed all project expenses and confirmed the gross profit calculation.</span>
      </label>

      <label style={checkStyle}>
        <input type="checkbox" style={boxStyle}
          checked={fictional}
          disabled={busy}
          onChange={event=>setFictional(event.target.checked)}/>
        <span>I confirm these are fictional acceptance amounts.</span>
      </label>

      <button type="button"
        disabled={busy||!reviewed||!fictional}
        onClick={()=>void submit('approve')}>
        Approve project expenses
      </button>
    </>}

    {state.expense_statement_approved===true&&
      state.approval!==null&&
      statement!==null&&
      <ApprovedProjectCompensation6182
        key={projectId+':'+msrId+':'+statement.evidence_id}
        api={api}
        projectId={projectId}
        msrId={msrId}
        statementId={statement.evidence_id}
      />
    }

    {busy&&<p role="status">Processing project expenses...</p>}

    {error&&<p role="alert" className="error">{error}</p>}

    <p className="muted">
      Fictional financial preparation only.
      Receipt delivery, payroll authorization, financial posting
      and formal project completion remain protected.
    </p>
  </section>;
}
