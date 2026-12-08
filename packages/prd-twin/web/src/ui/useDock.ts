import { useLayoutEffect, useRef } from 'react';
export function useDock<T extends HTMLElement>(visible:boolean, property='transform') {
  const ref=useRef<T>(null), first=useRef(true);
  useLayoutEffect(()=>{
    const el=ref.current!;
    if(first.current){el.hidden=!visible;el.classList.toggle('dock-closed',!visible);first.current=false;return;}
    if(visible){el.hidden=false;el.classList.add('dock-closed');void el.offsetWidth;el.classList.remove('dock-closed');return;}
    el.classList.add('dock-closed');
    const milliseconds=Math.max(0,...getComputedStyle(el).transitionDuration.split(',').map(s=>parseFloat(s)*(s.trim().endsWith('ms')?1:1000)));
    const finish=(event?:TransitionEvent)=>{if(event&&(event.target!==el||event.propertyName!==property))return;el.hidden=true;};
    const timeout=setTimeout(()=>finish(),milliseconds+50);
    if(milliseconds===0)finish();else el.addEventListener('transitionend',finish);
    return ()=>{clearTimeout(timeout);el.removeEventListener('transitionend',finish);};
  },[visible,property]);
  return ref;
}
