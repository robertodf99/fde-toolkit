export function Tools({fit}:{fit:()=>void}) {
  return <div id="tools"><span id="hint">Drag to explore · Scroll to zoom · Esc to clear</span><button id="fit" onClick={fit}>Fit graph</button></div>;
}
