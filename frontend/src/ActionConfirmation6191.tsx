import {useEffect,useRef} from 'react';
import {createPortal} from 'react-dom';

export type ActionMessage6191={
  kind:'success'|'error'|'pending';
  title:string;
  project:string;
  detail:string;
  next:string;
};

export function ActionConfirmation6191({
  message,onDismiss,
}:{
  message:ActionMessage6191|null;
  onDismiss:()=>void;
}){
  const target=useRef<HTMLDivElement>(null);

  useEffect(()=>{
    if(!message)return;

    window.scrollTo({top:0,behavior:'auto'});
    target.current?.focus({preventScroll:true});
  },[message]);

  if(!message)return null;

  const colors={
    success:{background:'#087F75',color:'#FFFFFF'},
    error:{background:'#A12626',color:'#FFFFFF'},
    pending:{background:'#FFF2D8',color:'#142B3B'},
  }[message.kind];

  return createPortal(
    <div
      ref={target}
      tabIndex={-1}
      role={message.kind==='error'?'alert':'status'}
      aria-live={message.kind==='error'?'assertive':'polite'}
      aria-atomic="true"
      style={{
        position:'fixed',
        top:60,
        left:'50%',
        transform:'translateX(-50%)',
        width:'min(900px,calc(100vw - 32px))',
        maxHeight:'50vh',
        overflowY:'auto',
        zIndex:10000,
        padding:20,
        boxSizing:'border-box',
        borderRadius:8,
        boxShadow:'0 6px 24px rgba(20,43,59,0.24)',
        ...colors,
      }}
    >
      <div style={{
        display:'flex',
        alignItems:'flex-start',
        gap:16,
      }}>
        <span aria-hidden="true" style={{
          fontSize:30,
          lineHeight:1,
        }}>
          {message.kind==='success'
            ?String.fromCharCode(10003)
            :message.kind==='error'?'!':'...'}
        </span>

        <div style={{flex:1}}>
          <h2 style={{
            margin:'0 0 8px',
            color:'inherit',
            fontSize:20,
          }}>
            {message.title}
          </h2>

          <p style={{margin:'4px 0',color:'inherit'}}>
            Project {message.project}
          </p>

          <p style={{margin:'4px 0',color:'inherit'}}>
            {message.detail}
          </p>

          <p style={{margin:'8px 0 0',color:'inherit'}}>
            <strong>Next:</strong> {message.next}
          </p>
        </div>

        <button type="button"
          onClick={onDismiss}
          style={{
            background:'#FFFFFF',
            color:'#142B3B',
            border:'1px solid #829DAA',
            borderRadius:5,
            padding:'8px 12px',
          }}>
          Dismiss
        </button>
      </div>
    </div>,
    document.body
  );
}
