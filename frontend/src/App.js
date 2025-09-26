
import React from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import styled, { createGlobalStyle } from 'styled-components';

import Navigation from './components/Navigation';
import HomePage from './pages/HomePage';
import MapPage from './pages/MapPage';
import ExportPage from './pages/ExportPage';
import HelpPage from './pages/HelpPage';
import AdminPage from './pages/AdminPage';

const GlobalStyle = createGlobalStyle`
  * {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
  }

  body {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', 'Oxygen',
      'Ubuntu', 'Cantarell', 'Fira Sans', 'Droid Sans', 'Helvetica Neue',
      sans-serif;
    -webkit-font-smoothing: antialiased;
    -moz-osx-font-smoothing: grayscale;
    background-color: #F9FAFB;
    color: #111827;
    line-height: 1.5;
  }

  h1, h2, h3, h4, h5, h6 {
    color: #111827;
    font-weight: 700;
  }

  button {
    cursor: pointer;
    border: none;
    border-radius: 8px;
    font-weight: 600;
    transition: all 0.2s ease;
    min-height: 44px;
    padding: 0.75rem 1.5rem;
  }

  .btn-primary {
    background: #2563EB;
    color: white;
  }

  .btn-primary:hover {
    background: #1D4ED8;
    transform: translateY(-1px);
  }

  .btn-secondary {
    background: #F3F4F6;
    color: #374151;
    border: 1px solid #D1D5DB;
  }

  .btn-secondary:hover {
    background: #E5E7EB;
  }

  .btn-danger {
    background: #DC2626;
    color: white;
  }

  .btn-danger:hover {
    background: #B91C1C;
  }
`;

const AppContainer = styled.div`
  min-height: 100vh;
  display: flex;
  flex-direction: column;
`;

const MainContent = styled.main`
  flex: 1;
  padding: 0 1rem;
  max-width: 1400px;
  margin: 0 auto;
  width: 100%;
`;

function App() {
  return (
    <Router>
      <GlobalStyle />
      <AppContainer>
        <Navigation />
        <MainContent>
          <Routes>
            <Route path="/" element={<HomePage />} />
            <Route path="/mapa" element={<MapPage />} />
            <Route path="/exportar" element={<ExportPage />} />
            <Route path="/ayuda" element={<HelpPage />} />
            <Route path="/admin" element={<AdminPage />} />
          </Routes>
        </MainContent>
      </AppContainer>
    </Router>
  );
}

export default App;
