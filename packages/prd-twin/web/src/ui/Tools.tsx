export function Tools({fit,bottomInset=0}:{fit:()=>void;bottomInset?:number}) {
  return <div id="tools" style={bottomInset?{bottom:bottomInset+16}:undefined}><span id="hint">Drag to explore · Scroll to zoom · Esc to clear</span><button id="fit" onClick={fit}>Fit graph</button></div>;
}
