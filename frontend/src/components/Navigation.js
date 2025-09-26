
import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import styled from 'styled-components';
import { Home, Map, Download, HelpCircle, Settings } from 'lucide-react';

const NavContainer = styled.nav`
  background: white;
  border-bottom: 1px solid #E5E7EB;
  padding: 1rem 0;
  position: sticky;
  top: 0;
  z-index: 100;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
`;

const NavContent = styled.div`
  max-width: 1400px;
  margin: 0 auto;
  padding: 0 1rem;
  display: flex;
  justify-content: space-between;
  align-items: center;
`;

const Logo = styled.div`
  font-size: 1.5rem;
  font-weight: 700;
  color: #2563EB;
  display: flex;
  align-items: center;
  gap: 0.5rem;
`;

const NavMenu = styled.div`
  display: flex;
  gap: 1rem;
  align-items: center;

  @media (max-width: 768px) {
    gap: 0.5rem;
  }
`;

const NavLink = styled(Link)`
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.5rem 1rem;
  border-radius: 8px;
  text-decoration: none;
  color: ${props => props.$active ? '#2563EB' : '#6B7280'};
  background: ${props => props.$active ? '#EBF4FF' : 'transparent'};
  font-weight: 500;
  transition: all 0.2s;

  &:hover {
    background: #F3F4F6;
    color: #2563EB;
  }

  @media (max-width: 768px) {
    padding: 0.5rem;
    span {
      display: none;
    }
  }
`;

function Navigation() {
  const location = useLocation();

  const navItems = [
    { path: '/', label: 'Inicio', icon: Home },
    { path: '/mapa', label: 'Mapa', icon: Map },
    { path: '/exportar', label: 'Exportar', icon: Download },
    { path: '/ayuda', label: 'Ayuda', icon: HelpCircle },
    { path: '/admin', label: 'Admin', icon: Settings },
  ];

  return (
    <NavContainer>
      <NavContent>
        <Logo>
          🏢 Mapa CIT
        </Logo>
        
        <NavMenu>
          {navItems.map(({ path, label, icon: Icon }) => (
            <NavLink
              key={path}
              to={path}
              $active={location.pathname === path}
            >
              <Icon size={18} />
              <span>{label}</span>
            </NavLink>
          ))}
        </NavMenu>
      </NavContent>
    </NavContainer>
  );
}

export default Navigation;
