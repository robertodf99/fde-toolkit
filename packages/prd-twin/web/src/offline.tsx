import { createRoot } from 'react-dom/client';
import { readData } from './data';
import { App } from './ui/App';
import './styles.css';
createRoot(document.getElementById('root')!).render(<App data={readData()}/>);
