import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import { reportHeightToParent } from './lib/embed';
import './styles.css';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);

// Lets a page that embeds the dashboard in an iframe size the frame to fit.
reportHeightToParent();
