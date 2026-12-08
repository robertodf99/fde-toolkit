import { useLayoutEffect, useRef } from 'react';
export function useListFade() {
  const ref=useRef<HTMLDivElement>(null);
  useLayoutEffect(()=>{
    const el=ref.current!;
    const update=()=>{el.classList.toggle('fade-top',el.scrollTop>1);el.classList.toggle('fade-bottom',el.scrollTop<el.scrollHeight-el.clientHeight-1);};
    const observer=new ResizeObserver(update);observer.observe(el);el.addEventListener('scroll',update);update();
    return ()=>{observer.disconnect();el.removeEventListener('scroll',update);};
  });
  return ref;
}
