import {useEffect,useState} from 'react';
import './ProcessingBanner6279.css';

type ProcessingBannerProps6279={
  title:string;
  detail:string;
};

export function ProcessingBanner6279({
  title,
  detail,
}:ProcessingBannerProps6279){

  const [takingLonger,setTakingLonger]=useState(false);

  useEffect(()=>{
    setTakingLonger(false);
    const timer=window.setTimeout(
      ()=>setTakingLonger(true),
      15000
    );
    return ()=>window.clearTimeout(timer);
  },[title,detail]);

  return (
    <div
      className="vpb-6279"
      role="status"
      aria-live="polite"
      aria-atomic="true"
    >
      <div className="vpb-6279-heading">
        <span
          className="vpb-6279-spinner"
          aria-hidden="true"
        />
        <h2>{title}</h2>
      </div>

      <p className="vpb-6279-detail">
        {detail}
      </p>

      <div
        className="vpb-6279-track"
        aria-hidden="true"
      >
        <div className="vpb-6279-progress"/>
      </div>

      <p className="vpb-6279-status">
        Processing in progress. No additional action required.
      </p>

      {takingLonger&&
        <p className="vpb-6279-long">
          This is taking longer than expected.
          Please do not submit the same request again.
        </p>
      }
    </div>
  );
}
