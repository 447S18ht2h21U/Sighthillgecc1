import type {CSSProperties} from 'react';

/**
 * Shared Payroll display helpers.
 * Presentation only: no financial calculations,
 * authorization decisions or API transformations.
 */

export function payrollDisplayDate7093(value:string):string {
  const match=/^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  return match
    ? `${match[2]}/${match[3]}/${match[1]}`
    : value;
}

export const payrollAmountStyle7093:CSSProperties={
  margin:0,
  textAlign:'right',
  whiteSpace:'nowrap',
  fontVariantNumeric:'tabular-nums',
};

export const payrollDateFormStyle7093:CSSProperties={
  display:'flex',
  flexWrap:'wrap',
  gap:12,
  alignItems:'flex-end',
  margin:'18px 0',
};

export const payrollDateLabelStyle7093:CSSProperties={
  display:'flex',
  flexDirection:'column',
  gap:4,
  margin:0,
};

export const payrollDateButtonStyle7093:CSSProperties={
  margin:0,
  minHeight:44,
};
