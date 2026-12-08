import { dashPattern } from '../graph/logic';
export function FilterRows({values,hidden,toggle,colour,coreFor,counts}:{values:string[];hidden:Set<string>;toggle:(s:string)=>void;colour:(s:string)=>string;coreFor?:(s:string)=>string;counts:(s:string)=>number}) {
  return [...values].sort((a,b)=>a.localeCompare(b)).map(value=>{
    const core=coreFor?.(value),pattern=core?dashPattern(core):[];
    return <label className={'toggle'+(hidden.has(value)?' off':'')} key={value}>
      {core?<span className="line-swatch" style={{color:colour(value)}} title={pattern.length?(core==='part_of'?'Dotted':'Dashed')+': PRD structure and traceability':undefined}>
        <svg viewBox="0 0 20 4" width="20" height="4"><line x1="0" x2="20" y1="2" y2="2" stroke="currentColor" strokeWidth="2" strokeDasharray={pattern.join(' ')||undefined} strokeLinecap={core==='part_of'?'round':undefined}/></svg>
      </span>:<span className="dot" style={{backgroundColor:colour(value)}}/>}
      <span className="name">{value}</span><span className="filter-count">{hidden.has(value)?'hidden':counts(value).toLocaleString('en')}</span>
      <input type="checkbox" checked={!hidden.has(value)} aria-label={value} onChange={()=>toggle(value)}/>
    </label>;
  });
}
