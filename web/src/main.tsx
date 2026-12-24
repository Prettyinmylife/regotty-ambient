import React from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import './index.css';
import './tema.css';
import { GOMULU } from './gomulu';

if (GOMULU) document.documentElement.classList.add('gomulu');

createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
