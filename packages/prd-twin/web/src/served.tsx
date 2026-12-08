import { createRoot } from 'react-dom/client';
import { readData } from './data';
import { App } from './ui/App';
import { ChatPanel } from './chat/ChatPanel';
import './styles.css';
const data=readData();
createRoot(document.getElementById('root')!).render(<App data={data} chat={(show,visibleNodes,reserveBottom)=><ChatPanel nodes={data.nodes} visibleNodes={visibleNodes} reserveBottom={reserveBottom} show={show}/>}/>);
