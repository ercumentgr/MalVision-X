import React from 'react';
const labels: Record<string,string> = {untrained:'Eğitilmemiş',unknown:'Bilinmiyor',anomalous:'Anormal yapı',malware:'Zararlı',benign:'Zararsız',demo:'Sentetik demo'};
export function Classification({decision,status,tr}: {decision:string;status:string;tr:boolean}){
  const key=status==='demo'?'demo':status==='untrained'?'untrained':decision;
  return <span data-classification={key}>{tr?labels[key]??key:key==='untrained'?'Untrained':key==='demo'?'Synthetic demo':key}</span>;
}
