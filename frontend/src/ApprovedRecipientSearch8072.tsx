import {useEffect,useId,useState} from 'react';

export type ApprovedRecipient8072={
  identity_type:string;
  identity_id:string;
  recipient_name:string;
  recipient_number:string;
  user_id?:string|null;
  directory_name?:string;
  username?:string;
};

export function ApprovedRecipientSearch8072({
  recipients,value,onChange,disabled=false,
}:{
  recipients:ApprovedRecipient8072[];
  value:string;
  onChange:(recipient:ApprovedRecipient8072|null)=>void;
  disabled?:boolean;
}){
  const selected=recipients.find(person=>
    person.identity_type+':'+person.identity_id===value
  );

  const [query,setQuery]=useState('');
  const [open,setOpen]=useState(false);
  const [active,setActive]=useState(0);

  const inputId=useId();
  const resultsId=inputId+'-results';

  const displayName=(person:ApprovedRecipient8072)=>
    person.directory_name||person.recipient_name;

  useEffect(()=>{
    if(selected)setQuery(displayName(selected));
    else if(value!==':')setQuery('');
    setActive(0);
  },[selected,value]);

  const words=query.trim().toLowerCase().split(/\\s+/)
    .filter(Boolean);

  const matches=recipients.filter(person=>{
    const searchable=[
      person.recipient_name,
      person.directory_name,
      person.username,
      person.recipient_number,
    ].filter(Boolean).join(' ').toLowerCase();

    return words.every(word=>searchable.includes(word));
  }).slice(0,30);

  function choose(person:ApprovedRecipient8072){
    onChange(person);
    setQuery(displayName(person));
    setOpen(false);
    setActive(0);
  }

  return <div style={{position:'relative',margin:'8px 0'}}>
    <label htmlFor={inputId}>Recipient name</label>

    <input
      id={inputId}
      type="text"
      role="combobox"
      autoComplete="off"
      aria-autocomplete="list"
      aria-expanded={open&&!disabled}
      aria-controls={resultsId}
      aria-activedescendant={
        open&&matches[active]
          ?resultsId+'-'+active
          :undefined
      }
      disabled={disabled}
      value={query}
      placeholder="Search approved employee or contractor names"
      onFocus={()=>setOpen(true)}
      onBlur={()=>setOpen(false)}
      onChange={event=>{
        if(selected)onChange(null);
        setQuery(event.target.value);
        setActive(0);
        setOpen(true);
      }}
      onKeyDown={event=>{
        if(event.key==='Escape'){
          setOpen(false);
        }else if(event.key==='ArrowDown'){
          event.preventDefault();
          setOpen(true);
          setActive(index=>Math.min(
            index+1,Math.max(0,matches.length-1)
          ));
        }else if(event.key==='ArrowUp'){
          event.preventDefault();
          setActive(index=>Math.max(0,index-1));
        }else if(event.key==='Enter'){
          event.preventDefault();
          if(open&&matches[active])choose(matches[active]);
        }
      }}
    />

    {selected&&<p style={{color:'#087F75',margin:'4px 0'}}>
      Approved {selected.identity_type==='EMPLOYEE'
        ?'employee':'contractor engagement'}
      {' - '}{selected.recipient_number}
    </p>}

    {open&&!disabled&&<div
      id={resultsId}
      role="listbox"
      style={{
        border:'1px solid #829DAA',
        borderRadius:6,
        background:'#F7F8F5',
        maxHeight:240,
        overflowY:'auto',
      }}
    >
      {matches.length===0&&<p style={{padding:10}}>
        No matching approved recipient. Review the employee
        directory or contractor register before assigning compensation.
      </p>}

      {matches.map((person,index)=>
        <button
          key={person.identity_type+':'+person.identity_id}
          id={resultsId+'-'+index}
          role="option"
          aria-selected={index===active}
          type="button"
          onMouseDown={event=>event.preventDefault()}
          onClick={()=>choose(person)}
          style={{
            display:'block',
            width:'100%',
            textAlign:'left',
            padding:10,
            color:'#142B3B',
            background:index===active?'#DCE9E7':'#F7F8F5',
            border:0,
            borderBottom:'1px solid #829DAA',
          }}
        >
          <strong>{displayName(person)}</strong>
          <div>{person.recipient_name}</div>
          <small>
            {person.identity_type==='EMPLOYEE'
              ?'Employee':'Contractor'}
            {' - '}{person.recipient_number}
            {person.username?' - '+person.username:''}
          </small>
        </button>
      )}
    </div>}

    {!selected&&!open&&query&&<p className="muted">
      Select a matching approved identity to confirm the recipient.
    </p>}
  </div>;
}
