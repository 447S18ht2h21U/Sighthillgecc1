import {useState} from 'react';

export type Address7540 = {
  street:string;
  city:string;
  state:string;
  zip:string;
};

export function parseAddress7540(
  value:string
):Address7540|null {

  const match=(value||'').trim().match(
    /^(.+?),\s*([^,]+),\s*([A-Za-z]{2})\s+(\d{5}(?:-\d{4})?)$/
  );

  if(!match)return null;

  return {
    street:match[1].trim(),
    city:match[2].trim(),
    state:match[3].toUpperCase(),
    zip:match[4],
  };
}

export function formatAddress7540(
  value:Address7540
):string {

  return [
    value.street.trim(),
    value.city.trim(),
    [
      value.state.trim().toUpperCase(),
      value.zip.trim()
    ].filter(Boolean).join(' ')
  ].filter(Boolean).join(', ');
}

export function completeAddress7540(
  value:Address7540
):boolean {

  return Boolean(
    value.street.trim()&&
    value.city.trim()&&
    /^[A-Za-z]{2}$/.test(value.state.trim())&&
    /^\d{5}(?:-\d{4})?$/.test(value.zip.trim())
  );
}

const states=[
  'AL','AK','AZ','AR','CA','CO','CT','DE','DC',
  'FL','GA','HI','ID','IL','IN','IA','KS','KY',
  'LA','ME','MD','MA','MI','MN','MS','MO','MT',
  'NE','NV','NH','NJ','NM','NY','NC','ND','OH',
  'OK','OR','PA','RI','SC','SD','TN','TX','UT',
  'VT','VA','WA','WV','WI','WY'
];

export function StructuredAddress7540({
  title,
  name,
  initial='',
  onChange,
  draftAllowed=false,
}:{
  title:string;
  name:string;
  initial?:string;
  onChange?:(address:string)=>void;
  draftAllowed?:boolean;
}){

  const [value,setValue]=useState<Address7540>(
    ()=>parseAddress7540(initial)||{
      street:initial,
      city:'',
      state:'',
      zip:'',
    }
  );

  function change(
    key:keyof Address7540,
    next:string
  ){
    const updated={
      ...value,
      [key]:next,
    };

    setValue(updated);
    onChange?.(formatAddress7540(updated));
  }

  return <fieldset className="veridian-address-7540">

    <legend>{title}</legend>

    <label className="address-street-7540">
      Street address
      <input
        aria-label={`${title} street address`}
        autoComplete="billing address-line1"
        value={value.street}
        required={!draftAllowed}
        maxLength={500}
        onChange={event=>
          change('street',event.target.value)
        }/>
    </label>

    <label>
      City
      <input
        aria-label={`${title} city`}
        autoComplete="billing address-level2"
        value={value.city}
        required={!draftAllowed}
        maxLength={100}
        onChange={event=>
          change('city',event.target.value)
        }/>
    </label>

    <label>
      State
      <select
        aria-label={`${title} state`}
        autoComplete="billing address-level1"
        value={value.state}
        required={!draftAllowed}
        onChange={event=>
          change('state',event.target.value)
        }>
        <option value="">Choose state</option>
        {states.map(state=>
          <option key={state} value={state}>
            {state}
          </option>
        )}
      </select>
    </label>

    <label>
      ZIP code
      <input
        aria-label={`${title} ZIP code`}
        autoComplete="billing postal-code"
        inputMode="numeric"
        pattern="[0-9]{5}(-[0-9]{4})?"
        maxLength={10}
        value={value.zip}
        required={!draftAllowed}
        onChange={event=>
          change('zip',event.target.value)
        }/>
    </label>

    <input
      type="hidden"
      name={name}
      value={formatAddress7540(value)}/>

  </fieldset>;
}
