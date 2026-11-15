import React from 'react';
import { createRoot } from 'react-dom/client';
import { AmbientAtolye } from './AmbientAtolye';
import './index.css';

createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <AmbientAtolye />
  </React.StrictMode>,
);
