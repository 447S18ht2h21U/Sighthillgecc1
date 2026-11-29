import {
  useEffect,
  useState,
} from 'react';

import './RequiredInformation6325.css';


export type RequiredIssue6325={
  fieldId:string;
  message:string;
};


export function useRequiredInformation6325(){

  const [issues,setIssues]=
    useState<RequiredIssue6325[]>([]);

  const [focusRequest,setFocusRequest]=
    useState<{fieldId:string}|null>(null);


  useEffect(()=>{

    if(!focusRequest)return;

    const field=document.getElementById(
      focusRequest.fieldId
    );

    if(field instanceof HTMLElement){

      field.scrollIntoView({
        behavior:'auto',
        block:'center',
      });

      field.focus({preventScroll:true});

    }

  },[focusRequest]);


  function validate(next:RequiredIssue6325[]){

    const unique=next.filter(
      (issue,index,all)=>
        all.findIndex(
          other=>other.fieldId===issue.fieldId
        )===index
    );

    setIssues(unique);

    setFocusRequest(
      unique.length>0
        ?{fieldId:unique[0].fieldId}
        :null
    );

    return unique.length===0;

  }


  function clearField(fieldId:string){

    setIssues(previous=>
      previous.filter(
        issue=>issue.fieldId!==fieldId
      )
    );

  }


  function reset(){

    setIssues([]);
    setFocusRequest(null);

  }


  function message(fieldId:string){

    return issues.find(
      issue=>issue.fieldId===fieldId
    )?.message;

  }


  function attributes(fieldId:string){

    const invalid=Boolean(message(fieldId));

    return {
      id:fieldId,
      'aria-invalid':invalid,
      'aria-describedby':invalid
        ?fieldId+'-required-error'
        :undefined,
    };

  }


  return {
    issues,
    validate,
    clearField,
    reset,
    message,
    attributes,
  };

}


export function RequiredInformationSummary6325({
  issues,
}:{
  issues:RequiredIssue6325[];
}){

  if(issues.length===0)return null;

  return <div
    className="veridian-required-summary"
    role="alert">

    <strong>
      {issues.length===1
        ?'1 item needs your attention.'
        :issues.length+' items need your attention.'}
    </strong>

    <p>
      Complete the highlighted information below.
    </p>

    <ul>

      {issues.map(issue=>

        <li key={issue.fieldId}>

          <button
            type="button"
            className="veridian-required-link"
            onClick={()=>{

              const field=document.getElementById(
                issue.fieldId
              );

              if(field instanceof HTMLElement){

                field.scrollIntoView({
                  behavior:'auto',
                  block:'center',
                });

                field.focus({
                  preventScroll:true,
                });

              }

            }}>

            {issue.message}

          </button>

        </li>

      )}

    </ul>

  </div>;

}


export function RequiredInformationError6325({
  fieldId,message,
}:{
  fieldId:string;
  message?:string;
}){

  if(!message)return null;

  return <p
    id={fieldId+'-required-error'}
    className="veridian-required-error">

    {message}

  </p>;

}


export function RequiredMarker6325(){

  return <span
    className="veridian-required-marker"
    aria-hidden="true">

    {' *'}

  </span>;

}
